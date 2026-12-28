"""Deterministic protocol fixtures, never real provider usage."""
from dataclasses import replace
import hashlib
import json
import unittest
from unittest.mock import patch

from dashboard.backend.model_gateway_contract import RoutePolicyDecision, TrustedAgent
from dashboard.backend.real_model_authority import CommittedReservation
from dashboard.backend.real_model_contract import plan_reservation
from dashboard.backend.real_model_protocol import (
    MAX_WIRE_RESPONSE_BYTES, MeterReport, ProtocolError, bind_meter, parse_response,
    prepare_request, protocol_evidence,
)
from dashboard.backend.test_model_gateway_contract import GEN
from dashboard.backend.test_real_model_contract import envelope, parse, payload


class RealModelProtocolTests(unittest.TestCase):
    def setUp(self):
        self.setup_route()

    def setup_route(self, gateway="litellm", upstream="commercial", raw=None):
        self.intent = parse(envelope(gateway, upstream))
        self.raw = payload() if raw is None else raw
        self.prepared = prepare_request(self.intent, self.raw)
        p = self.prepared
        self.report = MeterReport(p.approval_binding, p.route_id, p.request_sha256,
                                  p.body_sha256, "1"*64, 11)
        self.bound = bind_meter(self.intent, self.raw, p, self.report)
        plan = plan_reservation(self.intent, self.raw, active_binding=self.intent.binding,
            agent=TrustedAgent("lab-one", GEN, "agent-one", True),
            decision=RoutePolicyDecision("lab-one", GEN, "agent-one", "chat", True),
            bound=self.bound).plan
        self.reservation = CommittedReservation("a"*32, plan)

    def response(self):
        return {"id":"private-response-id", "object":"chat.completion", "created":1,
                "model":self.intent.config.routes[0].model, "choices":[{
                    "index":0, "finish_reason":"stop", "message":{
                        "role":"assistant","content":"private-response-text"}}],
                "usage":{"prompt_tokens":5,"completion_tokens":2,"total_tokens":7}}

    def observe(self, response=None, **changes):
        data = self.response() if response is None else response
        wire = data if type(data) is bytes else json.dumps(data).encode()
        args = dict(intent=self.intent, raw=self.raw, prepared=self.prepared,
                    reservation=self.reservation, response=wire)
        return parse_response(**(args | changes))

    def test_canonical_body_and_binding(self):
        raw = payload(prompt='line\n"\\雪')
        self.setup_route(raw=raw)
        p = self.prepared
        self.assertEqual(json.loads(p.body), {"model":self.intent.config.routes[0].model,
            "messages":[{"role":"user","content":'line\n"\\雪'}],
            "max_tokens":7,"stream":False,"n":1})
        self.assertEqual(p.request_sha256, hashlib.sha256(raw).hexdigest())
        self.assertEqual(p.body_sha256, hashlib.sha256(p.body).hexdigest())
        self.assertEqual(prepare_request(self.intent, raw), p)
        self.assertNotEqual(prepare_request(self.intent, raw+b" ").request_sha256, p.request_sha256)

    def test_both_gateways_and_upstreams_are_pure(self):
        with patch("socket.socket", side_effect=AssertionError("network")), \
             patch("sqlite3.connect", side_effect=AssertionError("storage")):
            for gateway in ("litellm","bifrost"):
                for upstream in ("commercial","self_hosted"):
                    self.setup_route(gateway, upstream)
                    observed = self.observe()
                    self.assertEqual(observed.outcome,"response_validated")
                    self.assertEqual(observed.usage.cost_microusd, 50 if upstream=="commercial" else 0)

    def test_request_rejects_unsupported_input(self):
        for raw in (payload(model="other"), payload(stream=True), payload(tools=[]),
                    payload(max_output_tokens=32768), payload(route_id="missing"), b'{}'):
            with self.assertRaises(ProtocolError):
                prepare_request(self.intent, raw)

    def test_meter_binds_every_field_and_bound(self):
        for key,value in (("approval_binding","0"*64),("route_id","other"),
            ("request_sha256","0"*64),("body_sha256","0"*64),
            ("meter_review_sha256","0"*64),("input_tokens_upper_bound",True),
            ("input_tokens_upper_bound",0),("input_tokens_upper_bound",131073)):
            with self.subTest(key=key), self.assertRaises(ProtocolError):
                bind_meter(self.intent,self.raw,self.prepared,replace(self.report,**{key:value}))
        self.assertEqual(self.bound.input_tokens_upper_bound,11)

    def test_tampered_wire_and_raw_denied(self):
        for p in (replace(self.prepared,body=b"{}"),replace(self.prepared,body_sha256="0"*64)):
            with self.assertRaises(ProtocolError):
                bind_meter(self.intent,self.raw,p,self.report)
            self.assertEqual(self.observe(prepared=p).outcome,"response_denied")
        self.assertEqual(self.observe(raw=self.raw+b" ").outcome,"response_denied")

    def test_exact_reservation_semantics(self):
        for key,value in (("scope_id","other"),("generation","b"*32),("route_id","other"),
            ("approval_binding","0"*64),("agent_id","other"),("request_sha256","0"*64),
            ("output_tokens",8),("input_tokens",131072),("cost_microusd",0)):
            reservation = replace(self.reservation,plan=replace(self.reservation.plan,**{key:value}))
            self.assertEqual(self.observe(reservation=reservation).outcome,"response_denied")

    def test_strict_response_envelope(self):
        for key,value in (("model","other"),("object","chat.completion.chunk"),
                          ("id","private id"),("created",True),("choices",[]),
                          ("system_fingerprint","extra"),("error",{})):
            response = self.response()
            response[key] = value
            result = self.observe(response)
            self.assertEqual((result.outcome,result.text,result.usage),("response_denied",None,None))

    def test_unsupported_choice_and_message(self):
        for change in ({"index":True},{"finish_reason":"tool_calls"},{"logprobs":{}},
                       {"message":{"role":"assistant","content":"x","tool_calls":[]}},
                       {"message":{"role":"user","content":"x"}},
                       {"message":{"role":"assistant","content":None}},
                       {"message":{"role":"assistant","content":"x","refusal":"no"}},
                       {"message":{"role":"assistant","content":"x"*32769}},
                       {"message":{"role":"assistant","content":"\ud800"}}):
            response = self.response()
            response["choices"][0].update(change)
            self.assertEqual(self.observe(response).outcome,"response_denied")
        response = self.response()
        response["choices"][0].update(finish_reason="length",logprobs=None)
        response["choices"][0]["message"]["refusal"] = None
        self.assertEqual(self.observe(response).outcome,"response_validated")

    def test_invalid_response_wire(self):
        for raw in (b"",b"\xff",b"{",b" "* (MAX_WIRE_RESPONSE_BYTES+1),
                    b'{"id":"first","id":"second"}',b'{"created":NaN}',
                    b"["*2000+b"]"*2000):
            self.assertEqual(self.observe(raw).outcome,"response_denied")

    def test_exact_usage_schema_and_arithmetic(self):
        for usage in (None,{},{"prompt_tokens":True,"completion_tokens":2,"total_tokens":3},
                      {"prompt_tokens":0,"completion_tokens":2,"total_tokens":2},
                      {"prompt_tokens":5,"completion_tokens":-1,"total_tokens":4},
                      {"prompt_tokens":5,"completion_tokens":2,"total_tokens":8},
                      {"prompt_tokens":5,"completion_tokens":2,"total_tokens":7,"cost":0}):
            response = self.response()
            response["usage"] = usage
            self.assertEqual(self.observe(response).outcome,"response_denied")
        result = self.observe()
        self.assertEqual((result.usage.input_tokens,result.usage.output_tokens,
                          result.usage.cost_microusd),(5,2,50))

    def test_overbound_usage_keeps_candidate_but_never_text(self):
        for i,o in ((12,2),(5,8),(10**12,2)):
            response = self.response()
            response["usage"] = dict(prompt_tokens=i,completion_tokens=o,total_tokens=i+o)
            result = self.observe(response)
            self.assertEqual((result.outcome,result.text),("usage_over_bound",None))
            self.assertEqual((result.usage.input_tokens,result.usage.output_tokens),(i,o))

    def test_sanitized_and_not_qualified(self):
        observed = self.observe()
        projection = protocol_evidence(observed)
        self.assertEqual(projection,{"schema_version":1,"event":"real_protocol_observation",
            "outcome":"response_validated","dispatch_state":"not_assessed",
            "budget_state":"not_assessed","qualification":"not_assessed"})
        public = repr(self.prepared)+repr(self.report)+repr(observed)+repr(observed.usage)+json.dumps(projection)
        for secret in ("private-response-text","private-response-id","private-prompt-sentinel",
                       self.prepared.body_sha256,self.intent.binding,"a"*32,"1"*64,"2"*64):
            self.assertNotIn(secret,public)
