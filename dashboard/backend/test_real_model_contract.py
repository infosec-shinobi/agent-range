"""No actual real provider, resolver, transport or budget authority."""
import copy
from dataclasses import replace
import hashlib
import json
import unittest
from unittest.mock import patch

from dashboard.backend.model_gateway_contract import ContractError, RoutePolicyDecision, TrustedAgent
from dashboard.backend.model_provider import SyntheticModelRunner
from dashboard.backend.real_model_contract import (
    MICROUSD_PER_CENT, PlanResult, TrustedInputBound, parse_real_approval,
    plan_reservation, reservation_evidence,
)
from dashboard.backend.test_model_gateway_contract import GEN, config


def envelope(gateway="litellm", upstream="commercial"):
    cfg = config(gateway, upstream)
    return {"schema_version": 1, "config": cfg, "reviews": [{
        "route_id": "chat", "protocol": "openai_chat_completions_v1",
        "authentication": "bearer" if upstream == "commercial" else "none",
        "meter_review_sha256": "1" * 64, "pricing_review_sha256": "2" * 64,
        "pricing": {"input_microusd_per_million": 3_000_000,
                    "output_microusd_per_million": 10_000_000,
                    "fixed_microusd_per_request": 1,
                    "billing_quantum_microusd": 10} if upstream == "commercial" else {
                        "input_microusd_per_million": 0, "output_microusd_per_million": 0,
                        "fixed_microusd_per_request": 0, "billing_quantum_microusd": 1},
    }]}


def parse(value):
    return parse_real_approval(json.dumps(value).encode())


def payload(**overrides):
    return json.dumps({"route_id": "chat", "prompt": "private-prompt-sentinel",
                       "max_output_tokens": 7} | overrides).encode()


class RealModelContractTests(unittest.TestCase):
    def setUp(self):
        self.intent = parse(envelope())
        self.raw = payload()
        self.agent = TrustedAgent("lab-one", GEN, "agent-one", True)
        self.decision = RoutePolicyDecision("lab-one", GEN, "agent-one", "chat", True)
        self.bound = TrustedInputBound(self.intent.binding, "chat",
                                       hashlib.sha256(self.raw).hexdigest(), "1" * 64, 11)

    def plan(self, **options):
        return plan_reservation(**({"intent": self.intent, "raw": self.raw,
                                    "active_binding": self.intent.binding, "agent": self.agent,
                                    "decision": self.decision, "bound": self.bound} | options))

    def test_exact_bound_conservative_integer_rounding_and_safe_projection(self):
        with patch("socket.socket", side_effect=AssertionError("network")), \
             patch("sqlite3.connect", side_effect=AssertionError("storage")):
            result = self.plan()
            self.assertEqual(result.reason, "reservation_planned")
            plan = result.plan
            # 11*3 = 33 -> 40, 7*10 = 70, fixed 1 -> 10.
            self.assertEqual((plan.requests, plan.input_tokens, plan.output_tokens,
                              plan.total_tokens, plan.cost_microusd), (1,11,7,18,120))
            self.assertEqual((plan.agent_id, plan.request_sha256, plan.approval_binding),
                             (self.agent.agent_id, hashlib.sha256(self.raw).hexdigest(), self.intent.binding))
            evidence = reservation_evidence(result)
            self.assertEqual(evidence, {"schema_version":1,"event":"real_reservation_plan",
                "outcome":"reservation_planned","budget_state":"not_reserved",
                "dispatch_state":"not_executed","qualification":"not_assessed",
                "scope_id":"lab-one","generation":GEN,"route_id":"chat",
                "proposed_requests":1,"proposed_input_tokens":11,"proposed_output_tokens":7,
                "proposed_cost_microusd":120})
            for marker in ("private-prompt-sentinel", "test-chat", "model.example.invalid",
                           "secret:model-test", "agent-one", "1"*64, "2"*64, self.intent.binding,
                           hashlib.sha256(self.raw).hexdigest()):
                self.assertNotIn(marker, repr(self.intent)+repr(self.bound)+repr(result)+json.dumps(evidence))

    def test_diy_and_both_gateway_intents_without_network(self):
        for gateway in ("litellm", "bifrost"):
            for upstream in ("commercial", "self_hosted"):
                with self.subTest(gateway=gateway, upstream=upstream), \
                     patch("socket.socket", side_effect=AssertionError("network")):
                    intent = parse(envelope(gateway, upstream))
                    result = self.plan(intent=intent, active_binding=intent.binding,
                                       bound=replace(self.bound, approval_binding=intent.binding))
                    self.assertEqual(result.reason, "reservation_planned")
                    self.assertEqual(result.plan.cost_microusd, 0 if upstream=="self_hosted" else 120)
                    self.assertEqual(SyntheticModelRunner(intent.config).invoke(
                        self.raw, agent=self.agent, decision=self.decision).outcome, "fixture_config_denied")

    def test_exact_generation_and_binding_changes(self):
        for key, value in (("generation", "b"*32), ("scope_id", "lab-two"),
                           ("gateway", "bifrost")):
            raw = envelope()
            raw["config"][key] = value
            other = parse(raw)
            self.assertNotEqual(other.binding,self.intent.binding)
            self.assertEqual(self.plan(intent=other).reason,"real_approval_denied")
        for key, value in (("endpoint","https://other.example.invalid/v1"),
                           ("credential_ref","secret:other"),("model","other-model"),
                           ("agent_ids",["agent-one","agent-two"])):
            raw = envelope()
            raw["config"]["routes"][0][key] = value
            self.assertNotEqual(parse(raw).binding,self.intent.binding)
        for key in ("meter_review_sha256","pricing_review_sha256"):
            raw = envelope()
            raw["reviews"][0][key] = "3"*64
            self.assertNotEqual(parse(raw).binding,self.intent.binding)
        raw = envelope()
        raw["reviews"][0]["pricing"]["billing_quantum_microusd"] = 1
        self.assertNotEqual(parse(raw).binding,self.intent.binding)
        self.assertEqual(self.plan(active_binding=None).reason,"real_approval_denied")

    def test_strict_review_shape_no_synthetic_mixed_or_implicit_consent(self):
        for mutation in (
            lambda d:d.update(schema_version=True),
            lambda d:d.update(extra="private-sentinel"),
            lambda d:d.update(config=config("none")),
            lambda d:d.update(config=config(upstream="synthetic")),
            lambda d:d["config"].update(generation="0"*32),
            lambda d:d["config"]["routes"][0].update(allow_real_calls=False),
            lambda d:d["config"]["routes"].append(config(upstream="synthetic")["routes"][0]|{"route_id":"fixture"}),
            lambda d:d.update(reviews=[]),
            lambda d:d.update(reviews=d["reviews"]*2),
            lambda d:d["reviews"][0].update(route_id="other"),
            lambda d:d["reviews"][0].update(protocol="auto"),
            lambda d:d["reviews"][0].update(authentication="none"),
            lambda d:d["reviews"][0].update(meter_review_sha256="0"*64),
            lambda d:d["reviews"][0].update(pricing_review_sha256="private-sentinel"),
            lambda d:d["reviews"][0].update(api_key="private-sentinel"),
        ):
            value = envelope()
            mutation(value)
            with self.assertRaises(ContractError) as caught:
                parse(value)
            self.assertNotIn("private-sentinel",str(caught.exception))
        for raw in (b"",b" "*131_073,b"{",b"\xff",b'{"schema_version":1,"schema_version":1}'):
            with self.assertRaises(ContractError):
                parse_real_approval(raw)

    def test_cost_validation_and_explicit_unauthenticated_diy(self):
        for key,value in (("input_microusd_per_million",True),("output_microusd_per_million",-1),
                          ("fixed_microusd_per_request",1.0),("billing_quantum_microusd",0),
                          ("billing_quantum_microusd",10**7)):
            raw = envelope()
            raw["reviews"][0]["pricing"][key] = value
            with self.assertRaises(ContractError):
                parse(raw)
        raw = envelope()
        raw["reviews"][0]["pricing"].update(input_microusd_per_million=0,
            output_microusd_per_million=0,fixed_microusd_per_request=0)
        with self.assertRaises(ContractError):
            parse(raw)
        raw = envelope(upstream="self_hosted")
        raw["config"]["routes"][0]["credential_ref"]="secret:local"
        with self.assertRaises(ContractError):
            parse(raw)
        raw["reviews"][0]["authentication"]="bearer"
        self.assertEqual(parse(raw).reviews[0].authentication,"bearer")

    def test_cost_bound_denies_single_call_beyond_consent(self):
        raw = envelope()
        raw["config"]["routes"][0]["limits"]["max_cost_cents"]=1
        raw["reviews"][0]["pricing"].update(input_microusd_per_million=1_000_000_000,
            output_microusd_per_million=0,fixed_microusd_per_request=0)
        intent = parse(raw)
        bound=replace(self.bound,approval_binding=intent.binding,input_tokens_upper_bound=10)
        result=self.plan(intent=intent,active_binding=intent.binding,bound=bound)
        self.assertEqual(result.plan.cost_microusd,MICROUSD_PER_CENT)
        self.assertEqual(self.plan(intent=intent,active_binding=intent.binding,
                                  bound=replace(bound,input_tokens_upper_bound=11)).reason,
                         "cost_bound_denied")

    def test_meter_required_exact_request_route_review_and_limits(self):
        for bound in (None,replace(self.bound,approval_binding="f"*64),
                      replace(self.bound,route_id="other"),replace(self.bound,request_sha256="f"*64),
                      replace(self.bound,meter_review_sha256="f"*64),
                      replace(self.bound,input_tokens_upper_bound=True),
                      replace(self.bound,input_tokens_upper_bound=0)):
            self.assertEqual(self.plan(bound=bound).reason,"metering_denied")
        self.assertEqual(self.plan(raw=payload(prompt="different")).reason,"metering_denied")
        self.assertEqual(self.plan(bound=replace(self.bound,input_tokens_upper_bound=101)).reason,
                         "call_limits_denied")
        self.assertEqual(self.plan(raw=payload(stream=True)).reason,"invalid_request")
        self.assertEqual(self.plan(raw=payload(max_output_tokens=21)).reason,"call_limits_denied")

    def test_identity_and_route_policy_before_metering(self):
        for agent in (None,replace(self.agent,active=False),replace(self.agent,scope_id="lab-two"),
                      replace(self.agent,generation="b"*32)):
            self.assertEqual(self.plan(agent=agent,bound=None).reason,"identity_or_scope_denied")
        for decision in (None,replace(self.decision,allowed=False),replace(self.decision,route_id="other"),
                         replace(self.decision,scope_id="lab-two"),replace(self.decision,agent_id="other")):
            self.assertEqual(self.plan(decision=decision,bound=None).reason,"route_denied")
        self.assertEqual(self.plan(raw=payload(route_id="private-sentinel"),bound=None).reason,"route_denied")
        self.assertNotIn("private-sentinel",json.dumps(reservation_evidence(
            self.plan(raw=payload(route_id="private-sentinel"),bound=None))))

    def test_review_inventory_and_no_unreviewed_route(self):
        raw = envelope()
        second=copy.deepcopy(raw["config"]["routes"][0])
        second["route_id"]="other"
        raw["config"]["routes"].append(second)
        with self.assertRaises(ContractError):
            parse(raw)
        raw["reviews"].append(copy.deepcopy(raw["reviews"][0])|{"route_id":"other"})
        intent=parse(raw)
        self.assertEqual(len(intent.reviews),2)
        raw["reviews"].reverse()
        self.assertEqual(parse(raw).binding,intent.binding)
        # Same intent can contain multiple independently reviewed routes;
        # policy and meter bound for chat cannot authorize other.
        self.assertEqual(self.plan(intent=intent,active_binding=intent.binding,
                                   raw=payload(route_id="other")).reason,"route_denied")

    def test_forged_dataclass_or_unsanitized_reason_fails_closed(self):
        intent=replace(self.intent,reviews=(replace(self.intent.reviews[0],protocol="invalid"),))
        self.assertEqual(self.plan(intent=intent,active_binding=intent.binding).reason,
                         "real_approval_denied")
        self.assertEqual(reservation_evidence(PlanResult("raw-private-sentinel"))["outcome"],
                         "real_approval_denied")
        self.assertEqual(reservation_evidence(PlanResult("reservation_planned"))["outcome"],
                         "real_approval_denied")
        plan=self.plan().plan
        self.assertEqual(reservation_evidence(PlanResult("reservation_planned",
                            replace(plan,scope_id="https://private-sentinel")))["outcome"],
                         "real_approval_denied")


if __name__ == "__main__":
    unittest.main()
