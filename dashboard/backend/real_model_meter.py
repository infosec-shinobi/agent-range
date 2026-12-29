"""H04.4d2b2a: closed executable meter selection for a controlled DIY reference.

The reference tokenizer is deliberately NOT a tokenizer for any actual LLM.
No external/provider adapter is registered. The reviewed rule is a code-defined
contract for an independently implemented local reference peer, not a way to
turn an operator-supplied hash, token estimate or price into external consent.
"""
from dataclasses import dataclass, replace
import hashlib
import ipaddress
import json
from urllib.parse import urlsplit

from dashboard.backend.real_model_contract import Pricing, TrustedInputBound
from dashboard.backend import real_model_vllm as vllm, real_model_cohere as cohere
from dashboard.backend.real_model_protocol import (
    MeterReport, ProtocolError, bind_meter, prepare_request,
)


@dataclass(frozen=True)
class _ReferenceReview:
    model: str = "agent-range-scalar-reference-v1"
    protocol: str = "openai_chat_completions_v1"
    input_rule: str = "unicode_scalar_per_prompt_character_plus_four_framing_tokens"
    output_rule: str = "unicode_scalar_per_output_character_no_billed_eos"
    pricing: Pricing = Pricing(0, 0, 0, 1)
    upstream: str = "self_hosted"
    authentication: str = "none"
    destination: str = "literal_loopback_only"

    @property
    def meter_binding(self):
        # Exact versioned rule and eligibility inventory; changes require a
        # fresh approval generation. No mutable/dynamic adapter registration.
        return _digest("meter", (self.model, self.protocol, self.input_rule,
                                 self.output_rule, self.upstream,
                                 self.authentication, self.destination))

    @property
    def pricing_binding(self):
        return _digest("pricing", (self.model, self.protocol, self.upstream,
                                   self.authentication, self.destination,
                                   self.pricing.input_microusd_per_million,
                                   self.pricing.output_microusd_per_million,
                                   self.pricing.fixed_microusd_per_request,
                                   self.pricing.billing_quantum_microusd))


def _digest(kind, value):
    payload = json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(b"agent-range-reference-review-v1\0" + kind.encode("ascii")
                          + b"\0" + payload).hexdigest()


_REFERENCE = _ReferenceReview()
REFERENCE_MODEL = _REFERENCE.model
REFERENCE_METER_REVIEW = _REFERENCE.meter_binding
REFERENCE_PRICING_REVIEW = _REFERENCE.pricing_binding


def _reference_selected(intent, route_id):
    """Select after caller has independently validated the intent."""
    route = next((r for r in intent.config.routes if r.route_id == route_id), None)
    review = next((r for r in intent.reviews if r.route_id == route_id), None)
    if route is None or review is None:
        raise ProtocolError("protocol_meter_denied")

    selected = (route.model == REFERENCE_MODEL,
                review.meter_review_sha256 == REFERENCE_METER_REVIEW,
                review.pricing_review_sha256 == REFERENCE_PRICING_REVIEW)
    if not any(selected):
        return False
    try:
        loopback = ipaddress.ip_address(urlsplit(route.endpoint).hostname).is_loopback
    except (ValueError, TypeError):
        loopback = False
    if (not all(selected) or route.upstream != _REFERENCE.upstream
            or review.protocol != _REFERENCE.protocol or route.allow_real_calls is not True
            or review.authentication != _REFERENCE.authentication or route.credential_ref is not None
            or review.pricing != _REFERENCE.pricing or route.limits.max_cost_cents != 0
            or not loopback):
        raise ProtocolError("protocol_meter_denied")
    return True


def _reviewed_profile(intent, route_id):
    reference = _reference_selected(intent, route_id)
    try:
        candidate = vllm.selected_profile(intent, route_id)
        native = cohere.selected_profile(intent, route_id)
    except (vllm.VllmReviewError, cohere.CohereReviewError):
        raise ProtocolError("protocol_meter_denied") from None
    if sum((reference, candidate is not None, native is not None)) > 1:
        raise ProtocolError("protocol_meter_denied")
    return "reference" if reference else native if native is not None else candidate


def _scalar_count(text):
    # Python Unicode code points, with surrogate code points forbidden.
    # This is the exact *reference* tokenizer, not a UTF-8 byte estimate.
    if type(text) is not str or any(0xD800 <= ord(c) <= 0xDFFF for c in text):
        raise ProtocolError("protocol_meter_denied")
    return len(text)


def reviewed_meter_report(intent, raw, prepared=None):
    """Derive the exact report from the canonical wire body, not agent claims.

    A caller may use bind_meter() and the existing transactional reserve()
    to reserve the returned bound. No provider calls, credential access,
    authority mutation or dynamic tokenizer loading here.
    """
    canonical = prepare_request(intent, raw)
    if prepared is not None and prepared != canonical:
        raise ProtocolError("protocol_meter_denied")
    profile = _reviewed_profile(intent, canonical.route_id)
    if profile is None or profile == "vllm_general_preflight":
        raise ProtocolError("protocol_meter_denied")
    if profile == "reference":
        prompt = json.loads(canonical.body.decode("utf-8"))["messages"][0]["content"]
        digest, count = REFERENCE_METER_REVIEW, _scalar_count(prompt) + 4
    elif profile in ("cohere", "cohere_account"):
        digest = cohere.ACCOUNT_METER_REVIEW if profile == "cohere_account" else cohere.METER_REVIEW
        count = cohere.CONTEXT_TOKENS
    else:
        # Capacity includes all chat framing. Do not estimate prompt length
        # from text bytes or assume the caller's max-output fits the context.
        digest = vllm.PRIVATE_METER_REVIEW if profile == "vllm_private" else vllm.VLLM_METER_REVIEW
        count = vllm.CONTEXT_TOKENS
    report = MeterReport(canonical.approval_binding, canonical.route_id,
                         canonical.request_sha256, canonical.body_sha256, digest, count)
    # Reject over-limit reports before reserving, never clip a token count.
    bind_meter(intent, raw, canonical, report)
    return report


def validate_authority_bound(intent, raw, route_id, bound):
    """Validate only reserved reference identifiers; legacy fixture contracts remain unchanged."""
    if _reviewed_profile(intent, route_id) is None:
        return
    prepared = prepare_request(intent, raw)
    if type(bound) is not TrustedInputBound or bound != bind_meter(intent, raw, prepared, reviewed_meter_report(intent, raw, prepared)):
        raise ProtocolError("protocol_meter_denied")


def validate_execution_meter(intent, raw, prepared, report):
    """Recompute any reserved reference review on every execution attempt."""
    profile = _reviewed_profile(intent, prepared.route_id)
    if profile is None:
        return None
    if report != reviewed_meter_report(intent, raw, prepared):
        raise ProtocolError("protocol_meter_denied")
    return profile


def reference_usage(report, observation, output_bound):
    """Independently verify reference usage, retaining uncertainty or incident.

    An over-bound wire claim stays an incident. If the structurally validated
    text itself exceeds the cap, independently count that excess even when
    the peer falsely claims lower usage. An in-bound mismatch retains debit.
    """
    candidate = observation.usage
    if observation.outcome == "usage_over_bound":
        return candidate
    if observation.outcome != "response_validated" or candidate is None:
        return None
    output = _scalar_count(observation.text)
    if output > output_bound:
        return replace(candidate, input_tokens=max(candidate.input_tokens,
                                                    report.input_tokens_upper_bound),
                       output_tokens=output)
    if (candidate.input_tokens != report.input_tokens_upper_bound
            or candidate.output_tokens != output or candidate.cost_microusd != 0):
        return None
    return candidate
