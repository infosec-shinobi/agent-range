"""E08.2d: actual dashboard-owned containment with a shared fixture lifecycle."""
from contextlib import contextmanager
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
from tools import run_containment_lab as lab, run_telemetry_lab
from tools.operation_events import Emitter, MAX_EVENTS


class ContainmentAdapterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)

    def wait(self, manager):
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            latest = manager.snapshot().latest
            if latest and latest.status != "running":
                return latest
            time.sleep(.05)
        self.fail("Containment adapter did not finish")

    def test_real_containment_run_and_switch_to_telemetry(self):
        manager = Manager(self.directory)
        release = threading.Event()
        execute = manager.launch

        def gated(run):
            release.wait(10)
            return execute(run)

        manager.launch = gated
        with (patch("dashboard.backend.runs.manager", manager),
              patch("dashboard.backend.telemetry.OUTPUT", self.directory/"lab-08"),
              patch("dashboard.backend.runs.local_environment", side_effect=AssertionError("Docker invoked")),
              TestClient(app) as client):
            self.assertEqual(client.get("/api/v1/runs").json()["supported_labs"],
                             ["lab-01", "lab-05", "lab-06", "lab-07", "lab-08", "lab-09", "lab-10"])
            self.assertEqual(client.post("/api/v1/runs", json={"lab_id": "lab-09"}).status_code, 403)
            for extra in ({"guided": True}, {"credential": "user-supplied"}, {"target": "arbitrary"},
                          {"command": "unexpected"}, {"review": True}):
                self.assertEqual(client.post("/api/v1/runs", json={"lab_id": "lab-09", **extra},
                                             headers=HEADERS).status_code, 422)
            accepted = client.post("/api/v1/runs", json={"lab_id": "lab-09"}, headers=HEADERS)
            try:
                self.assertEqual(accepted.status_code, 202)
                run_id = accepted.json()["run_id"]
                for other in ("lab-01", "lab-05", "lab-06", "lab-07", "lab-08", "lab-09"):
                    self.assertEqual(client.post("/api/v1/runs", json={"lab_id": other}, headers=HEADERS).status_code, 409)
                self.assertEqual(client.get(f"/api/v1/runs/{run_id}/evidence").status_code, 409)
            finally:
                release.set()

            latest = self.wait(manager)
            self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("pass", 0, False))
            self.assertEqual(latest.project, "ar-containment-local-" + run_id)
            self.assertEqual(latest.evidence_path, f"data/lab-09/evidence/{run_id}.json")
            self.assertFalse(manager.snapshot().blocked)
            evidence_url = f"/api/v1/runs/{run_id}/evidence"
            response = client.get(evidence_url)
            self.assertEqual(response.status_code, 200)
            view = response.json()
            self.assertEqual((view["lab_id"], view["cleanup"], view["control_effectiveness"]),
                             ("lab-09", "success", "not_assessed"))
            self.assertTrue(view["manifest_matches"])
            self.assertEqual(view["reason"], "All scoped containment assertions passed")
            self.assertEqual([row["actual"] for row in view["scenarios"]],
                             [200,200,200,401,200,403,403,200,403,401,409,200,
                              401,401,409,200,200,401,200,200,503,200,401])
            self.assertEqual([row["outcome"] for row in view["scenarios"]], ["pass"]*23)
            self.assertTrue(all(row["reason"] == "HTTP, authority state, effects and received audit verified"
                                for row in view["scenarios"]))

            saved, report = lab.read_saved_run(run_id, self.directory/"lab-09")
            self.assertEqual(saved["run_id"], run_id)
            self.assertIs(report["guided"], False)
            observations = report["observations"]
            rows = {row["scenario"]: row for row in observations}
            self.assertEqual(sum(len(row["events"]) for row in observations), 38)
            self.assertTrue(all(row["response_verified"] for row in observations))
            # Same stateful fixture, not isolated scenarios or reconstructed effects.
            self.assertEqual([row["state"]["reads"] for row in observations],
                             [0,1,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,3,3,4,4])
            for case in ("suspended-a", "suspended-b"):
                self.assertEqual((rows[case]["actual"], rows[case]["decision"], rows[case]["state"]["active"],
                                  rows[case]["state"]["revoked"]), (403, "suspended", False, 0))
            self.assertEqual((rows["still-valid"]["actual"], rows["still-valid"]["decision"]), (200, "allowed"))
            self.assertEqual(rows["issuance-blocked"]["state"]["issued"], 1)
            for case in ("revoked-a", "revoked-b", "old-after-recovery"):
                self.assertEqual((rows[case]["actual"], rows[case]["decision"]), (401, "revoked"))
            for case in ("premature-recovery", "unreviewed-recovery"):
                self.assertEqual(rows[case]["decision"], "recovery_blocked")
            self.assertTrue(rows["approve-recovery"]["state"]["approved"])
            self.assertEqual(rows["recover"]["state"]["revision"], 4)
            self.assertTrue(rows["recover"]["state"]["active"])
            self.assertFalse(rows["recover"]["state"]["approved"])
            self.assertEqual(rows["fresh-read"]["actual"], 200)
            self.assertEqual(rows["authority-outage"]["actual"], 503)
            self.assertEqual(rows["outage-recovery"]["actual"], 200)
            self.assertEqual(rows["expired-credential"]["decision"], "expired")
            self.assertEqual(rows["expired-credential"]["state"], {
                "active": True, "approved": False, "revision": 4, "issued": 3, "revoked": 1, "reads": 4})
            propagation = report["propagation"]
            self.assertEqual([(x["transition"], x["gateway"]) for x in propagation],
                             [("suspend", "gateway-a"), ("suspend", "gateway-b"),
                              ("revoke", "gateway-a"), ("revoke", "gateway-b")])
            for item in propagation:
                self.assertGreaterEqual(item["commit_to_denial_ns"], item["ack_to_denial_ns"])
                self.assertGreaterEqual(item["ack_to_denial_ns"], item["ack_to_probe_start_ns"])
                self.assertGreaterEqual(item["ack_to_probe_start_ns"], 0)
            # Preserve actual metrics, without exposing raw audit or monotonic timings in generic UI.
            for private in ("trace_id", "received_ns", "commit_to_denial_ns", "Bearer", "operator_key"):
                self.assertNotIn(private, response.text)

            stream = client.get(f"/api/v1/runs/{run_id}/events")
            self.assertEqual(stream.status_code, 200)
            events = [json.loads(line[6:]) for line in stream.text.splitlines() if line.startswith("data: ")]
            self.assertEqual([e["kind"] for e in events], ["accepted", "manifest_validated", "provisioning", "services_ready"] +
                             ["assertion"]*23 + ["cleanup_started", "cleanup_succeeded", "evidence_saved", "completed"])
            self.assertEqual([e["sequence"] for e in events], list(range(1, len(events)+1)))
            self.assertEqual(len(events), 31)
            self.assertLess(len(events), MAX_EVENTS)
            self.assertEqual([e["scenario"] for e in events if e["kind"] == "assertion"], [c.id for c in lab.CASES])
            self.assertEqual(events[-1]["outcome"], "pass")
            for private in ("trace_id", "received_ns", "commit_to_denial_ns", "Bearer", "operator_key"):
                self.assertNotIn(private, stream.text)
            replay = client.get(f"/api/v1/runs/{run_id}/events", headers={"Last-Event-ID": str(len(events)-1)})
            self.assertEqual([json.loads(line[6:]) for line in replay.text.splitlines() if line.startswith("data: ")], events[-1:])
            self.assertFalse((self.directory/f"events-{run_id}.jsonl").exists())

            self.assertEqual(client.get("/api/v1/evidence").json()["lab_ids"], ["lab-01"])
            self.assertEqual(client.get("/api/v1/evidence").json()["runs"], [])
            self.assertEqual(client.get(f"/api/v1/evidence/{run_id}/export?format=json").status_code, 404)
            self.assertFalse((self.directory/"evidence").exists())
            self.assertEqual(client.get(f"/api/v1/telemetry/lab-08/runs/{run_id}").status_code, 404)

            # HTTP status alone cannot authenticate an authority decision, effect, audit or interval.
            path = self.directory/"lab-09"/"observations"/(run_id+".json")
            for mutate in (
                lambda r: r.update(guided=True),
                lambda r: r["observations"][5]["state"].update(reads=3),
                lambda r: r["observations"][5]["state"].update(revoked=1),
                lambda r: r["observations"][5]["events"].clear(),
                lambda r: r["observations"][5]["events"][0].update(revision=0),
                lambda r: r["observations"][16]["state"].update(approved=True),
                lambda r: r["propagation"][0].update(commit_to_denial_ns=0),
            ):
                changed = deepcopy(report)
                mutate(changed)
                path.write_text(json.dumps(changed), encoding="utf-8")
                self.assertEqual(client.get(evidence_url).status_code, 422)
            path.write_text(json.dumps(report), encoding="utf-8")
            self.assertEqual(client.get(evidence_url).status_code, 200)

            second = client.post("/api/v1/runs", json={"lab_id": "lab-08"}, headers=HEADERS)
            self.assertEqual(second.status_code, 202)
            second_id = second.json()["run_id"]
            self.assertNotEqual(second_id, run_id)
            self.assertEqual(self.wait(manager).status, "pass")
            self.assertEqual(client.get(f"/api/v1/runs/{second_id}/evidence").json()["lab_id"], "lab-08")
            self.assertEqual(client.get(evidence_url).status_code, 404)
            self.assertEqual(lab.read_saved_run(run_id, self.directory/"lab-09"), (saved, report))
            self.assertEqual(run_telemetry_lab.read_saved_run(second_id, self.directory/"lab-08")[0]["outcome"], "pass")
            self.assertEqual(client.get(f"/api/v1/telemetry/lab-08/runs/{second_id}").status_code, 200)

    def injected_manager(self):
        # In-process injection into actual runner for deterministic failure tests.
        def launch(run):
            events = self.directory/("events-"+run.run_id+".jsonl")
            code, _, _ = lab.run(output=self.directory/"lab-09", print_results=False,
                                 run_id=run.run_id, emitter=Emitter(events, ADAPTERS["lab-09"].scenarios))
            manager.journal.ingest(events)
            return code

        manager = Manager(self.directory, launch)
        return manager

    def test_startup_error_keeps_lock_without_false_readiness(self):
        manager = self.injected_manager()
        with patch("tools.run_containment_lab.f.lab_services", side_effect=RuntimeError("private fixture fault")):
            run = manager.start("lab-09")
            latest = self.wait(manager)
        self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("error", 2, True))
        self.assertTrue(manager.snapshot().blocked)
        self.assertIsNone(manager.snapshot().lock_recovery_run_id)
        with self.assertRaises(RecoveryBlocked):
            manager.clear_execution_lock(run.run_id)
        saved, report = lab.read_saved_run(run.run_id, self.directory/"lab-09")
        self.assertEqual(saved["cleanup"], "error")
        self.assertEqual(report["observations"], [])
        self.assertEqual(report["propagation"], [])
        self.assertTrue(all(row["outcome"] == "not_run" for row in saved["scenarios"]))
        events, _, _ = manager.journal.read(0)
        self.assertEqual([e["kind"] for e in events], ["accepted", "manifest_validated", "provisioning",
                         "runner_error", "cleanup_failed", "evidence_saved", "completed"])
        self.assertEqual(events[-1]["outcome"], "error")
        self.assertNotIn("private fixture fault", json.dumps(events))

    def test_audit_loss_fails_assertion_with_observed_denial_and_clean_teardown(self):
        manager = self.injected_manager()
        exercise = lab.exercise

        def omit_first_denial_audit(case, *args):
            if case.id == "suspended-a":
                # Real denial and actual protected state, but omit authenticated audit.
                with patch.object(lab.f.Reporter, "emit", return_value=None):
                    return exercise(case, *args)
            return exercise(case, *args)

        with patch.object(lab, "exercise", side_effect=omit_first_denial_audit):
            run = manager.start("lab-09")
            latest = self.wait(manager)
        self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("fail", 1, False))
        self.assertFalse(manager.snapshot().blocked)
        saved, report = lab.read_saved_run(run.run_id, self.directory/"lab-09")
        self.assertEqual(saved["cleanup"], "success")
        denial = report["observations"][-1]
        self.assertEqual((denial["scenario"], denial["actual"], denial["state"]["reads"], denial["events"], denial["outcome"]),
                         ("suspended-a", 403, 2, [], "fail"))
        self.assertTrue(all(row["outcome"] == "not_run" for row in saved["scenarios"][6:]))
        self.assertEqual(report["propagation"], [])
        events, _, _ = manager.journal.read(0)
        self.assertEqual([e["kind"] for e in events][-4:], ["cleanup_started", "cleanup_succeeded", "evidence_saved", "completed"])
        self.assertEqual(events[-1]["outcome"], "fail")

    def test_unconfirmed_teardown_keeps_lock_despite_passing_assertions(self):
        manager = self.injected_manager()
        services = lab.f.lab_services

        @contextmanager
        def teardown_error():
            with services() as handles:
                yield handles
            # Inject error after real owned listeners shut down.
            raise RuntimeError("private cleanup fault")

        with patch.object(lab.f, "lab_services", side_effect=teardown_error):
            run = manager.start("lab-09")
            latest = self.wait(manager)
        self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("error", 2, True))
        self.assertTrue(manager.snapshot().blocked)
        self.assertIsNone(manager.snapshot().lock_recovery_run_id)
        saved, report = lab.read_saved_run(run.run_id, self.directory/"lab-09")
        self.assertEqual(saved["cleanup"], "error")
        self.assertTrue(all(row["outcome"] == "pass" for row in report["observations"]))
        self.assertEqual(len(report["observations"]), 23)
        events, _, _ = manager.journal.read(0)
        self.assertEqual([e["kind"] for e in events][-5:],
                         ["cleanup_started", "runner_error", "cleanup_failed", "evidence_saved", "completed"])
        self.assertEqual(events[-1]["outcome"], "error")
        self.assertNotIn("private cleanup fault", json.dumps(events))

    def test_journal_rejects_telemetry_scenario(self):
        path = self.directory/"events.jsonl"
        path.write_text(json.dumps({"kind": "assertion", "scenario": "missing-tool-span",
                                    "outcome": "pass", "expected": 200, "actual": 200})+"\n")
        journal = Journal("a"*32, scenarios=ADAPTERS["lab-09"].scenarios)
        journal.ingest(path)
        self.assertTrue(journal.degraded)
        self.assertEqual([e["kind"] for e in journal.read(0)[0]], ["observation_gap"])


if __name__ == "__main__":
    unittest.main()
