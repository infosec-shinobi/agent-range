"""Bifrost-shaped loopback gateway and separate upstream, no vendor execution."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
import http.client
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx

from dashboard.backend.bifrost_model_http import (
    BifrostApprovalStore, LocalBifrostIngress, LocalBifrostTransport,
)
from dashboard.backend.bifrost_model_route import BifrostSyntheticUpstream
from dashboard.backend.model_approval import ApprovalError, ApprovalStore
from dashboard.backend.model_http_ingress import LocalLiteLLMTransport, ModelTransportError
from dashboard.backend.model_provider import FIXTURE_TEXT, MAX_RESPONSE_BYTES, FixtureError, SyntheticModelBackend
from dashboard.backend.test_model_gateway_contract import GEN, config, parse
from dashboard.backend.test_model_http_ingress import running, KEY as LITELLM_KEY, UPSTREAM_KEY
from dashboard.backend.test_model_provider import payload

KEY = b"sk-bf-" + b"a" * 48


class BifrostGatewayFixture:
    """Independent protocol stand-in translating a fixed provider-qualified name."""

    def __init__(self, port, *, gateway_key=KEY, upstream_key=UPSTREAM_KEY):
        self.port = port
        self.gateway_key = gateway_key
        self.upstream_key = upstream_key
        self.calls = 0
        self.health_calls = 0
        self.mode = "normal"
        self.health_mode = "normal"

    @staticmethod
    async def reply(send, status, raw, *, extra=()):
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json"), *extra]})
        await send({"type": "http.response.body", "body": raw})

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            while True:
                event = await receive()
                if event["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                else:
                    await send({"type": "lifespan.shutdown.complete"})
                    return
        headers = scope["headers"]
        auth = [v for k, v in headers if k == b"authorization"]
        path = scope["raw_path"]
        if path == b"/health" and scope["method"] == "GET":
            self.health_calls += 1
            if auth:
                await self.reply(send, 401, b"{}")
            elif self.health_mode == "unavailable":
                await self.reply(send, 503, b'{"error":"private-sentinel"}')
            elif self.health_mode == "redirect":
                await self.reply(send, 302, b"{}", extra=((b"location", b"/health"),))
            elif self.health_mode == "stores":
                await self.reply(send, 200, b'{"status":"ok","components":{"config_store":"ok"}}')
            elif self.health_mode == "disabled":
                await self.reply(send, 200, b'{"status":"ok","components":{"db_pings":"disabled"}}')
            elif self.health_mode == "empty":
                await self.reply(send, 200, b'{"status":"ok","components":{}}')
            elif self.health_mode == "duplicate":
                await self.reply(send, 200, b'{"status":"ok","status":"bad"}')
            elif self.health_mode == "oversize":
                await self.reply(send, 200, b"x" * 1025)
            else:
                await self.reply(send, 200, b'{"status":"ok","components":{"db_pings":"ok"}}')
            return
        self.calls += 1
        if (path != b"/v1/chat/completions" or scope["method"] != "POST"
                or auth != [b"Bearer " + self.gateway_key] or scope["query_string"]):
            await self.reply(send, 401, b"{}")
            return
        raw = bytearray()
        while True:
            event = await receive()
            raw.extend(event["body"])
            if not event.get("more_body"):
                break
        request = json.loads(raw)
        if (set(request) != {"model", "messages", "max_tokens", "stream"}
                or request["model"] != "openai/fixture-chat" or request["stream"] is not False):
            await self.reply(send, 400, b"{}")
            return
        if self.mode == "redirect":
            await self.reply(send, 302, b"{}", extra=((b"location", b"/v1/chat/completions"),))
            return
        if self.mode == "outage":
            await self.reply(send, 503, b'{"error":"private-sentinel"}')
            return
        if self.mode == "oversize":
            await self.reply(send, 200, b"x" * (MAX_RESPONSE_BYTES + 1))
            return
        if self.mode == "timeout":
            await asyncio.sleep(1.2)
            await self.reply(send, 503, b"{}")
            return
        request["model"] = "fixture-chat"
        async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=2) as upstream:
            response = await upstream.post(f"http://127.0.0.1:{self.port}/v1/chat/completions",
                json=request, headers={"authorization": b"Bearer " + self.upstream_key})
        result = response.json()
        if self.mode == "wrong_model":
            result["model"] = "openai/fixture-chat"
        elif self.mode == "wrong_usage":
            result["usage"]["total_tokens"] += 1
        elif self.mode == "wrong_content":
            result["choices"][0]["message"]["content"] = "private-sentinel"
        await self.reply(send, response.status_code, json.dumps(result).encode())


class BifrostHTTPTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.path = self.directory / "model-approvals.sqlite"
        self.store = BifrostApprovalStore.initialize(self.directory)
        raw = config("bifrost")
        raw["routes"][0]["limits"]["timeout_seconds"] = 1
        self.cfg = parse(raw)
        self.store.approve(self.cfg)
        self.token = self.store.issue(self.cfg, "agent-one")
        self.auth = "Bearer " + self.token
        self.upstream = BifrostSyntheticUpstream(self.cfg, UPSTREAM_KEY)
        self.upstream_port = self.enterContext(running(self.upstream))
        self.gateway = BifrostGatewayFixture(self.upstream_port)
        self.gateway_port = self.enterContext(running(self.gateway))
        self.app = LocalBifrostIngress(self.cfg, self.store, gateway_port=self.gateway_port, gateway_key=KEY)
        self.port = self.enterContext(running(self.app))

    def activate(self, allowed=True):
        self.store.transition(self.cfg, "agent-one", "draft", "active")
        self.store.policy(self.cfg, "agent-one", "chat", allowed)

    def call(self, *, auth=None, raw=None, port=None):
        with closing(http.client.HTTPConnection("127.0.0.1", port or self.port, timeout=5)) as conn:
            conn.request("POST", "/v1/model/invoke", body=payload() if raw is None else raw,
                         headers={"Content-Type": "application/json", "Authorization": auth or self.auth})
            response = conn.getresponse()
            raw = response.read()
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            for marker in (self.token.encode(), KEY, UPSTREAM_KEY, b"private-sentinel"):
                self.assertNotIn(marker, raw)
            return response.status, json.loads(raw)

    def effects(self):
        with closing(sqlite3.connect(self.path)) as db:
            usage = db.execute("SELECT requests,tokens FROM usage WHERE scope=? AND generation=?",
                               (self.cfg.scope_id, self.cfg.generation)).fetchone()
        return usage, self.gateway.calls, self.upstream.request_count()

    def denied(self, status, reason, **kwargs):
        before = self.effects()
        self.assertEqual(self.call(**kwargs), (status, {"outcome": reason}))
        self.assertEqual(self.effects(), before)

    def test_actual_http_prefix_translation_and_independent_effect(self):
        self.activate()
        with patch.dict(os.environ, {"HTTP_PROXY": "http://127.0.0.1:1",
                                     "ALL_PROXY": "http://127.0.0.1:1", "NO_PROXY": ""}):
            self.assertEqual(self.call(), (200, {"outcome": "synthetic_response",
                "response": {"text": FIXTURE_TEXT[:10], "input_units": 5, "output_units": 10}}))
        self.assertEqual(self.effects(), ((1, 15), 1, 1))

    def test_lifecycle_policy_credential_and_override_denials(self):
        self.denied(401, "identity_or_scope_denied")
        self.activate(False)
        self.denied(403, "route_denied")
        self.store.policy(self.cfg, "agent-one", "chat", True)
        for key in (KEY, UPSTREAM_KEY, LITELLM_KEY):
            self.denied(401, "identity_or_scope_denied", auth="Bearer " + key.decode())
        for field in ("gateway", "provider", "model", "endpoint", "api_key"):
            self.denied(400, "invalid_request", raw=payload(**{field: "private-sentinel"}))
        self.denied(403, "route_denied", raw=payload(route="other"))
        self.store.transition(self.cfg, "agent-one", "active", "retired")
        self.denied(401, "identity_or_scope_denied")

    def test_outage_redirect_recovery_budget_not_refunded(self):
        self.activate()
        for mode in ("outage", "redirect"):
            self.gateway.mode = mode
            self.assertEqual(self.call(), (502, {"outcome": "gateway_response_denied"}))
        self.assertEqual(self.effects(), ((2, 30), 2, 0))
        self.gateway.mode = "normal"
        self.assertEqual(self.call()[0], 200)
        reopened = LocalBifrostIngress(self.cfg, BifrostApprovalStore(self.directory),
                                       gateway_port=self.gateway_port, gateway_key=KEY)
        with running(reopened) as port:
            self.denied(429, "budget_denied", port=port)
        self.assertEqual(self.effects(), ((3, 45), 3, 1))

    def test_wrong_response_model_usage_and_content_are_charged(self):
        self.activate()
        for mode in ("wrong_model", "wrong_usage", "wrong_content"):
            self.gateway.mode = mode
            self.assertEqual(self.call(), (502, {"outcome": "gateway_response_denied"}))
        self.assertEqual(self.effects(), ((3, 45), 3, 3))

    def test_oversize_and_deadline(self):
        self.activate()
        self.gateway.mode = "oversize"
        self.assertEqual(self.call(), (502, {"outcome": "gateway_response_denied"}))
        self.gateway.mode = "timeout"
        self.assertEqual(self.call(), (504, {"outcome": "gateway_timeout"}))
        self.assertEqual(self.effects(), ((2, 30), 2, 0))

    def test_readiness_fixed_no_inference_no_credentials_no_raw_errors(self):
        transport = LocalBifrostTransport(self.cfg, self.gateway_port, KEY)
        for mode, state, reason in (("normal", "available", "expected_response"),
                ("unavailable", "unavailable", "not_ready"), ("redirect", "unknown", "invalid_response"),
                ("stores", "unknown", "invalid_response"), ("disabled", "unknown", "invalid_response"),
                ("empty", "unknown", "invalid_response"), ("duplicate", "unknown", "invalid_response"),
                ("oversize", "unknown", "invalid_response")):
            self.gateway.health_mode = mode
            observed = asyncio.run(transport.probe())
            self.assertEqual((observed.scope_id, observed.generation, observed.state, observed.reason),
                             (self.cfg.scope_id, self.cfg.generation, state, reason))
            self.assertEqual(observed.control_effectiveness, "not_assessed")
            self.assertNotIn("private-sentinel", repr(observed))
        self.assertEqual(self.gateway.health_calls, 8)
        self.assertEqual(self.effects(), ((0, 0), 0, 0))

    def test_transport_and_authority_reject_provider_and_key_substitution(self):
        lite_raw = config()
        lite_raw["routes"][0]["limits"]["timeout_seconds"] = 1
        lite = parse(lite_raw)
        for key in (LITELLM_KEY, self.token.encode(), UPSTREAM_KEY, b"sk-bf-short"):
            with self.assertRaisesRegex(ModelTransportError, "^gateway_credential_denied$"):
                LocalBifrostTransport(self.cfg, self.gateway_port, key)
        with self.assertRaises(ModelTransportError):
            LocalBifrostTransport(lite, self.gateway_port, KEY)
        with self.assertRaises(ModelTransportError):
            LocalBifrostIngress(self.cfg, ApprovalStore(self.directory),
                                gateway_port=self.gateway_port, gateway_key=KEY)
        with self.assertRaises(ModelTransportError):
            LocalLiteLLMTransport(lite, self.gateway_port, KEY)
        self.activate()
        prepared = self.store._prepare(self.cfg, payload(), self.auth).request
        self.assertEqual(prepared.gateway, "bifrost")
        for transport, request in (
            (LocalBifrostTransport(self.cfg, self.gateway_port, KEY), replace(prepared, gateway="litellm")),
            (LocalLiteLLMTransport(lite, self.gateway_port, LITELLM_KEY), prepared),
        ):
            with self.assertRaisesRegex(ModelTransportError, "^fixture_dispatch_denied$"):
                asyncio.run(transport.dispatch(request))
        with self.assertRaisesRegex(FixtureError, "^fixture_dispatch_denied$"):
            SyntheticModelBackend(lite).dispatch(prepared)
        self.assertEqual(self.effects(), ((1, 15), 0, 0))

    def test_cross_provider_same_generation_cannot_reset_or_reuse_authority(self):
        self.activate()
        self.assertEqual(self.call()[0], 200)
        lite_raw = config("litellm")
        lite_raw["routes"][0]["limits"]["timeout_seconds"] = 1
        lite = parse(lite_raw)
        other_store = ApprovalStore(self.directory)
        self.assertEqual(other_store._prepare(lite, payload(), self.auth).outcome, "generation_denied")
        self.assertEqual(other_store._prepare(self.cfg, payload(), self.auth).outcome, "fixture_config_denied")
        self.assertEqual(self.store._prepare(lite, payload(), self.auth).outcome, "fixture_config_denied")
        with self.assertRaisesRegex(ApprovalError, "^generation_conflict$"):
            other_store.approve(lite, previous=GEN)
        self.assertEqual(self.effects(), ((1, 15), 1, 1))
        lite_raw["generation"] = "b" * 32
        rotated = parse(lite_raw)
        other_store.approve(rotated, previous=GEN)
        self.denied(403, "generation_denied")
        self.assertEqual(other_store._prepare(rotated, payload(), self.auth).outcome, "identity_or_scope_denied")
        with self.assertRaisesRegex(ApprovalError, "^generation_conflict$"):
            self.store.approve(self.cfg, previous="b" * 32)

    def test_expiry_revocation_and_cross_scope(self):
        self.activate()
        other_raw = config("bifrost")
        other_raw["scope_id"] = "lab-two"
        other = parse(other_raw)
        self.store.approve(other)
        other_token = self.store.issue(other, "agent-one")
        self.store.transition(other, "agent-one", "draft", "active")
        self.store.policy(other, "agent-one", "chat", True)
        self.denied(401, "identity_or_scope_denied", auth="Bearer " + other_token)
        with patch("dashboard.backend.model_approval.time.time", return_value=10**12):
            self.denied(401, "identity_or_scope_denied")
        self.store.revoke(self.cfg)
        self.denied(403, "generation_denied")

    def test_bifrost_authority_denies_invalid_staged_intent(self):
        for raw in (config("none"), config("litellm"), config("bifrost", "commercial"),
                    config("bifrost") | {"generation": "0" * 32}):
            with self.assertRaisesRegex(ApprovalError, "^fixture_config_denied$"):
                self.store.approve(parse(raw))
        raw = config("bifrost")
        raw["routes"][0]["model"] = "openai/fixture-chat"
        with self.assertRaisesRegex(ApprovalError, "^fixture_config_denied$"):
            self.store.approve(parse(raw))
        for port in (0, 65536, "8080", True):
            with self.assertRaisesRegex(ModelTransportError, "^gateway_destination_denied$"):
                LocalBifrostTransport(self.cfg, port, KEY)
        self.assertEqual(self.effects(), ((0, 0), 0, 0))

    def test_concurrent_bifrost_admissions_atomic_and_no_reopen_reset(self):
        self.activate()
        def reserve(_):
            return BifrostApprovalStore(self.directory)._prepare(self.cfg, payload(), self.auth).outcome
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(reserve, range(8)))
        self.assertEqual(results.count("reserved"), 3)
        self.assertTrue(set(results) <= {"reserved", "budget_denied", "authority_unavailable"})
        self.denied(429, "budget_denied")
        self.assertEqual(self.effects(), ((3, 45), 0, 0))


if __name__ == "__main__":
    unittest.main()
