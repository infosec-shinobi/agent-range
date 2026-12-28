"""Native commercial planning and denial effects; no provider network or key."""
from contextlib import closing
from dataclasses import asdict, replace
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend import real_model_cohere as cohere
from dashboard.backend.model_approval import ApprovalStore
from dashboard.backend.model_gateway_contract import ContractError, RoutePolicyDecision, TrustedAgent
from dashboard.backend.real_model_authority import CommittedReservation, RealApprovalStore
from dashboard.backend.real_model_contract import plan_reservation, reservation_evidence
from dashboard.backend.real_model_credentials import CredentialError, RealCredentialStore
from dashboard.backend.real_model_destination import DestinationError, DestinationReview, RealDestinationStore
from dashboard.backend.real_model_execution import ControlledRealModelExecutor
from dashboard.backend.real_model_meter import reviewed_meter_report
from dashboard.backend.real_model_protocol import (
    ProtocolError, bind_meter, prepare_request, parse_response, protocol_evidence,
)
from dashboard.backend.test_model_gateway_contract import GEN
from dashboard.backend.test_real_model_contract import envelope, parse, payload


def config(gateway="litellm"):
    value = envelope(gateway=gateway)
    route = value["config"]["routes"][0]
    route.update(model=cohere.COHERE_MODEL, endpoint=cohere.COHERE_ENDPOINT)
    route["limits"].update(max_input_tokens=128000, max_output_tokens=512,
                           max_total_tokens=385536, max_cost_cents=2)
    value["reviews"][0].update(protocol=cohere.COHERE_PROTOCOL,
        meter_review_sha256=cohere.METER_REVIEW, pricing_review_sha256=cohere.PRICING_REVIEW,
        pricing=asdict(cohere.PRICING))
    return value


def response():
    return {"id": "private-response-id", "finish_reason": "COMPLETE",
            "message": {"role": "assistant", "content": [{"type": "text", "text": "Hello!"}]},
            "usage": {"billed_units": {"input_tokens": 1, "output_tokens": 2},
                      "tokens": {"input_tokens": 71, "output_tokens": 3}}}


class CoherePlanningTests(unittest.TestCase):
    def setUp(self):
        self.intent = parse(config())
        self.raw = payload(prompt="Hello", max_output_tokens=512)
        self.prepared = prepare_request(self.intent, self.raw)
        self.report = reviewed_meter_report(self.intent, self.raw)
        self.bound = bind_meter(self.intent, self.raw, self.prepared, self.report)
        self.agent = TrustedAgent("lab-one", GEN, "agent-one", True)
        self.policy = RoutePolicyDecision("lab-one", GEN, "agent-one", "chat", True)
        self.item = CommittedReservation("a"*32, self.plan().plan)
        for target in ("socket.socket", "socket.getaddrinfo"):
            p = patch(target, side_effect=AssertionError("unexpected network"))
            p.start()
            self.addCleanup(p.stop)

    def plan(self, **kwargs):
        return plan_reservation(**(dict(intent=self.intent, raw=self.raw,
            active_binding=self.intent.binding, agent=self.agent, decision=self.policy,
            bound=self.bound) | kwargs))

    def observe(self, obj=None, **kwargs):
        if obj is None:
            obj = response()
        wire = obj if type(obj) is bytes else json.dumps(obj).encode()
        return parse_response(**(dict(intent=self.intent, raw=self.raw, prepared=self.prepared,
            reservation=self.item, response=wire) | kwargs))

    def test_canonical_native_canary_and_tariff(self):
        self.assertEqual(json.loads(self.prepared.body), {
            "model": "command-r7b-12-2024", "messages": [{"role": "user", "content": "Hello"}],
            "max_tokens": 512, "stream": False, "safety_mode": "STRICT", "tool_choice": "NONE"})
        self.assertEqual(self.report.input_tokens_upper_bound, 128000)
        p = self.plan()
        self.assertEqual((p.reason, p.plan.input_tokens, p.plan.output_tokens, p.plan.cost_microusd),
                         ("reservation_planned", 128000, 512, 4877))
        self.assertEqual(reservation_evidence(p)["budget_state"], "not_reserved")
        second = parse(config("bifrost"))
        self.assertNotEqual(second.binding, self.intent.binding)
        self.assertEqual(prepare_request(second, self.raw).body, self.prepared.body)

    def test_fixed_canary_only(self):
        for raw in (payload(prompt="Hello "), payload(prompt="hello"), payload(prompt="Hello\n"),
                    payload(prompt="Hello", max_output_tokens=513), payload(prompt="Hello", tools=[])):
            with self.subTest(raw=raw), self.assertRaises(ProtocolError):
                reviewed_meter_report(self.intent, raw)

    def test_partial_review_does_not_downgrade(self):
        for key, value in (("protocol", "openai_chat_completions_v1"),
                           ("meter_review_sha256", "1"*64), ("pricing_review_sha256", "2"*64),
                           ("pricing", asdict(replace(cohere.PRICING, output_microusd_per_million=1)))):
            doc = config()
            doc["reviews"][0][key] = value
            alternate = parse(doc)
            with self.subTest(key=key), self.assertRaises(ProtocolError):
                prepare_request(alternate, self.raw)
        for key, value in (("model", "command-r"), ("endpoint", "https://example.invalid/v2"),
                           ("endpoint", "https://api.cohere.ai:443/v2")):
            doc = config()
            doc["config"]["routes"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ContractError):
                parse(doc)

    def test_scope_policy_and_underbound(self):
        self.assertEqual(self.plan(bound=replace(self.bound, input_tokens_upper_bound=1)).reason,
                         "metering_denied")
        self.assertEqual(self.plan(agent=replace(self.agent, scope_id="lab-two")).reason,
                         "identity_or_scope_denied")
        self.assertEqual(self.plan(decision=replace(self.policy, allowed=False)).reason, "route_denied")
        self.assertEqual(self.plan(active_binding="0"*64).reason, "real_approval_denied")
        # The fixture's budget must be nonzero; zero consent is rejected.
        doc = config()
        doc["config"]["routes"][0]["limits"]["max_cost_cents"] = 0
        with self.assertRaises(ContractError):
            parse(doc)

    def test_native_usage_charges_total_without_cache_discount(self):
        obj = response()
        obj["usage"]["cached_tokens"] = 70
        obj["finish_reason"] = "MAX_TOKENS"
        r = self.observe(obj)
        self.assertEqual(r.outcome, "response_validated")
        self.assertEqual((r.usage.input_tokens, r.usage.output_tokens, r.usage.cost_microusd), (71, 3, 4))
        self.assertEqual(r.text, "Hello!")
        evidence = json.dumps(protocol_evidence(r)) + repr(r)
        for marker in ("Hello!", "private-response-id", self.intent.binding,
                       cohere.METER_REVIEW, cohere.PRICING_REVIEW):
            self.assertNotIn(marker, evidence)

    def test_overages_take_precedence_over_inconsistent_counters(self):
        for group, key, value in (("tokens", "input_tokens", 128001),
                                  ("billed_units", "output_tokens", 513),
                                  ("tokens", "output_tokens", 10**10),
                                  ("billed_units", "input_tokens", 128001)):
            obj = response()
            obj["usage"][group][key] = value
            with self.subTest(group=group, key=key):
                r = self.observe(obj)
                self.assertEqual(r.outcome, "usage_over_bound")
                self.assertIsNone(r.text)
                self.assertIsNotNone(r.usage)

    def test_unknown_and_uncertain_usage_never_releases(self):
        for group, key, value in (("billed_units", "input_tokens", 72),
                                  ("billed_units", "output_tokens", 4),
                                  ("tokens", "input_tokens", 128000),
                                  ("tokens", "output_tokens", True),
                                  ("tokens", "input_tokens", 0),
                                  ("tokens", "output_tokens", 3.0),
                                  ("tokens", "output_tokens", -1),
                                  ("tokens", "reasoning_tokens", 1)):
            obj = response()
            obj["usage"][group][key] = value
            with self.subTest(group=group, key=key):
                r = self.observe(obj)
                self.assertEqual((r.outcome, r.text, r.usage), ("response_denied", None, None))
        for mutate in (lambda r: r["usage"].pop("billed_units"),
                       lambda r: r.update(meta=r.pop("usage")),
                       lambda r: r["usage"].update(cache_write_tokens=1),
                       lambda r: r["usage"].update(cached_tokens=72),
                       lambda r: r["message"].update(tool_calls=[]),
                       lambda r: r["message"]["content"].append({"type": "text", "text": "other"}),
                       lambda r: r.update(finish_reason="TOOL_CALL"),
                       lambda r: r.update(model=cohere.COHERE_MODEL)):
            obj = response()
            mutate(obj)
            self.assertEqual(self.observe(obj).outcome, "response_denied")
        for wire in (b'{"id":"first","id":"second"}', b'{"usage":NaN}',
                     b" "* (cohere.MAX_WIRE_BYTES + 1), b"\xff"):
            self.assertEqual(self.observe(wire).outcome, "response_denied")

    def test_tampered_reservation_and_body(self):
        self.assertEqual(self.observe(prepared=replace(self.prepared, body=b"{}")).outcome,
                         "response_denied")
        self.assertEqual(self.observe(raw=self.raw+b" ").outcome, "response_denied")
        fake = replace(self.item, plan=replace(self.item.plan, input_tokens=1, cost_microusd=78))
        self.assertEqual(self.observe(reservation=fake).outcome, "response_denied")

    def test_planning_only_persistent_denials_without_network_or_credentials(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            dbdir, secrets = root/"authority", root/"secrets"
            dbdir.mkdir(mode=0o700)
            secrets.mkdir(mode=0o700)
            ApprovalStore.initialize(dbdir)
            authority = RealApprovalStore(dbdir)
            authority.upgrade()
            authority.upgrade_reservations()
            authority.upgrade_reconciliation()
            credentials = RealCredentialStore(authority, secrets)
            credentials.upgrade()
            destinations = RealDestinationStore(authority)
            destinations.upgrade()
            executor = ControlledRealModelExecutor(authority, secrets)
            executor.upgrade()
            authority.approve(self.intent)
            token = authority.issue(self.intent, "agent-one")
            authority.transition(self.intent, "agent-one", "draft", "active")
            authority.policy(self.intent, "agent-one", "chat", True)
            auth = "Bearer " + token
            destination = DestinationReview(self.intent.binding, "chat", "8.8.8.8", "1"*64)
            self.assertEqual(authority._plan(self.intent, self.raw, authorization=auth,
                                            bound=self.bound).reason, "reservation_planned")
            self.assertEqual(authority.reserve(self.intent, self.raw, authorization=auth,
                                                bound=self.bound).reason, "real_approval_denied")
            self.assertEqual(executor.reserve_reviewed(self.intent, self.raw, authorization=auth).reason,
                             "real_approval_denied")
            with self.assertRaises(CredentialError):
                credentials.provision(self.intent, "chat", b"fixture-not-a-real-key")
            with self.assertRaises(DestinationError):
                destinations.register(self.intent, destination)
            self.assertEqual(credentials.resolve(self.intent, self.item, self.raw,
                                                 authorization=auth).reason, "credential_denied")
            self.assertEqual(destinations.probe(self.intent, destination, self.item, self.raw,
                                               authorization=auth).reason, "destination_denied")
            self.assertEqual(executor.execute_reviewed(self.intent, self.raw, authorization=auth,
                reservation=self.item, destination=destination).reason, "execution_denied")
            self.assertEqual(list(secrets.iterdir()), [])
            with closing(sqlite3.connect(dbdir/"model-approvals.sqlite")) as db:
                for table in ("real_reservations", "real_reconciliations", "real_destinations",
                              "real_peer_attempts", "real_credential_claims", "real_dispatch_attempts"):
                    self.assertEqual(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone(), (0,))
