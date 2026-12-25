"""Explicit local Docker qualification; never part of default offline execution."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest
import uuid

from dashboard.backend.observation_collector import opa_registration
from dashboard.backend.service_observation import ObservationReader
from dashboard.backend.observation_registry import Registry, ObservationInventory
from tools.inspect_observation_deployment import inspect

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(os.getenv("EAS_RUN_OBSERVATION_INTEGRATION") == "1",
                     "opt in with EAS_RUN_OBSERVATION_INTEGRATION=1 on a dedicated Docker host")
class ObservationDockerTests(unittest.TestCase):
    def test_disposable_opa_collector_lifecycle(self):
        self.assertIsNotNone(shutil.which("docker"), "Docker CLI required")
        uid = os.environ.get("EAS_OBSERVATION_UID", str(os.getuid() if hasattr(os, "getuid") else 65532))
        gid = os.environ.get("EAS_OBSERVATION_GID", str(os.getgid() if hasattr(os, "getgid") else 65532))
        self.assertTrue(uid.isdecimal() and int(uid) > 0 and gid.isdecimal() and int(gid) > 0,
                        "Use a non-root output owner and group")
        project = "h02-" + uuid.uuid4().hex
        with tempfile.TemporaryDirectory(prefix="h02-observation-") as temp:
            registry = Registry(Path(temp).resolve()/"registry")
            scope = registry.register(project, "opa")
            gen = scope.registration.generation
            directory = registry.directory_for(scope)
            inventory = ObservationInventory(registry)
            env = dict(os.environ, EAS_OBSERVATION_UID=uid, EAS_OBSERVATION_GID=gid,
                       EAS_OBSERVATION_SCOPE=project, EAS_OBSERVATION_GENERATION=gen,
                       EAS_OBSERVATION_DIR=str(directory), EAS_OBSERVATION_MODE="new")
            prefix = ["docker", "compose", "-p", project, "-f", str(ROOT/"compose.yaml"),
                      "-f", str(ROOT/"compose.observation.yaml")]

            def command(args, *, compose=True, timeout=120):
                # Raw CLI, environment, and effective Compose config are not printed.
                result = subprocess.run((prefix if compose else ["docker"]) + args, cwd=ROOT,
                                        env=env, capture_output=True, text=True, timeout=timeout)
                self.assertEqual(result.returncode, 0, f"Docker operation failed: {args[0]}")
                return result.stdout.strip()

            command(["info", "--format", "{{.ServerVersion}}"], compose=False)
            command(["version"])
            config = json.loads(command(["config", "--format", "json"]))
            self.assertEqual(set(config["services"]["observation-collector"]["networks"]), {"observation"})
            self.assertTrue(config["networks"]["observation"]["internal"])
            reader = ObservationReader(directory, opa_registration(project, gen))

            def wait_health(state, after=0):
                deadline = time.monotonic() + 60
                while time.monotonic() < deadline:
                    reader.refresh()
                    row = next(r for r in reader.observations() if r["service_id"] == "opa")
                    if (reader.previous is not None and reader.previous.sequence > after
                        and row["health"]["state"] == state):
                        self.assertEqual(row["deployment"]["state"], "unknown")
                        self.assertEqual(row["control_effectiveness"], "not_assessed")
                        return reader.previous.sequence
                    time.sleep(0.5)
                self.fail(f"Did not observe a newer {state} snapshot")

            def check_deployment(expected):
                result = inspect(registry, project, gen)
                self.assertEqual(result["result"], "observed")
                self.assertEqual(result["states"]["opa"], expected)
                self.assertEqual(result["states"]["gateway"], "absent")
                row = next(r for r in inventory.read(project)["observations"]
                           if r["service_id"] == "opa")
                self.assertEqual(row["deployment"]["state"], expected)
                self.assertEqual(row["control_effectiveness"], "not_assessed")

            try:
                # Only these services: no gateway, registry, Keycloak, or host ports.
                command(["up", "--build", "-d", "opa", "observation-collector"], timeout=900)
                available = wait_health("available")
                check_deployment("running")
                collector_id = command(["ps", "-q", "observation-collector"])
                opa_id = command(["ps", "-q", "opa"])
                collector_info = json.loads(command(["inspect", collector_id], compose=False))[0]
                opa_info = json.loads(command(["inspect", opa_id], compose=False))[0]
                self.assertEqual(collector_info["Config"]["User"], f"{uid}:{gid}")
                self.assertTrue(collector_info["HostConfig"]["ReadonlyRootfs"])
                self.assertFalse(collector_info["HostConfig"]["Privileged"])
                self.assertIn("ALL", collector_info["HostConfig"]["CapDrop"])
                self.assertFalse(collector_info["HostConfig"]["PortBindings"])
                self.assertFalse(opa_info["HostConfig"]["PortBindings"])
                self.assertEqual(len(collector_info["Mounts"]), 1)
                mount = collector_info["Mounts"][0]
                self.assertEqual((mount["Type"], mount["Destination"], mount["RW"]),
                                 ("bind", "/observations", True))
                networks = collector_info["NetworkSettings"]["Networks"]
                self.assertEqual(len(networks), 1)
                network = json.loads(command(["network", "inspect", next(iter(networks))],
                                             compose=False))[0]
                self.assertTrue(network["Internal"])
                self.assertEqual(set(network["Containers"]), {collector_info["Id"], opa_info["Id"]})
                command(["stop", "opa"])
                check_deployment("stopped")
                unavailable = wait_health("unavailable", available)
                command(["start", "opa"])
                recovered = wait_health("available", unavailable)
                check_deployment("running")
                command(["stop", "observation-collector"])
                reader.refresh()
                stopped_sequence = reader.previous.sequence
                self.assertGreaterEqual(stopped_sequence, recovered)
                # Recreate the stopped collector only with explicit resume intent.
                env["EAS_OBSERVATION_MODE"] = "resume"
                command(["up", "-d", "--no-deps", "--force-recreate", "observation-collector"])
                self.assertGreater(wait_health("available", stopped_sequence), stopped_sequence)
            finally:
                command(["down", "--volumes", "--remove-orphans"], timeout=180)
                for args in (["ps", "-aq"], ["network", "ls", "-q"], ["volume", "ls", "-q"]):
                    remaining = command(args + ["--filter", f"label=com.docker.compose.project={project}"],
                                        compose=False)
                    self.assertEqual(remaining, "", "Disposable project resources remain")


if __name__ == "__main__":
    unittest.main()
