"""Explicit D01-dependent SPIRE observation acceptance in a disposable project."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest
import uuid

from dashboard.backend.observation_collector import identity_registration
from dashboard.backend.service_observation import ObservationReader

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(os.getenv("EAS_RUN_SPIRE_OBSERVATION_INTEGRATION") == "1",
                     "opt in after D01 on a dedicated Docker host")
class SpireObservationDockerTests(unittest.TestCase):
    def test_disposable_identity_readiness(self):
        self.assertIsNotNone(shutil.which("docker"), "Docker CLI required")
        uid = os.environ.get("EAS_OBSERVATION_UID", str(os.getuid() if hasattr(os, "getuid") else 65532))
        gid = os.environ.get("EAS_OBSERVATION_GID", str(os.getgid() if hasattr(os, "getgid") else 65532))
        self.assertTrue(uid.isdecimal() and int(uid) > 0 and gid.isdecimal() and int(gid) > 0,
                        "Use a non-root output owner and group")
        project = "h023-"+uuid.uuid4().hex
        gen = uuid.uuid4().hex
        with tempfile.TemporaryDirectory(prefix="h023-observation-") as temp:
            directory = Path(temp).resolve()
            env = dict(os.environ, EAS_OBSERVATION_UID=uid, EAS_OBSERVATION_GID=gid,
                       EAS_OBSERVATION_SCOPE=project, EAS_OBSERVATION_GENERATION=gen,
                       EAS_OBSERVATION_DIR=str(directory), EAS_OBSERVATION_MODE="new")
            prefix = ["docker", "compose", "-p", project]
            for filename in ("compose.yaml", "compose.identity.yaml", "compose.observation.yaml",
                             "compose.observation.identity.yaml"):
                prefix += ["-f", str(ROOT/filename)]

            def command(args, *, compose=True, timeout=120):
                result = subprocess.run((prefix if compose else ["docker"])+args, cwd=ROOT,
                                        env=env, capture_output=True, text=True, timeout=timeout)
                self.assertEqual(result.returncode, 0, f"Docker operation failed: {args[0]}")
                return result.stdout.strip()

            command(["info", "--format", "{{.ServerVersion}}"], compose=False)
            command(["version"])
            config = json.loads(command(["config", "--format", "json"]))
            self.assertEqual(set(config["services"]["observation-collector"]["networks"]),
                             {"observation", "identity-observation"})
            self.assertEqual(config["services"]["spire-bootstrap"]["network_mode"], "none")
            reader = ObservationReader(directory, identity_registration(project, gen))

            def wait_states(expected, after=0):
                deadline = time.monotonic()+150
                while time.monotonic() < deadline:
                    reader.refresh()
                    rows = {row["service_id"]: row for row in reader.observations()}
                    if (reader.previous and reader.previous.sequence > after
                        and all(rows[key]["health"]["state"] == state for key, state in expected.items())):
                        for key in expected:
                            self.assertEqual(rows[key]["deployment"]["state"], "unknown")
                            self.assertEqual(rows[key]["control_effectiveness"], "not_assessed")
                        return reader.previous.sequence
                    time.sleep(0.5)
                self.fail("No newer snapshot matching required independent states")

            def inspect(service):
                container = command(["ps", "-q", service])
                return json.loads(command(["inspect", container], compose=False))[0]

            try:
                # Agent has not started; never start the base services with host ports.
                command(["up", "--build", "-d", "opa", "spire-server", "observation-collector"], timeout=900)
                before = wait_states({"opa":"available", "spire-server":"available", "spire-agent":"unavailable"})
                command(["up", "--build", "-d", "spire-agent"], timeout=900)
                enrolled = wait_states({"opa":"available", "spire-server":"available", "spire-agent":"available"}, before)
                collector = inspect("observation-collector")
                server = inspect("spire-server")
                agent = inspect("spire-agent")
                for info in (collector, server, agent):
                    self.assertFalse(info["HostConfig"]["PortBindings"])
                self.assertEqual(len(collector["Mounts"]), 1)
                self.assertEqual(collector["Mounts"][0]["Destination"], "/observations")
                self.assertTrue(collector["HostConfig"]["ReadonlyRootfs"])
                self.assertFalse(collector["HostConfig"]["Privileged"])
                self.assertIn("ALL", collector["HostConfig"]["CapDrop"])
                networks = collector["NetworkSettings"]["Networks"]
                self.assertEqual(set(networks), {project+"_observation", project+"_identity-observation"})
                identity_net = json.loads(command(["network", "inspect", project+"_identity-observation"],
                                                  compose=False))[0]
                self.assertTrue(identity_net["Internal"])
                self.assertEqual(set(identity_net["Containers"]), {collector["Id"], server["Id"], agent["Id"]})
                # Stop only the server: agent readiness may remain available due to
                # SPIRE's cached/local check. Do not equate it to dependency health.
                command(["stop", "spire-server"])
                down = wait_states({"opa":"available", "spire-server":"unavailable"}, enrolled)
                command(["start", "spire-server"])
                recovered = wait_states({"spire-server":"available", "spire-agent":"available"}, down)
                command(["stop", "spire-agent"])
                agent_down = wait_states({"spire-server":"available", "spire-agent":"unavailable"}, recovered)
                command(["start", "spire-agent"])
                wait_states({"spire-server":"available", "spire-agent":"available"}, agent_down)
            finally:
                command(["down", "--volumes", "--remove-orphans"], timeout=180)
                for args in (["ps", "-aq"], ["network", "ls", "-q"], ["volume", "ls", "-q"]):
                    self.assertEqual(command(args+["--filter", f"label=com.docker.compose.project={project}"],
                                             compose=False), "", "Disposable project resources remain")


if __name__ == "__main__":
    unittest.main()
