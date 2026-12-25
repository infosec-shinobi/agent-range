"""Actual local registry, generation-bound observation cache and read-only API."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, redirect_stdout
from datetime import datetime, timedelta, timezone
import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from dashboard.backend.main import app
from dashboard.backend import observation_api
from dashboard.backend.observation_registry import Registry, RegistryError, ObservationInventory
from dashboard.backend.service_observation import ObservationError, SnapshotWriter, Sample, FILENAME
from tools import manage_observations


class RegistryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()/"data"/"observations"
        self.registry = Registry(self.root)
        self.wall = datetime(2026, 12, 24, tzinfo=timezone.utc)
        self.tick = 0
        self.inventory = ObservationInventory(self.registry, wall=lambda:self.wall, monotonic=lambda:self.tick)

    def writer(self, scope):
        return SnapshotWriter(self.registry.directory_for(scope), scope.registration,
                              resume=False, now=self.wall)

    def publish(self, scope):
        writer = self.writer(scope)
        writer.publish([Sample(s, self.wall, "available", "expected_response", 1, 200)
                        for s in scope.registration.adapters], self.wall)
        return writer

    def row(self, response, service="opa"):
        return next(row for row in response["observations"] if row["service_id"] == service)

    def test_default_unregistered_does_not_create_storage(self):
        self.assertEqual(self.inventory.list(), [])
        with self.assertRaisesRegex(RegistryError, "scope_unknown"):
            self.inventory.read("unknown")
        self.assertFalse(self.root.exists())

    def test_trusted_intent_and_no_deployment_inference(self):
        scope = self.registry.register("lab-a", "opa", enabled=["gateway"], disabled=["openbao"])
        path = self.registry.directory_for(scope)
        self.assertTrue(path.is_dir())
        self.assertEqual(path, self.root/"snapshots"/"lab-a"/scope.registration.generation)
        self.assertEqual(list(path.iterdir()), [])
        self.assertEqual(self.registry.get("lab-a"), scope)
        self.assertEqual(self.inventory.list(), [scope.public()])
        missing = self.inventory.read("lab-a")
        self.assertEqual(missing["ingestion"], "missing")
        self.assertEqual(self.row(missing)["health"]["reason"], "no_sample")
        self.assertEqual(self.row(missing, "gateway")["intent"], "enabled")
        self.assertEqual(self.row(missing, "gateway")["health"]["reason"], "adapter_pending")
        self.assertEqual(self.row(missing, "openbao")["health"]["state"], "disabled")
        self.assertEqual(self.row(missing, "spire-agent")["intent"], "unknown")
        self.publish(scope)
        ready = self.inventory.read("lab-a")
        self.assertEqual(ready["ingestion"], "accepted")
        self.assertEqual(self.row(ready)["health"]["state"], "available")
        self.assertEqual(self.row(ready)["deployment"]["state"], "unknown")
        self.assertEqual(self.row(ready)["control_effectiveness"], "not_assessed")
        self.assertNotIn(str(self.root), json.dumps(ready))

    def test_rotation_revocation_and_old_writer_isolation(self):
        old = self.registry.register("lab-a", "opa")
        writer = self.publish(old)
        self.assertEqual(self.row(self.inventory.read("lab-a"))["health"]["state"], "available")
        with self.assertRaisesRegex(RegistryError, "scope_exists"):
            self.registry.register("lab-a", "opa")
        with self.assertRaisesRegex(RegistryError, "generation_conflict"):
            self.registry.register("lab-a", "opa-spire", previous="0"*32)
        new = self.registry.register("lab-a", "opa-spire", previous=old.registration.generation)
        self.assertNotEqual(old.registration.generation, new.registration.generation)
        self.assertTrue(self.registry.directory_for(old).exists())
        self.wall += timedelta(seconds=1)
        writer.publish([Sample("opa", self.wall, "available", "expected_response", 1, 200)], self.wall)
        result = self.inventory.read("lab-a")
        self.assertEqual(result["scope"]["generation"], new.registration.generation)
        self.assertEqual(result["ingestion"], "missing")
        self.assertEqual(self.row(result)["health"]["state"], "unknown")
        old_path = self.registry.directory_for(old)/FILENAME
        (self.registry.directory_for(new)/FILENAME).write_bytes(old_path.read_bytes())
        self.assertEqual(self.inventory.read("lab-a")["ingestion"], "rejected")
        (self.registry.directory_for(new)/FILENAME).unlink()
        self.publish(new)
        self.assertEqual(self.row(self.inventory.read("lab-a"), "spire-agent")["health"]["state"], "available")
        self.registry.revoke("lab-a", new.registration.generation)
        with self.assertRaisesRegex(RegistryError, "scope_unknown"):
            self.inventory.read("lab-a")
        self.assertTrue((self.registry.directory_for(new)/FILENAME).exists())
        self.assertEqual(self.inventory.list(), [])

    def test_two_concurrent_rotations_only_one_wins(self):
        first = self.registry.register("lab-a", "opa")
        gate = threading.Barrier(2)

        def rotate(_):
            gate.wait(timeout=5)
            try:
                return self.registry.register("lab-a", "opa", previous=first.registration.generation)
            except RegistryError as error:
                self.assertEqual(str(error), "generation_conflict")
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(rotate, range(2)))
        winners = [scope for scope in results if scope is not None]
        self.assertEqual(len(winners), 1)
        self.assertEqual(self.registry.get("lab-a"), winners[0])
        self.assertEqual(len(list((self.root/"snapshots"/"lab-a").iterdir())), 2)

    def test_cross_scope_and_duplicate_do_not_refresh_freshness(self):
        a = self.registry.register("lab-a", "opa")
        b = self.registry.register("lab-b", "opa")
        self.publish(a)
        self.assertEqual(self.inventory.read("lab-a")["ingestion"], "accepted")
        (self.registry.directory_for(b)/FILENAME).write_bytes((self.registry.directory_for(a)/FILENAME).read_bytes())
        self.assertEqual(self.inventory.read("lab-b")["ingestion"], "rejected")
        self.tick = 31
        self.assertEqual(self.inventory.read("lab-a")["ingestion"], "duplicate")
        self.assertEqual(self.row(self.inventory.read("lab-a"))["health"]["state"], "stale")
        self.tick = 0
        self.assertEqual(self.row(self.inventory.read("lab-a"))["health"]["state"], "stale")
        self.assertEqual(self.row(self.inventory.read("lab-b"))["health"]["state"], "unknown")

    def test_invalid_scope_profile_or_conflicting_intent(self):
        for scope in ("../x", "host-loopback", "A", "a/b", "x"*65):
            with self.subTest(scope=scope), self.assertRaises(ObservationError):
                self.registry.register(scope, "opa")
        with self.assertRaisesRegex(RegistryError, "profile_unknown"):
            self.registry.register("valid", "custom")
        with self.assertRaises(ObservationError):
            self.registry.register("valid", "opa", disabled=["opa"])
        with self.assertRaises(ObservationError):
            self.registry.register("valid", "opa", enabled=["invalid"])
        self.assertFalse(self.root.exists())

    def test_corrupt_record_fails_closed(self):
        self.registry.register("lab-a", "opa")
        with closing(sqlite3.connect(self.registry.path)) as db, db:
            db.execute("UPDATE scopes SET body = ?", ('{"arbitrary_path":"/etc/passwd"}',))
        with self.assertRaisesRegex(RegistryError, "registry_unavailable"):
            self.inventory.list()

    def test_linked_registry_rejected(self):
        self.registry.register("lab-a", "opa")
        path = self.registry.path
        other = path.with_name("other.sqlite3")
        path.rename(other)
        os.link(other, path)
        with self.assertRaisesRegex(RegistryError, "registry_unavailable"):
            self.inventory.list()

    def test_linked_generation_rejected(self):
        scope = self.registry.register("lab-a", "opa")
        directory = self.registry.directory_for(scope)
        other = directory.with_name("other")
        directory.rename(other)
        try:
            directory.symlink_to(other, target_is_directory=True)
        except OSError:
            self.skipTest("directory symlink unavailable")
        self.assertEqual(self.inventory.read("lab-a")["ingestion"], "rejected")
        self.assertEqual(self.row(self.inventory.read("lab-a"))["health"]["state"], "unknown")

    def test_read_rechecks_rotation_before_return(self):
        old = self.registry.register("lab-a", "opa")
        self.publish(old)
        self.inventory.read("lab-a")
        reader = self.inventory._readers["lab-a"][1]
        original = reader.refresh

        def interleave():
            result = original()
            self.registry.register("lab-a", "opa", previous=old.registration.generation)
            return result

        with patch.object(reader, "refresh", side_effect=interleave):
            with self.assertRaisesRegex(RegistryError, "generation_conflict"):
                self.inventory.read("lab-a")
        self.assertEqual(self.row(self.inventory.read("lab-a"))["health"]["state"], "unknown")

    def test_concurrent_publish_read_serialized_and_inventory_bounded(self):
        scope = self.registry.register("lab-a", "opa")
        self.publish(scope)
        self.inventory.read("lab-a")
        reader = self.inventory._readers["lab-a"][1]
        original = reader.refresh
        active = 0
        peak = 0
        gate = threading.Lock()

        def measured():
            nonlocal active, peak
            with gate:
                active += 1
                peak = max(peak, active)
            try:
                # Actual read; yield briefly to expose accidental overlap.
                threading.Event().wait(0.005)
                return original()
            finally:
                with gate:
                    active -= 1

        with patch.object(reader, "refresh", side_effect=measured), ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: self.inventory.read("lab-a"), range(16)))
        self.assertEqual(peak, 1)
        self.assertTrue(all(result["ingestion"] == "duplicate" for result in results))
        self.registry.revoke("lab-a", scope.registration.generation)
        new = self.registry.register("lab-b", "opa")
        self.inventory.read("lab-b")
        self.assertEqual(list(self.inventory._readers), [new.registration.scope_id])

    def test_operator_cli_and_no_browser_mutations(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = manage_observations.main(["register", "demo", "--profile", "opa"], self.registry)
        self.assertEqual(code, 0)
        created = json.loads(out.getvalue())
        self.assertTrue(Path(created["collector_directory"]).is_dir())
        with patch.object(observation_api, "get_inventory", return_value=self.inventory), TestClient(app) as client:
            scopes = client.get("/api/v1/service-observations")
            self.assertEqual(scopes.status_code, 200)
            self.assertEqual(scopes.headers["cache-control"], "no-store")
            self.assertEqual(scopes.json()["scopes"][0]["scope_id"], "demo")
            self.assertNotIn("collector_directory", scopes.text)
            row = client.get("/api/v1/service-observations/demo")
            self.assertEqual(row.status_code, 200)
            self.assertNotIn("collector_directory", row.text)
            self.assertEqual(client.get("/api/v1/service-observations/nonexistent").status_code, 404)
            self.assertEqual(client.get("/api/v1/service-observations/host-loopback").status_code, 404)
            self.assertEqual(client.post("/api/v1/service-observations", json=created).status_code, 405)
            self.assertEqual(client.delete("/api/v1/service-observations/demo").status_code, 405)
            self.assertEqual(client.get("/api/v1/service-observations", headers={"Host": "foreign.invalid"}).status_code, 400)
        self.assertEqual(self.registry.get("demo").registration.generation, created["generation"])


if __name__ == "__main__":
    unittest.main()
