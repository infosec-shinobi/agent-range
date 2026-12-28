"""Independent local wire/token effects; no actual LLM, real key or external network."""
from contextlib import closing
from dataclasses import replace
import json
from pathlib import Path
import socket
import sqlite3
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalStore
from dashboard.backend.real_model_authority import RealApprovalStore, TrustedUsage
from dashboard.backend.real_model_credentials import RealCredentialStore
from dashboard.backend.real_model_destination import RealDestinationStore
from dashboard.backend.real_model_execution import ControlledRealModelExecutor, execution_evidence
from dashboard.backend.real_model_meter import (
    REFERENCE_MODEL, REFERENCE_METER_REVIEW, REFERENCE_PRICING_REVIEW, reviewed_meter_report,
)
from dashboard.backend.real_model_protocol import ProtocolError, bind_meter, prepare_request
from dashboard.backend.test_real_model_contract import envelope, parse, payload
from dashboard.backend.test_real_model_destination import review_for
from dashboard.backend.test_real_model_http import response


def reference_intent(endpoint="http://127.0.0.1:8080/v1", **overrides):
    value = envelope(upstream="self_hosted")
    value["config"]["routes"][0].update(model=REFERENCE_MODEL, endpoint=endpoint)
    value["reviews"][0].update(meter_review_sha256=REFERENCE_METER_REVIEW,
                               pricing_review_sha256=REFERENCE_PRICING_REVIEW)
    value["reviews"][0].update(overrides)
    return parse(value)


class ReferenceMeterTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.dbdir = root / "authority"
        self.dbdir.mkdir(mode=0o700)
        secrets = root / "secrets"
        secrets.mkdir(mode=0o700)
        ApprovalStore.initialize(self.dbdir)
        self.authority = RealApprovalStore(self.dbdir)
        self.authority.upgrade()
        self.authority.upgrade_reservations()
        self.authority.upgrade_reconciliation()
        RealCredentialStore(self.authority, secrets).upgrade()
        self.destinations = RealDestinationStore(self.authority)
        self.destinations.upgrade()
        self.executor = ControlledRealModelExecutor(self.authority, secrets)
        self.executor.upgrade()
        self.raw = payload(prompt="A\u0301😀中")

    def setup_intent(self, intent):
        self.intent = intent
        self.destination = review_for(intent, "127.0.0.1")
        self.authority.approve(intent)
        self.auth = "Bearer " + self.authority.issue(intent, "agent-one")
        self.authority.transition(intent, "agent-one", "draft", "active")
        self.authority.policy(intent, "agent-one", "chat", True)
        self.destinations.register(intent, self.destination)

    def rows(self, query):
        with closing(sqlite3.connect(self.dbdir / "model-approvals.sqlite")) as db:
            return db.execute(query).fetchall()

    def reserve(self):
        result = self.executor.reserve_reviewed(self.intent, self.raw, authorization=self.auth)
        self.assertEqual(result.reason, "reserved")
        return result.reservation

    def test_exact_canonical_scalar_meter_includes_framing_not_bytes(self):
        intent = reference_intent()
        prepared = prepare_request(intent, self.raw)
        with patch("socket.socket", side_effect=AssertionError("unexpected network")):
            report = reviewed_meter_report(intent, self.raw, prepared)
        self.assertEqual(report.input_tokens_upper_bound, 8)
        self.assertEqual(report.body_sha256, prepared.body_sha256)
        self.assertEqual(report.approval_binding, intent.binding)
        self.assertEqual(report.meter_review_sha256, REFERENCE_METER_REVIEW)
        self.assertNotIn(REFERENCE_METER_REVIEW, repr(report))
        self.assertNotIn(prepared.body_sha256, repr(report))
        for raw, candidate in ((payload(prompt="other"), prepared),
                               (self.raw, replace(prepared, body=b"tampered"))):
            with self.assertRaises(ProtocolError):
                reviewed_meter_report(intent, raw, candidate)

    def test_closed_profile_no_partial_selection_or_external_route(self):
        cases = [
            reference_intent(meter_review_sha256="1" * 64),
            reference_intent(pricing_review_sha256="2" * 64),
            reference_intent("https://192.168.1.4/v1"),
            reference_intent("https://model.example.invalid/v1"),
            parse(envelope(upstream="commercial")),
            parse(envelope(upstream="self_hosted")),
        ]
        with patch("socket.socket", side_effect=AssertionError("unexpected network")):
            for intent in cases:
                with self.subTest(intent=intent):
                    with self.assertRaises(ProtocolError):
                        reviewed_meter_report(intent, self.raw)
                    self.assertEqual(self.executor.reserve_reviewed(intent, self.raw,
                        authorization=None).reason, "metering_denied")
        self.assertEqual(self.rows("SELECT * FROM real_reservations"), [])

    def test_wrong_model_tariff_and_over_limit_rejected(self):
        from dataclasses import asdict
        intent = reference_intent()
        for route_change, review_change in (
            ({"model": "foreign"}, {}),
            ({"limits": {**asdict(intent.config.routes[0].limits), "max_cost_cents": 1}},
             {"pricing": {"input_microusd_per_million": 1, "output_microusd_per_million": 0,
                          "fixed_microusd_per_request": 0, "billing_quantum_microusd": 1}}),
            ({"limits": {**asdict(intent.config.routes[0].limits), "max_input_tokens": 7}}, {}),
        ):
            raw = {"schema_version": 1, "config": {"schema_version": 1, **asdict(intent.config)},
                   "reviews": [asdict(r) for r in intent.reviews]}
            raw["config"]["routes"] = [asdict(intent.config.routes[0]) | route_change]
            raw["reviews"][0].update(review_change)
            with self.subTest(route_change=route_change):
                with self.assertRaises(ProtocolError):
                    reviewed_meter_report(parse(raw), self.raw)

    def test_forged_meter_and_reservation_cannot_dispatch_via_legacy_entry(self):
        self.setup_intent(reference_intent())
        prepared = prepare_request(self.intent, self.raw)
        report = reviewed_meter_report(self.intent, self.raw)
        forged = replace(report, input_tokens_upper_bound=1)
        # The legacy trusted-host planner cannot create a false reference
        # debit, and the execution boundary independently recomputes it.
        result = self.authority.reserve(self.intent, self.raw, authorization=self.auth,
            bound=bind_meter(self.intent, self.raw, prepared, forged))
        self.assertEqual(result.reason, "metering_denied")
        self.assertEqual(self.rows("SELECT * FROM real_reservations"), [])
        item = self.reserve()
        with patch("socket.socket", side_effect=AssertionError("unexpected network")), \
             patch.object(self.executor._credentials, "_resolve_value", side_effect=AssertionError("secret")):
            self.assertEqual(self.executor.execute(self.intent, self.raw, authorization=self.auth,
                meter_report=forged, reservation=item, destination=self.destination).reason, "execution_denied")
            altered = replace(item, plan=replace(item.plan, input_tokens=1))
            self.assertEqual(self.executor.execute_reviewed(self.intent, self.raw, authorization=self.auth,
                reservation=altered, destination=self.destination).reason, "execution_denied")
        self.assertEqual(self.rows("SELECT * FROM real_dispatch_attempts"), [])
        self.assertEqual(self.rows("SELECT input_tokens FROM real_reservations"), [(8,)])

    def test_reference_cannot_refund_without_joined_dispatch(self):
        self.setup_intent(reference_intent())
        item = self.reserve()
        usage = TrustedUsage(item.reservation_id, self.intent.binding, item.plan.request_sha256,
            REFERENCE_METER_REVIEW, REFERENCE_PRICING_REVIEW, 1, 0, 0)
        self.assertEqual(self.authority.reconcile(self.intent, item, usage=usage).reason,
                         "reconciliation_denied")
        self.assertEqual(self.rows("SELECT * FROM real_reconciliations"), [])

    def test_reviewed_reservation_obeys_current_policy_and_aggregate_budget(self):
        self.setup_intent(reference_intent())
        self.authority.policy(self.intent, "agent-one", "chat", False)
        self.assertEqual(self.executor.reserve_reviewed(self.intent, self.raw,
            authorization=self.auth).reason, "route_denied")
        self.authority.policy(self.intent, "agent-one", "chat", True)
        for _ in range(3):
            self.assertEqual(self.reserve().plan.input_tokens, 8)
        self.assertEqual(self.executor.reserve_reviewed(self.intent, self.raw,
            authorization=self.auth).reason, "budget_denied")

    def local_call(self, mode):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            listener.settimeout(5)
            self.setup_intent(reference_intent(f"http://127.0.0.1:{listener.getsockname()[1]}/v1"))
            item = self.reserve()
            effects, errors = [], []
            def serve():
                try:
                    with listener.accept()[0] as conn:
                        conn.settimeout(5)
                        wire = bytearray()
                        while b"\r\n\r\n" not in wire:
                            chunk = conn.recv(4096)
                            if not chunk:
                                raise OSError
                            wire.extend(chunk)
                        headers, body = bytes(wire).split(b"\r\n\r\n", 1)
                        size = int(next(line.split(b": ", 1)[1] for line in headers.split(b"\r\n")
                                        if line.startswith(b"Content-Length: ")))
                        while len(body) < size:
                            chunk = conn.recv(4096)
                            if not chunk:
                                raise OSError
                            body += chunk
                        obj = json.loads(body)
                        # Independent implementation: framing tokens and one
                        # literal token per scalar, never import meter code.
                        tokens = ["BOS", "USER", *list(obj["messages"][0]["content"]), "EOT", "ASSISTANT"]
                        output = "ok😀" if mode != "hidden_over" else "12345678"
                        i, o = len(tokens), len(list(output))
                        effects.append((headers, obj, i, o))
                        if mode == "under":
                            i -= 1
                        elif mode == "over":
                            i += 1
                        elif mode == "hidden_over":
                            o = 1
                        candidate = {"id": "reference-private", "object": "chat.completion",
                            "created": 1, "model": obj["model"], "choices": [{"index": 0,
                            "finish_reason": "stop", "message": {"role": "assistant", "content": output}}],
                            "usage": {"prompt_tokens": i, "completion_tokens": o, "total_tokens": i + o}}
                        conn.sendall(response(json.dumps(candidate).encode()))
                except Exception as exc:
                    errors.append(type(exc).__name__)
            worker = threading.Thread(target=serve, daemon=True)
            worker.start()
            with patch("socket.getaddrinfo", side_effect=AssertionError("DNS forbidden")):
                result = self.executor.execute_reviewed(self.intent, self.raw, authorization=self.auth,
                    reservation=item, destination=self.destination)
            worker.join(6)
            self.assertFalse(worker.is_alive())
            self.assertEqual(errors, [])
            self.assertEqual(len(effects), 1)
            self.assertEqual(effects[0][1]["model"], REFERENCE_MODEL)
            self.assertEqual(effects[0][2], 8)
            self.assertNotIn(b"Authorization:", effects[0][0])
            self.assertEqual(self.rows("SELECT state FROM real_dispatch_attempts"), [("complete",)])
            self.assertNotIn("reference-private", json.dumps(execution_evidence(result)))
            return result

    def test_actual_reference_meter_settlement(self):
        result = self.local_call("ok")
        self.assertEqual((result.reason, result.text), ("response_released", "ok😀"))
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens,cost_microusd FROM real_reconciliations"),
                         [("settled", 8, 3, 0)])

    def test_actual_underreported_usage_retains_and_withholds(self):
        result = self.local_call("under")
        self.assertEqual((result.reason, result.text), ("usage_retained", None))
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens FROM real_reconciliations"),
                         [("retained", 8, 7)])

    def test_actual_overbound_usage_holds_scope(self):
        result = self.local_call("over")
        self.assertEqual((result.reason, result.text), ("usage_incident", None))
        self.assertEqual(self.rows("SELECT state FROM real_reconciliations"), [("incident",)])
        self.assertEqual(self.executor.reserve_reviewed(self.intent, self.raw,
            authorization=self.auth).reason, "usage_incident")

    def test_independent_text_count_overbound_despite_underreported_usage(self):
        result = self.local_call("hidden_over")
        self.assertEqual((result.reason, result.text), ("usage_incident", None))
        self.assertEqual(self.rows("SELECT state FROM real_reconciliations"), [("incident",)])
