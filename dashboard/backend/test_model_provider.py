"""Actual local fixture calls and durable effect checks; no model or network."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.model_gateway_contract import (
    RoutePolicyDecision, TrustedAgent, offline_default,
)
from dashboard.backend.model_provider import (
    FIXTURE_TEXT, MAX_REQUEST_BYTES, FixtureError, ProviderRequest,
    SyntheticBudget, SyntheticModelBackend, SyntheticModelRunner, parse_request,
)
from dashboard.backend.test_model_gateway_contract import GEN, config, parse


def payload(prompt="hello", limit=10, route="chat", **extra):
    return json.dumps({"route_id": route, "prompt": prompt,
                       "max_output_tokens": limit, **extra}).encode()


class SyntheticProviderTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "budget.sqlite"
        self.cfg = parse(config())
        self.agent = TrustedAgent("lab-one", GEN, "agent-one", True)
        self.decision = RoutePolicyDecision("lab-one", GEN, "agent-one", "chat", True)
        # No network or DNS even when a valid external configuration is supplied.
        for target in ("socket.socket", "socket.getaddrinfo"):
            p = patch(target, side_effect=AssertionError("unexpected network"))
            p.start()
            self.addCleanup(p.stop)
        SyntheticBudget.provision(self.path, self.cfg)
        self.runner = SyntheticModelRunner(self.cfg, self.path)

    def call(self, raw=None, *, runner=None, **kwargs):
        return (runner or self.runner).invoke(
            payload() if raw is None else raw,
            agent=kwargs.get("agent", self.agent),
            decision=kwargs.get("decision", self.decision),
        )

    def usage(self, path=None, route="chat"):
        with closing(sqlite3.connect(path or self.path)) as db:
            return db.execute("SELECT requests,tokens FROM usage WHERE route=?", (route,)).fetchone()

    def assert_no_dispatch(self, outcome, raw=None, **kwargs):
        before = self.usage(), self.runner.request_count("chat")
        self.assertEqual(self.call(raw, **kwargs).outcome, outcome)
        self.assertEqual((self.usage(), self.runner.request_count("chat")), before)

    def test_deterministic_response_and_independent_effect(self):
        first = self.call()
        second = self.call()
        self.assertEqual(first.outcome, "synthetic_response")
        self.assertEqual(first, second)
        self.assertEqual(first.response.text, FIXTURE_TEXT[:10])
        self.assertEqual((first.response.input_tokens, first.response.output_tokens), (5, 10))
        self.assertEqual(self.runner.request_count("chat"), 2)
        self.assertEqual(self.usage(), (2, 30))

    def test_no_model_default_has_no_effect_even_with_payload(self):
        disabled = SyntheticModelRunner(offline_default("lab-one", GEN))
        self.assertEqual(self.call(runner=disabled).outcome, "model_disabled")
        self.assertEqual(disabled.request_count("chat"), 0)
        self.assertEqual(self.usage(), (0, 0))

    def test_identity_lifecycle_scope_and_policy_denials(self):
        for agent in (None, TrustedAgent("lab-one", GEN, "agent-one", False),
                      TrustedAgent("other", GEN, "agent-one", True),
                      TrustedAgent("lab-one", "b"*32, "agent-one", True)):
            self.assert_no_dispatch("identity_or_scope_denied", agent=agent)
        self.assert_no_dispatch("route_denied", agent=TrustedAgent("lab-one", GEN, "other", True))
        for decision in (None, RoutePolicyDecision("lab-one", GEN, "agent-one", "chat", False),
                         RoutePolicyDecision("other", GEN, "agent-one", "chat", True),
                         RoutePolicyDecision("lab-one", "b"*32, "agent-one", "chat", True),
                         RoutePolicyDecision("lab-one", GEN, "other", "chat", True),
                         RoutePolicyDecision("lab-one", GEN, "agent-one", "other", True)):
            self.assert_no_dispatch("route_denied", decision=decision)
        self.assert_no_dispatch("route_denied", payload(route="other"))

    def test_strict_payload_and_independent_byte_limits(self):
        for raw in (b"", b"x"*(MAX_REQUEST_BYTES+1), b"\xff", b"[]",
                    b'{"route_id":"chat","route_id":"other","prompt":"a","max_output_tokens":1}',
                    b'{"route_id":"chat","prompt":"\\ud800","max_output_tokens":1}',
                    payload(prompt=""), payload(limit=True), payload(limit=0),
                    payload(limit=32769), payload(model="override"), payload(stream=True),
                    payload(endpoint="https://example.invalid"), payload(api_key="sentinel"),
                    payload(headers={}), payload(agent_id="agent-one"), payload(tools=[])):
            with self.subTest(size=len(raw)):
                self.assert_no_dispatch("invalid_request", raw)
        self.assert_no_dispatch("call_limits_denied", payload(prompt="é"*51))
        self.assert_no_dispatch("call_limits_denied", payload(limit=21))
        result = self.call(payload(prompt="é"*50, limit=1))
        self.assertEqual(result.response.input_tokens, 100)
        self.assertEqual(result.response.text, "S")

    def test_real_upstreams_never_resolve_or_dispatch(self):
        for upstream in ("commercial", "self_hosted"):
            cfg = parse(config(upstream=upstream))
            real = SyntheticModelRunner(cfg, self.path)
            self.assertEqual(self.call(runner=real).outcome, "fixture_config_denied")
            self.assertEqual(real.request_count("chat"), 0)
            with self.assertRaisesRegex(FixtureError, "^fixture_config_denied$"):
                SyntheticBudget.provision(self.path.parent / upstream, cfg)
            self.assertFalse((self.path.parent / upstream).exists())
        self.assertEqual(self.usage(), (0, 0))

    def test_request_budget_persists_and_provision_cannot_reset(self):
        for _ in range(3):
            self.assertEqual(self.call().outcome, "synthetic_response")
        self.assert_no_dispatch("budget_denied")
        reopened = SyntheticModelRunner(self.cfg, self.path)
        self.assertEqual(self.call(runner=reopened).outcome, "budget_denied")
        self.assertEqual(reopened.request_count("chat"), 0)
        with self.assertRaisesRegex(FixtureError, "^budget_unavailable$"):
            SyntheticBudget.provision(self.path, self.cfg)
        self.assertEqual(self.usage(), (3, 45))

    def test_token_budget_upper_bound_not_reported_usage(self):
        raw = config()
        raw["routes"][0]["limits"].update(max_total_tokens=164, max_output_tokens=64)
        cfg = parse(raw)
        path = self.path.parent / "token.sqlite"
        SyntheticBudget.provision(path, cfg)
        runner = SyntheticModelRunner(cfg, path)
        self.assertEqual(self.call(payload(prompt="a"*100, limit=64), runner=runner).outcome,
                         "synthetic_response")
        self.assertEqual(self.call(payload(prompt="a", limit=1), runner=runner).outcome,
                         "budget_denied")
        self.assertEqual(self.usage(path), (1, 164))
        self.assertEqual(runner.request_count("chat"), 1)

    def test_atomic_concurrent_reservations_across_connections(self):
        runners = [SyntheticModelRunner(self.cfg, self.path) for _ in range(12)]
        with ThreadPoolExecutor(max_workers=12) as pool:
            outcomes = list(pool.map(lambda r: self.call(runner=r).outcome, runners))
        self.assertEqual(outcomes.count("synthetic_response"), 3)
        self.assertTrue(set(outcomes) <= {"synthetic_response", "budget_denied", "budget_unavailable"})
        self.assertEqual(sum(r.request_count("chat") for r in runners), 3)
        self.assertEqual(self.usage(), (3, 45))

    def test_busy_budget_fails_closed_without_dispatch(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("BEGIN IMMEDIATE")
            self.assertEqual(self.call().outcome, "budget_unavailable")
            self.assertEqual(self.runner.request_count("chat"), 0)
            db.rollback()
        self.assertEqual(self.usage(), (0, 0))
        self.assertEqual(self.call().outcome, "synthetic_response")

    def test_bifrost_intent_uses_same_offline_fixture_not_gateway(self):
        cfg = parse(config(gateway="bifrost"))
        path = self.path.parent / "bifrost.sqlite"
        SyntheticBudget.provision(path, cfg)
        runner = SyntheticModelRunner(cfg, path)
        self.assertEqual(self.call(runner=runner).response.text, FIXTURE_TEXT[:10])
        self.assertEqual(runner.request_count("chat"), 1)
        self.assertEqual(self.usage(path), (1, 15))
        self.assertEqual(self.usage(), (0, 0))

    def test_missing_corrupt_or_changed_ledger_fails_closed(self):
        missing = self.path.parent / "missing.sqlite"
        for path in (None, missing):
            runner = SyntheticModelRunner(self.cfg, path)
            self.assertEqual(self.call(runner=runner).outcome, "budget_unavailable")
            self.assertEqual(runner.request_count("chat"), 0)
        self.assertFalse(missing.exists())
        broken = self.path.parent / "broken.sqlite"
        broken.write_bytes(b"not sqlite")
        self.assertEqual(self.call(runner=SyntheticModelRunner(self.cfg, broken)).outcome,
                         "budget_unavailable")
        raw = config()
        raw["routes"][0]["limits"]["max_requests"] = 4
        self.assertEqual(self.call(runner=SyntheticModelRunner(parse(raw), self.path)).outcome,
                         "budget_unavailable")
        self.assertEqual(self.usage(), (0, 0))

    def test_bound_scope_generation_and_separate_route_windows(self):
        raw = config()
        raw["scope_id"], raw["generation"] = "lab-two", "b"*32
        second = dict(raw["routes"][0], route_id="second")
        raw["routes"].append(second)
        cfg = parse(raw)
        agent = TrustedAgent("lab-two", "b"*32, "agent-one", True)
        policy = RoutePolicyDecision("lab-two", "b"*32, "agent-one", "chat", True)
        wrong = SyntheticModelRunner(cfg, self.path)
        self.assertEqual(self.call(runner=wrong, agent=agent, decision=policy).outcome,
                         "budget_unavailable")
        path = self.path.parent / "scope-two.sqlite"
        SyntheticBudget.provision(path, cfg)
        separate = SyntheticModelRunner(cfg, path)
        self.assertEqual(self.call(runner=separate, agent=agent, decision=policy).outcome,
                         "synthetic_response")
        self.assertEqual(separate.request_count("chat"), 1)
        self.assertEqual(separate.request_count("second"), 0)
        self.assertEqual(self.usage(path, "second"), (0, 0))
        other_policy = RoutePolicyDecision("lab-two", "b"*32, "agent-one", "second", True)
        self.assertEqual(self.call(payload(route="second"), runner=separate, agent=agent,
                                   decision=other_policy).outcome, "synthetic_response")
        self.assertEqual(self.usage(path, "second"), (1, 15))
        self.assertEqual(self.usage(path), (1, 15))
        self.assertEqual(self.usage(), (0, 0))

    def test_dispatch_failure_is_not_retried_or_refunded(self):
        with patch.object(self.runner._adapter, "dispatch",
                          side_effect=FixtureError("private-provider-marker")) as dispatch:
            result = self.call()
            self.assertEqual(result.outcome, "fixture_dispatch_denied")
            self.assertEqual(dispatch.call_count, 1)
            self.assertNotIn("private-provider-marker", repr(result))
        self.assertEqual(self.usage(), (1, 15))
        self.assertEqual(self.runner.request_count("chat"), 0)

    def test_private_prompt_model_and_raw_output_not_in_reprs_or_ledger(self):
        prompt = "private-prompt-marker"
        result = self.call(payload(prompt=prompt, limit=10))
        self.assertEqual(result.outcome, "synthetic_response")
        self.assertNotIn(prompt, repr(parse_request(payload(prompt=prompt))))
        self.assertNotIn(prompt, repr(result))
        self.assertNotIn(result.response.text, repr(result))
        self.assertNotIn(prompt.encode(), self.path.read_bytes())

    def test_fixture_defensively_rejects_wrong_direct_dispatch_binding(self):
        adapter = SyntheticModelBackend(self.cfg)
        request = ProviderRequest("lab-two", GEN, "chat", "fixture-chat", "hello", 10, 15, "litellm")
        with self.assertRaisesRegex(FixtureError, "^fixture_dispatch_denied$"):
            adapter.dispatch(request)
        self.assertEqual(adapter.request_count("chat"), 0)


if __name__ == "__main__":
    unittest.main()
