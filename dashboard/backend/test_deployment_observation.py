"""Trusted deployment inventory with fake bounded Docker CLI and real SQLite."""
from datetime import datetime, timedelta, timezone
import io
import json
from contextlib import redirect_stdout, closing
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
import yaml

from dashboard.backend import observation_api
from dashboard.backend.main import app
from dashboard.backend.observation_registry import Registry, RegistryError, ObservationInventory
from dashboard.backend.deployment_observation import GENERATION_LABEL, PROJECT_LABEL
from dashboard.backend.service_observation import Sample, SnapshotWriter
from tools.inspect_observation_deployment import inspect
from tools import manage_observations
from tools.validate_manifest import ROOT


class FakeEngine:
    def __init__(self):
        self.identity = SimpleNamespace(context="local-test", server_id="engine-123")
        self.raw = ""
        self.calls = []
        self.checks = 0
        self.error = None
        self.hook = None

    def check_identity(self):
        self.checks += 1

    def _run(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        if self.hook:
            self.hook()
        if self.error:
            raise self.error
        return self.raw


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.registry = Registry(Path(tmp.name).resolve()/"registry")
        self.scope = self.registry.register("demo-lab", "opa", disabled=["openbao"])
        self.gen = self.scope.registration.generation
        self.now = datetime(2026, 12, 24, tzinfo=timezone.utc)
        self.tick = 0
        self.engine = FakeEngine()
        self.inventory = ObservationInventory(self.registry, wall=lambda: self.now,
                                              monotonic=lambda: self.tick)

    def line(self, service="opa", state="running", cid="a"*64, project="demo-lab",
             generation=None, oneoff="False"):
        if generation is None:
            generation = self.gen
        return ", ".join(json.dumps(x) for x in (cid, project, service, generation, oneoff, state))

    def capture(self, raw=None):
        if raw is not None:
            self.engine.raw = raw
        self.now += timedelta(seconds=1)
        self.tick += 1
        return inspect(self.registry, "demo-lab", self.gen, engine_factory=lambda: self.engine,
                       clock=lambda: self.now)

    def observation(self, service="opa"):
        return next(row for row in self.inventory.read("demo-lab")["observations"]
                    if row["service_id"] == service)

    def test_fixed_project_query_and_explicit_anchor(self):
        self.assertEqual(self.capture("")["result"], "unbound")
        self.assertEqual(self.observation()["deployment"]["state"], "unknown")
        result = self.capture(self.line())
        self.assertEqual(result["result"], "observed")
        self.assertEqual(result["states"]["opa"], "running")
        args, kwargs = self.engine.calls[-1]
        self.assertEqual(args[:6], ("ps", "--all", "--no-trunc", "--filter",
                                    "label="+PROJECT_LABEL+"=demo-lab", "--format"))
        self.assertIn(GENERATION_LABEL, args[6])
        self.assertNotIn("Labels}}", args[6])
        self.assertEqual(kwargs, {"timeout": 10})
        self.assertEqual(self.engine.checks, 4)
        self.assertEqual(self.observation("gateway")["deployment"]["state"], "absent")
        self.assertEqual(self.observation()["health"]["state"], "unknown")

    def test_states_independent_of_intent_health_and_effectiveness(self):
        self.capture(self.line("opa", "exited")+"\n"+self.line("openbao", "running", cid="b"*64))
        writer = SnapshotWriter(self.registry.directory_for(self.scope), self.scope.registration,
                                resume=False, now=self.now)
        writer.publish([Sample("opa", self.now, "available", "expected_response", 1, 200)], self.now)
        row = self.observation()
        self.assertEqual(row["deployment"]["state"], "stopped")
        self.assertEqual(row["health"]["state"], "available")
        self.assertEqual(row["control_effectiveness"], "not_assessed")
        row = self.observation("openbao")
        self.assertEqual(row["intent"], "disabled")
        self.assertEqual(row["deployment"]["state"], "running")
        self.assertEqual(row["health"]["state"], "disabled")

    def test_pause_restart_removing_unknown(self):
        for state in ("paused", "restarting", "removing"):
            self.assertEqual(self.capture(self.line(state=state))["states"]["opa"], "unknown")

    def test_bound_empty_and_same_container_restart(self):
        self.capture(self.line())
        self.assertEqual(self.capture(self.line(state="exited"))["states"]["opa"], "stopped")
        self.assertEqual(self.capture("")["states"]["opa"], "absent")
        self.assertEqual(self.capture(self.line())["states"]["opa"], "running")

    def test_new_container_requires_rotation_even_after_absence(self):
        self.capture(self.line())
        self.capture("")
        result = self.capture(self.line(cid="c"*64))
        self.assertEqual(result["result"], "identity_conflict")
        self.assertEqual(self.observation()["deployment"]["state"], "unknown")
        self.assertEqual(self.capture(self.line())["result"], "observed")

    def test_auxiliary_recreation_not_a_service_identity(self):
        self.capture(self.line()+"\n"+self.line("observation-collector", cid="b"*64))
        self.assertEqual(self.capture(self.line()+"\n"+self.line("observation-collector", cid="c"*64))
                         ["result"], "observed")

    def test_different_daemon_never_claims_absence(self):
        self.capture(self.line())
        self.engine.identity.server_id = "different-daemon"
        calls = len(self.engine.calls)
        self.assertEqual(self.capture("")["result"], "identity_conflict")
        self.assertEqual(len(self.engine.calls), calls)
        self.assertEqual(self.observation()["deployment"]["reason"], "identity_conflict")
        self.engine.identity.server_id = "engine-123"
        self.assertEqual(self.capture("")["states"]["opa"], "absent")

    def test_malformed_foreign_or_ambiguous_batch_fails_closed(self):
        for raw in (self.line(project="other"), self.line(generation="f"*32),
                    self.line(generation=""), self.line(oneoff="True"),
                    self.line(service="unknown"), self.line(state="bogus"), "not json",
                    self.line()+"\n"+self.line(cid="b"*64), "x"*262145,
                    "\n".join([self.line()]*33)):
            self.assertEqual(self.capture(raw)["result"], "identity_conflict")
            self.assertEqual(self.observation()["deployment"]["state"], "unknown")
        self.assertEqual(self.capture(self.line())["result"], "observed")

    def test_failure_invalidates_previous_without_identity_loss(self):
        self.capture(self.line())
        for error in (FileNotFoundError(), subprocess.TimeoutExpired("docker", 10)):
            self.engine.error = error
            self.assertEqual(self.capture()["result"], "inspection_unavailable")
            self.assertEqual(self.observation()["deployment"]["state"], "unknown")
        self.engine.error = None
        self.assertEqual(self.capture(self.line(cid="b"*64))["result"], "identity_conflict")

    def test_independent_expiry_and_clock_rollback(self):
        self.capture(self.line())
        self.assertEqual(self.observation()["deployment"]["freshness"], "fresh")
        self.tick += 31
        self.assertEqual(self.observation()["deployment"]["freshness"], "stale")
        self.now -= timedelta(seconds=2)
        self.assertEqual(self.observation()["deployment"]["state"], "unknown")
        self.now += timedelta(seconds=3)
        self.capture(self.line())
        self.assertEqual(self.observation()["deployment"]["state"], "running")

    def test_rotation_removes_deployment_and_blocks_inflight_capture(self):
        self.capture(self.line())
        def rotate():
            self.registry.register("demo-lab", "opa", previous=self.gen)
        self.engine.hook = rotate
        with self.assertRaisesRegex(RegistryError, "generation_conflict"):
            self.capture()
        self.assertEqual(self.observation()["deployment"]["state"], "unknown")
        self.assertEqual(self.observation()["deployment"]["reason"], "no_inventory")
        with self.assertRaisesRegex(RegistryError, "generation_conflict"):
            self.capture()

    def test_optimistic_concurrent_capture(self):
        self.capture(self.line())
        previous = self.registry.deployment(self.scope)
        self.capture(self.line(state="exited"))
        with self.assertRaisesRegex(RegistryError, "inventory_conflict"):
            self.registry.publish_deployment(self.scope, previous, previous)

    def test_read_only_migration_corruption_and_normalized_api(self):
        with closing(sqlite3.connect(self.registry.path)) as db, db:
            db.execute("DROP TABLE deployments")
        self.assertIsNone(self.registry.deployment(self.scope))
        self.capture(self.line())
        with patch.object(observation_api, "get_inventory", return_value=self.inventory):
            with TestClient(app, base_url="http://localhost") as client:
                response = client.get("/api/v1/service-observations/demo-lab")
                self.assertEqual(response.status_code, 200)
                self.assertNotIn("engine-123", response.text)
                self.assertNotIn("a"*64, response.text)
                self.assertNotIn(str(self.registry.path), response.text)
                self.assertIn("trusted_docker_inventory", response.text)
        with closing(sqlite3.connect(self.registry.path)) as db, db:
            db.execute("UPDATE deployments SET body='{}'")
        with self.assertRaisesRegex(RegistryError, "registry_unavailable"):
            self.observation()

    def test_cli_no_default_docker_and_explicit_inspect(self):
        with patch("tools.inspect_observation_deployment.inspect",
                   return_value={"result": "observed"}) as action, redirect_stdout(io.StringIO()):
            self.assertEqual(manage_observations.main(["list"], self.registry), 0)
            action.assert_not_called()
            self.assertEqual(manage_observations.main(
                ["inspect", "demo-lab", "--expected-generation", self.gen], self.registry), 0)
            action.assert_called_once_with(self.registry, "demo-lab", self.gen)

    def test_labels_opt_in_and_scope_preserved(self):
        for name in ("compose.observation.yaml", "compose.observation.identity.yaml",
                     "compose.observation.secrets.yaml"):
            services = yaml.safe_load((ROOT/name).read_text(encoding="utf-8"))["services"]
            for service, obj in services.items():
                if service != "observation-collector" or name == "compose.observation.yaml":
                    self.assertEqual(obj["labels"][GENERATION_LABEL],
                                     "${EAS_OBSERVATION_GENERATION:?set generation}")
        for name in ("compose.yaml", "compose.identity.yaml", "compose.secrets.yaml"):
            self.assertNotIn(GENERATION_LABEL, (ROOT/name).read_text(encoding="utf-8"))
