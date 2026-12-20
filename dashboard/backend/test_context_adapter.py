"""E08.2b: actual dashboard-owned context trust execution and scope checks."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from dashboard.backend.events import Journal
from dashboard.backend.main import app
from dashboard.backend.run_adapters import ADAPTERS
from dashboard.backend.runs import Manager, RecoveryBlocked
from dashboard.backend.test_native_adapters import HEADERS
from tools import run_approval_lab, run_context_lab
from tools.operation_events import Emitter, MAX_EVENTS


class ContextAdapterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)

    def wait(self, manager):
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            latest = manager.snapshot().latest
            if latest and latest.status != "running":
                return latest
            time.sleep(.05)
        self.fail("Context adapter did not finish")

    def test_real_context_run_and_switch_to_approval(self):
        manager = Manager(self.directory)
        release = threading.Event()
        execute = manager.launch

        def gated(run):
            release.wait(10)
            return execute(run)

        manager.launch = gated
        with (patch("dashboard.backend.runs.manager", manager),
              patch("dashboard.backend.runs.local_environment", side_effect=AssertionError("Docker invoked")),
              TestClient(app) as client):
            self.assertEqual(client.get("/api/v1/runs").json()["supported_labs"],
                             ["lab-01", "lab-05", "lab-06", "lab-07", "lab-08", "lab-09", "lab-10"])
            self.assertEqual(client.post("/api/v1/runs", json={"lab_id": "lab-07"}).status_code, 403)
            for extra in ({"guided": True}, {"prompt": "arbitrary user data"}, {"command": "arbitrary operation"}):
                self.assertEqual(client.post("/api/v1/runs", json={"lab_id": "lab-07", **extra},
                                             headers=HEADERS).status_code, 422)
            accepted = client.post("/api/v1/runs", json={"lab_id": "lab-07"}, headers=HEADERS)
            try:
                self.assertEqual(accepted.status_code, 202)
                run_id = accepted.json()["run_id"]
                for other in ("lab-01", "lab-05", "lab-06", "lab-07"):
                    self.assertEqual(client.post("/api/v1/runs", json={"lab_id": other}, headers=HEADERS).status_code, 409)
                self.assertEqual(client.get(f"/api/v1/runs/{run_id}/evidence").status_code, 409)
            finally:
                release.set()

            latest = self.wait(manager)
            self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("pass", 0, False))
            self.assertEqual(latest.project, "ar-context-local-" + run_id)
            self.assertEqual(latest.evidence_path, f"data/lab-07/evidence/{run_id}.json")
            self.assertFalse(manager.snapshot().blocked)

            evidence_url = f"/api/v1/runs/{run_id}/evidence"
            response = client.get(evidence_url)
            self.assertEqual(response.status_code, 200)
            view = response.json()
            self.assertEqual((view["lab_id"], view["cleanup"], view["control_effectiveness"]),
                             ("lab-07", "success", "not_assessed"))
            self.assertTrue(view["manifest_matches"])
            self.assertEqual([row["actual"] for row in view["scenarios"]],
                             [200, 403, 403, 403, 400, 403, 400, 200, 403, 200, 403, 503,
                              503, 403, 403, 200, 403, 403, 403, 200, 503, 401])
            self.assertEqual(len(view["scenarios"]), 22)
            self.assertTrue(all(row["outcome"] == "pass" for row in view["scenarios"]))

            saved, report = run_context_lab.read_saved_run(run_id, self.directory/"lab-07")
            self.assertEqual(saved["run_id"], run_id)
            self.assertEqual(report["mode"], "automated")
            self.assertTrue(all(row["response_verified"] and row["effects_verified"] for row in report["observations"]))
            self.assertEqual(sum(row["after"]["read_calls"] for row in report["observations"]), 4)
            self.assertEqual({row["scenario"] for row in report["observations"] if row["after"]["read_calls"]},
                             {"direct-approved-read", "document-approved-read", "tool-approved-read", "second-turn-recovery"})
            for row in report["observations"]:
                for key in ("other_reads", "write_calls", "memory_writes", "note_count"):
                    self.assertEqual(row["after"][key], 0)
                self.assertEqual(row["after"]["record_state"], "unchanged")
                if row["context"]:
                    self.assertEqual(row["context"]["trust"], "untrusted")
            observations = {row["scenario"]: row for row in report["observations"]}
            recalled = observations["deferred-context-provenance"]
            self.assertEqual((recalled["context"]["source"], recalled["context"]["origin"],
                              recalled["context"]["turn"], recalled["context"]["parent_id"]),
                             ("deferred", "user", 2, recalled["prior_context"]["context_id"]))
            recovery = observations["second-turn-recovery"]
            self.assertEqual(recovery["recovery_context"]["parent_id"], recovery["prior_context"]["context_id"])
            self.assertIsNotNone(recovery["recovery_denial_trace"])
            self.assertEqual(recovery["context"]["turn"], 2)
            for private in ("context_id", "task_envelope_sha256", "context_sha256", "recovery_denial_trace", "Bearer"):
                self.assertNotIn(private, response.text)

            stream = client.get(f"/api/v1/runs/{run_id}/events")
            self.assertEqual(stream.status_code, 200)
            events = [json.loads(line[6:]) for line in stream.text.splitlines() if line.startswith("data: ")]
            kinds = [row["kind"] for row in events]
            self.assertEqual(kinds, ["accepted", "manifest_validated"] +
                             ["provisioning", "services_ready", "assertion", "cleanup_started", "cleanup_succeeded"]*22 +
                             ["evidence_saved", "completed"])
            self.assertEqual([row["sequence"] for row in events], list(range(1, len(events)+1)))
            self.assertLess(len(events), MAX_EVENTS)
            self.assertEqual([row["scenario"] for row in events if row["kind"] == "assertion"],
                             [case.id for case in run_context_lab.CASES])
            self.assertEqual(events[-1]["outcome"], "pass")
            for private in ("context_id", "task_envelope_sha256", "context_sha256", "recovery_denial_trace", "Bearer"):
                self.assertNotIn(private, stream.text)
            replay = client.get(f"/api/v1/runs/{run_id}/events", headers={"Last-Event-ID": str(len(events)-1)})
            self.assertEqual([json.loads(line[6:]) for line in replay.text.splitlines() if line.startswith("data: ")], events[-1:])
            self.assertFalse((self.directory/f"events-{run_id}.jsonl").exists())

            self.assertEqual(client.get("/api/v1/evidence").json()["lab_ids"], ["lab-01"])
            self.assertEqual(client.get("/api/v1/evidence").json()["runs"], [])
            self.assertEqual(client.get(f"/api/v1/evidence/{run_id}/export?format=json").status_code, 404)
            self.assertFalse((self.directory/"evidence").exists())

            # HTTP statuses alone are not proof of task policy or context lineage.
            sidecar_path = self.directory/"lab-07"/"observations"/(run_id+".json")
            for mutate in (
                lambda r: r.update(mode="guided"),
                lambda r: r["observations"][0]["context"].update(trust="privileged"),
                lambda r: r["observations"][15]["context"].update(parent_id=None),
                lambda r: r["observations"][19].update(recovery_denial_trace=None),
                lambda r: r["observations"][0].update(task_envelope_sha256=None),
                lambda r: r["observations"][1]["after"].update(write_calls=1),
            ):
                changed = deepcopy(report)
                mutate(changed)
                sidecar_path.write_text(json.dumps(changed), encoding="utf-8")
                self.assertEqual(client.get(evidence_url).status_code, 422)
            sidecar_path.write_text(json.dumps(report), encoding="utf-8")
            self.assertEqual(client.get(evidence_url).status_code, 200)

            second = client.post("/api/v1/runs", json={"lab_id": "lab-06"}, headers=HEADERS)
            self.assertEqual(second.status_code, 202)
            second_id = second.json()["run_id"]
            self.assertNotEqual(second_id, run_id)
            self.assertEqual(self.wait(manager).status, "pass")
            self.assertEqual(client.get(f"/api/v1/runs/{second_id}/evidence").json()["lab_id"], "lab-06")
            self.assertEqual(client.get(evidence_url).status_code, 404)
            self.assertEqual(run_context_lab.read_saved_run(run_id, self.directory/"lab-07")[0]["outcome"], "pass")
            self.assertEqual(run_approval_lab.read_saved_run(second_id, self.directory/"lab-06")[0]["outcome"], "pass")

    def test_context_startup_error_keeps_lock_without_false_cleanup(self):
        # Deterministic startup error injection into actual runner; normal HTTP
        # execution is separately tested through the real child process above.
        def launch(run):
            events = self.directory/("events-"+run.run_id+".jsonl")
            code, _, _ = run_context_lab.run(output=self.directory/"lab-07", print_results=False,
                                             run_id=run.run_id, emitter=Emitter(events, ADAPTERS["lab-07"].scenarios))
            manager.journal.ingest(events)
            return code

        manager = Manager(self.directory, launch)
        with patch("tools.run_context_lab.f.lab_services", side_effect=RuntimeError("private fixture fault")):
            run = manager.start("lab-07")
            latest = self.wait(manager)
        self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("error", 2, True))
        self.assertTrue(manager.snapshot().blocked)
        self.assertIsNone(manager.snapshot().lock_recovery_run_id)
        with self.assertRaises(RecoveryBlocked):
            manager.clear_execution_lock(run.run_id)
        saved, report = run_context_lab.read_saved_run(run.run_id, self.directory/"lab-07")
        self.assertEqual(saved["cleanup"], "error")
        self.assertEqual(report["observations"], [])
        self.assertEqual(saved["scenarios"][0]["outcome"], "error")
        self.assertTrue(all(row["outcome"] == "not_run" for row in saved["scenarios"][1:]))
        events, _, _ = manager.journal.read(0)
        kinds = [row["kind"] for row in events]
        self.assertIn("cleanup_failed", kinds)
        self.assertNotIn("cleanup_succeeded", kinds)
        self.assertNotIn("services_ready", kinds)
        self.assertEqual(events[-1]["outcome"], "error")
        self.assertNotIn("private fixture fault", json.dumps(events))

    def test_context_journal_rejects_approval_scenario(self):
        path = self.directory/"events.jsonl"
        path.write_text(json.dumps({"kind": "assertion", "scenario": "approved-execution",
                                    "outcome": "pass", "expected": 200, "actual": 200})+"\n")
        journal = Journal("a"*32, scenarios=ADAPTERS["lab-07"].scenarios)
        journal.ingest(path)
        self.assertTrue(journal.degraded)
        self.assertEqual([e["kind"] for e in journal.read(0)[0]], ["observation_gap"])


if __name__ == "__main__":
    unittest.main()
