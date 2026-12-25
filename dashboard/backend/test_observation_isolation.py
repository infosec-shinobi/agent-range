"""Cross-layer H02.5 offline acceptance using real SQLite, files and FastAPI.

Synthetic observations/deployment records are not Docker evidence.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from dashboard.backend import observation_api
from dashboard.backend.main import app
from dashboard.backend.deployment_observation import Deployment
from dashboard.backend.observation_registry import Registry, ObservationInventory
from dashboard.backend.service_observation import SERVICES, SnapshotWriter, Sample, FILENAME


class ScopedIsolationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.registry = Registry(Path(temp.name).resolve()/"registry")
        self.now = datetime(2026, 12, 24, tzinfo=timezone.utc)
        self.tick = 0
        self.inventory = ObservationInventory(self.registry, wall=lambda:self.now, monotonic=lambda:self.tick)
        guard = patch.object(observation_api, "get_inventory", return_value=self.inventory)
        guard.start()
        self.addCleanup(guard.stop)
        self.client = TestClient(app, base_url="http://localhost")
        self.addCleanup(self.client.close)
        self.a = self.registry.register("lab-a","opa",enabled=["gateway"],disabled=["openbao"])
        self.b = self.registry.register("lab-b","opa-spire",disabled=["openbao"])

    def advance(self, seconds):
        self.now += timedelta(seconds=seconds)
        self.tick += seconds

    def writer(self, scope):
        return SnapshotWriter(self.registry.directory_for(scope),scope.registration,resume=False,now=self.now)

    def publish(self, scope, writer, unavailable=False):
        return writer.publish([Sample(s,self.now,"unavailable" if unavailable else "available",
                       "connection_failed" if unavailable else "expected_response",1,None if unavailable else 200)
                       for s in scope.registration.adapters],self.now)

    def deploy(self, scope, state):
        prior = self.registry.deployment(scope)
        row = Deployment(scope.registration.generation,self.now,"a"*64,"observed",
                         tuple(sorted((s,state if s=="opa" else "absent") for s in SERVICES)),
                         (("opa","b"*64),))
        self.registry.publish_deployment(scope,row,prior)

    def read(self, scope):
        response = self.client.get("/api/v1/service-observations/"+scope.registration.scope_id)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.headers["cache-control"],"no-store")
        data=response.json()
        self.assertEqual(data["scope"]["generation"],scope.registration.generation)
        self.assertEqual({r["service_id"] for r in data["observations"]},SERVICES)
        self.assertTrue(all(r["control_effectiveness"]=="not_assessed" for r in data["observations"]))
        self.assertNotIn(str(self.registry.directory),response.text)
        self.assertNotIn("b"*64,response.text)
        return data

    def row(self, scope, service="opa"):
        return next(r for r in self.read(scope)["observations"] if r["service_id"]==service)

    def test_two_scope_independent_health_deployment_expiry_and_recovery(self):
        a_writer,b_writer=self.writer(self.a),self.writer(self.b)
        self.assertEqual(self.row(self.a)["health"]["state"],"unknown")
        self.assertEqual(self.row(self.a,"gateway")["coverage"],"pending")
        self.assertEqual(self.row(self.b,"openbao")["health"]["state"],"disabled")
        self.publish(self.a,a_writer)
        self.publish(self.b,b_writer)
        self.deploy(self.a,"running")
        self.deploy(self.b,"running")
        self.assertEqual(self.row(self.a)["health"]["state"],"available")
        self.advance(10)
        self.publish(self.a,a_writer,unavailable=True)
        self.deploy(self.a,"stopped")
        self.assertEqual(self.row(self.a)["health"]["state"],"unavailable")
        self.assertEqual(self.row(self.b)["health"]["state"],"available")
        self.advance(21)
        # B health and deployment expired; A is still current.
        self.assertEqual(self.row(self.b)["health"]["state"],"stale")
        self.assertEqual(self.row(self.b)["deployment"]["state"],"unknown")
        self.assertEqual(self.row(self.a)["health"]["state"],"unavailable")
        self.assertEqual(self.row(self.a)["deployment"]["state"],"stopped")
        self.publish(self.b,b_writer)
        self.assertEqual(self.row(self.b)["health"]["state"],"available")
        self.assertEqual(self.row(self.b)["deployment"]["freshness"],"stale")
        self.advance(11)
        self.deploy(self.b,"running")
        self.assertEqual(self.row(self.b)["deployment"]["state"],"running")
        self.assertEqual(self.row(self.a)["health"]["state"],"stale")
        self.assertEqual(self.row(self.a)["deployment"]["freshness"],"stale")
        resumed = SnapshotWriter(self.registry.directory_for(self.a),self.a.registration,resume=True,now=self.now)
        self.assertEqual(self.publish(self.a,resumed),3)
        self.assertEqual(self.row(self.a)["health"]["state"],"available")
        self.assertEqual(self.row(self.a)["deployment"]["state"],"unknown")

    def test_cross_scope_replay_rotation_revocation_and_unchanged_neighbor(self):
        a_writer,b_writer=self.writer(self.a),self.writer(self.b)
        self.publish(self.a,a_writer)
        self.publish(self.b,b_writer,unavailable=True)
        self.deploy(self.b,"stopped")
        self.assertEqual(self.row(self.a)["health"]["state"],"available")
        original=(self.registry.directory_for(self.a)/FILENAME).read_bytes()
        b_path=self.registry.directory_for(self.b)/FILENAME
        b_original=b_path.read_bytes()
        a_path=self.registry.directory_for(self.a)/FILENAME
        a_path.write_bytes(b_original)
        self.assertEqual(self.read(self.a)["ingestion"],"rejected")
        self.assertEqual(self.row(self.a)["health"]["state"],"available")
        a_path.write_bytes(original)
        self.advance(31)
        self.assertEqual(self.row(self.a)["health"]["state"],"stale")
        new=self.registry.register("lab-a","opa",previous=self.a.registration.generation)
        target=self.registry.directory_for(new)/FILENAME
        target.write_bytes(original)
        self.assertEqual(self.read(new)["ingestion"],"rejected")
        self.assertEqual(self.row(new)["health"]["state"],"unknown")
        target.unlink()
        self.publish(new,self.writer(new))
        self.assertEqual(self.row(new)["health"]["state"],"available")
        self.assertEqual(b_path.read_bytes(),b_original)
        self.assertEqual(self.row(self.b)["health"]["state"],"stale")
        self.registry.revoke("lab-a",new.registration.generation)
        self.assertEqual(self.client.get("/api/v1/service-observations/lab-a").status_code,404)
        self.assertEqual([s["scope_id"] for s in self.client.get("/api/v1/service-observations").json()["scopes"]],["lab-b"])
        self.publish(self.b,b_writer)
        self.assertEqual(self.row(self.b)["health"]["state"],"available")
