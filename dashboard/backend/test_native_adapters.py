"""E08.1: real native subprocess pilot and scope/failure regressions."""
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
from dashboard.backend.runs import Busy, Manager, RecoveryBlocked
from dashboard.backend.run_adapters import ADAPTERS
from dashboard.backend.events import Journal
from tools import run_mcp_lab

HEADERS = {"Origin": "http://127.0.0.1:5173", "X-EAS-Action": "start-run"}


class NativeAdapterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)

    def wait(self, manager):
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            latest = manager.snapshot().latest
            if latest and latest.status != "running":
                return latest
            time.sleep(.05)
        self.fail("Native run did not finish")

    def test_actual_api_run_events_report_pair_and_archive_isolation(self):
        manager = Manager(self.directory)
        with (patch("dashboard.backend.runs.manager", manager),
              patch("dashboard.backend.runs.local_environment", side_effect=AssertionError("Docker invoked")),
              TestClient(app) as client):
            self.assertEqual(client.get("/api/v1/runs").json()["supported_labs"], ["lab-01", "lab-05", "lab-06", "lab-07", "lab-08", "lab-09", "lab-10"])
            self.assertEqual(client.post("/api/v1/runs", json={"lab_id": "lab-05"}).status_code, 403)
            self.assertEqual(client.post("/api/v1/runs", json={"lab_id": "lab-05", "command": "bad"},
                                         headers=HEADERS).status_code, 422)
            self.assertEqual(client.post("/api/v1/runs", json={"lab_id": "lab-11"}, headers=HEADERS).status_code, 404)
            accepted = client.post("/api/v1/runs", json={"lab_id": "lab-05"}, headers=HEADERS)
            self.assertEqual(accepted.status_code, 202)
            run_id = accepted.json()["run_id"]
            latest = self.wait(manager)
            self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("pass", 0, False))
            self.assertEqual(latest.project, "ar-mcp-local-" + run_id)
            self.assertFalse(manager.snapshot().blocked)
            self.assertEqual(latest.evidence_path, f"data/lab-05/evidence/{run_id}.json")

            response = client.get(f"/api/v1/runs/{run_id}/evidence")
            self.assertEqual(response.status_code, 200)
            view = response.json()
            self.assertEqual(view["lab_id"], "lab-05")
            self.assertTrue(view["manifest_matches"])
            self.assertEqual(view["control_effectiveness"], "not_assessed")
            self.assertEqual([row["actual"] for row in view["scenarios"]],
                             [200, 200, 403, 403, 400, 403, 403, 403, 503, 401, 200])
            self.assertTrue(all(row["outcome"] == "pass" for row in view["scenarios"]))
            saved, sidecar = run_mcp_lab.read_saved_run(run_id, self.directory/"lab-05")
            self.assertEqual((saved["run_id"], saved["cleanup"]), (run_id, "success"))
            self.assertEqual(sum(row["actual_counters"]["reads"] for row in sidecar["observations"]), 2)
            self.assertTrue(all(row["effects_verified"] for row in sidecar["observations"]))
            self.assertEqual(client.get("/api/v1/evidence").json()["lab_ids"], ["lab-01"])
            self.assertEqual(client.get("/api/v1/evidence").json()["runs"], [])
            self.assertEqual(client.get(f"/api/v1/evidence/{run_id}/export?format=json").status_code, 404)
            self.assertFalse((self.directory/"evidence").exists())
            stream = client.get(f"/api/v1/runs/{run_id}/events")
            self.assertEqual(stream.status_code, 200)
            rows = [json.loads(line[6:]) for line in stream.text.splitlines() if line.startswith("data: ")]
            self.assertEqual([row["sequence"] for row in rows], list(range(1, len(rows)+1)))
            self.assertEqual([row["scenario"] for row in rows if row["kind"] == "assertion"],
                             [case.scenario for case in run_mcp_lab.CASES])
            self.assertEqual(rows[-1]["kind"], "completed")
            self.assertEqual(rows[-1]["outcome"], "pass")
            self.assertIn("cleanup_succeeded", [row["kind"] for row in rows])
            self.assertNotIn("authenticated", [row["kind"] for row in rows])
            replay = client.get(f"/api/v1/runs/{run_id}/events", headers={"Last-Event-ID": str(len(rows)-1)})
            self.assertEqual([json.loads(line[6:]) for line in replay.text.splitlines() if line.startswith("data: ")], rows[-1:])
            self.assertFalse((self.directory/f"events-{run_id}.jsonl").exists())

            # Valid HTTP statuses alone cannot replace the sidecar or its effects.
            path = self.directory/"lab-05"/"observations"/(run_id+".json")
            mutated = json.loads(path.read_text())
            mutated["observations"][0]["actual_counters"]["reads"] = 1
            path.write_text(json.dumps(mutated))
            self.assertEqual(client.get(f"/api/v1/runs/{run_id}/evidence").status_code, 422)
            path.write_text(json.dumps(sidecar))
            evidence_path = self.directory/"lab-05"/"evidence"/(run_id+".json")
            altered = {**saved, "project": "ar-mcp-local-" + "f"*32}
            evidence_path.write_text(json.dumps(altered))
            self.assertEqual(client.get(f"/api/v1/runs/{run_id}/evidence").status_code, 422)
            evidence_path.write_text(json.dumps(saved))
            self.assertEqual(client.get(f"/api/v1/runs/{run_id}/evidence").status_code, 200)
            # A dashboard restart does not promote native reports into history.
            with patch("dashboard.backend.runs.manager", Manager(self.directory)):
                self.assertEqual(client.get(f"/api/v1/runs/{run_id}/evidence").status_code, 404)
                self.assertEqual(client.get("/api/v1/evidence").json()["runs"], [])
            self.assertEqual(run_mcp_lab.read_saved_run(run_id, self.directory/"lab-05")[0]["outcome"], "pass")

    def test_cross_adapter_lock_and_native_missing_evidence(self):
        release = threading.Event()
        def launch(_):
            release.wait(5)
            return 0
        manager = Manager(self.directory, launch)
        run = manager.start("lab-05")
        try:
            with self.assertRaises(Busy):
                manager.start("lab-01")
            with self.assertRaises(Busy):
                Manager(self.directory, launch).start("lab-01")
        finally:
            release.set()
            latest = self.wait(manager)
        self.assertEqual(latest.status, "error")
        self.assertTrue(latest.recovery_required)
        self.assertIsNone(manager.snapshot().lock_recovery_run_id)
        with self.assertRaises(RecoveryBlocked):
            manager.clear_execution_lock(run.run_id)

    def test_native_timeout_requires_manual_recovery(self):
        def launch(_):
            raise subprocess.TimeoutExpired("trusted native runner", 120)
        manager = Manager(self.directory, launch)
        manager.start("lab-05")
        latest = self.wait(manager)
        self.assertIn("native process", latest.reason)
        self.assertTrue(latest.recovery_required)
        self.assertIsNone(manager.snapshot().lock_recovery_run_id)

    def test_event_journal_rejects_cross_lab_scenarios(self):
        path = self.directory/"events.jsonl"
        path.write_text(json.dumps({"kind": "assertion", "scenario": "active-read",
                                    "outcome": "pass", "expected": 200, "actual": 200})+"\n")
        journal = Journal("a"*32, scenarios=ADAPTERS["lab-05"].scenarios)
        journal.ingest(path)
        self.assertEqual([e["kind"] for e in journal.read(0)[0]], ["observation_gap"])
        self.assertTrue(journal.degraded)

    def test_native_unsafe_output_rejected_before_start(self):
        root = self.directory/"lab-05"
        root.write_text("not a directory")
        manager = Manager(self.directory)
        with patch("dashboard.backend.runs.subprocess.Popen") as child:
            manager.start("lab-05")
            latest = self.wait(manager)
            child.assert_not_called()
        self.assertEqual(latest.status, "error")
        self.assertFalse(latest.recovery_required)
        self.assertFalse(manager.snapshot().blocked)


if __name__ == "__main__":
    unittest.main()
