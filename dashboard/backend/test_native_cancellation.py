"""E08.6b1: cooperative native stop, acceptance and safe ownership checks."""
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
from dashboard.backend.runs import Manager, RunnerExit
from tools.validate_manifest import ROOT
from tools import evidence, run_approval_lab, run_containment_lab, run_context_lab, run_mcp_lab, run_retirement_lab, run_telemetry_lab

RUNS = "/api/v1/runs"
HISTORY = "/api/v1/evidence/multi-lab"
START = {"Origin": "http://localhost:8090", "X-EAS-Action": "start-run"}
CANCEL = {**START, "X-EAS-Action": "cancel-run"}


class NativeCancellationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.manager = Manager(self.root)
        patcher = patch("dashboard.backend.runs.manager", self.manager)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def start(self, lab):
        response = self.client.post(RUNS, headers=START, json={"lab_id": lab})
        self.assertEqual(response.status_code, 202, response.text)
        return response.json()["run_id"]

    def cancel(self, ident):
        return self.client.post(RUNS + "/cancel", headers=CANCEL, json={"run_id": ident})

    def until(self, predicate, message, timeout=45):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            value = predicate()
            if value:
                return value
            time.sleep(.01)
        self.fail(message)

    def wait(self):
        return self.until(lambda: self.manager.latest if self.manager.latest.status != "running" else None,
                          "Native worker did not finish")

    def test_all_six_runners_stop_at_safe_boundary_and_validate_partial_pair(self):
        # Actual fixture work: allow exactly one scenario, then ask for a stop.
        for lab, runner in (("lab-05", run_mcp_lab), ("lab-06", run_approval_lab),
                            ("lab-07", run_context_lab), ("lab-08", run_telemetry_lab),
                            ("lab-09", run_containment_lab), ("lab-10", run_retirement_lab)):
            with self.subTest(lab=lab):
                decisions = iter((False, True))
                ident = "e" * 32
                output = self.root / lab
                code, report, sidecar = runner.run(output=output, run_id=ident, print_results=False,
                                                   cancel_requested=lambda: next(decisions))
                self.assertEqual((code, report["outcome"], report["reason"], report["cleanup"]),
                                 (2, "error", evidence.NATIVE_CANCELLED, "success"))
                self.assertEqual(len(sidecar["observations"]), 1)
                self.assertEqual(report["scenarios"][0]["outcome"], "pass")
                self.assertTrue(all(s["outcome"] == "not_run" and s["actual"] is None
                                    for s in report["scenarios"][1:]))
                exact = self.client.get(f"{HISTORY}/{lab}/{ident}")
                self.assertEqual(exact.status_code, 200, exact.text)
                self.assertEqual(exact.json()["evidence"]["reason"], evidence.NATIVE_CANCELLED)
                scenario = report["scenarios"][1]["scenario"]
                facts = self.client.get(f"{HISTORY}/{lab}/{ident}/scenario-facts/{scenario}")
                self.assertEqual(facts.status_code, 200)
                self.assertIsNone(facts.json()["observation"])

    def test_actual_child_active_cancel_and_exact_replay_then_other_lab(self):
        children = []
        spawn = subprocess.Popen

        def capture(*args, **kwargs):
            child = spawn(*args, **kwargs)
            children.append(child)
            return child

        with patch("dashboard.backend.runs.subprocess.Popen", side_effect=capture):
            ident = self.start("lab-06")
            path = self.root / f"events-{ident}.jsonl"
            # Observe actual in-flight runner events, not a synthetic 'running' state.
            def observed_first():
                try:
                    return b'"kind":"assertion"' in path.read_bytes()
                except FileNotFoundError:
                    return False
            try:
                self.until(observed_first, "No actual assertion observed before cancellation")
                requested = self.cancel(ident)
                self.assertEqual(requested.status_code, 202, requested.text)
                self.assertTrue(requested.json()["latest"]["cancel_requested"])
                self.assertTrue(requested.json()["blocked"])
            finally:
                latest = self.wait()
        self.assertEqual((latest.status, latest.reason, latest.exit_code, latest.recovery_required,
                          latest.cancel_requested), ("error", evidence.NATIVE_CANCELLED, 2, False, True))
        self.assertFalse(self.manager.snapshot().blocked)
        self.assertEqual(len(children), 1)
        self.assertEqual(children[0].poll(), 2)
        view = self.client.get(f"{RUNS}/{ident}/evidence").json()
        passed = [s["scenario"] for s in view["scenarios"] if s["outcome"] == "pass"]
        self.assertGreaterEqual(len(passed), 1)
        self.assertLess(len(passed), len(view["scenarios"]))
        self.assertTrue(all(s["outcome"] == "not_run" for s in view["scenarios"][len(passed):]))
        response = self.client.get(f"{RUNS}/{ident}/events")
        events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
        self.assertEqual([e["scenario"] for e in events if e["kind"] == "assertion"], passed)
        self.assertEqual((events[-1]["kind"], events[-1]["outcome"], events[-1]["recovery_required"]),
                         ("completed", "error", False))
        replay = self.client.get(f"{RUNS}/{ident}/events", headers={"Last-Event-ID": str(len(events)-1)})
        self.assertEqual([json.loads(line[6:]) for line in replay.text.splitlines() if line.startswith("data: ")], events[-1:])
        self.assertEqual(self.cancel(ident).status_code, 409)
        self.assertNotEqual(self.start("lab-05"), ident)
        self.assertEqual(self.wait().status, "pass")
        self.assertEqual(self.client.get(f"{HISTORY}/lab-06/{ident}").json()["evidence"], view)

    def test_parent_pipe_eof_stops_real_child_without_claiming_dashboard_acceptance(self):
        # Model loss of the parent channel without killing an unrelated process.
        # No dashboard manager owns this child, so the test verifies only the
        # actual partial pair and reaped process, not acceptance or lock release.
        ident = "d" * 32
        event_path = self.root / f"events-{ident}.jsonl"
        event_path.touch()
        adapter = ADAPTERS["lab-06"]
        import sys
        with subprocess.Popen([sys.executable, "-E", "-s", *adapter.command(ident, self.root)],
                              cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL) as child:
            try:
                self.until(lambda: b'"kind":"assertion"' in event_path.read_bytes(),
                           "No assertion before parent pipe closed")
                child.stdin.close()
                self.assertEqual(child.wait(timeout=30), 2)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
        report, sidecar = adapter.read_native_pair(self.root, ident, dashboard_owned=True)
        self.assertEqual((report["reason"], report["cleanup"]), (evidence.NATIVE_CANCELLED, "success"))
        self.assertGreaterEqual(len(sidecar["observations"]), 1)
        self.assertLess(len(sidecar["observations"]), len(adapter.scenarios))

    def test_cancel_before_launch_is_exact_id_idempotent_and_no_child(self):
        release = threading.Event()
        def gated(run):
            release.wait(10)
            return self.manager.execute(run)
        self.manager.launch = gated
        ident = self.start("lab-05")
        try:
            self.assertEqual(self.client.post(RUNS+"/cancel", json={"run_id": ident}).status_code, 403)
            self.assertEqual(self.client.post(RUNS+"/cancel", headers=CANCEL,
                                              json={"run_id": ident, "force": True}).status_code, 422)
            self.assertEqual(self.cancel("b"*32).status_code, 409)
            for _ in range(2):
                ack = self.cancel(ident)
                self.assertEqual(ack.status_code, 202)
                self.assertTrue(ack.json()["blocked"])
            self.assertEqual(self.client.post(RUNS, headers=START, json={"lab_id": "lab-10"}).status_code, 409)
        finally:
            with patch("dashboard.backend.runs.subprocess.Popen") as spawn:
                release.set()
                latest = self.wait()
                spawn.assert_not_called()
        self.assertEqual((latest.status, latest.reason, latest.evidence_path, latest.recovery_required),
                         ("error", "Native cancellation requested before runner launch", None, False))
        self.assertFalse(self.manager.snapshot().blocked)

    def test_lab01_cancel_denied_and_late_request_does_not_relabel_success(self):
        release = threading.Event()
        def launch(run):
            release.wait(10)
            report = evidence.new_run(run.run_id, run.project)
            evidence.finish(report, 2, time.monotonic())
            evidence.save(report, self.root / "evidence")
            return RunnerExit(2, None)
        self.manager.launch = launch
        ident = self.start("lab-01")
        try:
            self.assertEqual(self.cancel(ident).status_code, 409)
            self.assertFalse(self.manager.latest.cancel_requested)
        finally:
            release.set()
            self.wait()
        # Child has finished normally, but acceptance is still pending.
        def completed(run):
            code = self.manager.execute(run)
            self.assertEqual(code.code, 0)
            self.assertEqual(self.cancel(run.run_id).status_code, 202)
            return code
        self.manager.launch = completed
        self.start("lab-05")
        latest = self.wait()
        self.assertEqual((latest.status, latest.exit_code, latest.cancel_requested), ("pass", 0, True))
        self.assertFalse(self.manager.snapshot().blocked)

    def test_acceptance_rejects_unsafe_pair_before_unlock(self):
        def launch(run):
            output = self.root / run.lab_id
            code, _, _ = run_mcp_lab.run(output=output, run_id=run.run_id, print_results=False)
            sidecar = output / "observations" / (run.run_id+".json")
            # Bounded-reader check: a valid pair with an extra filesystem hardlink.
            sidecar.with_suffix(".alias").hardlink_to(sidecar)
            return code
        # Check platform capability outside worker.
        probe = self.root / "probe"
        probe.write_text("x")
        try:
            probe.with_suffix(".link").hardlink_to(probe)
        except OSError:
            self.skipTest("Hardlinks unsupported")
        self.manager.launch = launch
        ident = self.start("lab-05")
        latest = self.wait()
        self.assertEqual((latest.status, latest.evidence_path, latest.recovery_required), ("error", None, True))
        self.assertTrue(self.manager.snapshot().blocked)
        self.assertEqual(self.client.get(f"{RUNS}/{ident}/evidence").status_code, 404)
        self.assertEqual(self.client.get(f"{HISTORY}/lab-05/{ident}").status_code, 422)
        self.assertEqual(self.client.post(RUNS, headers=START, json={"lab_id": "lab-06"}).status_code, 409)

    def test_missing_marker_does_not_admit_second_run(self):
        release = threading.Event()
        def gated(run):
            release.wait(10)
            return 2
        self.manager.launch = gated
        self.start("lab-05")
        try:
            self.manager.marker.unlink()
            self.assertTrue(self.manager.snapshot().blocked)
            self.assertEqual(self.client.post(RUNS, headers=START, json={"lab_id": "lab-10"}).status_code, 409)
        finally:
            release.set()
            self.wait()
        self.assertTrue(self.manager.snapshot().blocked)


if __name__ == "__main__":
    unittest.main()
