"""Controlled offline preflight tests. No actual native artifacts or model peer.

The runtime doubles exercise the boundary, not native tokenization accuracy.
The original pinned Hello IDs are a previously measured independent oracle.
"""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from dashboard.backend import real_model_preflight as pf, real_model_vllm as vllm
from dashboard.backend.model_approval import ApprovalStore
from dashboard.backend.real_model_authority import RealApprovalStore, CommittedReservation
from dashboard.backend.real_model_contract import TrustedInputBound, plan_reservation
from dashboard.backend.model_gateway_contract import TrustedAgent, RoutePolicyDecision
from dashboard.backend.real_model_credentials import RealCredentialStore, CredentialError
from dashboard.backend.real_model_destination import RealDestinationStore, DestinationError
from dashboard.backend.real_model_execution import ControlledRealModelExecutor
from dashboard.backend.real_model_meter import reviewed_meter_report
from dashboard.backend.real_model_protocol import (
    MeterReport, ProtocolError, bind_meter, prepare_request, parse_response,
)
from dashboard.backend.test_model_gateway_contract import GEN
from dashboard.backend.test_real_model_contract import payload
from dashboard.backend.test_real_model_destination import review_for
from dashboard.backend.test_real_model_vllm import vllm_intent, vendor_response


TOKENIZER = b'{"fixture":"not a real tokenizer"}'
CONFIG = json.dumps({"chat_template": "reviewed fixture",
                     "bos_token": "<s>", "eos_token": {"content": "</s>"},
                     "unk_token": "<unk>"}).encode()
ARTIFACTS = (("tokenizer.json", hashlib.sha256(TOKENIZER).hexdigest()),
             ("tokenizer_config.json", hashlib.sha256(CONFIG).hexdigest()))


def intent(endpoint="https://127.0.0.1:8443/v1", **kwargs):
    overrides = kwargs.pop("review_updates", {})
    return vllm_intent(endpoint, review_updates={
        "meter_review_sha256": vllm.GENERAL_METER_REVIEW,
        "pricing_review_sha256": vllm.GENERAL_PRICING_REVIEW} | overrides, **kwargs)


class NativePreflightTests(unittest.TestCase):
    def setUp(self):
        self.intent = intent()
        self.raw = payload(prompt="Private lab sample А😀")
        self.ids = [11, 22, 33]
        self.tokenizer = Mock()
        self.tokenizer.get_vocab_size.return_value = vllm.VOCAB_SIZE
        self.tokenizer.truncation = None
        self.tokenizer.padding = None
        self.template = Mock()
        self.template.render.side_effect = lambda *, messages, add_generation_prompt, **kw: (
            "rendered:" + messages[0]["content"])
        self.tokenizer.encode.side_effect = lambda text, *, add_special_tokens: Mock(
            ids=list(vllm.PRIVATE_CANARY_IDS) if text == "rendered:Hello" else self.ids)
        self.loader = Mock()
        self.loader.from_str.return_value = self.tokenizer
        self.env = Mock()
        self.env.return_value.from_string.return_value = self.template
        self.undefined = object()
        for target in ("socket.socket", "socket.getaddrinfo", "sqlite3.connect"):
            p = patch(target, side_effect=AssertionError("unexpected external effect"))
            p.start()
            self.addCleanup(p.stop)
        for p in (patch.object(vllm, "MODEL_ARTIFACTS", ARTIFACTS),
                  patch.object(pf, "_runtime", return_value=(self.loader, self.undefined, self.env))):
            p.start()
            self.addCleanup(p.stop)

    def run_preflight(self, raw=None, selected=None, **kwargs):
        return pf.preflight(self.intent if selected is None else selected,
                            self.raw if raw is None else raw,
                            **({"tokenizer_json": TOKENIZER, "tokenizer_config": CONFIG} | kwargs))

    def test_exact_request_and_template_binding_no_authority(self):
        result = self.run_preflight()
        self.assertEqual(result.outcome, "preflight_fit")
        r = result.report
        p = prepare_request(self.intent, self.raw)
        self.assertEqual((r.approval_binding, r.route_id, r.request_sha256, r.body_sha256,
                          r.meter_review_sha256, r.prompt_token_ids, r.max_output_tokens),
                         (p.approval_binding, p.route_id, p.request_sha256, p.body_sha256,
                          vllm.GENERAL_METER_REVIEW, tuple(self.ids), 7))
        self.env.assert_called_once_with(undefined=self.undefined, trim_blocks=True, lstrip_blocks=True)
        self.env.return_value.from_string.assert_called_once_with("reviewed fixture")
        self.template.render.assert_called_with(messages=[{"role":"user","content":"Private lab sample А😀"}],
            add_generation_prompt=True, bos_token="<s>", eos_token="</s>", unk_token="<unk>")
        self.tokenizer.encode.assert_called_with("rendered:Private lab sample А😀", add_special_tokens=False)
        self.assertEqual(r.framed_input_tokens, 3)
        self.assertNotIsInstance(r, MeterReport)
        evidence = pf.preflight_evidence(result)
        self.assertEqual(evidence, {"schema_version":1, "event":"real_model_native_preflight",
            "outcome":"preflight_fit", "egress_consent":"not_assessed", "budget_state":"not_assessed",
            "dispatch_state":"not_assessed", "qualification":"not_assessed"})
        for value in (p.body_sha256, p.request_sha256, self.intent.binding, "Private lab sample", "[11, 22, 33]"):
            self.assertNotIn(value, repr(result) + repr(r) + json.dumps(evidence))

    def test_evidence_denies_reportless_success(self):
        corrupt = pf.PreflightResult("preflight_fit")
        self.assertEqual(pf.preflight_evidence(corrupt)["outcome"], "preflight_request_denied")
        unknown = pf.PreflightResult("sensitive-error-text")
        self.assertNotIn("sensitive-error-text", str(pf.preflight_evidence(unknown)))

    def test_exact_fit_accepts_boundary_and_rejects_one_extra(self):
        self.ids = [19] * (vllm.CONTEXT_TOKENS - 7)
        self.assertEqual(self.run_preflight().outcome, "preflight_fit")
        self.ids.append(19)
        denied = self.run_preflight()
        self.assertEqual((denied.outcome, denied.report), ("preflight_fit_denied", None))

    def test_same_canonical_body_different_raw_binding_and_full_output(self):
        first = self.run_preflight().report
        raw = json.dumps(json.loads(self.raw), ensure_ascii=False, indent=2).encode()
        second = self.run_preflight(raw).report
        self.assertEqual(first.body_sha256, second.body_sha256)
        self.assertNotEqual(first.request_sha256, second.request_sha256)
        third = self.run_preflight(payload(prompt="Private lab sample А😀", max_output_tokens=20)).report
        self.assertEqual(third.max_output_tokens, 20)
        self.assertNotEqual(third.body_sha256, first.body_sha256)

    def test_wrong_bytes_and_missing_artifacts_never_load_runtime(self):
        for opts in ({"tokenizer_json": TOKENIZER + b" "}, {"tokenizer_config": b""},
                     {"tokenizer_json": bytearray(TOKENIZER)},
                     {"tokenizer_config": b"x"*(vllm.GENERAL_MAX_CONFIG_BYTES+1)}):
            with self.subTest(opts=list(opts)):
                self.assertEqual(self.run_preflight(**opts).outcome, "preflight_artifact_denied")
        pf._runtime.assert_not_called()
        self.loader.from_str.assert_not_called()

    def test_runtime_unavailable_and_bad_self_check(self):
        pf._runtime.side_effect = pf.PreflightError("preflight_runtime_unavailable")
        self.assertEqual(self.run_preflight().outcome, "preflight_runtime_unavailable")
        pf._runtime.side_effect = None
        self.tokenizer.encode.side_effect = None
        self.tokenizer.encode.return_value.ids = [1]
        self.assertEqual(self.run_preflight().outcome, "preflight_runtime_denied")
        self.assertEqual(self.tokenizer.encode.call_count, 1)

    def test_bad_native_ids_or_error_sanitized(self):
        for value in ([], [True], [-1], [vllm.VOCAB_SIZE], (1,)):
            self.ids = value
            self.assertEqual(self.run_preflight().outcome, "preflight_runtime_denied")
        self.tokenizer.encode.side_effect = RuntimeError("secret-prompt-or-artifact")
        result = self.run_preflight()
        self.assertEqual(result.outcome, "preflight_runtime_denied")
        self.assertNotIn("secret-prompt-or-artifact", repr(result)+str(pf.preflight_evidence(result)))

    def test_no_implicit_padding_truncation_or_wrong_vocab(self):
        for attr, value in (("truncation", {"max_length": 10}), ("padding", {})):
            setattr(self.tokenizer, attr, value)
            self.assertEqual(self.run_preflight().outcome, "preflight_runtime_denied")
            setattr(self.tokenizer, attr, None)
        self.tokenizer.get_vocab_size.return_value = 32001
        self.assertEqual(self.run_preflight().outcome, "preflight_runtime_denied")
        self.template.render.assert_not_called()

    def test_distinct_profile_eligibility_and_prompt_bounds_before_tokenizer(self):
        for selected in (vllm_intent(), intent("http://127.0.0.1/v1"),
                         intent("https://8.8.8.8/v1"), intent("https://model.example.invalid/v1"),
                         intent(review_updates={"pricing_review_sha256":vllm.PRIVATE_PRICING_REVIEW}),
                         intent(route_updates={"model":"other"})):
            self.assertEqual(self.run_preflight(selected=selected).outcome, "preflight_request_denied")
        for p in ("", "a"*(vllm.GENERAL_MAX_PROMPT_BYTES+1), "😀"*1025, "\u0000"*2000):
            self.assertEqual(self.run_preflight(payload(prompt=p)).outcome, "preflight_request_denied")
        self.assertEqual(self.run_preflight(payload(max_output_tokens=21)).outcome, "preflight_request_denied")
        pf._runtime.assert_not_called()
        self.assertEqual(self.run_preflight(selected=intent("https://10.0.0.1/v1")).outcome, "preflight_fit")

    def test_rendered_bytes_bounded_even_if_runtime_template_changes(self):
        self.template.render.side_effect = None
        self.template.render.return_value = "x"*(vllm.GENERAL_MAX_RENDERED_BYTES+1)
        self.assertEqual(self.run_preflight().outcome, "preflight_fit_denied")
        self.tokenizer.encode.assert_not_called()


class PreflightAuthorityDenialTests(unittest.TestCase):
    def test_pinned_runtime_version_absence_denies_before_import(self):
        with patch.object(pf.metadata, "version", return_value="unreviewed"):
            with self.assertRaisesRegex(pf.PreflightError, "^preflight_runtime_unavailable$"):
                pf._runtime()
        with patch.object(pf.metadata, "version", side_effect=pf.metadata.PackageNotFoundError("tokenizers")):
            with self.assertRaisesRegex(pf.PreflightError, "^preflight_runtime_unavailable$"):
                pf._runtime()

    def test_real_authority_no_allow_even_with_forged_bound_or_receipt(self):
        selected = intent()
        raw = payload(prompt="fixture not a canary")
        prepared = prepare_request(selected, raw)
        report = MeterReport(selected.binding, "chat", prepared.request_sha256,
                              prepared.body_sha256, vllm.GENERAL_METER_REVIEW, 2048)
        # Neither the pure binder nor the durable authority accepts this profile.
        with self.assertRaises(ProtocolError):
            bind_meter(selected, raw, prepared, report)
        bound = TrustedInputBound(selected.binding, "chat", prepared.request_sha256,
                                  vllm.GENERAL_METER_REVIEW, 2048)
        with self.assertRaises(ProtocolError):
            reviewed_meter_report(selected, raw)
        with TemporaryDirectory() as temp, patch("socket.socket", side_effect=AssertionError("network")), \
                patch("socket.getaddrinfo", side_effect=AssertionError("DNS")):
            directory = Path(temp)
            dbdir = directory / "authority"
            secretroot = directory / "secrets"
            dbdir.mkdir(mode=0o700)
            secretroot.mkdir(mode=0o700)
            ApprovalStore.initialize(dbdir)
            authority = RealApprovalStore(dbdir)
            authority.upgrade()
            authority.upgrade_reservations()
            authority.upgrade_reconciliation()
            credentials = RealCredentialStore(authority, secretroot)
            credentials.upgrade()
            destinations = RealDestinationStore(authority)
            destinations.upgrade()
            executor = ControlledRealModelExecutor(authority, secretroot)
            executor.upgrade()
            authority.approve(selected)
            auth = "Bearer " + authority.issue(selected, "agent-one")
            authority.transition(selected, "agent-one", "draft", "active")
            authority.policy(selected, "agent-one", "chat", True)
            self.assertEqual(authority.reserve(selected, raw, authorization=auth, bound=bound).reason,
                             "metering_denied")
            with self.assertRaises(CredentialError):
                credentials.provision(selected, "chat", b"fake-key")
            destination = review_for(selected, address="127.0.0.1", ca=b"invalid")
            with patch("dashboard.backend.real_model_destination._tls_context",
                       side_effect=AssertionError("unexpected TLS")), self.assertRaises(DestinationError):
                destinations.register(selected, destination, ca_pem=b"invalid")
            plan = plan_reservation(selected, raw, active_binding=selected.binding,
                agent=TrustedAgent("lab-one", GEN, "agent-one", True),
                decision=RoutePolicyDecision("lab-one", GEN, "agent-one", "chat", True),
                bound=bound).plan
            fake = CommittedReservation("a"*32, plan)
            self.assertEqual(credentials.resolve(selected, fake, raw, authorization=auth).reason,
                             "credential_denied")
            self.assertEqual(destinations.probe(selected, destination, fake, raw,
                             authorization=auth, ca_pem=b"invalid").reason, "destination_denied")
            self.assertEqual(executor.execute(selected, raw, authorization=auth, meter_report=report,
                             reservation=fake, destination=destination, ca_pem=b"invalid").reason,
                             "execution_denied")
            self.assertEqual(executor.execute_reviewed(selected, raw, authorization=auth,
                             reservation=fake, destination=destination, ca_pem=b"invalid").reason,
                             "execution_denied")
            self.assertEqual(parse_response(selected, raw, prepared, fake,
                             json.dumps(vendor_response()).encode()).outcome, "response_denied")
            self.assertEqual(list(secretroot.iterdir()), [])
            with closing(sqlite3.connect(dbdir / "model-approvals.sqlite")) as db:
                for table in ("real_reservations", "real_destinations", "real_credential_claims",
                              "real_peer_attempts", "real_dispatch_attempts"):
                    self.assertEqual(db.execute("SELECT count(*) FROM "+table).fetchone(), (0,))
