"""H02.5 opt-in acceptance on a dedicated local Docker context.

Only disposable, randomly named OPA/collector projects are used. No model,
host-published ports, existing project changes, or permanent registry writes.
"""
from datetime import datetime
import json
import os
from pathlib import Path
import ipaddress
import shutil
import tempfile
import time
import unittest
import uuid

from dashboard.backend.free_lab_engine import Engine
from dashboard.backend.observation_registry import Registry, ObservationInventory, RegistryError
from dashboard.backend.service_observation import FILENAME
from tools.inspect_observation_deployment import inspect
from tools.validate_manifest import ROOT

FLAG = "EAS_RUN_OBSERVATION_ISOLATION_INTEGRATION"
SERVICES = ("opa", "observation-collector")


class DisposableProject:
    def __init__(self, test, engine, registry, scope, uid, gid):
        self.test, self.engine, self.registry = test, engine, registry
        self.project = scope.registration.scope_id
        self.uid, self.gid = uid, gid
        self.configure(scope)

    def configure(self, scope):
        self.test.assertEqual(scope.registration.scope_id, self.project)
        self.scope = scope
        self.directory = self.registry.directory_for(scope)
        self.env = dict(EAS_OBSERVATION_SCOPE=self.project,
                        EAS_OBSERVATION_GENERATION=scope.registration.generation,
                        EAS_OBSERVATION_DIR=str(self.directory), EAS_OBSERVATION_MODE="new",
                        EAS_OBSERVATION_UID=self.uid, EAS_OBSERVATION_GID=self.gid)

    def command(self, *args, compose=True, timeout=30, capture=True):
        self.engine.check_identity()
        prefix = ("compose", "-p", self.project, "-f", str(ROOT/"compose.yaml"),
                  "-f", str(ROOT/"compose.observation.yaml")) if compose else ()
        old = self.engine.env
        self.engine.env = dict(old, **self.env)
        try:
            return self.engine._run(*prefix, *args, timeout=timeout, capture=capture).strip()
        finally:
            self.engine.env = old

    def assert_empty(self):
        for args in (("ps", "-aq"), ("network", "ls", "-q"), ("volume", "ls", "-q")):
            self.test.assertEqual(self.command(*args, "--filter",
                "label=com.docker.compose.project="+self.project, compose=False), "",
                "Disposable project collision or incomplete cleanup")

    def down(self):
        self.command("down", "--volumes", "--remove-orphans", timeout=180, capture=False)
        self.assert_empty()

    def start(self):
        self.command("up", "--build", "-d", *SERVICES, timeout=900, capture=False)

    def container(self, service):
        container_id = self.command("ps", "-q", service)
        self.test.assertRegex(container_id, r"^[a-f0-9]{12,64}$")
        rows = json.loads(self.command("inspect", container_id, compose=False))
        self.test.assertEqual(len(rows), 1)
        info = rows[0]
        labels = info["Config"]["Labels"]
        self.test.assertEqual(labels["com.docker.compose.project"], self.project)
        self.test.assertEqual(labels["com.docker.compose.service"], service)
        self.test.assertEqual(labels["io.agentrange.observation.generation"],
                              self.scope.registration.generation)
        return info

    def assert_cross_network_denied(self, other):
        # The target is exclusively the other disposable project's actual
        # OPA address on its verified observation network.
        own = self.container("observation-collector")
        target = other.container("opa")["NetworkSettings"]["Networks"][other.project+"_observation"]["IPAddress"]
        address = ipaddress.ip_address(target)
        self.test.assertTrue(not address.is_loopback and not address.is_unspecified)
        code = ("import socket,sys\n"
                "try:\n"
                "    with socket.create_connection((sys.argv[1],8181),timeout=2): print('reachable')\n"
                "except OSError: print('blocked')\n")
        self.test.assertEqual(self.command("exec",own["Id"],"python","-c",code,str(address),
                                           compose=False,timeout=10), "blocked")

    def boundaries(self):
        collector, opa = (self.container(service) for service in reversed(SERVICES))
        for info in (collector, opa):
            self.test.assertFalse(info["HostConfig"]["PortBindings"])
            self.test.assertRegex(info["Image"], r"^sha256:[a-f0-9]{64}$")
        config = collector["HostConfig"]
        self.test.assertTrue(config["ReadonlyRootfs"])
        self.test.assertFalse(config["Privileged"])
        self.test.assertIn("ALL", config["CapDrop"])
        self.test.assertIn("no-new-privileges:true", config["SecurityOpt"])
        self.test.assertEqual(collector["Config"]["User"], f"{self.uid}:{self.gid}")
        self.test.assertEqual(len(collector["Mounts"]), 1)
        mount = collector["Mounts"][0]
        self.test.assertEqual((mount["Type"], mount["Destination"], mount["RW"]),
                              ("bind", "/observations", True))
        networks = collector["NetworkSettings"]["Networks"]
        self.test.assertEqual(set(networks), {self.project+"_observation"})
        net = json.loads(self.command("network", "inspect", self.project+"_observation",
                                     compose=False))[0]
        self.test.assertTrue(net["Internal"])
        self.test.assertEqual(set(net["Containers"]), {collector["Id"], opa["Id"]})
        # The only observed file is the snapshot read by its registered host directory.
        return net["Id"], mount["Source"], collector["Image"], opa["Image"]


@unittest.skipUnless(os.getenv(FLAG) == "1", "explicit two-project local Docker qualification")
class ObservationIsolationDockerTests(unittest.TestCase):
    def test_two_project_isolation_expiry_recreation_and_revocation(self):
        self.assertIsNotNone(shutil.which("docker"), "Docker CLI required")
        uid = os.environ.get("EAS_OBSERVATION_UID", str(os.getuid() if hasattr(os, "getuid") else 65532))
        gid = os.environ.get("EAS_OBSERVATION_GID", str(os.getgid() if hasattr(os, "getgid") else 65532))
        self.assertTrue(uid.isdecimal() and int(uid)>0 and gid.isdecimal() and int(gid)>0,
                        "Use a qualified non-root output owner and group")
        engine = Engine()  # existing local-only context pin and daemon identity check
        version = engine._run("info", "--format", "{{.ServerVersion}}").strip()
        self.assertRegex(version, r"^[A-Za-z0-9.+_-]{1,64}$")
        print("H02.5 Docker Engine:", version)
        temp = tempfile.TemporaryDirectory(prefix="h025-isolation-")
        self.addCleanup(temp.cleanup)
        registry = Registry(Path(temp.name).resolve()/"registry")
        inventory = ObservationInventory(registry)
        projects = []
        for _ in range(2):
            scope = registry.register("h025-"+uuid.uuid4().hex, "opa",
                                      enabled=["gateway"], disabled=["openbao"])
            project = DisposableProject(self, engine, registry, scope, uid, gid)
            project.assert_empty()  # never adopt a pre-existing project
            self.addCleanup(project.down)
            projects.append(project)
        a, b = projects

        def row(project, service="opa"):
            result = inventory.read(project.project)
            self.assertEqual(result["scope"]["generation"], project.scope.registration.generation)
            record = next(r for r in result["observations"] if r["service_id"] == service)
            self.assertEqual(record["control_effectiveness"], "not_assessed")
            return record

        def wait_health(project, state, after=None):
            limit = time.monotonic()+75
            while time.monotonic()<limit:
                health = row(project)["health"]
                if health["state"]==state and (after is None or datetime.fromisoformat(health["checked_at"])>datetime.fromisoformat(after)):
                    return health["checked_at"]
                time.sleep(.5)
            self.fail("Required scoped health transition not observed")

        def deploy(project, expected):
            result = inspect(registry, project.project, project.scope.registration.generation,
                             engine_factory=lambda:engine)
            self.assertEqual(result["result"], "observed")
            self.assertEqual(result["states"]["opa"], expected)
            self.assertEqual(result["states"]["gateway"], "absent")
            self.assertEqual(row(project)["deployment"]["state"], expected)

        for p in projects:
            self.assertEqual(row(p)["health"]["state"], "unknown")
            self.assertEqual(row(p)["deployment"]["state"], "unknown")
            self.assertEqual(row(p,"gateway")["coverage"], "pending")
            self.assertEqual(row(p,"openbao")["health"]["state"], "disabled")
            p.start()
        for p in projects:
            wait_health(p,"available")
            deploy(p,"running")
        # Exact mount and network membership must differ even with identical service names.
        a_net,a_mount,a_collector,a_opa = a.boundaries()
        b_net,b_mount,b_collector,b_opa = b.boundaries()
        self.assertNotEqual(a_net,b_net)
        self.assertNotEqual(a_mount,b_mount)
        a.assert_cross_network_denied(b)
        b.assert_cross_network_denied(a)
        print("H02.5 observed image IDs:", a_collector,a_opa,b_collector,b_opa)
        a_initial = row(a)["health"]["checked_at"]
        b_initial = row(b)["health"]["checked_at"]
        a.command("stop","opa",capture=False)
        deploy(a,"stopped")
        a_down = wait_health(a,"unavailable",a_initial)
        wait_health(b,"available",b_initial)
        deploy(b,"running")
        a.command("start","opa",capture=False)
        wait_health(a,"available",a_down)
        deploy(a,"running")
        a.command("stop","observation-collector",capture=False)
        stopped = row(a)["health"]["checked_at"]
        wait_health(a,"stale")
        limit = time.monotonic()+45
        while row(a)["deployment"]["freshness"]!="stale" and time.monotonic()<limit:
            time.sleep(.5)
        self.assertEqual(row(a)["deployment"]["freshness"],"stale")
        self.assertEqual(row(a)["deployment"]["state"],"unknown")
        wait_health(b,"available")
        deploy(b,"running")

        # The stopped writer permits controlled replay of the other scope's real sample.
        target = a.directory/FILENAME
        saved = target.read_bytes()
        target.write_bytes((b.directory/FILENAME).read_bytes())
        self.assertEqual(inventory.read(a.project)["ingestion"],"rejected")
        self.assertEqual(row(a)["health"]["state"],"stale")
        target.write_bytes(saved)
        self.assertEqual(row(a)["health"]["state"],"stale")
        a.env["EAS_OBSERVATION_MODE"]="resume"
        a.command("up","-d","--no-deps","--force-recreate","observation-collector",timeout=180,capture=False)
        wait_health(a,"available",stopped)
        deploy(a,"running")

        # Deliberately replace only the isolated test service under its old generation.
        a.command("up","-d","--no-deps","--force-recreate","opa",timeout=180,capture=False)
        conflict = inspect(registry,a.project,a.scope.registration.generation,engine_factory=lambda:engine)
        self.assertEqual(conflict["result"],"identity_conflict")
        self.assertEqual(row(a)["deployment"]["state"],"unknown")
        deploy(b,"running")

        old_scope = a.scope
        a.down()
        new_scope = registry.register(a.project,"opa",enabled=["gateway"],disabled=["openbao"],
                                      previous=old_scope.registration.generation)
        a.configure(new_scope)
        self.assertEqual(row(a)["deployment"]["state"],"unknown")
        self.assertEqual(row(a)["health"]["state"],"unknown")
        new_target = a.directory/FILENAME
        new_target.write_bytes(saved)
        self.assertEqual(inventory.read(a.project)["ingestion"],"rejected")
        self.assertEqual(row(a)["health"]["state"],"unknown")
        new_target.unlink()
        a.assert_empty()
        a.start()
        wait_health(a,"available")
        deploy(a,"running")
        a.down()
        registry.revoke(a.project,new_scope.registration.generation)
        with self.assertRaisesRegex(RegistryError,"scope_unknown"):
            inventory.read(a.project)
        wait_health(b,"available")
        deploy(b,"running")
