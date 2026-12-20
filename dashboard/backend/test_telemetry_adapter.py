"""E08.2c: dashboard-owned native telemetry and independent trace audit."""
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
from tools import run_telemetry_lab as lab
from tools.operation_events import Emitter, MAX_EVENTS

BASE = "/api/v1/telemetry/lab-08/runs"


class TelemetryAdapterTests(unittest.TestCase):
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
        self.fail("Native adapter did not finish")

    def test_real_telemetry_run_and_exact_trace_handoff(self):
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
            self.assertEqual(client.post("/api/v1/runs", json={"lab_id": "lab-08"}).status_code, 403)
            for extra in ({"guided": True}, {"collector_port": 4318}, {"command": "unexpected"}, {"url": "http://localhost"}):
                self.assertEqual(client.post("/api/v1/runs", json={"lab_id": "lab-08", **extra},
                                             headers=HEADERS).status_code, 422)
            accepted = client.post("/api/v1/runs", json={"lab_id": "lab-08"}, headers=HEADERS)
            try:
                self.assertEqual(accepted.status_code, 202)
                run_id = accepted.json()["run_id"]
                for other in ("lab-01", "lab-05", "lab-06", "lab-07", "lab-08"):
                    self.assertEqual(client.post("/api/v1/runs", json={"lab_id": other}, headers=HEADERS).status_code, 409)
                self.assertEqual(client.get(f"/api/v1/runs/{run_id}/evidence").status_code, 409)
            finally:
                release.set()

            latest = self.wait(manager)
            self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("pass", 0, False))
            self.assertEqual(latest.project, "ar-telemetry-local-" + run_id)
            self.assertEqual(latest.evidence_path, f"data/lab-08/evidence/{run_id}.json")
            self.assertFalse(manager.snapshot().blocked)
            evidence_url = f"/api/v1/runs/{run_id}/evidence"
            response = client.get(evidence_url)
            self.assertEqual(response.status_code, 200)
            view = response.json()
            self.assertEqual((view["lab_id"], view["cleanup"], view["control_effectiveness"]),
                             ("lab-08", "success", "not_assessed"))
            self.assertTrue(view["manifest_matches"])
            self.assertIn("including expected incomplete traces", view["reason"])
            self.assertEqual([row["actual"] for row in view["scenarios"]], [200,403,200,403,503,503,200,200])
            self.assertEqual([row["outcome"] for row in view["scenarios"]], ["pass"]*8)
            for private in ("trace_id", "export_stats", "mirror_accepted", "Bearer"):
                self.assertNotIn(private, response.text)

            saved, report = lab.read_saved_run(run_id, self.directory/"lab-08")
            self.assertEqual(saved["run_id"], run_id)
            self.assertEqual((report["mode"], report["guided"]), ("native", False))
            rows = report["observations"]
            self.assertTrue(all(r["response_verified"] and r["effects_verified"] and r["trace_verified"] for r in rows))
            self.assertEqual(sum(r["state"]["reads"] for r in rows), 3)
            self.assertEqual(sum(r["state"]["writes"] for r in rows), 1)
            self.assertEqual(sum(len(r["spans"]) for r in rows), 50)
            self.assertEqual(sum(len(lab.expected_graph(c)) for c in lab.CASES), 52)
            self.assertTrue(all(r["export_stats"]["mirror_accepted"] == r["export_stats"]["mirror_failed"] == 0 for r in rows))
            for row in rows[1], rows[3], rows[4], rows[5]:
                self.assertEqual((row["state"]["reads"], row["state"]["writes"]), (0, 0))
            trace_url = BASE+"/"+run_id
            self.assertEqual(client.get(BASE).json()["runs"][0]["run_id"], run_id)
            audit = client.get(trace_url)
            self.assertEqual(audit.status_code, 200)
            trace = audit.json()
            self.assertEqual(trace["run_id"], run_id)
            self.assertFalse(trace["collector_debug_verified"])
            self.assertEqual(trace["control_effectiveness"], "not_assessed")
            self.assertEqual(client.get(trace_url+"/export").json(), trace)
            rows = trace["scenarios"]
            self.assertEqual([r["observed"]["trace_check"]["state"] for r in rows], ["complete"]*6+["incomplete"]*2)
            self.assertNotIn("tool.execute", [r["name"] for r in rows[1]["expected_spans"]])
            for row in rows[-2:]:
                self.assertEqual(row["observed"]["trace_check"]["missing"], ["tool.execute"])
                self.assertEqual(row["observed"]["state"]["reads"], 1)
            self.assertEqual(rows[-2]["observed"]["export_stats"]["dropped"], 1)
            self.assertEqual(rows[-1]["observed"]["receiver_rejections"], 1)

            stream = client.get(f"/api/v1/runs/{run_id}/events")
            self.assertEqual(stream.status_code, 200)
            events = [json.loads(line[6:]) for line in stream.text.splitlines() if line.startswith("data: ")]
            self.assertEqual([e["kind"] for e in events], ["accepted", "manifest_validated"] +
                             ["provisioning", "services_ready", "assertion", "cleanup_started", "cleanup_succeeded"]*8 +
                             ["evidence_saved", "completed"])
            self.assertEqual([e["sequence"] for e in events], list(range(1, len(events)+1)))
            self.assertEqual(len(events), 44)
            self.assertLess(len(events), MAX_EVENTS)
            self.assertEqual([e["scenario"] for e in events if e["kind"] == "assertion"], [c.id for c in lab.CASES])
            self.assertEqual(events[-1]["outcome"], "pass")
            for private in ("trace_id", "export_stats", "mirror_accepted", "Bearer"):
                self.assertNotIn(private, stream.text)
            replay = client.get(f"/api/v1/runs/{run_id}/events", headers={"Last-Event-ID": str(len(events)-1)})
            self.assertEqual([json.loads(line[6:]) for line in replay.text.splitlines() if line.startswith("data: ")], events[-1:])
            self.assertFalse((self.directory/f"events-{run_id}.jsonl").exists())

            self.assertEqual(client.get("/api/v1/evidence").json()["lab_ids"], ["lab-01"])
            self.assertEqual(client.get("/api/v1/evidence").json()["runs"], [])
            self.assertEqual(client.get(f"/api/v1/evidence/{run_id}/export?format=json").status_code, 404)
            self.assertFalse((self.directory/"evidence").exists())

            path = self.directory/"lab-08"/"observations"/(run_id+".json")
            for mutate in (
                lambda r: r["observations"][0]["trace_check"].update(state="incomplete"),
                lambda r: r["observations"][0]["spans"][0].update(parent_span_id="f"*16),
                lambda r: r["observations"][0]["state"].update(reads=0),
            ):
                changed = deepcopy(report)
                mutate(changed)
                path.write_text(json.dumps(changed), encoding="utf-8")
                self.assertEqual(client.get(evidence_url).status_code, 422)
                self.assertEqual(client.get(trace_url).status_code, 404)
            # A structurally valid CLI report is not dashboard-owned native evidence.
            changed = deepcopy(report)
            changed["guided"] = True
            path.write_text(json.dumps(changed), encoding="utf-8")
            self.assertEqual(client.get(evidence_url).status_code, 422)
            self.assertTrue(client.get(trace_url).json()["guided"])
            changed = deepcopy(report)
            changed["mode"] = "native_with_collector_mirror"
            for row in changed["observations"]:
                row["export_stats"]["mirror_accepted"] = row["export_stats"]["accepted"]
            path.write_text(json.dumps(changed), encoding="utf-8")
            self.assertEqual(client.get(evidence_url).status_code, 422)
            self.assertEqual(client.get(trace_url).status_code, 200)
            path.write_text(json.dumps(report), encoding="utf-8")
            self.assertEqual(client.get(evidence_url).status_code, 200)

            second = client.post("/api/v1/runs", json={"lab_id": "lab-07"}, headers=HEADERS)
            self.assertEqual(second.status_code, 202)
            second_id = second.json()["run_id"]
            self.assertNotEqual(second_id, run_id)
            self.assertEqual(self.wait(manager).status, "pass")
            self.assertEqual(client.get(f"/api/v1/runs/{second_id}/evidence").json()["lab_id"], "lab-07")
            self.assertEqual(client.get(evidence_url).status_code, 404)
            self.assertEqual(client.get(trace_url).json(), trace)

    def test_telemetry_startup_error_keeps_lock_without_false_cleanup(self):
        # Actual runner with deterministic startup fault, not a simulated success.
        def launch(run):
            events = self.directory/("events-"+run.run_id+".jsonl")
            code, _, _ = lab.run(output=self.directory/"lab-08", print_results=False,
                                 run_id=run.run_id, emitter=Emitter(events, ADAPTERS["lab-08"].scenarios))
            manager.journal.ingest(events)
            return code

        manager = Manager(self.directory, launch)
        with patch("tools.run_telemetry_lab.f.lab_services", side_effect=RuntimeError("private fixture fault")):
            run = manager.start("lab-08")
            latest = self.wait(manager)
        self.assertEqual((latest.status, latest.exit_code, latest.recovery_required), ("error", 2, True))
        self.assertTrue(manager.snapshot().blocked)
        with self.assertRaises(RecoveryBlocked):
            manager.clear_execution_lock(run.run_id)
        saved, report = lab.read_saved_run(run.run_id, self.directory/"lab-08")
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

    def test_telemetry_journal_rejects_context_scenario(self):
        path = self.directory/"events.jsonl"
        path.write_text(json.dumps({"kind": "assertion", "scenario": "deferred-context-provenance",
                                    "outcome": "pass", "expected": 200, "actual": 200})+"\n")
        journal = Journal("a"*32, scenarios=ADAPTERS["lab-08"].scenarios)
        journal.ingest(path)
        self.assertTrue(journal.degraded)
        self.assertEqual([e["kind"] for e in journal.read(0)[0]], ["observation_gap"])


if __name__ == "__main__":
    unittest.main()
