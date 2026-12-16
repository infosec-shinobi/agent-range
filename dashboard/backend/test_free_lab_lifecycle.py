import json
from pathlib import Path
import socket
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from dashboard.backend import free_lab_lifecycle as lifecycle, runs
from dashboard.backend.free_lab import PlanRequest, read_catalog, resolve_plan
from dashboard.backend.free_lab_engine import (
    Engine, Inventory, ISOLATED_BRIDGE, configuration_digest, write_configuration,
)
from dashboard.backend.main import app

BASE = "/api/v1/free-lab"
ORIGIN = "http://127.0.0.1:8090"
MANAGE = {"Origin": ORIGIN, "X-EAS-Action": "manage-free-lab"}
PREVIEW = {"Origin": ORIGIN, "X-EAS-Action": "preview-free-lab"}
CORE = {"catalog_version": "1.1.0", "service_ids": ["gateway"], "publish_endpoint_ids": ["gateway-tool-api"]}


class FixtureEngine:
    identity = runs.DockerEngine(context="local", server_id="fixture-engine")

    def __init__(self):
        self.projects = {}
        self.actions = []
        self.marker = None
        self.fail = None
        self.fail_verification = False

    def check_requirements(self, plan):
        pass

    def inventory(self, project, labels, plan):
        assert project == "eas-free-" + labels["io.agentrange.environment"]
        if self.fail_verification and project in self.projects:
            raise ValueError("Temporary inventory failure")
        return self.projects.get(project, Inventory("absent", {}))

    def compose(self, project, directory, action, config_digest):
        assert configuration_digest(directory) == config_digest
        if action == "check":
            return
        assert json.loads(self.marker.read_text())["operation"] == "free-lab"
        self.actions.append((project, action))
        if action == self.fail:
            raise subprocess.TimeoutExpired("compose", 600)
        resources = self.projects.get(project, Inventory("absent", {"volume/fixture": "original"})).resources
        self.projects[project] = Inventory("stopped" if action == "stop" else "running", resources)


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.data = Path(temporary.name) / "data"
        self.store = lifecycle.Store(self.data)
        self.manager = runs.Manager(self.data)
        self.engine = FixtureEngine()
        self.engine.marker = self.manager.marker
        for context in (patch.object(lifecycle, "store", self.store),
                        patch.object(runs, "manager", self.manager),
                        patch.object(lifecycle, "Engine", return_value=self.engine)):
            context.start()
            self.addCleanup(context.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def preview(self):
        response = self.client.post(BASE + "/preview", json=CORE, headers=PREVIEW)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def create(self, plan=None):
        plan = self.preview() if plan is None else plan
        payload = {**CORE, "request_id": uuid4().hex, "plan_digest": plan["plan_digest"]}
        response = self.client.post(BASE + "/environments", json=payload, headers=MANAGE)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.client.post(BASE + "/environments", json=payload, headers=MANAGE).json(),
                         response.json())
        return response.json()

    def action(self, environment, action, request_id=None):
        return self.client.post(f'{BASE}/environments/{environment["id"]}/{action}', headers=MANAGE,
                                json={"expected_revision": environment["revision"],
                                      "request_id": request_id or uuid4().hex})

    def test_apply_stop_resume_survives_store_restart(self):
        first = self.create()
        self.assertEqual(self.engine.actions, [])
        initial_port = first["plan"]["bindings"][0]["host_port"]
        op = uuid4().hex
        applied = self.action(first, "apply", op)
        self.assertEqual(applied.status_code, 200, applied.text)
        self.assertEqual(self.action(first, "apply", op).json(), applied.json())
        active = applied.json()
        stopped = self.action(active, "stop")
        self.assertEqual(stopped.status_code, 200, stopped.text)
        self.assertNotEqual(self.preview()["bindings"][0]["host_port"], initial_port)
        with patch.object(lifecycle, "store", lifecycle.Store(self.data)):
            response = self.client.get(f'{BASE}/environments/{first["id"]}')
            self.assertEqual(response.json()["observed_state"], "stopped")
            resumed = self.action(stopped.json(), "resume")
        self.assertEqual(resumed.status_code, 200, resumed.text)
        self.assertEqual(resumed.json()["generation"], active["generation"])
        self.assertEqual(resumed.json()["plan"], active["plan"])
        self.assertEqual([action for _, action in self.engine.actions], ["apply", "stop", "resume"])
        self.assertFalse(self.manager.marker.exists())

    def test_refuses_foreign_ownership_and_changed_engine(self):
        environment = self.create()
        self.engine.projects[environment["project"]] = Inventory("running", {"container/foreign": "foreign"})
        self.assertEqual(self.action(environment, "apply").status_code, 409)
        self.engine.projects.clear()
        applied = self.action(environment, "apply").json()
        self.engine.identity = runs.DockerEngine(context="other", server_id="other-engine")
        self.assertEqual(self.action(applied, "stop").status_code, 409)
        self.assertEqual([action for _, action in self.engine.actions], ["apply"])
        self.assertFalse(self.manager.marker.exists())

    def test_port_conflict_and_autopilot_marker(self):
        environment = self.create()
        binding = environment["plan"]["bindings"][0]
        with socket.socket() as listener:
            listener.bind((binding["host_address"], binding["host_port"]))
            self.assertEqual(self.action(environment, "apply").json()["detail"]["code"], "port_conflict")
        self.manager._claim_marker({"run_id": "a" * 32, "project": "eas-a04-" + "a" * 32})
        self.assertEqual(self.action(environment, "apply").status_code, 409)
        self.assertEqual(self.engine.actions, [])
        self.assertEqual(json.loads(self.manager.marker.read_text())["run_id"], "a" * 32)

    def test_uncertain_mutation_retains_marker_and_status(self):
        environment = self.create()
        self.engine.fail = "apply"
        request_id = uuid4().hex
        response = self.action(environment, "apply", request_id)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.action(environment, "apply", request_id).status_code, 409)
        self.assertEqual(json.loads(self.manager.marker.read_text())["request_id"], request_id)
        view = self.client.get(f'{BASE}/environments/{environment["id"]}').json()
        self.assertTrue(view["recovery_required"])
        self.assertFalse(view["can_reconcile"])
        self.assertEqual(self.action(environment, "reconcile", request_id).status_code, 409)
        self.assertEqual(view["pending_operation_id"], request_id)
        self.assertEqual(view["observed_state"], "absent")

    def test_reconcile_rechecks_inventory_without_repeating_compose(self):
        environment = self.create()
        request_id = uuid4().hex
        self.engine.fail_verification = True
        self.assertEqual(self.action(environment, "apply", request_id).status_code, 503)
        view = self.client.get(f'{BASE}/environments/{environment["id"]}').json()
        self.assertTrue(view["can_reconcile"])
        self.engine.fail_verification = False
        with patch.object(lifecycle, "store", lifecycle.Store(self.data)):
            recovered = self.action(environment, "reconcile", request_id)
        self.assertEqual(recovered.status_code, 200, recovered.text)
        self.assertEqual(recovered.json()["last_verified_state"], "running")
        self.assertEqual(self.action(environment, "apply", request_id).json(), recovered.json())
        self.assertEqual([action for _, action in self.engine.actions], ["apply"])
        self.assertFalse(self.manager.marker.exists())

    def test_stale_preview_revision_and_foreign_origin(self):
        preview = self.preview()
        environment = self.create(preview)
        stale = self.client.post(BASE + "/environments", headers=MANAGE,
                                 json={**CORE, "request_id": uuid4().hex, "plan_digest": preview["plan_digest"]})
        self.assertEqual(stale.json()["detail"]["code"], "preview_changed")
        self.assertEqual(self.action({**environment, "revision": 2}, "apply").status_code, 409)
        foreign = self.client.post(BASE + "/environments", headers={**MANAGE, "Origin": "https://foreign.example"},
                                   json={**CORE, "request_id": uuid4().hex, "plan_digest": preview["plan_digest"]})
        self.assertEqual(foreign.status_code, 403)
        self.assertEqual(self.engine.actions, [])


class EngineTests(unittest.TestCase):
    def test_compose_keeps_host_plugin_paths_and_ignores_ambient_compose_settings(self):
        host_environments = {
            "Windows": {
                "Path": r"C:\Program Files\Docker\Docker\resources\bin",
                "ProgramFiles": r"C:\Program Files",
                "PROGRAMDATA": r"C:\ProgramData",
                "USERPROFILE": r"C:\Users\tester",
            },
            "Unix": {
                "PATH": "/usr/local/bin:/usr/bin",
                "HOME": "/home/tester",
                "DOCKER_CONFIG": "/home/tester/.docker",
                "XDG_RUNTIME_DIR": "/run/user/1000",
            },
        }
        identity = runs.DockerEngine(context="local", server_id="fixture-engine")
        for platform, host in host_environments.items():
            with self.subTest(platform=platform):
                inspected = {
                    **host, "DOCKER_CONTEXT": "local", "COMPOSE_FILE": "other.yml",
                    "COMPOSE_PROJECT_NAME": "other", "COMPOSE_DISABLE_ENV_FILE": "0",
                    "UNRELATED_SECRET": "omitted",
                }
                with (patch("dashboard.backend.free_lab_engine.local_environment", return_value=inspected),
                      patch("dashboard.backend.free_lab_engine.docker_engine", return_value=identity) as verify,
                      patch("dashboard.backend.free_lab_engine.subprocess.run") as run):
                    Engine()._run("compose", "version")
                expected = {**host, "DOCKER_CONTEXT": "local", "COMPOSE_DISABLE_ENV_FILE": "1"}
                verify.assert_called_once_with(expected)
                self.assertEqual(run.call_args.args[0], ["docker", "--context", "local", "compose", "version"])
                self.assertEqual(run.call_args.kwargs["env"], expected)


class ExperimentConfigurationTests(unittest.TestCase):
    @staticmethod
    def plan():
        catalog = read_catalog()
        selection = PlanRequest(catalog_version=catalog.catalog_version, service_ids=["experiment", "registry"])
        return resolve_plan(catalog, selection, available=lambda _: True)

    def test_experiment_and_relay_use_separate_networks_and_no_host_resources(self):
        plan = self.plan()
        labels = {"io.agentrange.owner": "owner", "io.agentrange.environment": "fixture"}
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            digest = write_configuration(directory, plan, labels)
            self.assertEqual(digest, configuration_digest(directory))
            compose = json.loads((directory / "compose.json").read_bytes())
        services = compose["services"]
        experiment = services["experiment"]
        access = services["experiment-access"]
        self.assertEqual(experiment["networks"], ["experiment"])
        self.assertEqual(access["networks"], ["control", "experiment"])
        self.assertEqual(services["registry"]["networks"], ["control"])
        self.assertEqual(access["sysctls"], {"net.ipv4.ip_forward": "0"})
        self.assertEqual(access["environment"], {"ENABLED_SERVICES": "registry"})
        self.assertEqual(experiment["volumes"], ["experiment-workspace:/workspace"])
        self.assertEqual(compose["volumes"]["experiment-workspace"]["labels"], labels)
        self.assertEqual(compose["networks"]["experiment"], {
            "internal": True, "enable_ipv6": False, "labels": labels,
            "driver_opts": {ISOLATED_BRIDGE: "isolated"},
        })
        for service in (experiment, access):
            self.assertEqual(service["user"], "10001:10001")
            self.assertIs(service["read_only"], True)
            self.assertEqual(service["cap_drop"], ["ALL"])
            self.assertEqual(service["security_opt"], ["no-new-privileges:true"])
            self.assertEqual(service["dns"], ["127.0.0.1"])
            self.assertFalse({"ports", "privileged", "network_mode", "pid"} & service.keys())
        self.assertNotIn("volumes", access)

    def test_experiment_guard_requires_isolated_bridge_capable_engine(self):
        engine = Engine.__new__(Engine)
        plan = self.plan()
        with patch.object(engine, "_run", return_value="27.5.1"):
            with self.assertRaisesRegex(ValueError, "Docker Engine 28"):
                engine.check_requirements(plan)
        with patch.object(engine, "_run", return_value="28.0.1"):
            engine.check_requirements(plan)

    def test_inventory_rejects_changes_to_experiment_privileges_and_workspace(self):
        project = "eas-free-fixture"
        plan = self.plan()
        experiment = next(row for row in plan.services if row.id == "experiment")
        host = {
            "Privileged": False, "PidMode": "", "ReadonlyRootfs": True, "CapAdd": None, "CapDrop": ["ALL"],
            "SecurityOpt": ["no-new-privileges:true"], "PidsLimit": 64, "Dns": ["127.0.0.1"],
            "IpcMode": "private", "UTSMode": "",
        }
        container = {
            "Config": {"User": "10001:10001"}, "HostConfig": host,
            "NetworkSettings": {"Networks": {project + "_experiment": {}}},
            "Mounts": [{"Type": "volume", "Name": project + "_experiment-workspace",
                        "Destination": "/workspace", "RW": True}],
        }
        Engine._check_attachments(container, plan, experiment, project)
        for change in ({"ReadonlyRootfs": False}, {"CapAdd": ["NET_ADMIN"]}, {"Dns": ["8.8.8.8"]},
                       {"IpcMode": "host"}, {"SecurityOpt": []}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "experiment container"):
                Engine._check_attachments({**container, "HostConfig": {**host, **change}}, plan, experiment, project)
        with self.assertRaisesRegex(ValueError, "workspace mount"):
            Engine._check_attachments({**container, "Mounts": [{**container["Mounts"][0], "RW": False}]},
                                      plan, experiment, project)


class InventoryTests(unittest.TestCase):
    def test_verified_inventory_and_refusal_of_unexpected_volume_identity(self):
        catalog = read_catalog()
        selection = PlanRequest(catalog_version=catalog.catalog_version, service_ids=["registry"])
        plan = resolve_plan(catalog, selection, available=lambda _: True)
        engine = Engine.__new__(Engine)
        project = "eas-free-fixture"
        labels = {"io.agentrange.owner": "owner", "io.agentrange.environment": "fixture"}
        metadata = {**labels, "com.docker.compose.project": project}
        network_name = project + "_control"
        volume_name = project + "_registry-data"
        objects = {
            "container": {"Name": f"/{project}-registry-1", "Id": "aa", "Config": {
                "Labels": {**metadata, "com.docker.compose.service": "registry"},
            }, "State": {"Status": "running", "Running": True},
                "HostConfig": {"PortBindings": {}, "PublishAllPorts": False, "Privileged": False, "PidMode": ""},
                "NetworkSettings": {"Networks": {network_name: {}}, "Ports": {}},
                "Mounts": [{"Type": "volume", "Name": volume_name}]},
            "network": {"Name": network_name, "Id": "bb", "Labels": metadata, "Driver": "bridge",
                        "Internal": True, "Containers": {"aa": {}}},
            "volume": {"Name": volume_name, "CreatedAt": "created", "Labels": metadata},
        }

        def docker(kind, action, *args):
            if action == "inspect":
                return json.dumps([objects[kind]])
            return {"container": "aa", "network": "bb", "volume": volume_name}[kind]

        with patch.object(engine, "check_identity"), patch.object(engine, "_run", side_effect=docker):
            observed = engine.inventory(project, labels, plan)
            self.assertEqual(observed.state, "running")
            self.assertEqual(observed.resources[f"volume/{volume_name}"], "created")
            objects["network"]["Containers"]["foreign"] = {}
            with self.assertRaisesRegex(ValueError, "Unowned container"):
                engine.inventory(project, labels, plan)
            objects["network"]["Containers"].pop("foreign")
            objects["volume"]["Labels"] = {}
            with self.assertRaisesRegex(ValueError, "ownership"):
                engine.inventory(project, labels, plan)
