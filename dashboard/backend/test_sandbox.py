from contextlib import ExitStack
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from dashboard.backend.main import app
from dashboard.backend.sandbox import ConfigurationStore

CONFIG = "/api/v1/sandbox/config"
ORIGIN = "http://127.0.0.1:5173"
UPDATE_HEADERS = {"Origin": ORIGIN, "X-EAS-Action": "configure-sandbox"}
RESET_HEADERS = {"Origin": ORIGIN, "X-EAS-Action": "reset-sandbox"}
DEFAULTS = {"opa_dependency_fault": "off", "policy_comparison": "off"}
BOTH_ON = {"opa_dependency_fault": "on", "policy_comparison": "on"}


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
            "runtime_status": "unavailable",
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
                             {**applied, "configuration_status": "recovery_required"})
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
