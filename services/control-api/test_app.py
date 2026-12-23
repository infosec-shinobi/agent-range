"""Isolated control API contract tests; synthetic keys, local JWKS, no Compose."""
import json
from importlib import metadata
import re
import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest
from unittest.mock import patch

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

import app as service


class ControlApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(cls.key.public_key()))
        jwk.update(kid="test-key", alg="RS256", use="sig")
        payload = json.dumps({"keys": [jwk]}).encode()

        class Jwks(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Jwks)
        cls.addClassCleanup(cls.server.server_close)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.addClassCleanup(cls.thread.join, 5)
        cls.addClassCleanup(cls.server.shutdown)

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(service, "DB", str(Path(tmp.name) / "registry.db")))
        self.enterContext(patch.object(service, "ADMIN", "test-admin"))
        self.enterContext(patch.dict(os.environ, {
            "JWKS_URL": f"http://127.0.0.1:{self.server.server_port}/jwks",
            "EXPECTED_AUDIENCE": "tool-api",
            "EXPECTED_ISSUER": "test-issuer",
            "REGISTRY_URL": "http://registry.test",
            "OPA_URL": "http://opa.test/decision",
        }))
        self.client = self.enterContext(TestClient(service.app))

    def token(self, *, omit=None, **changes):
        claims = {"iss": "test-issuer", "aud": "tool-api",
                  "azp": "agent-demo", "exp": int(time.time()) + 60}
        claims.update(changes)
        if omit:
            claims.pop(omit)
        return jwt.encode(claims, self.key, algorithm="RS256", headers={"kid": "test-key"})

    def test_installed_service_inventory_matches_lock(self):
        canonical = lambda name: re.sub(r"[-_.]+", "-", name).lower()
        expected = {}
        for line in Path(__file__).with_name("requirements-lock.txt").read_text().splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            name, version = line.split("==")
            expected[canonical(name)] = version
        installed = {canonical(dist.metadata["Name"]): dist.version
                     for dist in metadata.distributions()
                     if canonical(dist.metadata["Name"]) not in {"pip", "setuptools", "wheel"}}
        self.assertEqual(installed, expected)

    def test_registry_lifecycle_and_admin_boundary(self):
        with patch.object(service, "MODE", "registry"):
            agent = "/agents/agent-demo"
            header = {"X-Lab-Admin-Key": "test-admin"}
            self.assertEqual(self.client.post(agent, params={"owner": "lab"}).status_code, 403)
            self.assertEqual(self.client.post(agent, params={"owner": "lab"}, headers=header).json()["lifecycle"], "draft")
            self.assertEqual(self.client.post(agent, params={"owner": "lab"}, headers=header).status_code, 409)
            for state in ("active", "suspended", "active", "retired"):
                response = self.client.post(f"{agent}/state/{state}", headers=header)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(self.client.get(f"/internal{agent}").json()["lifecycle"], state)
            self.assertEqual(self.client.post(f"{agent}/state/active", headers=header).status_code, 409)

    def test_real_jwks_signature_and_claim_validation(self):
        self.assertEqual(service.authenticate_agent(self.token()), "agent-demo")
        for claims in ({"aud": "wrong"}, {"iss": "wrong"}, {"exp": 1},
                       {"omit": "exp"}, {"omit": "azp"}, {"azp": 123}, {"azp": ""}):
            with self.subTest(claims=claims), self.assertRaises((jwt.PyJWTError, ValueError)):
                service.authenticate_agent(self.token(**claims))
        wrong_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        claims = jwt.decode(self.token(), options={"verify_signature": False})
        for token in (
            jwt.encode(claims, wrong_key, algorithm="RS256", headers={"kid": "test-key"}),
            jwt.encode(claims, "synthetic-secret-for-testing-only-32", algorithm="HS256", headers={"kid": "test-key"}),
        ):
            with self.assertRaises(jwt.PyJWTError):
                service.authenticate_agent(token)

    def test_gateway_real_auth_and_policy_http_contract(self):
        lifecycle = "active"
        calls = []
        unavailable = False

        def dependency(request):
            calls.append(request)
            if unavailable:
                return httpx.Response(503)
            if request.url.host == "registry.test":
                self.assertEqual(request.url.path, "/internal/agents/agent-demo")
                return httpx.Response(200, json={"lifecycle": lifecycle})
            self.assertEqual(request.url.host, "opa.test")
            supplied = json.loads(request.content)["input"]
            self.assertIn(supplied["action"], {"records:read", "records:delete"})
            self.assertEqual(supplied, {
                "identity_valid": True, "registered": True, "lifecycle": lifecycle,
                "action": supplied["action"], "resource": "synthetic-customer-records",
            })
            return httpx.Response(200, json={"result": lifecycle == "active" and supplied["action"] == "records:read"})

        real_client = httpx.AsyncClient
        with (patch.object(service, "MODE", "gateway"),
              patch.object(service.httpx, "AsyncClient", side_effect=lambda **kwargs:
                           real_client(transport=httpx.MockTransport(dependency), **kwargs))):
            path = "/tools/records/one"
            self.assertEqual(self.client.get(path).status_code, 401)
            self.assertEqual(self.client.get(path, headers={"Authorization": "Bearer " + self.token(aud="wrong")}).status_code, 401)
            self.assertEqual(calls, [])
            header = {"Authorization": "Bearer " + self.token()}
            self.assertEqual(self.client.get(path, headers=header).json()["customer"], "Synthetic Customer")
            self.assertEqual(self.client.delete(path, headers=header).status_code, 403)
            lifecycle = "suspended"
            self.assertEqual(self.client.get(path, headers=header).status_code, 403)
            unavailable = True
            self.assertEqual(self.client.get(path, headers=header).status_code, 503)
            self.assertEqual(len(calls), 7)


if __name__ == "__main__":
    unittest.main()
