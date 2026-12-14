import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import sqlite3
import tempfile
from threading import Event
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from agent_range_gateway import enforce_record
from dashboard.backend.main import app
from dashboard.backend.sandbox import ConfigurationStore
from dashboard.backend.sandbox_gateway import exercise
from tools.validate_manifest import load_manifest, ROOT

CONFIG = "/api/v1/sandbox/config"
EXPERIMENTS = "/api/v1/sandbox/experiments"
ORIGIN = "http://127.0.0.1:5173"
UPDATE_HEADERS = {"Origin": ORIGIN, "X-EAS-Action": "configure-sandbox"}
EXPERIMENT_HEADERS = {"Origin": ORIGIN, "X-EAS-Action": "run-sandbox"}
RESET_HEADERS = {"Origin": ORIGIN, "X-EAS-Action": "reset-sandbox"}
DEFAULTS = {"opa_dependency_fault": "off", "policy_comparison": "off"}
BOTH_ON = {"opa_dependency_fault": "on", "policy_comparison": "on"}
COMPARE_ON = {**DEFAULTS, "policy_comparison": "on"}


class SandboxTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name) / "data"
        self.store = ConfigurationStore(self.data)
        store_patch = patch("dashboard.backend.sandbox.store", self.store)
        store_patch.start()
        self.addCleanup(store_patch.stop)
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.client = stack.enter_context(TestClient(app))

    def update(self, revision, settings=BOTH_ON):
        return self.client.put(CONFIG, headers=UPDATE_HEADERS,
                               json={"expected_revision": revision, "settings": settings})

    def reset(self, revision):
        return self.client.post(CONFIG + "/reset", headers=RESET_HEADERS,
                                json={"expected_revision": revision})

    def configuration(self):
        response = self.client.get(CONFIG)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    def test_defaults_and_restart(self):
        self.assertEqual(self.configuration(), {
            "environment_id": "lab-01-sandbox",
            "configuration_status": "verified",
            "runtime_status": "fixture_ready",
            "revision": 0,
            "settings": DEFAULTS,
        })
        response = self.update(0)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json()["settings"], BOTH_ON)
        self.assertEqual(response.json()["revision"], 1)
        with patch("dashboard.backend.sandbox.store", ConfigurationStore(self.data)):
            self.assertEqual(self.configuration(), response.json())

    def test_revision_conflict_returns_latest_configuration(self):
        latest = self.update(0).json()
        for response in (self.update(0, DEFAULTS), self.reset(0)):
            with self.subTest(method=response.request.method):
                self.assertEqual(response.status_code, 409)
                self.assertEqual(response.json()["detail"]["configuration"], latest)
        self.assertEqual(self.configuration(), latest)

    def test_apply_and_reset_are_idempotent_at_verified_revision(self):
        self.assertEqual(self.reset(0).json()["revision"], 0)
        self.assertEqual(self.update(0).json()["revision"], 1)
        self.assertEqual(self.update(1).json()["revision"], 1)
        self.assertEqual(self.reset(1).json()["settings"], DEFAULTS)
        self.assertEqual(self.reset(2).json()["revision"], 2)

    def test_strict_config_and_reset_validation(self):
        for body in (
            {"expected_revision": True, "settings": DEFAULTS},
            {"expected_revision": "0", "settings": DEFAULTS},
            {"expected_revision": -1, "settings": DEFAULTS},
            {"expected_revision": 0, "settings": {"opa_dependency_fault": "on"}},
            {"expected_revision": 0, "settings": {**DEFAULTS, "opa_dependency_fault": "stop"}},
            {"expected_revision": 0, "settings": {**DEFAULTS, "policy_comparison": True}},
            {"expected_revision": 0, "settings": {**DEFAULTS, "extra": "on"}},
            {"expected_revision": 0, "settings": DEFAULTS, "environment_id": "manual"},
        ):
            with self.subTest(body=body):
                response = self.client.put(CONFIG, headers=UPDATE_HEADERS, json=body)
                self.assertEqual(response.status_code, 422)
        response = self.client.post(CONFIG + "/reset", headers=RESET_HEADERS,
                                    json={"expected_revision": 0, "extra": "on"})
        self.assertEqual(response.status_code, 422)
        self.assertFalse(self.store.directory.exists())

    def test_local_origin_content_type_and_action_are_required(self):
        payload = {"expected_revision": 0, "settings": DEFAULTS}
        for headers in ({}, {"Origin": ORIGIN}, RESET_HEADERS,
                        {**UPDATE_HEADERS, "Origin": "https://example.invalid"},
                        {**UPDATE_HEADERS, "Content-Type": "text/plain"}):
            with self.subTest(headers=headers):
                response = self.client.put(CONFIG, headers=headers, json=payload)
                self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.post(CONFIG + "/reset", headers=UPDATE_HEADERS,
                                          json={"expected_revision": 0}).status_code, 403)
        self.assertEqual(self.client.get(CONFIG, headers={"Origin": "null"}).status_code, 403)
        self.assertEqual(self.client.get(CONFIG, headers={"Host": "example.invalid"}).status_code, 400)
        self.assertFalse(self.store.directory.exists())

    def test_concurrent_write_returns_busy_and_preserves_state(self):
        baseline = self.configuration()
        with sqlite3.connect(self.store.path, timeout=0) as connection:
            self.addCleanup(connection.close)
            connection.execute("BEGIN IMMEDIATE")
            self.assertEqual(self.configuration(), baseline)
            conflict = self.update(0)
            self.assertEqual(conflict.status_code, 409)
            self.assertEqual(conflict.json()["detail"], "Sandbox configuration busy")
        self.assertEqual(self.update(0).status_code, 200)

    def test_failed_verification_rolls_back_configuration(self):
        baseline = self.configuration()
        read = self.store._read
        def fail_on_new_configuration(connection):
            current = read(connection)
            if current.revision != baseline["revision"]:
                raise ValueError("failed")
            return current

        with patch.object(self.store, "_read", side_effect=fail_on_new_configuration):
            response = self.update(0)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["configuration"]["settings"], DEFAULTS)
        self.assertEqual(self.configuration(), baseline)
        self.assertEqual(self.update(0).status_code, 200)

    def test_missing_store_preserves_last_acknowledgment_and_blocks_writes(self):
        applied = self.update(0).json()
        moved = self.store.path.with_suffix(".backup")
        self.store.path.rename(moved)
        for response in (self.client.get(CONFIG), self.update(1), self.reset(1)):
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["detail"]["configuration"],
                             {**applied, "configuration_status": "recovery_required", "runtime_status": "unavailable"})
        with patch("dashboard.backend.sandbox.store", ConfigurationStore(self.data)):
            response = self.client.get(CONFIG)
            self.assertEqual(response.status_code, 503)
            self.assertIsNone(response.json()["detail"]["configuration"]["settings"])
        self.assertFalse(self.store.path.exists())
        moved.rename(self.store.path)
        self.assertEqual(self.configuration(), applied)

    def test_mismatched_ownership_blocks_reset(self):
        self.configuration()
        with sqlite3.connect(self.store.path) as connection:
            self.addCleanup(connection.close)
            connection.execute("UPDATE configuration SET environment_id = 'manual-lab'")
        self.assertEqual(self.reset(0).status_code, 503)
        with sqlite3.connect(self.store.path) as connection:
            self.addCleanup(connection.close)
            self.assertEqual(connection.execute("SELECT environment_id FROM configuration").fetchone(),
                             ("manual-lab",))

    def test_linked_storage_is_rejected(self):
        target = self.data.parent / "other"
        target.mkdir()
        self.data.mkdir()
        try:
            self.store.directory.symlink_to(target, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"Directory symlinks unavailable: {error}")
        self.assertEqual(self.update(0).status_code, 503)
        self.assertEqual(list(target.iterdir()), [])

    def test_reset_touches_only_sandbox_configuration(self):
        evidence = self.data / "evidence"
        evidence.mkdir(parents=True)
        stored = evidence / "prior.json"
        stored.write_text("prior evidence", encoding="utf-8")
        lock = self.data / "dashboard-run.lock"
        lock.write_text("autopilot marker", encoding="utf-8")
        self.assertEqual(self.update(0).status_code, 200)
        self.assertEqual(self.reset(1).status_code, 200)
        self.assertEqual(stored.read_text(encoding="utf-8"), "prior evidence")
        self.assertEqual(lock.read_text(encoding="utf-8"), "autopilot marker")

    def experiment(self, revision, scenario="active-read"):
        return self.client.post(EXPERIMENTS, headers=EXPERIMENT_HEADERS,
                                json={"expected_revision": revision, "scenario": scenario})

    def test_gateway_baseline_and_policy_denial_match_lab_manifest(self):
        manifest = load_manifest(ROOT / "labs/01-control-plane/manifest.yaml")
        statuses = {scenario["id"]: scenario["expected"]["http_status"]
                    for scenario in manifest["scenarios"]}
        for scenario, outcome, reached, decision in (
            ("active-read", "allowed", True, "allow"),
            ("active-delete", "policy_denied", False, "deny"),
        ):
            with self.subTest(scenario=scenario):
                response = self.experiment(0, scenario)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers["cache-control"], "no-store")
                observation = response.json()
                self.assertEqual(observation["gateway_http_status"], statuses[scenario])
                self.assertEqual(observation["outcome"], outcome)
                self.assertEqual(observation["protected_operation_reached"], reached)
                self.assertEqual(observation["assertion"], "pass")
                self.assertFalse(observation["opa_fault_reached"])
                self.assertEqual(observation["opa_availability"], "unknown")
                self.assertEqual(observation["gateway_source"], "isolated_fixture")
                self.assertEqual(observation["fixture_observations"], {
                    "registry_responded": True, "policy_decision": decision,
                })
                self.assertNotIn("record_id", observation)
                self.assertEqual(observation["policy_comparison"], {"status": "disabled"})

    def test_opa_fault_takes_precedence_and_reset_restores_baseline(self):
        self.assertEqual(self.update(0).json()["revision"], 1)
        for scenario in ("active-read", "active-delete"):
            with self.subTest(scenario=scenario):
                response = self.experiment(1, scenario)
                self.assertEqual(response.status_code, 200)
                observation = response.json()
                self.assertEqual(observation["configuration_revision"], 1)
                self.assertEqual(observation["environment_id"], "lab-01-sandbox")
                self.assertRegex(observation["operation_id"], "^[a-f0-9]{32}$")
                self.assertEqual(observation["gateway_http_status"], 503)
                self.assertEqual(observation["expected_http_status"], 503)
                self.assertTrue(observation["opa_fault_configured"])
                self.assertTrue(observation["opa_fault_reached"])
                self.assertFalse(observation["protected_operation_reached"])
                self.assertEqual(observation["outcome"], "decision_unavailable")
                self.assertEqual(observation["fixture_observations"], {
                    "registry_responded": True, "policy_decision": None,
                })
                self.assertEqual(observation["policy_comparison"], {"status": "unavailable"})
                self.assertEqual(observation["assertion"], "pass")
                self.assertEqual(observation["opa_availability"], "unknown")
        self.assertEqual(self.reset(1).json()["revision"], 2)
        restored = self.experiment(2).json()
        self.assertEqual(restored["gateway_http_status"], 200)
        self.assertEqual(restored["configuration_revision"], 2)
        self.assertFalse(restored["opa_fault_reached"])

    def test_unrelated_gateway_503_is_not_attributed_to_opa(self):
        failure = HTTPException(503, "Fixture failure before policy")
        self.assertEqual(self.update(0).status_code, 200)
        with patch("dashboard.backend.sandbox_gateway.enforce_record", side_effect=failure):
            observation = self.experiment(1).json()
        self.assertEqual(observation["gateway_http_status"], 503)
        self.assertEqual(observation["outcome"], "unknown")
        self.assertEqual(observation["policy_comparison"], {"status": "unavailable"})
        self.assertEqual(observation["assertion"], "fail")
        self.assertFalse(observation["opa_fault_reached"])
        self.assertEqual(observation["fixture_observations"], {
            "registry_responded": False, "policy_decision": None,
        })

    def test_partial_fixture_observations_survive_an_unrelated_gateway_error(self):
        async def fail_after_registry(record_id, method, authorization, *, client, registry_url, **kwargs):
            await client.get(f"{registry_url}/internal/agents/agent-demo")
            raise HTTPException(503, "Fixture failure after registry")

        with patch("dashboard.backend.sandbox_gateway.enforce_record", side_effect=fail_after_registry):
            result = self.experiment(0).json()

        self.assertEqual(result["outcome"], "unknown")
        self.assertEqual(result["fixture_observations"], {"registry_responded": True, "policy_decision": None})
        self.assertFalse(result["opa_fault_reached"])

    def test_experiments_reject_untrusted_requests_and_extra_target_fields(self):
        payload = {"expected_revision": 0, "scenario": "active-read"}
        for headers in ({}, UPDATE_HEADERS, {**EXPERIMENT_HEADERS, "Origin": "null"}):
            response = self.client.post(EXPERIMENTS, headers=headers, json=payload)
            self.assertEqual(response.status_code, 403)
        for modified in ({**payload, "target": "manual-lab"}, {**payload, "scenario": "other"}):
            response = self.client.post(EXPERIMENTS, headers=EXPERIMENT_HEADERS, json=modified)
            self.assertEqual(response.status_code, 422)
        self.assertFalse(self.store.directory.exists())

    def test_stale_or_unverified_configuration_prevents_experiment(self):
        self.update(0)
        with patch("dashboard.backend.sandbox.exercise") as run:
            self.assertEqual(self.experiment(0).status_code, 409)
            self.store.path.rename(self.store.path.with_suffix(".backup"))
            response = self.experiment(1)
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["detail"]["configuration"]["runtime_status"], "unavailable")
            run.assert_not_called()

    def test_experiment_serializes_configuration_and_releases_revision(self):
        entered = Event()
        release = Event()

        async def held_experiment(*args, **kwargs):
            entered.set()
            await asyncio.to_thread(release.wait, 2)
            return await exercise(*args, **kwargs)

        with patch("dashboard.backend.sandbox.exercise", side_effect=held_experiment):
            with ThreadPoolExecutor(max_workers=1) as pool:
                pending = pool.submit(self.experiment, 0)
                try:
                    self.assertTrue(entered.wait(1))
                    self.assertEqual(self.update(0).status_code, 409)
                    self.assertEqual(self.reset(0).status_code, 409)
                    self.assertEqual(self.experiment(0).status_code, 409)
                    self.assertEqual(self.configuration()["revision"], 0)
                finally:
                    release.set()
                self.assertEqual(pending.result(timeout=3).json()["assertion"], "pass")
        self.assertEqual(self.update(0).status_code, 200)

    def test_supervisor_timeout_releases_experiment_lock(self):
        with patch("dashboard.backend.sandbox.exercise", side_effect=asyncio.TimeoutError):
            response = self.experiment(0)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "Sandbox experiment did not complete")
        self.assertEqual(self.configuration()["configuration_status"], "verified")
        self.assertEqual(self.update(0).status_code, 200)

    def test_policy_comparison_projects_one_confirmed_denial(self):
        self.assertEqual(self.update(0, COMPARE_ON).status_code, 200)
        module = "dashboard.backend.sandbox_gateway.enforce_record"
        with patch(module, wraps=enforce_record) as gateway:
            observed = self.experiment(1, "active-delete")
            self.assertEqual(observed.status_code, 200)
            gateway.assert_awaited_once()

        result = observed.json()
        self.assertEqual(result["configuration_revision"], 1)
        self.assertEqual(result["gateway_http_status"], 403)
        self.assertEqual(result["outcome"], "policy_denied")
        self.assertEqual(result["assertion"], "pass")
        self.assertFalse(result["protected_operation_reached"])
        self.assertEqual(result["policy_comparison"], {
            "status": "simulated",
            "projected_outcome": "protected_operation_would_be_reachable",
        })
        self.assertFalse((self.data / "evidence").exists())

        read = self.experiment(1, "active-read").json()
        self.assertEqual(read["gateway_http_status"], 200)
        self.assertEqual(read["policy_comparison"], {"status": "not_applicable"})

    def test_identity_rejection_takes_precedence_over_fault_and_comparison(self):
        async def reject_fixture(record_id, method, authorization, **kwargs):
            return await enforce_record(record_id, method, "Bearer rejected-fixture", **kwargs)

        self.assertEqual(self.update(0).status_code, 200)
        with patch("dashboard.backend.sandbox_gateway.enforce_record", side_effect=reject_fixture):
            result = self.experiment(1, "active-delete").json()

        self.assertEqual(result["gateway_http_status"], 401)
        self.assertEqual(result["outcome"], "authentication_rejected")
        self.assertEqual(result["fixture_observations"], {"registry_responded": False, "policy_decision": None})
        self.assertEqual(result["assertion"], "fail")
        self.assertTrue(result["opa_fault_configured"])
        self.assertFalse(result["opa_fault_reached"])
        self.assertFalse(result["protected_operation_reached"])
        self.assertEqual(result["policy_comparison"], {"status": "unavailable"})

    def test_reset_disables_comparison_at_the_new_revision(self):
        self.assertEqual(self.update(0, COMPARE_ON).status_code, 200)
        self.assertEqual(self.experiment(1, "active-delete").json()["policy_comparison"]["status"], "simulated")
        self.assertEqual(self.reset(1).json()["settings"], DEFAULTS)
        self.assertEqual(self.experiment(1, "active-delete").status_code, 409)
        result = self.experiment(2, "active-delete").json()
        self.assertEqual(result["gateway_http_status"], 403)
        self.assertEqual(result["policy_comparison"], {"status": "disabled"})
