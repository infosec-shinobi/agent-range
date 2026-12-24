import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from dashboard.backend.model_gateway_contract import (
    Admission, ContractError, RoutePolicyDecision, TrustedAgent, admit,
    capability_matrix, offline_default, parse_config,
)

GEN = "a" * 32


def config(gateway="litellm", upstream="synthetic"):
    real = upstream != "synthetic"
    return {
        "schema_version": 1, "scope_id": "lab-one", "generation": GEN,
        "gateway": gateway,
        "routes": [] if gateway == "none" else [{
            "route_id": "chat", "agent_ids": ["agent-one"], "upstream": upstream,
            "model": "fixture-chat" if not real else "test-chat",
            "endpoint": "https://model.example.invalid/v1" if real else None,
            "credential_ref": "secret:model-test" if upstream == "commercial" else None,
            "allow_real_calls": real,
            "limits": {"timeout_seconds": 15, "max_input_tokens": 100, "max_output_tokens": 20,
                       "max_requests": 3, "max_total_tokens": 360,
                       "max_cost_cents": 100 if upstream == "commercial" else 0},
        }],
    }


def parse(raw):
    return parse_config(json.dumps(raw).encode())


class ModelGatewayContractTests(unittest.TestCase):
    def test_default_no_network_or_model(self):
        with patch("socket.socket", side_effect=AssertionError("network forbidden")):
            cfg = offline_default("lab-one", GEN)
            self.assertEqual(cfg, parse(config("none")))
            self.assertEqual(admit(cfg, None, "chat", decision=None,
                                   input_tokens=1, output_tokens=1).reason, "model_disabled")

    def test_repository_examples_validate(self):
        examples = Path(__file__).resolve().parents[2] / "infrastructure" / "model-gateway"
        self.assertEqual(parse_config((examples / "offline.example.json").read_bytes()).gateway, "none")
        cfg = parse_config((examples / "synthetic.example.json").read_bytes())
        self.assertEqual(cfg.routes[0].upstream, "synthetic")
        self.assertFalse(cfg.routes[0].allow_real_calls)

    def test_gateway_upstream_matrix_is_intent_only(self):
        with patch("socket.socket", side_effect=AssertionError("network forbidden")):
            for gateway in ("litellm", "bifrost"):
                for upstream in ("synthetic", "commercial", "self_hosted"):
                    with self.subTest(gateway=gateway, upstream=upstream):
                        cfg = parse(config(gateway, upstream))
                        self.assertEqual(cfg.gateway, gateway)
                        self.assertEqual(cfg.routes[0].upstream, upstream)
        for row in capability_matrix():
            self.assertEqual(row["health"], "not_observed")
            self.assertEqual(row["control_effectiveness"], "not_assessed")
        self.assertEqual(capability_matrix()[1]["implementation"], "planned")

    def test_strict_shape_version_and_size(self):
        for raw in (b"", b" " * 65537, b"{", b"\xff", b'{"routes":[],"routes":[]}',
                    b"[" * 2000 + b"]" * 2000):
            with self.subTest(size=len(raw)), self.assertRaises(ContractError):
                parse_config(raw)
        for k, v in (("schema_version", True), ("schema_version", 2), ("gateway", "auto"),
                     ("scope_id", "../lab"), ("generation", "latest"), ("routes", {})):
            with self.subTest(k=k, v=v), self.assertRaises(ContractError):
                parse(config() | {k: v})
        with self.assertRaises(ContractError):
            parse(config() | {"api_key": "must-not-leak"})

    def test_consistency_and_route_uniqueness(self):
        base = config()
        for raw in (base | {"gateway": "none"}, base | {"routes": []},
                    base | {"routes": base["routes"] * 2}):
            with self.assertRaises(ContractError):
                parse(raw)
        for agents in ([], ["agent-one", "agent-one"], ["*"], [True]):
            raw = config()
            raw["routes"][0]["agent_ids"] = agents
            with self.assertRaises(ContractError):
                parse(raw)

    def test_synthetic_rejects_real_inputs(self):
        for k, v in (("endpoint", "https://model.example.invalid"), ("allow_real_calls", True),
                     ("credential_ref", "secret:other"), ("api_key", "dummy")):
            raw = config()
            raw["routes"][0][k] = v
            with self.subTest(k=k), self.assertRaises(ContractError):
                parse(raw)

    def test_real_consent_and_commercial_reference_required(self):
        for k, v in (("allow_real_calls", False), ("allow_real_calls", 1),
                     ("credential_ref", None), ("credential_ref", "not-a-reference"),
                     ("endpoint", None)):
            raw = config(upstream="commercial")
            raw["routes"][0][k] = v
            with self.subTest(k=k), self.assertRaises(ContractError) as caught:
                parse(raw)
            self.assertNotIn("not-a-reference", str(caught.exception))
        raw = config(upstream="commercial")
        raw["routes"][0]["limits"]["max_cost_cents"] = 0
        with self.assertRaises(ContractError):
            parse(raw)

    def test_self_hosted_tls_or_literal_loopback_optional_ref(self):
        raw = config(upstream="self_hosted")
        for endpoint in ("http://127.0.0.1:11434/v1", "http://[::1]:11434/v1",
                         "https://models.example.invalid/v1"):
            raw["routes"][0]["endpoint"] = endpoint
            self.assertEqual(parse(raw).routes[0].endpoint, endpoint)
        raw["routes"][0]["credential_ref"] = "secret:local-test"
        self.assertEqual(parse(raw).routes[0].credential_ref, "secret:local-test")

    def test_reject_ambiguous_and_insecure_endpoints(self):
        for endpoint in ("http://models.example.invalid", "http://localhost:11434",
                         "https://a:b@model.example.invalid", "https://model.example.invalid?key=sentinel",
                         "https://model.example.invalid#x", "https://model.example.invalid/%2e",
                         "https://model.example.invalid/../v1", "https://model.example.invalid:99999",
                         "https://model.example.invalid:0", "http://[::1]extra/v1", "https://model.example.invalid\\evil",
                         " https://model.example.invalid", "file:///tmp/model"):
            raw = config(upstream="self_hosted")
            raw["routes"][0]["endpoint"] = endpoint
            with self.subTest(endpoint=endpoint), self.assertRaises(ContractError) as caught:
                parse(raw)
            self.assertNotIn(endpoint, str(caught.exception))
        raw = config(upstream="commercial")
        raw["routes"][0]["endpoint"] = "http://127.0.0.1:11434/v1"
        with self.assertRaises(ContractError):
            parse(raw)

    def test_limits_strict_and_bounded(self):
        for key, value in (("timeout_seconds", 0), ("timeout_seconds", 121),
                           ("max_input_tokens", True), ("max_output_tokens", 32769),
                           ("max_requests", 1001), ("max_total_tokens", 119),
                           ("max_cost_cents", 1)):
            raw = config()
            raw["routes"][0]["limits"][key] = value
            with self.subTest(key=key), self.assertRaises(ContractError):
                parse(raw)

    def test_admission_requires_exact_active_identity_and_policy(self):
        cfg = parse(config())
        agent = TrustedAgent("lab-one", GEN, "agent-one", True)
        decision = RoutePolicyDecision("lab-one", GEN, "agent-one", "chat", True)
        def check(a=agent, d=decision, route="chat", inp=1, out=1):
            return admit(cfg, a, route, decision=d, input_tokens=inp, output_tokens=out)
        self.assertEqual(check(), Admission(True, "contract_checks_passed"))
        for a in (None, TrustedAgent("lab-two", GEN, "agent-one", True),
                  TrustedAgent("lab-one", "b" * 32, "agent-one", True),
                  TrustedAgent("lab-one", GEN, "agent-one", False),
                  TrustedAgent("lab-one", GEN, "other", True)):
            self.assertFalse(check(a=a).allowed)
        for d in (None, RoutePolicyDecision("lab-one", GEN, "agent-one", "other", True),
                  RoutePolicyDecision("lab-one", GEN, "agent-one", "chat", False),
                  RoutePolicyDecision("lab-two", GEN, "agent-one", "chat", True),
                  RoutePolicyDecision("lab-one", "b" * 32, "agent-one", "chat", True),
                  RoutePolicyDecision("lab-one", GEN, "other", "chat", True)):
            self.assertFalse(check(d=d).allowed)
        self.assertFalse(check(route="unapproved").allowed)
        for inp, out in ((0, 1), (101, 1), (1, 21), (True, 1)):
            self.assertEqual(check(inp=inp, out=out).reason, "call_limits_denied")

    def test_diagnostics_and_projection_omit_private_fields(self):
        cfg = parse(config(upstream="commercial"))
        projection = repr(cfg) + repr(cfg.routes[0]) + json.dumps(capability_matrix())
        for marker in ("model.example.invalid", "secret:model-test", "agent-one", "test-chat"):
            self.assertNotIn(marker, projection)
        raw = copy.deepcopy(config())
        raw["routes"][0]["credential_ref"] = "raw-key-marker"
        with self.assertRaises(ContractError) as error:
            parse(raw)
        self.assertNotIn("raw-key-marker", str(error.exception))


if __name__ == "__main__":
    unittest.main()
