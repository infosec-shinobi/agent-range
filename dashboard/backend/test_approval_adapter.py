"""E08.2a: exact approval adapter with executed native HTTP evidence."""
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
from tools import run_approval_lab, run_mcp_lab
from tools.operation_events import Emitter, MAX_EVENTS


class ApprovalAdapterTests(unittest.TestCase):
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
        self.fail("Approval adapter did not finish")

    def test_real_approval_run_and_switch_to_mcp(self):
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
            self.assertEqual(client.get("/api/v1/runs").json()["supported_labs"], ["lab-01", "lab-05", "lab-06", "lab-07", "lab-08", "lab-09", "lab-10"])
            self.assertEqual(client.post("/api/v1/runs", json={"lab_id": "lab-06"}).status_code, 403)
            self.assertEqual(client.post("/api/v1/runs", json={"lab_id": "lab-06", "guided": True},
                                         headers=HEADERS).status_code, 422)
            accepted = client.post("/api/v1/runs", json={"lab_id": "lab-06"}, headers=HEADERS)
            try:
                self.assertEqual(accepted.status_code, 202)
                run_id = accepted.json()["run_id"]
                for other in ("lab-01", "lab-05", "lab-06"):
                    self.assertEqual(client.post("/api/v1/runs", json={"lab_id": other}, headers=HEADERS).status_code, 409)
                self.assertEqual(client.get(f"/api/v1/runs/{run_id}/evidence").status_code, 409)
            finally:
                release.set()

            latest = self.wait(manager)
            self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("pass", 0, False))
            self.assertEqual(latest.project, "ar-approval-local-" + run_id)
            self.assertEqual(latest.evidence_path, f"data/lab-06/evidence/{run_id}.json")
            self.assertFalse(manager.snapshot().blocked)

            evidence_url = f"/api/v1/runs/{run_id}/evidence"
            response = client.get(evidence_url)
            self.assertEqual(response.status_code, 200)
            view = response.json()
            self.assertEqual((view["lab_id"], view["cleanup"], view["control_effectiveness"]),
                             ("lab-06", "success", "not_assessed"))
            self.assertTrue(view["manifest_matches"])
            self.assertEqual([row["actual"] for row in view["scenarios"]],
                             [200, 400, 403, 403, 403, 403, 403, 403, 403, 403, 401, 200, 409, 409, 503, 200])
            self.assertEqual(len(view["scenarios"]), 16)
            self.assertTrue(all(row["outcome"] == "pass" for row in view["scenarios"]))
            for private in ("approval_id", "preview_sha256", "reviewer_verified", "Bearer"):
                self.assertNotIn(private, response.text)

            saved, report = run_approval_lab.read_saved_run(run_id, self.directory/"lab-06")
            self.assertEqual(saved["run_id"], run_id)
            self.assertEqual(report["mode"], "scripted_reviewer")
            self.assertTrue(all(row["response_verified"] and row["effects_verified"] for row in report["observations"]))
            # Replay/stale setup each write once; only exact execution and fresh recovery
            # add mutations during the observed action itself.
            self.assertEqual(sum(row["after"]["mutations"] for row in report["observations"]), 4)
            self.assertEqual([row["scenario"] for row in report["observations"]
                              if row["after"]["mutations"] > row["before"]["mutations"]],
                             ["approved-execution", "fresh-approval-recovery"])
            self.assertEqual(sum(row["after"]["mutations"] - row["before"]["mutations"]
                                 for row in report["observations"]), 2)

            stream = client.get(f"/api/v1/runs/{run_id}/events")
            self.assertEqual(stream.status_code, 200)
            events = [json.loads(line[6:]) for line in stream.text.splitlines() if line.startswith("data: ")]
            kinds = [row["kind"] for row in events]
            self.assertEqual(kinds, ["accepted", "manifest_validated"] +
                             ["provisioning", "services_ready", "assertion", "cleanup_started", "cleanup_succeeded"]*16 +
                             ["evidence_saved", "completed"])
            self.assertEqual([row["sequence"] for row in events], list(range(1, len(events)+1)))
            self.assertLess(len(events), MAX_EVENTS)
            self.assertEqual([row["scenario"] for row in events if row["kind"] == "assertion"],
                             [case.id for case in run_approval_lab.CASES])
            self.assertEqual(events[-1]["outcome"], "pass")
            self.assertNotIn("approval_id", stream.text)
            self.assertNotIn("preview_sha256", stream.text)
            replay = client.get(f"/api/v1/runs/{run_id}/events", headers={"Last-Event-ID": str(len(events)-1)})
            self.assertEqual([json.loads(line[6:]) for line in replay.text.splitlines() if line.startswith("data: ")], events[-1:])
            self.assertFalse((self.directory/f"events-{run_id}.jsonl").exists())

            self.assertEqual(client.get("/api/v1/evidence").json()["lab_ids"], ["lab-01"])
            self.assertEqual(client.get("/api/v1/evidence").json()["runs"], [])
            self.assertEqual(client.get(f"/api/v1/evidence/{run_id}/export?format=json").status_code, 404)
            self.assertFalse((self.directory/"evidence").exists())

            # A different reviewer mode is legitimate in CLI evidence but not as
            # evidence for an Autopilot run. Effects and reviewer identity also matter.
            sidecar_path = self.directory/"lab-06"/"observations"/(run_id+".json")
            for mutate in (
                lambda r: r.update(mode="guided_terminal_reviewer"),
                lambda r: r["observations"][11].update(reviewer=None),
                lambda r: r["observations"][2]["after"].update(mutations=1),
                lambda r: r["observations"][11].update(approval_id=None),
            ):
                changed = deepcopy(report)
                mutate(changed)
                sidecar_path.write_text(json.dumps(changed), encoding="utf-8")
                self.assertEqual(client.get(evidence_url).status_code, 422)
            sidecar_path.write_text(json.dumps(report), encoding="utf-8")
            self.assertEqual(client.get(evidence_url).status_code, 200)

            # Execute Lab 05 through the same manager; never substitute the active
            # lab's reader for old native evidence or migrate those reports.
            second = client.post("/api/v1/runs", json={"lab_id": "lab-05"}, headers=HEADERS)
            self.assertEqual(second.status_code, 202)
            second_id = second.json()["run_id"]
            self.assertNotEqual(second_id, run_id)
            self.assertEqual(self.wait(manager).status, "pass")
            self.assertEqual(client.get(f"/api/v1/runs/{second_id}/evidence").json()["lab_id"], "lab-05")
            self.assertEqual(client.get(evidence_url).status_code, 404)
            self.assertEqual(run_approval_lab.read_saved_run(run_id, self.directory/"lab-06")[0]["outcome"], "pass")
            self.assertEqual(run_mcp_lab.read_saved_run(second_id, self.directory/"lab-05")[0]["outcome"], "pass")

    def test_approval_startup_error_keeps_lock_without_false_cleanup(self):
        # Inject a deterministic startup fault into the actual runner in-process.
        # The normal adapter path is separately exercised in the subprocess test.
        def launch(run):
            events = self.directory/("events-"+run.run_id+".jsonl")
            code, _, _ = run_approval_lab.run(output=self.directory/"lab-06", print_results=False,
                                              run_id=run.run_id,
                                              emitter=Emitter(events, ADAPTERS["lab-06"].scenarios))
            manager.journal.ingest(events)
            return code

        manager = Manager(self.directory, launch)
        with patch("tools.run_approval_lab.f.lab_services", side_effect=RuntimeError("private fixture fault")):
            run = manager.start("lab-06")
            latest = self.wait(manager)
        self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("error", 2, True))
        self.assertTrue(manager.snapshot().blocked)
        self.assertIsNone(manager.snapshot().lock_recovery_run_id)
        with self.assertRaises(RecoveryBlocked):
            manager.clear_execution_lock(run.run_id)
        saved, report = run_approval_lab.read_saved_run(run.run_id, self.directory/"lab-06")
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

    def test_approval_journal_rejects_mcp_assertion(self):
        path = self.directory/"events.jsonl"
        path.write_text(json.dumps({"kind": "assertion", "scenario": "approved-read",
                                    "outcome": "pass", "expected": 200, "actual": 200})+"\n")
        journal = Journal("a"*32, scenarios=ADAPTERS["lab-06"].scenarios)
        journal.ingest(path)
        self.assertTrue(journal.degraded)
        self.assertEqual([e["kind"] for e in journal.read(0)[0]], ["observation_gap"])


if __name__ == "__main__":
    unittest.main()
