import json
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from dashboard.backend.main import app
from dashboard.backend.runs import Busy, DockerEngine, Manager, RecoveryBlocked, RunnerExit, local_environment
from tools import evidence

HEADERS={"Origin":"http://127.0.0.1:5173","X-EAS-Action":"start-run"}
RECOVERY_HEADERS = {**HEADERS, "X-EAS-Action": "clear-execution-lock"}
ENGINE = DockerEngine("desktop-linux", "test-engine-id")

class RunTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory=Path(self.tmp.name)

    def wait(self, manager):
        deadline=time.monotonic()+3
        while time.monotonic()<deadline:
            row=manager.snapshot().latest
            if row and row.status!="running":
                return row
            time.sleep(.01)
        self.fail("Worker did not finish")

    def report(self, run, code=2, cleanup="not_required", mismatch=False, reason="Execution incomplete"):
        report=evidence.new_run(run.run_id,run.project)
        report.update(cleanup=cleanup, reason=reason)
        evidence.finish(report,code,time.monotonic())
        if mismatch:
            report["project"]="other"
        evidence.save(report,self.directory/"evidence")
        return code

    def test_valid_evidence_unlocks(self):
        m=Manager(self.directory,self.report)
        run=m.start("lab-01")
        row=self.wait(m)
        self.assertEqual(row.status,"error")
        self.assertFalse(row.recovery_required)
        self.assertFalse(m.snapshot().blocked)
        self.assertEqual(row.evidence_path,"data/evidence/"+run.run_id+".json")

    def test_single_run_across_managers(self):
        release=threading.Event()
        def launch(run):
            release.wait(3)
            return self.report(run)
        m=Manager(self.directory,launch)
        m.start("lab-01")
        try:
            with self.assertRaises(Busy):
                m.start("lab-01")
            with self.assertRaises(Busy):
                Manager(self.directory,launch).start("lab-01")
        finally:
            release.set()
            self.wait(m)

    def test_missing_evidence_blocks(self):
        m=Manager(self.directory,lambda r:0)
        m.start("lab-01")
        self.assertTrue(self.wait(m).recovery_required)
        self.assertTrue(Manager(self.directory).snapshot().blocked)

    def test_mismatch_blocks(self):
        m=Manager(self.directory,lambda r:self.report(r,mismatch=True))
        m.start("lab-01")
        self.assertTrue(self.wait(m).recovery_required)

    def test_cleanup_error_blocks(self):
        reason = "Compose startup and cleanup failed"
        m = Manager(self.directory, lambda run: self.report(run, cleanup="error", reason=reason))
        run = m.start("lab-01")
        row = self.wait(m)
        self.assertTrue(row.recovery_required)
        self.assertTrue(Manager(self.directory).snapshot().blocked)
        self.assertEqual(row.reason, "Cleanup not confirmed. " + reason)
        self.assertEqual(row.evidence_path, "data/evidence/" + run.run_id + ".json")
        with self.assertRaises(Busy):
            m.start("lab-01")

    def recoverable_run(self, reason=evidence.STARTUP_AND_CLEANUP_COMMAND_ERROR):
        def launch(run):
            code = self.report(run, cleanup="error", reason=reason)
            return RunnerExit(code, ENGINE)
        manager = Manager(self.directory, launch)
        run = manager.start("lab-01")
        self.wait(manager)
        return manager, run

    def test_clear_execution_lock(self):
        manager, run = self.recoverable_run()
        report = self.directory / "evidence" / (run.run_id + ".json")
        original = report.read_bytes()
        self.assertEqual(manager.snapshot().lock_recovery_run_id, run.run_id)
        with (
            patch("dashboard.backend.runs.local_environment", return_value={"DOCKER_CONTEXT": ENGINE.context}),
            patch("dashboard.backend.runs.docker_query", side_effect=[ENGINE.server_id, "", "", "", ENGINE.server_id]) as docker,
        ):
            result = manager.clear_execution_lock(run.run_id)
        commands = [call.args[1:] for call in docker.call_args_list]
        label = "label=com.docker.compose.project=" + run.project
        self.assertEqual(commands[1:-1], [
            ("ps", "--all", "--quiet", "--filter", label),
            ("network", "ls", "--quiet", "--filter", label),
            ("volume", "ls", "--quiet", "--filter", label),
        ])
        self.assertEqual(result.latest.status, "error")
        self.assertFalse(result.blocked)
        self.assertFalse(result.latest.recovery_required)
        self.assertIsNone(result.lock_recovery_run_id)
        self.assertEqual(report.read_bytes(), original)
        manager.start("lab-01")
        self.wait(manager)

    def test_recovery_requires_same_engine_and_empty_project(self):
        manager, run = self.recoverable_run()
        for output, expected in (
            (["different-engine-id"], "Switch to the local Docker Engine"),
            ([ENGINE.server_id, "container-id"], "Docker resources still exist"),
            ([ENGINE.server_id, "", "network-id"], "Docker resources still exist"),
            ([ENGINE.server_id, "", "", "volume-id"], "Docker resources still exist"),
            ([ENGINE.server_id, "", "", "", "different-engine-id"], "Docker Engine changed"),
            ([subprocess.CalledProcessError(1, ["docker"])], "Docker verification failed"),
        ):
            with (
                self.subTest(expected=expected),
                patch("dashboard.backend.runs.local_environment", return_value={"DOCKER_CONTEXT": ENGINE.context}),
                patch("dashboard.backend.runs.docker_query", side_effect=output),
            ):
                with self.assertRaisesRegex(RecoveryBlocked, expected):
                    manager.clear_execution_lock(run.run_id)
                self.assertTrue(manager.snapshot().blocked)

    def test_recovery_rejects_replaced_marker(self):
        manager, run = self.recoverable_run()
        commands = iter([ENGINE.server_id, "", "", "", ENGINE.server_id])
        def replace_during_checks(*_args, **_kwargs):
            value = next(commands)
            if value == "":
                manager.marker.write_text('{"operation":"evidence-retention"}', encoding="utf-8")
            return value
        with (
            patch("dashboard.backend.runs.local_environment", return_value={"DOCKER_CONTEXT": ENGINE.context}),
            patch("dashboard.backend.runs.docker_query", side_effect=replace_during_checks),
            self.assertRaisesRegex(RecoveryBlocked, "lock changed"),
        ):
            manager.clear_execution_lock(run.run_id)
        self.assertEqual(json.loads(manager.marker.read_bytes()), {"operation": "evidence-retention"})

    def test_recovery_requires_observed_normal_exit(self):
        manager, run = self.recoverable_run(reason="Cleanup failed")
        restarted = Manager(self.directory)
        for target in (manager, restarted):
            self.assertIsNone(target.snapshot().lock_recovery_run_id)
            with self.assertRaisesRegex(RecoveryBlocked, "manual recovery"):
                target.clear_execution_lock(run.run_id)
            self.assertTrue(target.snapshot().blocked)

    def test_recovery_api_guards_and_stale_run_id(self):
        manager, run = self.recoverable_run()
        body = {"run_id": run.run_id}
        with patch("dashboard.backend.runs.manager", manager), TestClient(app) as client:
            self.assertEqual(client.post("/api/v1/runs/recovery", json=body).status_code, 403)
            self.assertEqual(client.post("/api/v1/runs/recovery", json={**body, "force": True},
                                         headers=RECOVERY_HEADERS).status_code, 422)
            self.assertEqual(client.post("/api/v1/runs/recovery", json={"run_id": "0" * 32},
                                         headers=RECOVERY_HEADERS).status_code, 409)
            with (
                patch("dashboard.backend.runs.local_environment", return_value={"DOCKER_CONTEXT": ENGINE.context}),
                patch("dashboard.backend.runs.docker_query",
                      side_effect=[ENGINE.server_id, "", "", "", ENGINE.server_id]),
            ):
                response = client.post("/api/v1/runs/recovery", json=body, headers=RECOVERY_HEADERS)
            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.json()["blocked"])

    def test_preflight_errors_unlock(self):
        for cleanup, reason in (
            ("not_required", "Docker Engine unavailable in the selected local context"),
            ("not_required", "Compose configuration check failed"),
            ("success", "Compose startup failed"),
        ):
            with self.subTest(reason=reason):
                m = Manager(self.directory, lambda run: self.report(run, cleanup=cleanup, reason=reason))
                m.start("lab-01")
                row = self.wait(m)
                self.assertEqual((row.status, row.reason), ("error", reason))
                self.assertFalse(row.recovery_required)
                self.assertFalse(m.snapshot().blocked)

    def test_context_error_unlocks_before_launch(self):
        with (
            patch("dashboard.backend.runs.local_environment", side_effect=OSError("synthetic-secret")),
            patch("dashboard.backend.runs.subprocess.Popen") as child,
        ):
            m = Manager(self.directory)
            m.start("lab-01")
            row = self.wait(m)
            child.assert_not_called()
        self.assertEqual(row.reason, "Local Docker context unavailable or unsupported")
        self.assertIsNone(row.evidence_path)
        self.assertFalse(row.recovery_required)
        self.assertFalse(m.snapshot().blocked)

    def test_timeout_blocks(self):
        def launch(r):
            raise subprocess.TimeoutExpired("runner",1)
        m=Manager(self.directory,launch)
        m.start("lab-01")
        self.assertIn("deadline",self.wait(m).reason)
        self.assertTrue(m.snapshot().blocked)

    def test_api(self):
        release=threading.Event()
        def launch(r):
            release.wait(3)
            return self.report(r)
        m=Manager(self.directory,launch)
        with patch("dashboard.backend.runs.manager",m), TestClient(app) as c:
            self.assertEqual(c.post("/api/v1/runs",json={"lab_id":"lab-01"}).status_code,403)
            self.assertEqual(c.post("/api/v1/runs",json={"lab_id":"lab-01"},headers={**HEADERS,"Origin":"https://example.invalid"}).status_code,403)
            self.assertEqual(c.post("/api/v1/runs",json={"lab_id":"lab-99"},headers=HEADERS).status_code,404)
            self.assertEqual(c.post("/api/v1/runs",json={"lab_id":"lab-01","command":"bad"},headers=HEADERS).status_code,422)
            response=c.post("/api/v1/runs",json={"lab_id":"lab-01"},headers=HEADERS)
            try:
                self.assertEqual(response.status_code,202)
                rid=response.json()["run_id"]
                self.assertEqual(c.get("/api/v1/runs/"+rid).status_code,200)
                self.assertEqual(c.get("/api/v1/runs/unknown").status_code,404)
                self.assertEqual(c.post("/api/v1/runs",json={"lab_id":"lab-01"},headers=HEADERS).status_code,409)
                self.assertTrue(c.get("/api/v1/runs").json()["blocked"])
            finally:
                release.set()
                self.wait(m)

    def test_remote_context_rejected(self):
        with patch.dict("os.environ",{},clear=True),patch("dashboard.backend.runs.subprocess.run",side_effect=[subprocess.CompletedProcess([],0,"remote\n"),subprocess.CompletedProcess([],0,"ssh://host\n")]):
            with self.assertRaises(ValueError):
                local_environment()

    def test_local_context_pinned(self):
        with patch.dict("os.environ",{},clear=True),patch("dashboard.backend.runs.subprocess.run",side_effect=[subprocess.CompletedProcess([],0,"desktop-linux\n"),subprocess.CompletedProcess([],0,"npipe:////./pipe/dockerDesktopLinuxEngine\n")]):
            self.assertEqual(local_environment()["DOCKER_CONTEXT"],"desktop-linux")
