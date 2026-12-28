"""Pinned real-vendor shaped codec, metering, and independent controlled TLS effects."""
from contextlib import closing
from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import ssl
import subprocess
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalStore
from dashboard.backend.model_gateway_contract import RoutePolicyDecision, TrustedAgent
from dashboard.backend.real_model_authority import CommittedReservation, RealApprovalStore, TrustedUsage
from dashboard.backend.real_model_contract import plan_reservation
from dashboard.backend.real_model_credentials import RealCredentialStore
from dashboard.backend.real_model_destination import RealDestinationStore
from dashboard.backend.real_model_execution import ControlledRealModelExecutor, execution_evidence
from dashboard.backend.real_model_meter import reviewed_meter_report
from dashboard.backend.real_model_protocol import ProtocolError, bind_meter, prepare_request, parse_response
from dashboard.backend.real_model_vllm import (
    VLLM_MODEL, VLLM_METER_REVIEW, VLLM_PRICING_REVIEW, CONTEXT_TOKENS,
)
from dashboard.backend.test_model_gateway_contract import GEN
from dashboard.backend.test_real_model_contract import envelope, parse, payload
from dashboard.backend.test_real_model_destination import review_for
from dashboard.backend.test_real_model_http import response


def vllm_intent(endpoint="https://127.0.0.1:8443/v1", *, route_updates=None, review_updates=None):
    value = envelope(upstream="self_hosted")
    route = value["config"]["routes"][0]
    route.update(model=VLLM_MODEL, endpoint=endpoint, credential_ref="secret:local-vllm")
    route["limits"].update(max_input_tokens=2048, max_output_tokens=20, max_total_tokens=6204)
    route.update(route_updates or {})
    value["reviews"][0].update(authentication="bearer", meter_review_sha256=VLLM_METER_REVIEW,
                               pricing_review_sha256=VLLM_PRICING_REVIEW)
    value["reviews"][0].update(review_updates or {})
    return parse(value)


# Independently generated from the exact pinned tokenizer.json and rendered
# native chat template using tokenizers 0.22.1/Jinja 3.1.6, not codec estimates.
HELLO_IDS = [529, 29989, 1792, 29989, 29958, 13, 10994, 2, 29871, 13,
             29966, 29989, 465, 22137, 29989, 29958, 13]


def vendor_response(i=None, o=None, ids=None, output_ids=None):
    ids = HELLO_IDS if ids is None else ids
    output_ids = [15043, 29991] if output_ids is None else output_ids
    i = len(ids) if i is None else i
    o = len(output_ids) if o is None else o
    return {"id": "chatcmpl-private", "object": "chat.completion", "created": 7,
            "model": VLLM_MODEL, "system_fingerprint": "fixture-private",
            "service_tier": None, "prompt_logprobs": None, "prompt_token_ids": ids,
            "prompt_text": None, "kv_transfer_params": None, "ec_transfer_params": None,
            "metrics": None, "choices": [{"index": 0, "finish_reason": "stop",
                "message": {"role": "assistant", "content": "Hello!", "refusal": None,
                            "audio": None, "function_call": None, "reasoning": None},
                "logprobs": None, "stop_reason": None, "token_ids": output_ids,
                "routed_experts": None, "weight_versions": None}],
            "usage": {"prompt_tokens": i, "completion_tokens": o, "total_tokens": i+o,
                      "completion_tokens_details": None}}


class VllmProtocolTests(unittest.TestCase):
    def setUp(self):
        self.intent = vllm_intent()
        self.raw = payload(prompt="Hello")
        self.prepared = prepare_request(self.intent, self.raw)
        self.report = reviewed_meter_report(self.intent, self.raw)
        self.bound = bind_meter(self.intent, self.raw, self.prepared, self.report)
        plan = plan_reservation(self.intent, self.raw, active_binding=self.intent.binding,
            agent=TrustedAgent("lab-one", GEN, "agent-one", True),
            decision=RoutePolicyDecision("lab-one", GEN, "agent-one", "chat", True),
            bound=self.bound).plan
        self.item = CommittedReservation("a"*32, plan)

    def observe(self, obj):
        return parse_response(self.intent, self.raw, self.prepared, self.item, json.dumps(obj).encode())

    def test_source_reviewed_fixed_body_and_capacity(self):
        with patch("socket.socket", side_effect=AssertionError("unexpected network")):
            self.assertEqual(self.report.input_tokens_upper_bound, 2048)
            body = json.loads(self.prepared.body)
            self.assertEqual(body, {"model": VLLM_MODEL, "messages": [{"role": "user", "content": "Hello"}],
                "max_completion_tokens": 7, "stream": False, "n": 1,
                "add_generation_prompt": True, "add_special_tokens": False,
                "continue_final_message": False, "echo": False, "return_token_ids": True,
                "return_prompt_text": False, "include_reasoning": True})
            other = payload(prompt="A\u0301😀中")
            self.assertEqual(reviewed_meter_report(self.intent, other).input_tokens_upper_bound, CONTEXT_TOKENS)
            self.assertNotEqual(reviewed_meter_report(self.intent, other).body_sha256, self.report.body_sha256)
        self.assertEqual((self.item.plan.input_tokens, self.item.plan.output_tokens,
                          self.item.plan.cost_microusd), (2048, 7, 0))

    def test_profile_requires_bearer_tls_exact_approval_and_no_private_or_commercial(self):
        bad = [vllm_intent("http://127.0.0.1:8080/v1"), vllm_intent("https://10.0.0.1/v1"),
            vllm_intent("https://model.example.invalid/v1"), vllm_intent("https://127.0.0.1/other"),
            vllm_intent(review_updates={"pricing_review_sha256": "2"*64}),
            vllm_intent(review_updates={"meter_review_sha256": "1"*64}),
            vllm_intent(route_updates={"model": "other"}),
            vllm_intent(route_updates={"credential_ref": None}, review_updates={"authentication": "none"})]
        commercial = envelope(upstream="commercial")
        commercial["config"]["routes"][0].update(model=VLLM_MODEL)
        commercial["reviews"][0].update(meter_review_sha256=VLLM_METER_REVIEW,
                                        pricing_review_sha256=VLLM_PRICING_REVIEW)
        bad.append(parse(commercial))
        with patch("socket.socket", side_effect=AssertionError("unexpected network")):
            for intent in bad:
                with self.subTest(intent=intent), self.assertRaises(ProtocolError):
                    reviewed_meter_report(intent, self.raw)

    def test_limit_and_tariff_drift_denied(self):
        limits = {"timeout_seconds": 4, "max_input_tokens": 2047, "max_output_tokens": 7,
                  "max_requests": 3, "max_total_tokens": 6204, "max_cost_cents": 0}
        for change, review in (({"limits": limits}, {}),
                ({"limits": limits | {"max_input_tokens":2048, "max_output_tokens":513}}, {}),
                ({"limits": limits | {"max_input_tokens":2048, "max_cost_cents":1}},
                 {"pricing":{"input_microusd_per_million":1, "output_microusd_per_million":0,
                             "fixed_microusd_per_request":0, "billing_quantum_microusd":1}})):
            with self.subTest(change=change), self.assertRaises(ProtocolError):
                reviewed_meter_report(vllm_intent(route_updates=change, review_updates=review), self.raw)

    def test_actual_vendor_shape_corroborates_counts_and_withholds_metadata(self):
        observation = self.observe(vendor_response())
        self.assertEqual((observation.outcome, observation.text), ("response_validated", "Hello!"))
        self.assertEqual((observation.usage.input_tokens, observation.usage.output_tokens,
                          observation.usage.cost_microusd), (17, 2, 0))
        self.assertNotIn("Hello!", repr(observation))
        self.assertNotIn("chatcmpl-private", repr(observation))
        self.assertNotIn(str(HELLO_IDS), repr(observation))
        self.assertEqual(self.observe(vendor_response(i=16)).outcome, "response_denied")
        self.assertEqual(self.observe(vendor_response(o=3)).outcome, "response_denied")

    def test_over_bound_report_or_ids_preserved_as_incident_candidate(self):
        for candidate in (vendor_response(o=8), vendor_response(o=1, output_ids=[15043]*8),
                          vendor_response(i=2049), vendor_response(i=1, ids=[529]*2049)):
            with self.subTest(candidate=candidate["usage"]):
                obs = self.observe(candidate)
                self.assertEqual((obs.outcome, obs.text), ("usage_over_bound", None))
                self.assertTrue(obs.usage.input_tokens > 2048 or obs.usage.output_tokens > 7)
        self.assertEqual(self.observe(vendor_response(ids=[529]*2048)).outcome, "response_denied")

    def test_response_excludes_unknown_and_sensitive_extensions(self):
        for field, value in (("prompt_text", "raw prompt"), ("metrics", {}),
                             ("service_tier", "priority"), ("prompt_token_ids", [32000]),
                             ("prompt_token_ids", [True]), ("unexpected", None)):
            candidate = vendor_response()
            candidate[field] = value
            self.assertEqual(self.observe(candidate).outcome, "response_denied")
        for field, value in (("reasoning","hidden"), ("tool_calls",[{}]), ("audio",{})):
            candidate = vendor_response()
            candidate["choices"][0]["message"][field] = value
            self.assertEqual(self.observe(candidate).outcome, "response_denied")
        candidate = vendor_response()
        candidate["usage"]["completion_tokens_details"] = {"reasoning_tokens":1}
        self.assertEqual(self.observe(candidate).outcome, "response_denied")

    def test_exact_model_and_reservation_required(self):
        candidate = vendor_response()
        candidate["model"] = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
        self.assertEqual(self.observe(candidate).outcome, "response_denied")
        altered = replace(self.item, plan=replace(self.item.plan, input_tokens=17))
        self.assertEqual(parse_response(self.intent, self.raw, self.prepared, altered,
                     json.dumps(vendor_response()).encode()).outcome, "response_denied")


class VllmAuthorityTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.dbdir = self.root / "authority"
        self.dbdir.mkdir(mode=0o700)
        self.secret_dir = self.root / "secrets"
        self.secret_dir.mkdir(mode=0o700)
        ApprovalStore.initialize(self.dbdir)
        self.authority = RealApprovalStore(self.dbdir)
        self.authority.upgrade()
        self.authority.upgrade_reservations()
        self.authority.upgrade_reconciliation()
        self.credentials = RealCredentialStore(self.authority, self.secret_dir)
        self.credentials.upgrade()
        self.destinations = RealDestinationStore(self.authority)
        self.destinations.upgrade()
        self.executor = ControlledRealModelExecutor(self.authority, self.secret_dir)
        self.executor.upgrade()
        self.raw = payload(prompt="Hello")

    def activate(self, intent):
        self.intent = intent
        self.authority.approve(intent)
        self.auth = "Bearer " + self.authority.issue(intent, "agent-one")
        self.authority.transition(intent, "agent-one", "draft", "active")
        self.authority.policy(intent, "agent-one", "chat", True)

    def rows(self, query):
        with closing(sqlite3.connect(self.dbdir / "model-approvals.sqlite")) as db:
            return db.execute(query).fetchall()

    def test_authority_recomputes_capacity_and_blocks_standalone_refund(self):
        self.activate(vllm_intent())
        p = prepare_request(self.intent, self.raw)
        report = reviewed_meter_report(self.intent, self.raw)
        forged = bind_meter(self.intent, self.raw, p, replace(report, input_tokens_upper_bound=17))
        self.assertEqual(self.authority.reserve(self.intent, self.raw, authorization=self.auth,
                                               bound=forged).reason, "metering_denied")
        self.assertEqual(self.rows("SELECT * FROM real_reservations"), [])
        item = self.executor.reserve_reviewed(self.intent, self.raw, authorization=self.auth).reservation
        receipt = TrustedUsage(item.reservation_id, self.intent.binding, item.plan.request_sha256,
                               VLLM_METER_REVIEW, VLLM_PRICING_REVIEW, 17, 2, 0)
        self.assertEqual(self.authority.reconcile(self.intent, item, usage=receipt).reason,
                         "reconciliation_denied")
        self.assertEqual(self.rows("SELECT input_tokens,output_tokens FROM real_reservations"), [(2048,7)])

    def test_unreviewed_private_route_denied_before_debit_and_connection(self):
        self.activate(vllm_intent("https://192.168.1.4/v1"))
        with patch("socket.socket", side_effect=AssertionError("unexpected network")):
            self.assertEqual(self.executor.reserve_reviewed(self.intent, self.raw,
                authorization=self.auth).reason, "metering_denied")
        self.assertEqual(self.rows("SELECT * FROM real_reservations"), [])
        self.assertEqual(self.rows("SELECT * FROM real_dispatch_attempts"), [])

    def local(self, candidate):
        key, cert = self.root / "fixture.key", self.root / "fixture.pem"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2",
                        "-subj", "/CN=fixture.invalid", "-addext", "subjectAltName=IP:127.0.0.1",
                        "-keyout", str(key), "-out", str(cert)], capture_output=True, check=True, timeout=20)
        ca = cert.read_bytes()
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1",0))
            listener.listen(1)
            listener.settimeout(5)
            self.activate(vllm_intent(f"https://127.0.0.1:{listener.getsockname()[1]}/v1"))
            dest = review_for(self.intent, "127.0.0.1", ca)
            self.destinations.register(self.intent, dest, ca_pem=ca)
            self.credentials.provision(self.intent, "chat", b"disposable-test-key")
            item = self.executor.reserve_reviewed(self.intent, self.raw, authorization=self.auth).reservation
            prepared = prepare_request(self.intent, self.raw)
            effects, errors = [], []
            def serve():
                try:
                    with listener.accept()[0] as sock:
                        sock.settimeout(5)
                        with context.wrap_socket(sock, server_side=True) as conn:
                            wire = bytearray()
                            while b"\r\n\r\n" not in wire:
                                chunk = conn.recv(4096)
                                if not chunk:
                                    raise OSError
                                wire.extend(chunk)
                            header, body = bytes(wire).split(b"\r\n\r\n", 1)
                            while len(body) < len(prepared.body):
                                chunk = conn.recv(4096)
                                if not chunk:
                                    raise OSError
                                body += chunk
                            effects.append((header, body))
                            conn.sendall(response(json.dumps(candidate).encode()))
                            try:
                                with conn.unwrap():
                                    pass
                            except OSError:
                                pass
                except Exception as exc:
                    errors.append(type(exc).__name__)
            worker = threading.Thread(target=serve, daemon=True)
            worker.start()
            with patch("socket.getaddrinfo", side_effect=AssertionError("DNS forbidden")):
                result = self.executor.execute_reviewed(self.intent, self.raw, authorization=self.auth,
                             reservation=item, destination=dest, ca_pem=ca)
            worker.join(6)
            self.assertFalse(worker.is_alive())
            self.assertEqual(errors, [])
            self.assertEqual(len(effects), 1)
            self.assertIn(b"Authorization: Bearer disposable-test-key", effects[0][0])
            self.assertEqual(effects[0][1], prepared.body)
            self.assertEqual(self.rows("SELECT state FROM real_dispatch_attempts"), [("complete",)])
            with patch("socket.socket", side_effect=AssertionError("unexpected retry")):
                self.assertEqual(self.executor.execute_reviewed(self.intent, self.raw, authorization=self.auth,
                    reservation=item, destination=dest, ca_pem=ca).reason, "attempt_already_claimed"
                    if result.reason != "usage_incident" else "execution_denied")
            evidence = repr(result) + json.dumps(execution_evidence(result))
            for private in ("disposable-test-key", "chatcmpl-private", "Hello!", VLLM_MODEL,
                            VLLM_METER_REVIEW, str(HELLO_IDS)):
                self.assertNotIn(private, evidence)
            return result

    @unittest.skipUnless(os.name == "posix" and shutil.which("openssl"), "POSIX private credentials and OpenSSL required")
    def test_actual_tls_with_pinned_vendor_shape_settles(self):
        result = self.local(vendor_response())
        self.assertEqual((result.reason, result.text), ("response_released", "Hello!"))
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens FROM real_reconciliations"),
                         [("settled",17,2)])

    @unittest.skipUnless(os.name == "posix" and shutil.which("openssl"), "POSIX private credentials and OpenSSL required")
    def test_actual_tls_mismatch_retains_reservation(self):
        result = self.local(vendor_response(i=16))
        self.assertEqual((result.reason, result.text), ("usage_retained", None))
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens FROM real_reconciliations"),
                         [("retained",2048,7)])

    @unittest.skipUnless(os.name == "posix" and shutil.which("openssl"), "POSIX private credentials and OpenSSL required")
    def test_actual_tls_underreported_overcap_ids_hold_scope(self):
        result = self.local(vendor_response(o=1, output_ids=[15043]*8))
        self.assertEqual((result.reason, result.text), ("usage_incident", None))
        self.assertEqual(self.rows("SELECT state FROM real_reconciliations"), [("incident",)])
        self.assertEqual(self.executor.reserve_reviewed(self.intent, self.raw,
            authorization=self.auth).reason, "usage_incident")
