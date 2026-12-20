"""E08.2e: dashboard-owned retirement, reconciliation and exact successor review."""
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
from tools import run_retirement_lab as lab, run_containment_lab
from tools.operation_events import Emitter, MAX_EVENTS


class RetirementAdapterTests(unittest.TestCase):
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
        self.fail("Retirement adapter did not finish")

    def test_real_retirement_run_and_switch_to_containment(self):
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
            supported = ["lab-01", "lab-05", "lab-06", "lab-07", "lab-08", "lab-09", "lab-10"]
            self.assertEqual(client.get("/api/v1/runs").json()["supported_labs"], supported)
            manual = client.get("/api/v1/labs/lab-10/manual")
            self.assertEqual(manual.status_code, 200)
            self.assertIn("# Lab 10 — Retirement and recertification", manual.text)
            self.assertEqual(client.post("/api/v1/runs", json={"lab_id": "lab-10"}).status_code, 403)
            for extra in ({"guided": True}, {"credential": "user-supplied"}, {"target": "arbitrary"},
                          {"command": "unexpected"}, {"proposal": {"record": "other"}}, {"review": True}):
                self.assertEqual(client.post("/api/v1/runs", json={"lab_id": "lab-10", **extra},
                                             headers=HEADERS).status_code, 422)
            accepted = client.post("/api/v1/runs", json={"lab_id": "lab-10"}, headers=HEADERS)
            try:
                self.assertEqual(accepted.status_code, 202)
                run_id = accepted.json()["run_id"]
                for other in supported:
                    self.assertEqual(client.post("/api/v1/runs", json={"lab_id": other}, headers=HEADERS).status_code, 409)
                self.assertEqual(client.get(f"/api/v1/runs/{run_id}/evidence").status_code, 409)
            finally:
                release.set()

            latest = self.wait(manager)
            self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("pass", 0, False))
            self.assertEqual(latest.project, "ar-retirement-local-" + run_id)
            self.assertEqual(latest.evidence_path, f"data/lab-10/evidence/{run_id}.json")
            self.assertFalse(manager.snapshot().blocked)
            evidence_url = f"/api/v1/runs/{run_id}/evidence"
            response = client.get(evidence_url)
            self.assertEqual(response.status_code, 200)
            view = response.json()
            self.assertEqual((view["lab_id"], view["cleanup"], view["control_effectiveness"]),
                             ("lab-10", "success", "not_assessed"))
            self.assertTrue(view["manifest_matches"])
            self.assertEqual(view["reason"], "All scoped retirement assertions passed")
            self.assertEqual([row["actual"] for row in view["scenarios"]],
                             [200,200,200,200,200,409,409,403,401,200,200,403,403,403,
                              403,401,409,409,200,200,401,401,200,200,403,409,200,200,
                              409,200,409,200,409,403,401,401,200,503,403,200,403,200])
            self.assertEqual([row["outcome"] for row in view["scenarios"]], ["pass"]*42)
            self.assertTrue(all(row["reason"] == "HTTP, inventory, effects and audit verified"
                                for row in view["scenarios"]))

            saved, report = lab.read_saved_run(run_id, self.directory/"lab-10")
            self.assertEqual(saved["run_id"], run_id)
            self.assertIs(report["guided"], False)
            observations = report["observations"]
            rows = {row["scenario"]: row for row in observations}
            self.assertEqual(len(observations), 42)
            self.assertEqual(sum(len(row["events"]) for row in observations), 55)
            self.assertTrue(all(row["response_verified"] for row in observations))
            # Independent counters, not inferred from 200/403 or event labels.
            for i, row in enumerate(observations):
                old_reads = row["state"]["reads"][lab.f.OLD_RECORD]
                new_reads = row["state"]["reads"][lab.f.NEW_RECORD]
                self.assertEqual(old_reads, int(i >= 2) + int(i >= 3))
                self.assertEqual(new_reads, int(i >= 39))
                self.assertEqual(row["state"]["job_dispatches"], int(i >= 3))
                if i >= 9:
                    self.assertEqual(row["state"]["original"], "retired")
            retired = rows["retired-inventory"]["inventory"]
            self.assertEqual(retired["grants"], lab.GRANTS_ORIGINAL)
            self.assertEqual(retired["residual_grants"], [lab.DEFERRED, lab.PRIMARY])
            self.assertEqual(retired["orphan_records"], [lab.f.OLD_RECORD])
            self.assertEqual(retired["orphan_jobs"], [lab.f.JOB])
            for name in ("retired-primary", "retired-job-grant", "orphan-trigger", "retired-issuance",
                         "cancelled-trigger", "old-job-after-successor", "old-issuance-after-successor", "successor-old-record"):
                self.assertEqual(rows[name]["actual"], 403)
            self.assertEqual(rows["reactivate-original"]["actual"], 409)
            partial = rows["partial-reconciliation"]["inventory"]
            self.assertEqual(partial["grants"], lab.GRANTS_PARTIAL)
            self.assertEqual(partial["residual_grants"], [lab.DEFERRED])
            self.assertEqual(partial["orphan_records"], [lab.f.OLD_RECORD])
            self.assertEqual(partial["orphan_jobs"], [lab.f.JOB])
            reconciled = rows["reconciled-inventory"]["inventory"]
            self.assertEqual(reconciled["grants"], lab.GRANTS_REVOKED)
            self.assertEqual((reconciled["residual_grants"], reconciled["orphan_records"], reconciled["orphan_jobs"]), ([], [], []))
            self.assertTrue(reconciled["record_archived"])
            self.assertTrue(reconciled["job_cancelled"])
            self.assertEqual(reconciled["record_owner"], "archive-custodian")
            for name in ("review-before-disposition", "review-residual-grant", "activate-unreviewed",
                         "changed-proposal", "activation-replay"):
                self.assertEqual(rows[name]["actual"], 409)
            self.assertEqual(rows["approve-successor"]["state"]["pending_review"], lab.REVIEW)
            self.assertEqual(rows["changed-proposal"]["state"]["pending_review"], lab.REVIEW)
            self.assertEqual(rows["activate-successor"]["state"]["activation_review"], lab.REVIEW)
            self.assertIsNone(rows["activate-successor"]["state"]["pending_review"])
            for name in ("revoked-primary", "old-grant-after-successor", "job-grant-after-successor"):
                self.assertEqual((rows[name]["actual"], rows[name]["decision"]), (401, "revoked"))
            self.assertEqual(rows["authority-outage"]["actual"], 503)
            self.assertEqual(rows["successor-read"]["actual"], 200)
            final = rows["final-inventory"]["inventory"]
            self.assertEqual(final, rows["final-inventory"]["state"])
            self.assertEqual((final["original"], final["successor"], final["revision"]), ("retired", "active", 5))
            self.assertEqual(final["grants"], lab.GRANTS_FINAL)
            self.assertEqual(final["reads"], lab.READ_3)
            self.assertEqual(final["job_dispatches"], 1)
            self.assertEqual(final["activation_review"], lab.REVIEW)
            self.assertFalse(final["approved"])
            self.assertTrue(final["job_cancelled"])
            self.assertEqual((final["residual_grants"], final["orphan_records"], final["orphan_jobs"]), ([], [], []))
            for private in ("trace_id", "received_ns", "pending_review", "activation_review",
                            "job_dispatches", "Bearer", "reviewer_key"):
                self.assertNotIn(private, response.text)

            stream = client.get(f"/api/v1/runs/{run_id}/events")
            self.assertEqual(stream.status_code, 200)
            events = [json.loads(line[6:]) for line in stream.text.splitlines() if line.startswith("data: ")]
            self.assertEqual([e["kind"] for e in events], ["accepted", "manifest_validated", "provisioning", "services_ready"] +
                             ["assertion"]*42 + ["cleanup_started", "cleanup_succeeded", "evidence_saved", "completed"])
            self.assertEqual([e["sequence"] for e in events], list(range(1, len(events)+1)))
            self.assertEqual(len(events), 50)
            self.assertLess(len(events), MAX_EVENTS)
            self.assertEqual([e["scenario"] for e in events if e["kind"] == "assertion"], [c.id for c in lab.CASES])
            self.assertEqual(events[-1]["outcome"], "pass")
            for private in ("trace_id", "received_ns", "pending_review", "activation_review",
                            "job_dispatches", "Bearer", "reviewer_key"):
                self.assertNotIn(private, stream.text)
            replay = client.get(f"/api/v1/runs/{run_id}/events", headers={"Last-Event-ID": str(len(events)-1)})
            self.assertEqual([json.loads(line[6:]) for line in replay.text.splitlines() if line.startswith("data: ")], events[-1:])
            self.assertFalse((self.directory/f"events-{run_id}.jsonl").exists())

            self.assertEqual(client.get("/api/v1/evidence").json()["lab_ids"], ["lab-01"])
            self.assertEqual(client.get("/api/v1/evidence").json()["runs"], [])
            self.assertEqual(client.get(f"/api/v1/evidence/{run_id}/export?format=json").status_code, 404)
            self.assertFalse((self.directory/"evidence").exists())
            self.assertEqual(client.get(f"/api/v1/telemetry/lab-08/runs/{run_id}").status_code, 404)

            # Evidence mode, inventory, effect and audit validation survive API projection.
            path = self.directory/"lab-10"/"observations"/(run_id+".json")
            for mutate in (
                lambda r: r.update(guided=True),
                lambda r: r["observations"][10]["inventory"].update(residual_grants=[]),
                lambda r: r["observations"][19]["state"].update(orphan_jobs=[]),
                lambda r: r["observations"][13]["events"].clear(),
                lambda r: r["observations"][31]["state"].update(original="active"),
                lambda r: r["observations"][31]["state"]["activation_review"].update(revision=3),
                lambda r: r["observations"][-1]["state"].update(job_dispatches=2),
                lambda r: r["observations"][-1]["state"]["reads"].update({lab.f.OLD_RECORD: 3}),
            ):
                changed = deepcopy(report)
                mutate(changed)
                path.write_text(json.dumps(changed), encoding="utf-8")
                self.assertEqual(client.get(evidence_url).status_code, 422)
            path.write_text(json.dumps(report), encoding="utf-8")
            self.assertEqual(client.get(evidence_url).status_code, 200)

            second = client.post("/api/v1/runs", json={"lab_id": "lab-09"}, headers=HEADERS)
            self.assertEqual(second.status_code, 202)
            second_id = second.json()["run_id"]
            self.assertNotEqual(second_id, run_id)
            self.assertEqual(self.wait(manager).status, "pass")
            self.assertEqual(client.get(f"/api/v1/runs/{second_id}/evidence").json()["lab_id"], "lab-09")
            self.assertEqual(client.get(evidence_url).status_code, 404)
            self.assertEqual(lab.read_saved_run(run_id, self.directory/"lab-10"), (saved, report))
            self.assertEqual(run_containment_lab.read_saved_run(second_id, self.directory/"lab-09")[0]["outcome"], "pass")

    def injected_manager(self):
        def launch(run):
            events = self.directory/("events-"+run.run_id+".jsonl")
            code, _, _ = lab.run(output=self.directory/"lab-10", print_results=False,
                                 run_id=run.run_id, emitter=Emitter(events, ADAPTERS["lab-10"].scenarios))
            manager.journal.ingest(events)
            return code

        manager = Manager(self.directory, launch)
        return manager

    def test_startup_error_keeps_lock_without_false_readiness(self):
        manager = self.injected_manager()
        with patch.object(lab.f, "lab_services", side_effect=RuntimeError("private fixture fault")):
            run = manager.start("lab-10")
            latest = self.wait(manager)
        self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("error", 2, True))
        self.assertTrue(manager.snapshot().blocked)
        self.assertIsNone(manager.snapshot().lock_recovery_run_id)
        with self.assertRaises(RecoveryBlocked):
            manager.clear_execution_lock(run.run_id)
        saved, report = lab.read_saved_run(run.run_id, self.directory/"lab-10")
        self.assertEqual(saved["cleanup"], "error")
        self.assertEqual(report["observations"], [])
        self.assertTrue(all(row["outcome"] == "not_run" for row in saved["scenarios"]))
        events, _, _ = manager.journal.read(0)
        self.assertEqual([e["kind"] for e in events], ["accepted", "manifest_validated", "provisioning",
                         "runner_error", "cleanup_failed", "evidence_saved", "completed"])
        self.assertEqual(events[-1]["outcome"], "error")
        self.assertNotIn("private fixture fault", json.dumps(events))

    def test_audit_loss_fails_orphan_trigger_assertion_without_dispatch(self):
        manager = self.injected_manager()
        exercise = lab.exercise

        def omit_trigger_audit(case, *args):
            if case.id == "orphan-trigger":
                with patch.object(lab.f.Reporter, "emit", return_value=None):
                    return exercise(case, *args)
            return exercise(case, *args)

        with patch.object(lab, "exercise", side_effect=omit_trigger_audit):
            run = manager.start("lab-10")
            latest = self.wait(manager)
        self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("fail", 1, False))
        self.assertFalse(manager.snapshot().blocked)
        saved, report = lab.read_saved_run(run.run_id, self.directory/"lab-10")
        self.assertEqual(saved["cleanup"], "success")
        denial = report["observations"][-1]
        self.assertEqual((denial["scenario"], denial["actual"], denial["state"]["job_dispatches"],
                          denial["events"], denial["outcome"]), ("orphan-trigger", 403, 1, [], "fail"))
        self.assertEqual(denial["state"]["reads"], lab.READ_2)
        self.assertTrue(all(row["outcome"] == "not_run" for row in saved["scenarios"][14:]))
        events, _, _ = manager.journal.read(0)
        self.assertEqual([e["kind"] for e in events][-4:], ["cleanup_started", "cleanup_succeeded", "evidence_saved", "completed"])
        self.assertEqual(events[-1]["outcome"], "fail")

    def test_execution_fault_preserves_retired_partial_run(self):
        manager = self.injected_manager()
        exercise = lab.exercise

        def interrupt_inventory(case, *args):
            if case.id == "retired-inventory":
                raise RuntimeError("private fixture execution fault")
            return exercise(case, *args)

        with patch.object(lab, "exercise", side_effect=interrupt_inventory):
            run = manager.start("lab-10")
            latest = self.wait(manager)
        self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("error", 2, False))
        self.assertFalse(manager.snapshot().blocked)
        saved, report = lab.read_saved_run(run.run_id, self.directory/"lab-10")
        self.assertEqual(saved["cleanup"], "success")
        self.assertEqual(len(report["observations"]), 10)
        self.assertEqual(report["observations"][-1]["state"]["original"], "retired")
        self.assertEqual(saved["scenarios"][10]["outcome"], "error")
        self.assertTrue(all(row["outcome"] == "not_run" for row in saved["scenarios"][11:]))
        events, _, _ = manager.journal.read(0)
        self.assertEqual([e["kind"] for e in events][-5:],
                         ["assertion", "cleanup_started", "cleanup_succeeded", "evidence_saved", "completed"])
        self.assertEqual((events[-5]["scenario"], events[-5]["outcome"], events[-5]["actual"]),
                         ("retired-inventory", "error", None))
        self.assertNotIn("private fixture execution fault", json.dumps(events))

    def test_unconfirmed_teardown_keeps_lock_despite_passing_assertions(self):
        manager = self.injected_manager()
        services = lab.f.lab_services

        @contextmanager
        def teardown_error():
            with services() as handles:
                yield handles
            raise RuntimeError("private cleanup fault")

        with patch.object(lab.f, "lab_services", side_effect=teardown_error):
            run = manager.start("lab-10")
            latest = self.wait(manager)
        self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("error", 2, True))
        self.assertTrue(manager.snapshot().blocked)
        self.assertIsNone(manager.snapshot().lock_recovery_run_id)
        saved, report = lab.read_saved_run(run.run_id, self.directory/"lab-10")
        self.assertEqual(saved["cleanup"], "error")
        self.assertTrue(all(row["outcome"] == "pass" for row in report["observations"]))
        self.assertEqual(len(report["observations"]), 42)
        events, _, _ = manager.journal.read(0)
        self.assertEqual([e["kind"] for e in events][-5:],
                         ["cleanup_started", "runner_error", "cleanup_failed", "evidence_saved", "completed"])
        self.assertEqual(events[-1]["outcome"], "error")
        self.assertNotIn("private cleanup fault", json.dumps(events))

    def test_journal_rejects_containment_only_scenario(self):
        path = self.directory/"events.jsonl"
        path.write_text(json.dumps({"kind": "assertion", "scenario": "suspended-a",
                                    "outcome": "pass", "expected": 200, "actual": 200})+"\n")
        journal = Journal("a"*32, scenarios=ADAPTERS["lab-10"].scenarios)
        journal.ingest(path)
        self.assertTrue(journal.degraded)
        self.assertEqual([e["kind"] for e in journal.read(0)[0]], ["observation_gap"])


if __name__ == "__main__":
    unittest.main()
