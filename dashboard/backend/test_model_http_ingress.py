"""Real loopback HTTP ingress and gateway-shaped fixture, not live LiteLLM."""
import asyncio
from contextlib import contextmanager, closing
import http.client
import json
import os
from pathlib import Path
import socket
import sqlite3
import threading
import time
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import uvicorn

from dashboard.backend.model_approval import ApprovalStore
from dashboard.backend.model_http_ingress import LocalModelIngress, LocalLiteLLMTransport, ModelTransportError
from dashboard.backend.model_provider import FIXTURE_TEXT, MAX_REQUEST_BYTES, MAX_RESPONSE_BYTES
from dashboard.backend.synthetic_model_upstream import SyntheticUpstream
from dashboard.backend.test_model_gateway_contract import config, parse
from dashboard.backend.test_model_provider import payload

KEY = b"sk-" + b"g"*43
UPSTREAM_KEY = b"fixture-upstream-service-only-0123456789"
PATH = "/v1/model/invoke"


@contextmanager
def running(app):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port,
            log_level="critical", access_log=False, proxy_headers=False,
            lifespan="on", ws="none", timeout_keep_alive=1))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 5
            while not server.started and thread.is_alive() and time.monotonic() < deadline:
                time.sleep(0.01)
            if not server.started:
                raise AssertionError("fixture server failed to start")
            yield port
        finally:
            server.should_exit = True
            thread.join(5)
            if thread.is_alive():
                raise AssertionError("fixture server failed to stop")


class GatewayFixture:
    def __init__(self, cfg, *, gateway_key=KEY, upstream_key=UPSTREAM_KEY):
        self.gateway_key = gateway_key
        self.upstream_key = upstream_key
        self.upstream = SyntheticUpstream(cfg, upstream_key)
        self.calls = []
        self.mode = "normal"

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.upstream(scope, receive, send)
            return
        headers = scope["headers"]
        self.calls.append((scope["raw_path"], [v for k, v in headers if k == b"authorization"]))
        if self.calls[-1] != (b"/v1/chat/completions", [b"Bearer " + self.gateway_key]):
            await send({"type": "http.response.start", "status": 401, "headers": []})
            await send({"type": "http.response.body", "body": b""})
            return
        mode = self.mode
        if mode == "normal" or mode in ("usage", "content"):
            scope = dict(scope, headers=[(k, b"Bearer " + self.upstream_key if k == b"authorization" else v)
                                         for k, v in headers])
            async def modify(event):
                if mode != "normal" and event["type"] == "http.response.start":
                    event = dict(event, headers=[(k,v) for k,v in event["headers"] if k != b"content-length"])
                elif mode != "normal" and event["type"] == "http.response.body":
                    doc = json.loads(event["body"])
                    if mode == "usage":
                        doc["usage"]["total_tokens"] = 0
                    else:
                        doc["choices"][0]["message"]["content"] = "private-sentinel"
                    event = dict(event, body=json.dumps(doc).encode())
                await send(event)
            await self.upstream(scope, receive, modify)
            return
        headers = [(b"content-type", b"application/json")]
        status = 200
        if mode == "redirect":
            status = 302
            headers.append((b"location", b"/v1/chat/completions"))
        elif mode == "error":
            status = 500
        elif mode == "encoding":
            headers.append((b"content-encoding", b"gzip"))
        elif mode == "wrong_type":
            headers = [(b"content-type", b"text/plain")]
        await send({"type": "http.response.start", "status": status, "headers": headers})
        if mode == "timeout":
            for _ in range(3):
                await asyncio.sleep(.45)
                await send({"type": "http.response.body", "body": b"x", "more_body": True})
        await send({"type": "http.response.body",
                    "body": b"x"*(MAX_RESPONSE_BYTES+1) if mode == "oversize" else b"private-sentinel"})


class LocalHTTPTests(unittest.TestCase):
    def setUp(self):
        directory = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.path = directory / "model-approvals.sqlite"
        self.store = ApprovalStore.initialize(directory)
        raw = config()
        raw["routes"][0]["limits"]["timeout_seconds"] = 1
        self.config = parse(raw)
        self.store.approve(self.config)
        self.token = self.store.issue(self.config, "agent-one")
        self.auth = "Bearer " + self.token
        self.gateway = GatewayFixture(self.config)
        self.gateway_port = self.enterContext(running(self.gateway))
        self.app = LocalModelIngress(self.config, self.store, gateway_port=self.gateway_port, gateway_key=KEY)
        self.port = self.enterContext(running(self.app))

    def activate(self, policy=True):
        self.store.transition(self.config, "agent-one", "draft", "active")
        self.store.policy(self.config, "agent-one", "chat", policy)

    def usage(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT requests,tokens FROM usage").fetchone()

    def call(self, body=None, *, auth=True, path=PATH, method="POST", extra=None):
        with closing(http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)) as conn:
            headers = {"Content-Type": "application/json"}
            if auth is not None:
                headers["Authorization"] = self.auth if auth is True else auth
            headers.update(extra or {})
            conn.request(method, path, body=payload() if body is None else body, headers=headers)
            res = conn.getresponse()
            self.assertEqual(res.getheader("Cache-Control"), "no-store")
            raw = res.read()
            for secret in (self.token, KEY.decode(), UPSTREAM_KEY.decode(), "private-sentinel"):
                self.assertNotIn(secret.encode(), raw)
            return res.status, json.loads(raw)

    def denied(self, status, outcome, **kwargs):
        before = self.usage(), len(self.gateway.calls)
        self.assertEqual(self.call(**kwargs), (status, {"outcome": outcome}))
        self.assertEqual((self.usage(), len(self.gateway.calls)), before)

    def test_real_http_success_separate_credentials_and_proxy_disabled(self):
        self.activate()
        with patch.dict(os.environ, {"HTTP_PROXY":"http://127.0.0.1:1",
                                     "ALL_PROXY":"http://127.0.0.1:1", "NO_PROXY":""}):
            self.assertEqual(self.call(), (200, {"outcome":"synthetic_response",
                "response":{"text":FIXTURE_TEXT[:10], "input_units":5, "output_units":10}}))
        self.assertEqual(self.gateway.calls, [(b"/v1/chat/completions", [b"Bearer "+KEY])])
        self.assertEqual(self.gateway.upstream.request_count(), 1)
        self.assertEqual(self.usage(), (1,15))

    def test_lifecycle_policy_and_credential(self):
        self.denied(401, "identity_or_scope_denied")
        self.activate(False)
        self.denied(403, "route_denied")
        self.store.policy(self.config, "agent-one", "chat", True)
        for auth in (None, "Bearer "+"x"*43, "Bearer "+KEY.decode()):
            self.denied(401, "identity_or_scope_denied", auth=auth)
        self.store.transition(self.config, "agent-one", "active", "suspended")
        self.denied(401, "identity_or_scope_denied")

    def test_expiry(self):
        self.activate()
        with patch("dashboard.backend.model_approval.time.time", return_value=10**12):
            self.denied(401, "identity_or_scope_denied")

    def test_no_untrusted_routing_or_credential_override(self):
        self.activate()
        for fields in ({"agent_id":"agent-one"}, {"api_key":"sentinel"}, {"endpoint":"http://elsewhere"}):
            self.denied(400, "invalid_request", body=payload(**fields))
        self.denied(403, "route_denied", body=payload(route="other"))
        self.denied(400, "call_limits_denied", body=payload(prompt="é"*51))

    def test_budget_persists_and_denies_before_dispatch(self):
        self.activate()
        for _ in range(3):
            self.assertEqual(self.call()[0], 200)
        self.denied(429, "budget_denied")
        self.assertEqual(self.usage(), (3,45))
        self.assertEqual(len(self.gateway.calls), 3)

    def test_http_boundary(self):
        self.activate()
        for extra in ({"Host":"localhost"}, {"Origin":"https://other.invalid"},
                      {"X-Forwarded-For":"127.0.0.1"}, {"Forwarded":"for=127.0.0.1"}):
            self.denied(403, "local_boundary_denied", extra=extra)
        for path in ("/", "/admin", "/v1/model/invoke?probe=1", "/v1/model%2finvoke"):
            self.denied(404, "not_found", path=path)
        self.denied(404, "not_found", method="GET")
        self.denied(400, "invalid_request", extra={"Content-Type":"text/plain"})
        self.denied(400, "invalid_request", extra={"Content-Encoding":"gzip"})
        self.denied(413, "invalid_request", body=b"x"*(MAX_REQUEST_BYTES+1))

    def test_duplicate_auth_denied(self):
        self.activate()
        with closing(http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)) as conn:
            conn.putrequest("POST", PATH)
            conn.putheader("Authorization", self.auth)
            conn.putheader("Authorization", self.auth)
            conn.putheader("Content-Type", "application/json")
            conn.putheader("Content-Length", str(len(payload())))
            conn.endheaders(payload())
            self.assertEqual(conn.getresponse().status, 401)
        self.assertFalse(self.gateway.calls)
        self.assertEqual(self.usage(), (0, 0))

    def test_gateway_redirect_error_and_wrong_type_never_retry(self):
        self.activate()
        for i, mode in enumerate(("redirect", "error", "wrong_type"), 1):
            self.gateway.mode = mode
            self.assertEqual(self.call(), (502, {"outcome":"gateway_response_denied"}))
            self.assertEqual(len(self.gateway.calls), i)
            self.assertEqual(self.usage(), (i,i*15))

    def test_gateway_response_content_and_usage_validation(self):
        self.activate()
        for mode in ("usage", "content", "encoding"):
            self.gateway.mode = mode
            self.assertEqual(self.call(), (502, {"outcome":"gateway_response_denied"}))
        self.assertEqual(self.usage(), (3,45))
        self.assertEqual(len(self.gateway.calls), 3)

    def test_gateway_oversize_and_total_timeout(self):
        self.activate()
        self.gateway.mode = "oversize"
        self.assertEqual(self.call(), (502, {"outcome":"gateway_response_denied"}))
        self.gateway.mode = "timeout"
        self.assertEqual(self.call(), (504, {"outcome":"gateway_timeout"}))
        self.assertEqual(self.usage(), (2,30))
        self.assertEqual(len(self.gateway.calls), 2)

    def test_transport_constructor_rejects_invalid_trusted_inputs(self):
        for port in (0, 65536, "123", True):
            with self.assertRaises(ModelTransportError):
                LocalLiteLLMTransport(self.config, port, KEY)
        for key in (self.token.encode(), KEY.decode(), b"sk-short"):
            with self.assertRaises(ModelTransportError):
                LocalLiteLLMTransport(self.config, self.gateway_port, key)
        with self.assertRaises(ModelTransportError):
            LocalLiteLLMTransport(parse(config("bifrost")), self.gateway_port, KEY)


class IngressBoundaryTests(unittest.IsolatedAsyncioTestCase):
    def setup_app(self):
        directory = Path(self.enterContext(TemporaryDirectory())).resolve()
        store = ApprovalStore.initialize(directory)
        cfg = parse(config())
        store.approve(cfg)
        token = store.issue(cfg, "agent-one")
        store.transition(cfg, "agent-one", "draft", "active")
        store.policy(cfg, "agent-one", "chat", True)
        app = LocalModelIngress(cfg, store, gateway_port=1, gateway_key=KEY)
        scope = {"type":"http", "method":"POST", "raw_path":PATH.encode(),
                 "query_string":b"", "client":("127.0.0.1",12345), "server":("127.0.0.1",12346),
                 "headers":[(b"host",b"127.0.0.1:12346"), (b"authorization",b"Bearer "+token.encode()),
                            (b"content-type",b"application/json"),
                            (b"content-length",str(len(payload())).encode())]}
        return app, scope

    async def test_body_deadline_and_concurrency(self):
        app, scope = self.setup_app()
        events = []
        async def receive():
            await asyncio.sleep(.1)
            return {"type":"http.request", "body":payload()}
        async def send(event):
            events.append(event)
        with patch("dashboard.backend.model_http_ingress.BODY_TIMEOUT_SECONDS", .01):
            await app(scope, receive, send)
        self.assertEqual(events[0]["status"], 408)
        self.assertEqual(app._inflight, 0)
        events.clear()
        with patch("dashboard.backend.model_http_ingress.MAX_INFLIGHT", 0):
            await app(scope, receive, send)
        self.assertEqual(events[0]["status"], 503)

    async def test_cancelled_admission_holds_slot_until_thread_finishes(self):
        app, scope = self.setup_app()
        started, release = threading.Event(), threading.Event()
        real_prepare = app._store._prepare
        def prepare(*args):
            started.set()
            if not release.wait(3):
                raise AssertionError("test thread deadline")
            return real_prepare(*args)
        async def receive():
            return {"type":"http.request","body":payload()}
        async def send(event):
            self.fail("cancelled request must not reply")
        with patch.object(app._store, "_prepare", side_effect=prepare), patch.object(
                app._transport, "dispatch", side_effect=AssertionError("cancelled dispatch")):
            task = asyncio.create_task(app(scope, receive, send))
            try:
                self.assertTrue(await asyncio.to_thread(started.wait, 2))
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
                self.assertEqual(app._inflight, 1)
            finally:
                release.set()
            async with asyncio.timeout(3):
                while app._inflight:
                    await asyncio.sleep(.01)
            self.assertEqual(app._inflight, 0)
