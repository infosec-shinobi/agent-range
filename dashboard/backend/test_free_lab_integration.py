"""Opt-in I03 lifecycle check against a real local Docker Engine."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from dashboard.backend import free_lab_lifecycle as lifecycle, runs
from dashboard.backend.free_lab_engine import Engine
from dashboard.backend.free_lab_engine import ENVIRONMENT, OWNER, configuration_digest
from dashboard.backend.main import app
from tools.validate_manifest import ROOT


BASE = "/api/v1/free-lab"
ORIGIN = "http://127.0.0.1:8090"
PREVIEW = {"Origin": ORIGIN, "X-EAS-Action": "preview-free-lab"}
MANAGE = {"Origin": ORIGIN, "X-EAS-Action": "manage-free-lab"}
SENTINEL = "/data/.agent-range-i03-validation"


def change(client, environment, action):
    payload = {"expected_revision": environment["revision"], "request_id": uuid4().hex}
    result = client.post(f'{BASE}/environments/{environment["id"]}/{action}', headers=MANAGE, json=payload)
    assert result.status_code == 200, result.text
    return result.json()


def resume_in_clean_process(data, environment_id):
    lifecycle.store = lifecycle.Store(Path(data))
    runs.manager = runs.Manager(Path(data))
    with TestClient(app) as client:
        response = client.get(f"{BASE}/environments/{environment_id}")
        assert response.status_code == 200, response.text
        stopped = response.json()
        assert stopped["observed_state"] == "stopped", stopped
        resumed = change(client, stopped["environment"], "resume")
        response = client.get(f"{BASE}/environments/{environment_id}")
        assert response.status_code == 200, response.text
        assert response.json()["observed_state"] == "running", response.text
    print(json.dumps(resumed))


@unittest.skipUnless(os.getenv("EAS_RUN_FREE_LAB_INTEGRATION") == "1",
                     "Set EAS_RUN_FREE_LAB_INTEGRATION=1 for local Docker lifecycle validation")
class FreeLabDockerIntegration(unittest.TestCase):
    def test_registry_data_survives_dashboard_process_restart(self):
        self.exercise_lifecycle(with_experiment=False)

    def test_experiment_workspace_and_relay_survive_dashboard_process_restart(self):
        self.exercise_lifecycle(with_experiment=True)

    def exercise_lifecycle(self, *, with_experiment):
        try:
            engine = Engine()
        except FileNotFoundError:
            self.fail("Docker CLI is unavailable on PATH.")
        except subprocess.TimeoutExpired:
            self.fail("Local Docker Engine verification timed out. Start Docker and check `docker info`.")
        except (ValueError, OSError, subprocess.SubprocessError):
            self.fail("Could not verify the local Docker Engine. Check `docker context show` and `docker info`.")
        try:
            engine._run("compose", "version")
        except subprocess.TimeoutExpired:
            self.fail("Docker Compose version check timed out. Check `docker compose version`.")
        except subprocess.CalledProcessError as exc:
            self.fail(f"Docker Compose version check exited with code {exc.returncode}. "
                      "Check `docker compose version` in the same shell.")
        except (OSError, ValueError):
            self.fail("Could not read the Docker Compose version. Check `docker compose version`.")

        # Leave this directory available for inspection if an operation fails.
        data = Path(tempfile.mkdtemp(prefix="agent-range-i03-"))
        store = lifecycle.Store(data)
        nonce = uuid4().hex
        project = None
        try:
            with (patch.object(lifecycle, "store", store),
                  patch.object(runs, "manager", runs.Manager(data)),
                  TestClient(app) as client):
                catalog = client.get(BASE + "/catalog")
                self.assertEqual(catalog.status_code, 200)
                services = ["registry", "experiment"] if with_experiment else ["registry"]
                selection = {"catalog_version": catalog.json()["catalog_version"], "service_ids": services}
                proposed = client.post(BASE + "/preview", headers=PREVIEW, json=selection)
                self.assertEqual(proposed.status_code, 200, proposed.text)
                created = client.post(BASE + "/environments", headers=MANAGE, json={
                    **selection, "request_id": uuid4().hex, "plan_digest": proposed.json()["plan_digest"],
                })
                self.assertEqual(created.status_code, 200, created.text)
                draft = created.json()
                project = draft["project"]
                self.assertEqual(project, "eas-free-" + draft["id"])
                applied = change(client, draft, "apply")
                environment = lifecycle.Environment.model_validate(applied)
                with store.database() as database:
                    record = store.get(database, environment.id)
                labels = {OWNER: record["owner"], ENVIRONMENT: environment.id}
                self.assertEqual(record["engine"], vars(engine.identity))
                running = engine.inventory(project, labels, environment.plan)
                self.assertEqual(running.state, "running")
                self.assertEqual(running.resources, record["resources"])
                target = "experiment" if with_experiment else "registry"
                container = running.resources[f"container/{project}-{target}-1"]
                sentinel = "/workspace/.agent-range-i05-validation" if with_experiment else SENTINEL
                self.assertIn(f"volume/{project}_registry-data", running.resources)
                if with_experiment:
                    self.assertIn(f"volume/{project}_experiment-workspace", running.resources)
                    self.check_experiment_relay(engine, container)
                engine.check_identity()
                engine._run("container", "exec", container, "python", "-c",
                            "from pathlib import Path; import sys; Path(sys.argv[1]).write_text(sys.argv[2])",
                            sentinel, nonce)
                stopped = change(client, applied, "stop")
                stopped_inventory = engine.inventory(project, labels, environment.plan)
                self.assertEqual(stopped_inventory.state, "stopped")
                self.assertEqual(stopped_inventory.resources, running.resources)

            restart = subprocess.run(
                [sys.executable, "-c",
                 "import sys; from dashboard.backend.test_free_lab_integration import resume_in_clean_process; "
                 "resume_in_clean_process(*sys.argv[1:])", str(data), environment.id],
                cwd=ROOT, capture_output=True, text=True, timeout=240,
            )
            self.assertEqual(restart.returncode, 0, restart.stderr or restart.stdout)
            resumed = json.loads(restart.stdout)
            self.assertEqual(resumed["generation"], applied["generation"])
            self.assertEqual(resumed["revision"], stopped["revision"] + 1)
            self.assertEqual(engine.inventory(project, labels, environment.plan), running)
            self.assertEqual(engine._run("container", "exec", container, "python", "-c",
                                         "from pathlib import Path; import sys; print(Path(sys.argv[1]).read_text())",
                                         sentinel).strip(), nonce)
            if with_experiment:
                self.check_experiment_relay(engine, container)
            self.assertFalse((data / "dashboard-run.lock").exists())

            # Cleanup is exclusive to this fixture after both inventory and
            # stored IDs match. A failed check leaves resources for inspection.
            directory = store.directory / environment.id
            self.assertEqual(configuration_digest(directory), record["config_digest"])
            engine.check_identity()
            engine._run("compose", "--project-name", project, "--project-directory", str(directory),
                        "--file", str(directory / "compose.json"), "down", "--volumes",
                        capture=False, timeout=120)
            self.assertEqual(engine.inventory(project, labels, environment.plan).state, "absent")
        except Exception:
            print(f"I03 fixture retained at {data}. Project {project or 'unallocated'}.", file=sys.stderr)
            raise
        else:
            shutil.rmtree(data)

    def check_experiment_relay(self, engine, container):
        deadline = time.monotonic() + 25
        while True:
            engine.check_identity()
            try:
                result = engine._run("container", "exec", container, "python", "/opt/agent-range/starter.py", "registry")
                self.assertIn("HTTP 200", result)
                break
            except subprocess.CalledProcessError:
                if time.monotonic() >= deadline:
                    self.fail("Registry did not respond through the experiment relay.")
                time.sleep(.4)
        engine._run(
            "container", "exec", container, "python", "-c",
            "import socket; import sys\n"
            "try:\n    socket.create_connection(('registry', 8000), timeout=2).close()\n"
            "except OSError:\n    sys.exit(0)\n"
            "sys.exit(1)",
        )
