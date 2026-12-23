"""Explicit opt-in only: local Docker, fixed ports must be free."""
import json
import os
from pathlib import Path
import subprocess
import socket
import time
import uuid
import sys
import unittest
from validate_manifest import ROOT
import evidence
import run_lab01
from http_runner import HttpRunner

@unittest.skipUnless(os.getenv("EAS_RUN_INTEGRATION") == "1", "Set EAS_RUN_INTEGRATION=1 for local Docker integration")
class ComposeIntegration(unittest.TestCase):
    def test_repeatable_lifecycle(self):
        ids = set()
        for _ in range(2):
            result = subprocess.run([sys.executable,str(ROOT/"tools/run_lab01.py")],
                                    cwd=ROOT,capture_output=True,text=True,timeout=1000)
            self.assertEqual(result.returncode,0,result.stdout)
            paths = [line.removeprefix("Evidence: ") for line in result.stdout.splitlines() if line.startswith("Evidence: ")]
            self.assertEqual(len(paths),1)
            path = Path(paths[0])
            run = json.loads(path.read_text(encoding="utf-8"))
            evidence.validate(run)
            self.assertEqual(run["outcome"],"pass")
            self.assertEqual(run["cleanup"],"success")
            self.assertEqual([s["actual"] for s in run["scenarios"]],[403,403,200,403,403])
            self.assertNotIn(run["run_id"],ids)
            ids.add(run["run_id"])
            for resource in ("ps","volume","network"):
                args = ["docker",resource,"ls"] if resource != "ps" else ["docker","ps","-a"]
                check = subprocess.run(args+["--filter","label=com.docker.compose.project="+run["project"],"--format","{{.ID}}"],capture_output=True,text=True,check=True,timeout=30)
                self.assertEqual(check.stdout.strip(),"",resource+" remains")

    def test_live_opa_unavailable_denies_and_recovers(self):
        # Separate disposable project. Never stop a service belonging to an
        # existing lab; require free ports before starting any resources.
        for port in (8000, 8001, 8081):
            with socket.socket() as sock:
                sock.settimeout(1)
                self.assertNotEqual(sock.connect_ex(("127.0.0.1", port)), 0,
                                    f"Host port occupied: {port}")
        project = "eas-f05-" + uuid.uuid4().hex
        run_lab01.check_docker(project)
        try:
            run_lab01.compose(project, "up", "--build", "-d")
            with HttpRunner() as runner:
                run_lab01.ready(runner)
                run_lab01.require_state(runner.client, None)
                run_lab01.transition(runner.client, "draft")
                run_lab01.transition(runner.client, "active")
                action = "lab-01-active-read"
                # Keycloak-issued token + real OPA + registry must allow first.
                self.assertEqual(runner.execute(action, 200).outcome, "pass")
                run_lab01.compose(project, "stop", "opa", timeout=60)
                run_lab01.require_state(runner.client, "active")
                result = runner.execute(action, 503)
                self.assertEqual((result.outcome, result.actual), ("pass", 503))
                run_lab01.compose(project, "start", "opa", timeout=60)
                # Explicit bounded readiness after startup, not a retry of
                # the prior security assertion. Same token and registry.
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    result = runner.execute(action, 200)
                    if result.outcome == "pass":
                        break
                    time.sleep(1)
                self.assertEqual((result.outcome, result.actual), ("pass", 200))
        finally:
            run_lab01.compose(project, "down", "-v", timeout=120)
            for resource in ("ps", "volume", "network"):
                args = ["docker", resource, "ls"] if resource != "ps" else ["docker", "ps", "-a"]
                check = subprocess.run(
                    args + ["--filter", "label=com.docker.compose.project=" + project,
                            "--format", "{{.ID}}"],
                    capture_output=True, text=True, check=True, timeout=30)
                self.assertEqual(check.stdout.strip(), "", resource + " remains")
