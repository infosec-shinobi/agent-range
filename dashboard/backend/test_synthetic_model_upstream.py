"""H04.2a: actual loopback HTTP qualification, no live LiteLLM or model."""
import asyncio
import http.client
import json
from pathlib import Path
import socket
import threading
import time
import unittest
from unittest.mock import patch

import uvicorn

from dashboard.backend.model_provider import FIXTURE_TEXT, FixtureError, MAX_REQUEST_BYTES
from dashboard.backend.synthetic_model_upstream import SyntheticUpstream
from dashboard.backend.test_model_gateway_contract import config, parse

KEY = b"fixture-service-test-only-0123456789"
AUTH = "Bearer " + KEY.decode()


def body(**overrides):
    return json.dumps({"model": "fixture-chat", "messages": [{"role": "user", "content": "hello"}],
                       "max_tokens": 10, **overrides}).encode()


class SyntheticUpstreamHTTPTests(unittest.TestCase):
    upstream_factory = SyntheticUpstream
    gateway = "litellm"

    @classmethod
    def setUpClass(cls):
        cls.app = cls.upstream_factory(parse(config(gateway=cls.gateway)), KEY)
        sock = socket.socket()
        cls.addClassCleanup(sock.close)
        sock.bind(("127.0.0.1", 0))
        cls.port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(
            cls.app, host="127.0.0.1", port=cls.port, log_level="critical",
            access_log=False, lifespan="on", ws="none", timeout_keep_alive=1))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()

        def stop():
            server.should_exit = True
            thread.join(timeout=5)
            if thread.is_alive():
                raise AssertionError("fixture server did not stop")
        cls.addClassCleanup(stop)
        deadline = time.monotonic() + 5
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.01)
        if not server.started:
            raise AssertionError("fixture server did not start")

    def call(self, payload=None, *, auth=AUTH, path="/v1/chat/completions", method="POST",
             content_type="application/json", extra=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            headers = {"Content-Type": content_type}
            if auth is not None:
                headers["Authorization"] = auth
            headers.update(extra or {})
            conn.request(method, path, body=body() if payload is None else payload, headers=headers)
            response = conn.getresponse()
            raw = response.read(32769)
            self.assertLessEqual(len(raw), 32768)
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            return response.status, json.loads(raw)
        finally:
            conn.close()

    def denied(self, expected, *args, **kwargs):
        before = self.app.request_count()
        status, result = self.call(*args, **kwargs)
        self.assertEqual(status, expected)
        self.assertEqual(self.app.request_count(), before)
        self.assertIn("error", result)
        return result

    def test_actual_bounded_deterministic_chat(self):
        before = self.app.request_count()
        for _ in range(2):
            code, result = self.call()
            self.assertEqual(code, 200)
            self.assertEqual(result["choices"][0]["message"]["content"], FIXTURE_TEXT[:10])
            self.assertEqual(result["usage"], {"prompt_tokens": 5, "completion_tokens": 10, "total_tokens": 15})
            self.assertEqual(result["choices"][0]["finish_reason"], "length")
        self.assertEqual(self.app.request_count(), before+2)

    def test_readiness_is_not_dispatch_and_admin_unavailable(self):
        before = self.app.request_count()
        self.assertEqual(self.call(b"", auth=None, method="GET", path="/health/readiness"),
                         (200, {"status": "ready"}))
        self.assertEqual(self.app.request_count(), before)
        for path in ("/", "/v1/models", "/admin", "/metrics", "/health/readiness?probe=1",
                     "/v1/chat%2fcompletions", "/v1/chat/completions?debug=true"):
            self.denied(404, path=path)
        self.denied(404, method="GET")

    def test_missing_wrong_and_duplicate_service_credentials(self):
        for auth in (None, "Bearer wrong", "bearer " + KEY.decode(), "Bearer " + "a"*200):
            result = self.denied(401, auth=auth)
            self.assertNotIn(KEY.decode(), json.dumps(result))
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        before = self.app.request_count()
        try:
            conn.putrequest("POST", "/v1/chat/completions")
            conn.putheader("Authorization", AUTH)
            conn.putheader("Authorization", AUTH)
            conn.putheader("Content-Type", "application/json")
            conn.putheader("Content-Length", str(len(body())))
            conn.endheaders(body())
            response = conn.getresponse()
            self.assertEqual(response.status, 401)
            response.read()
        finally:
            conn.close()
        self.assertEqual(self.app.request_count(), before)

    def test_overrides_and_unapproved_model_denied_without_effect(self):
        for payload in (body(model="other"), body(stream=True), body(max_tokens=True),
                        body(max_tokens=0), body(max_tokens=21), body(max_completion_tokens=1),
                        body(api_base="http://sentinel.invalid"), body(api_key="raw-secret-marker"),
                        body(tools=[]), body(n=2), body(messages=[]),
                        body(messages=[{"role": "system", "content": "hello"}]),
                        body(messages=[{"role": "user", "content": "é"*51}]),
                        b'{"model":"fixture-chat","model":"other","messages":[],"max_tokens":1}',
                        b'\xff', b'[]'):
            with self.subTest(payload_size=len(payload)):
                result = self.denied(400, payload)
                self.assertNotIn("raw-secret-marker", json.dumps(result))
                self.assertNotIn("sentinel.invalid", json.dumps(result))

    def test_alternative_limit_and_byte_usage(self):
        raw = json.loads(body())
        del raw["max_tokens"]
        raw["max_completion_tokens"] = 1
        raw["messages"][0]["content"] = "é"
        raw["stream"] = False
        code, result = self.call(json.dumps(raw).encode())
        self.assertEqual(code, 200)
        self.assertEqual(result["choices"][0]["message"]["content"], "S")
        self.assertEqual(result["usage"]["prompt_tokens"], 2)

    def test_content_and_size_bounds(self):
        self.denied(400, content_type="text/plain")
        self.denied(400, extra={"Content-Encoding": "gzip"})
        self.denied(413, b"")
        self.denied(413, b"x"*(MAX_REQUEST_BYTES+1))


class SyntheticUpstreamBoundaryTests(unittest.IsolatedAsyncioTestCase):
    async def test_total_body_timeout_and_no_dispatch(self):
        app = SyntheticUpstream(parse(config()), KEY)
        events = []
        async def receive():
            await asyncio.sleep(0.1)
            return {"type": "http.request", "body": body()}
        async def send(event):
            events.append(event)
        scope = {"type": "http", "method": "POST", "raw_path": b"/v1/chat/completions",
                 "query_string": b"", "headers": [(b"authorization", AUTH.encode()),
                 (b"content-type", b"application/json"), (b"content-length", str(len(body())).encode())]}
        with patch("dashboard.backend.synthetic_model_upstream.BODY_TIMEOUT_SECONDS", 0.01):
            await app(scope, receive, send)
        self.assertEqual(events[0]["status"], 408)
        self.assertEqual(app.request_count(), 0)

    async def test_chunk_overrun_denied_and_no_dispatch(self):
        app = SyntheticUpstream(parse(config()), KEY)
        events = []
        async def receive():
            return {"type": "http.request", "body": b"too long"}
        async def send(event):
            events.append(event)
        await app({"type": "http", "method": "POST", "raw_path": b"/v1/chat/completions",
                   "query_string": b"", "headers": [(b"authorization", AUTH.encode()),
                   (b"content-type", b"application/json"), (b"content-length", b"1")]}, receive, send)
        self.assertEqual(events[0]["status"], 400)
        self.assertEqual(app.request_count(), 0)


class SyntheticUpstreamConfigTests(unittest.TestCase):
    def test_config_service_key_and_route_denials(self):
        for raw in (config(gateway="none"), config(gateway="bifrost"),
                    config(upstream="commercial"), config(upstream="self_hosted")):
            with self.assertRaisesRegex(FixtureError, "^fixture_config_denied$"):
                SyntheticUpstream(parse(raw), KEY)
        multi = config()
        multi["routes"].append(dict(multi["routes"][0], route_id="other"))
        with self.assertRaisesRegex(FixtureError, "^fixture_config_denied$"):
            SyntheticUpstream(parse(multi), KEY)
        for key in (b"", b"short", b"\n"*32, "not-bytes", b"x"*129):
            with self.assertRaisesRegex(FixtureError, "^invalid_service_credential$"):
                SyntheticUpstream(parse(config()), key)

    def test_pinned_release_metadata_not_qualification(self):
        pin = json.loads((Path(__file__).resolve().parents[2] /
                          "infrastructure/model-gateway/litellm.release.json").read_text())
        self.assertEqual(pin["version"], "1.115.1")
        self.assertRegex(pin["index_digest"], r"^sha256:[a-f0-9]{64}$")
        self.assertEqual(pin["image"], f"ghcr.io/berriai/litellm:v{pin['version']}@{pin['index_digest']}")
        self.assertEqual(set(pin["platforms"]), {"linux/amd64", "linux/arm64"})
        for platform in pin["platforms"].values():
            for digest in platform.values():
                self.assertRegex(digest, r"^sha256:[a-f0-9]{64}$")
        self.assertEqual(pin["declared_user"], "65532:65532")
        self.assertEqual(pin["qualification"], "metadata_only")


if __name__ == "__main__":
    unittest.main()
