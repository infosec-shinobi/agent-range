"""E08.6: exercise the integrated native lifecycle through the real dashboard API."""
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from dashboard.backend.main import app
from dashboard.backend.run_adapters import ADAPTERS
from dashboard.backend.runs import Manager
from dashboard.backend.test_native_adapters import HEADERS
from dashboard.backend.test_control_coverage import new_report
from tools import evidence, run_retirement_lab
from tools.operation_events import Emitter

RUNS = "/api/v1/runs"
HISTORY = "/api/v1/evidence/multi-lab"
COVERAGE = "/api/v1/controls/multi-lab"
TRACE = "/api/v1/telemetry/lab-08/runs"
NATIVE_COUNTS = {"lab-05": 11, "lab-06": 16, "lab-07": 22,
                 "lab-08": 8, "lab-09": 23, "lab-10": 42}


class CrossLabIntegrationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.manager = Manager(self.root)
        for patcher in (
            patch("dashboard.backend.runs.manager", self.manager),
            patch("dashboard.backend.telemetry.OUTPUT", self.root / "lab-08"),
            patch("dashboard.backend.runs.local_environment", side_effect=AssertionError("Docker invoked")),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def get(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, (url, response.text))
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    def start(self, lab):
        response = self.client.post(RUNS, json={"lab_id": lab}, headers=HEADERS)
        self.assertEqual(response.status_code, 202, response.text)
        return response.json()["run_id"]

    def wait(self):
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            state = self.manager.snapshot()
            if state.latest and state.latest.status != "running":
                return state
            time.sleep(.05)
        self.fail("Native worker did not complete")

    def events(self, ident, cursor=None):
        response = self.client.get(f"{RUNS}/{ident}/events", headers=(
            {} if cursor is None else {"Last-Event-ID": str(cursor)}))
        self.assertEqual(response.status_code, 200)
        return [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]

    def test_all_native_adapters_through_one_manager_and_all_read_surfaces(self):
        # Legacy fixture is a historical compatibility seed, not a Docker run.
        legacy_id = "a" * 32
        legacy_path = evidence.save(new_report(legacy_id, ["pass"] * 5), self.root / "evidence")
        legacy_before = legacy_path.read_bytes()
        saved = {}
        for lab_id, count in NATIVE_COUNTS.items():
            with self.subTest(lab=lab_id):
                release = threading.Event()
                # Deterministically test busy state before allowing the real child.
                def gated(run):
                    if not release.wait(10):
                        raise RuntimeError("Test gate not released")
                    return self.manager.execute(run)
                self.manager.launch = gated
                ident = self.start(lab_id)
                try:
                    self.assertTrue(self.get(RUNS)["blocked"])
                    for other in ADAPTERS:
                        self.assertEqual(self.client.post(RUNS, json={"lab_id": other},
                                                         headers=HEADERS).status_code, 409)
                    self.assertEqual(self.client.get(f"{RUNS}/{ident}/evidence").status_code, 409)
                finally:
                    release.set()
                    state = self.wait()
                self.assertEqual((state.latest.status, state.latest.exit_code,
                                  state.latest.recovery_required, state.blocked), ("pass", 0, False, False))
                self.assertEqual(state.latest.lab_id, lab_id)
                view = self.get(f"{RUNS}/{ident}/evidence")
                self.assertEqual((view["lab_id"], view["run_id"], view["cleanup"],
                                  view["control_effectiveness"]), (lab_id, ident, "success", "not_assessed"))
                self.assertEqual(len(view["scenarios"]), count)
                self.assertTrue(all(s["outcome"] == "pass" for s in view["scenarios"]))
                events = self.events(ident)
                self.assertEqual([e["sequence"] for e in events], list(range(1, len(events) + 1)))
                self.assertTrue(all(e["operation_id"] == ident for e in events))
                self.assertEqual([e["scenario"] for e in events if e["kind"] == "assertion"],
                                 [s["scenario"] for s in view["scenarios"]])
                self.assertEqual(events[-1]["kind"], "completed")
                self.assertEqual(events[-1]["outcome"], "pass")
                self.assertFalse(events[-1]["recovery_required"])
                self.assertNotIn("observation_gap", [e["kind"] for e in events])
                self.assertEqual(self.events(ident, len(events) - 1), events[-1:])
                self.assertFalse((self.root / f"events-{ident}.jsonl").exists())
                exact = f"{HISTORY}/{lab_id}/{ident}"
                self.assertEqual(self.get(exact)["evidence"], view)
                for previous_lab, previous in saved.items():
                    self.assertEqual(self.client.get(f"{RUNS}/{previous['run_id']}/events").status_code, 404)
                    self.assertEqual(self.client.get(f"{RUNS}/{previous['run_id']}/evidence").status_code, 404)
                    self.assertEqual(self.get(f"{HISTORY}/{previous_lab}/{previous['run_id']}")["evidence"], previous)
                saved[lab_id] = view

        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*.json")}
        # Restarts preserve composite reads but not prior latest-run state.
        with patch("dashboard.backend.runs.manager", Manager(self.root)):
            page = self.get(HISTORY)
            self.assertEqual(page["matching_reports"], 7)
            self.assertTrue(all(c["valid_reports"] == 1 and c["invalid_reports"] == c["pending_reports"] == 0
                                for c in page["counts"]))
            self.assertIsNone(self.get(RUNS)["latest"])
            for lab_id, view in saved.items():
                ident = view["run_id"]
                exact = f"{HISTORY}/{lab_id}/{ident}"
                detail = self.get(exact)
                self.assertEqual(detail["evidence"], view)
                export = self.get(exact + "/export?format=json")
                self.assertEqual(export["evidence"], {k: v for k, v in view.items() if k != "controls"})
                for assertion in view["scenarios"]:
                    facts = self.get(f"{exact}/scenario-facts/{assertion['scenario']}")
                    self.assertEqual((facts["lab_id"], facts["run_id"], facts["manifest_sha256"],
                                      facts["run_finished_at"], facts["run_outcome"]),
                                     (lab_id, ident, view["manifest_sha256"], view["finished_at"], "pass"))
                    self.assertEqual(facts["assertion"], assertion)
                    self.assertIsNotNone(facts["observation"])
                    self.assertEqual(facts["recorded_mode"], detail["recorded_mode"])
                    self.assertEqual(facts["guided"], detail["guided"])
            coverage = self.get(COVERAGE)
            self.assertEqual(coverage["control_effectiveness"], "not_assessed")
            self.assertEqual(len(coverage["controls"]), 71)
            assertions = {(s["lab_id"], s["scenario_id"]): s for c in coverage["controls"] for s in c["scenarios"]}
            self.assertEqual(len(assertions), 127)
            for lab_id, view in saved.items():
                for assertion in view["scenarios"]:
                    row = assertions[(lab_id, assertion["scenario"])]
                    self.assertFalse(row["source_unresolved"])
                    self.assertEqual(row["latest_attempt"], row["latest_result"])
                    self.assertEqual((row["latest_attempt"]["run_id"], row["latest_attempt"]["outcome"]),
                                     (view["run_id"], assertion["outcome"]))
            trace_id = saved["lab-08"]["run_id"]
            trace = self.get(f"{TRACE}/{trace_id}")
            self.assertEqual(trace, self.get(f"{TRACE}/{trace_id}/export"))
            self.assertEqual(trace["manifest_sha256"], saved["lab-08"]["manifest_sha256"])
            self.assertEqual(sum(len(s["observed"]["spans"]) for s in trace["scenarios"]), 50)
            self.assertEqual(sum(len(s["expected_spans"]) for s in trace["scenarios"]), 52)
            self.assertEqual(self.get("/api/v1/evidence")["matching_reports"], 1)
        self.assertEqual(legacy_path.read_bytes(), legacy_before)
        self.assertEqual(before, {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*.json")})

    def test_latest_native_and_historical_reads_share_file_identity_and_state_gate(self):
        ident = self.start("lab-05")
        self.assertEqual(self.wait().latest.status, "pass")
        latest_url = f"{RUNS}/{ident}/evidence"
        exact = f"{HISTORY}/lab-05/{ident}"
        self.assertEqual(self.get(latest_url), self.get(exact)["evidence"])
        sidecar = self.root / "lab-05" / "observations" / f"{ident}.json"
        alias = sidecar.with_suffix(".bak")
        try:
            alias.hardlink_to(sidecar)
        except OSError:
            self.skipTest("Hardlinks unsupported")
        try:
            for url in (latest_url, exact, exact + "/export?format=json",
                        exact + "/scenario-facts/approved-read"):
                self.assertEqual(self.client.get(url).status_code, 422, url)
        finally:
            alias.unlink()
        self.assertEqual(self.get(latest_url), self.get(exact)["evidence"])
        # A changed manager state during the read cannot silently downgrade the
        # dashboard-owned mode and identity check to an independent history read.
        from dashboard.backend import multi_lab_history as history
        original = history.manager_state
        previous = self.manager.latest
        def changed(manager):
            manager.latest = None
            return original(manager)
        try:
            with patch.object(history, "manager_state", side_effect=changed):
                self.assertEqual(self.client.get(latest_url).status_code, 409)
        finally:
            self.manager.latest = previous

    def test_failed_native_assertion_releases_lock_without_erasing_failure(self):
        # Suppress one actual audit delivery, retaining the real HTTP denial
        # and independent counters. Execute the same native runner in-process
        # solely to inject this deterministic fault; next run is a real child.
        original = run_retirement_lab.exercise

        def omit_audit(case, *args):
            if case.id == "orphan-trigger":
                with patch.object(run_retirement_lab.f.Reporter, "emit", return_value=None):
                    return original(case, *args)
            return original(case, *args)

        def launch(run):
            path = self.root / f"events-{run.run_id}.jsonl"
            try:
                return run_retirement_lab.run(output=self.root / run.lab_id,
                    run_id=run.run_id, print_results=False,
                    emitter=Emitter(path, ADAPTERS[run.lab_id].scenarios))[0]
            finally:
                self.manager.journal.ingest(path)
                path.unlink()

        self.manager.launch = launch
        with patch.object(run_retirement_lab, "exercise", side_effect=omit_audit):
            ident = self.start("lab-10")
            state = self.wait()
        self.assertEqual((state.latest.status, state.latest.exit_code,
                          state.latest.recovery_required, state.blocked), ("fail", 1, False, False))
        exact = f"{HISTORY}/lab-10/{ident}"
        failed = self.get(exact)["evidence"]
        self.assertEqual(self.get(f"{RUNS}/{ident}/evidence"), failed)
        assertion = next(s for s in failed["scenarios"] if s["scenario"] == "orphan-trigger")
        self.assertEqual((assertion["outcome"], assertion["actual"], assertion["expected"]),
                         ("fail", 403, 403))
        self.assertEqual(self.get(exact + "/scenario-facts/orphan-trigger")["assertion"], assertion)
        self.assertEqual(self.events(ident)[-1]["outcome"], "fail")
        self.manager.launch = self.manager.execute
        successor = self.start("lab-05")
        self.assertEqual(self.wait().latest.status, "pass")
        self.assertEqual(self.get(f"{RUNS}/{successor}/evidence")["lab_id"], "lab-05")
        self.assertEqual(self.get(exact)["evidence"], failed)
        self.assertEqual(self.get(exact + "/export?format=json")["evidence"]["outcome"], "fail")
        page = self.get(COVERAGE)
        matches = [s for c in page["controls"] for s in c["scenarios"]
                   if (s["lab_id"], s["scenario_id"]) == ("lab-10", "orphan-trigger")]
        self.assertTrue(matches)
        self.assertTrue(all(s["latest_attempt"]["run_id"] == ident and
                            s["latest_attempt"]["outcome"] == "fail" for s in matches))

    def test_real_child_deadline_reaped_lock_retained_and_confirmed_recovery(self):
        # Shorten only the test-owned adapter deadline; use the real command.
        adapters = {**ADAPTERS, "lab-05": replace(ADAPTERS["lab-05"], timeout=0)}
        spawn = subprocess.Popen
        children = []
        def capture(*args, **kwargs):
            child = spawn(*args, **kwargs)
            children.append(child)
            return child
        with (patch("dashboard.backend.runs.ADAPTERS", adapters),
              patch("dashboard.backend.runs.subprocess.Popen", side_effect=capture)):
            ident = self.start("lab-05")
            state = self.wait()
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].poll(), "Deadline must reap the owned child")
        self.assertEqual((state.latest.status, state.latest.recovery_required, state.blocked),
                         ("error", True, True))
        self.assertIsNone(state.latest.evidence_path)
        self.assertIsNone(state.lock_recovery_run_id)
        self.assertIn("deadline", state.latest.reason)
        self.assertEqual(self.events(ident)[-1]["recovery_required"], True)
        self.assertFalse((self.root / f"events-{ident}.jsonl").exists())
        self.assertEqual(self.client.post(RUNS, json={"lab_id": "lab-10"}, headers=HEADERS).status_code, 409)
        self.assertEqual(self.client.post(RUNS + "/recovery", json={"run_id": ident},
                         headers={**HEADERS, "X-EAS-Action": "clear-execution-lock"}).status_code, 409)
        # Simulate the documented operator recovery only in this temp directory,
        # after the actual captured process is confirmed reaped.
        restarted = Manager(self.root)
        self.assertTrue(restarted.snapshot().blocked)
        self.assertEqual(json.loads(restarted.marker.read_text()), {"run_id": ident, "project": state.latest.project})
        restarted.marker.unlink()
        with patch("dashboard.backend.runs.manager", restarted):
            accepted = self.start("lab-05")
            deadline = time.monotonic() + 120
            while restarted.snapshot().latest.status == "running" and time.monotonic() < deadline:
                time.sleep(.05)
            self.assertNotEqual(accepted, ident)
            self.assertEqual(restarted.snapshot().latest.status, "pass")
            self.assertFalse(restarted.snapshot().blocked)
            self.assertEqual(len(self.get(f"{HISTORY}/lab-05/{accepted}")["evidence"]["scenarios"]), 11)


if __name__ == "__main__":
    unittest.main()
