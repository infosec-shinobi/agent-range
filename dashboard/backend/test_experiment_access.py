import http.client
from io import BytesIO
import json
import runpy
from threading import Thread
import unittest
from unittest.mock import Mock, patch

from tools.validate_manifest import ROOT

ACCESS = runpy.run_path(str(ROOT / "infrastructure/free-lab/experiment/access.py"))


class ExperimentAccessTests(unittest.TestCase):
    def setUp(self):
        self.server = ACCESS["ExperimentAccess"](("127.0.0.1", 0), {"registry", "keycloak", "gateway"})
        self.thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join, 5)
        self.addCleanup(self.server.shutdown)
        self.upstream = Mock()
        patcher = patch.dict(ACCESS["relay"].__globals__, {"HTTPConnection": self.upstream})
        patcher.start()
        self.addCleanup(patcher.stop)

    def request(self, method, path, headers=None):
        client = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        try:
            client.request(method, path, headers=headers or {})
            response = client.getresponse()
            return response.status, json.loads(response.read())
        finally:
            client.close()

    def upstream_response(self, status, body=b"{}"):
        client = self.upstream.return_value
        client.getresponse.return_value.status = status
        client.getresponse.return_value.read.side_effect = BytesIO(body).read
        return client

    def test_service_allowlist_rejects_unknown_disabled_and_write_requests(self):
        for verb, path, code in (
            ("GET", "/opa/health", 404),
            ("GET", "/registry/health?target=example.test", 404),
            ("GET", "/registry/internal/agents/agent-demo", 404),
            ("GET", "/keycloak/admin", 404),
            ("POST", "/registry/health", 405),
            ("DELETE", "/gateway/record", 405),
        ):
            with self.subTest(verb=verb, path=path):
                self.assertEqual(self.request(verb, path)[0], code)
        self.upstream.assert_not_called()

    def test_metadata_is_projected_and_only_gateway_read_accepts_bearer(self):
        upstream = self.upstream_response(200, b'{"issuer":"realm","jwks_uri":"keys","admin":"discard"}')
        status, metadata = self.request("GET", "/keycloak/discovery", {"Authorization": "Bearer demo"})
        self.assertEqual((status, metadata), (200, {"service": "keycloak", "status": 200,
                                                    "issuer": "realm", "jwks_uri": "keys"}))
        self.upstream.assert_called_once_with("keycloak", 8080, timeout=4)
        upstream.request.assert_called_once_with("GET", "/realms/agent-lab/.well-known/openid-configuration",
                                                 headers={"Accept": "application/json"})
        upstream.reset_mock()
        self.upstream_response(403)
        self.assertEqual(self.request("GET", "/gateway/record", {
            "Authorization": "Bearer demo", "X-Lab-Admin-Key": "discard",
        })[0], 403)
        upstream.request.assert_called_once_with("GET", "/tools/records/001", headers={
            "Accept": "application/json", "Authorization": "Bearer demo",
        })

    def test_relay_does_not_follow_redirects_or_return_large_responses(self):
        upstream = self.upstream_response(302)
        self.assertEqual(self.request("GET", "/registry/health")[0], 503)
        upstream.request.assert_called_once()
        self.upstream_response(200, b" " * 65537)
        self.assertEqual(self.request("GET", "/keycloak/discovery")[0], 503)
