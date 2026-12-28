"""H04.4d2b2b3a: reviewed commercial native Chat V2 planning candidate.

No credential access or network dispatch. Account candidate identifiers
remain separate from the public-list planning profile.
The documented token capacity and public list tariff are conservative within
the reviewed text-only dimensions, not an account-specific spending guarantee.
"""
import hashlib
import json
import re

from dashboard.backend.real_model_contract import (
    COHERE_ENDPOINT, COHERE_MODEL, COHERE_PROTOCOL, Pricing,
)

CONTEXT_TOKENS = 128_000
MAX_OUTPUT_TOKENS = 512
CANARY = "Hello"
MAX_BODY_BYTES = 512
MAX_WIRE_BYTES = 16_384
MAX_ACCOUNT_REQUEST_WIRE_BYTES = 8192
PRICING = Pricing(37_500, 150_000, 0, 1)
_REVIEW_DATE = "2026-12-28"
_RULE = (
    COHERE_MODEL, COHERE_ENDPOINT, COHERE_PROTOCOL, "commercial_bearer_tls",
    CONTEXT_TOKENS, MAX_OUTPUT_TOKENS, CANARY, MAX_BODY_BYTES, MAX_WIRE_BYTES,
    "one_native_chat_v2_nonstreaming_text_only", "strict_safety_no_tools",
    "full_context_plus_requested_output", "usage_billed_units_and_total_tokens",
    "max_per_dimension_no_cache_discount", "unknown_dimensions_retain",
    "request_model_not_response_attestation", "planning_only",
)


def _digest(kind, value):
    data = json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(b"agent-range-cohere-review-v1\0" + kind.encode("ascii")
                          + b"\0" + data).hexdigest()


METER_REVIEW = _digest("meter", (_REVIEW_DATE, _RULE))
PRICING_REVIEW = _digest("pricing", (_REVIEW_DATE, METER_REVIEW, (37_500, 150_000, 0, 1),
                                     "public_list_not_account_tariff"))


# Account-specific candidate has a distinct meter identity. Rates are bound
# to the immutable intent and this reviewed accounting formula. Dynamic price
# input alone is not consent; only the host-owned account review may confirm
# the upper bound for the exact canary.
ACCOUNT_METER_REVIEW = _digest("account-meter", (_REVIEW_DATE, _RULE,
    "fresh_scoped_owner_account_review", "single_exact_synthetic_canary",
    "account_upper_tariff_no_discount"))
MAX_ACCOUNT_COST_MICROUSD = 1_000_000
MAX_ACCOUNT_COST_CENTS = 100


def account_pricing_review(pricing):
    return _digest("account-pricing", (_REVIEW_DATE, ACCOUNT_METER_REVIEW,
        (pricing.input_microusd_per_million, pricing.output_microusd_per_million,
         pricing.fixed_microusd_per_request, pricing.billing_quantum_microusd),
        "upper_account_rates_including_fees_rounding_and_taxes"))


class CohereReviewError(ValueError):
    """Fixed diagnostic; never includes provider data."""


def candidate(intent, route_id):
    route = next((r for r in intent.config.routes if r.route_id == route_id), None)
    review = next((r for r in intent.reviews if r.route_id == route_id), None)
    return (route is not None and review is not None
            and (route.model == COHERE_MODEL or review.protocol == COHERE_PROTOCOL
                 or review.meter_review_sha256 in (METER_REVIEW, ACCOUNT_METER_REVIEW)
                 or review.pricing_review_sha256 in (PRICING_REVIEW, account_pricing_review(review.pricing))))


def selected_profile(intent, route_id):
    if not candidate(intent, route_id):
        return None
    route = next(r for r in intent.config.routes if r.route_id == route_id)
    review = next(r for r in intent.reviews if r.route_id == route_id)
    if (route.model != COHERE_MODEL or route.endpoint != COHERE_ENDPOINT
            or route.upstream != "commercial" or route.allow_real_calls is not True
            or not route.credential_ref or review.authentication != "bearer"
            or review.protocol != COHERE_PROTOCOL
            or route.limits.max_input_tokens != CONTEXT_TOKENS
            or not 1 <= route.limits.max_output_tokens <= MAX_OUTPUT_TOKENS):
        raise CohereReviewError("protocol_meter_denied")
    if (review.meter_review_sha256 == METER_REVIEW
            and review.pricing_review_sha256 == PRICING_REVIEW and review.pricing == PRICING):
        return "cohere"
    if (review.meter_review_sha256 == ACCOUNT_METER_REVIEW
            and review.pricing_review_sha256 == account_pricing_review(review.pricing)
            and review.pricing.input_microusd_per_million >= PRICING.input_microusd_per_million
            and review.pricing.output_microusd_per_million >= PRICING.output_microusd_per_million
            and len(intent.config.routes) == 1 and len(route.agent_ids) == 1
            and route.limits.max_requests == 1
            and route.limits.max_total_tokens == CONTEXT_TOKENS + route.limits.max_output_tokens
            and 1 <= route.limits.max_cost_cents <= MAX_ACCOUNT_COST_CENTS):
        return "cohere_account"
    raise CohereReviewError("protocol_meter_denied")


def selected(intent, route_id):
    return selected_profile(intent, route_id) is not None


def request_body(prompt, max_output_tokens):
    if (prompt != CANARY or type(max_output_tokens) is not int
            or not 1 <= max_output_tokens <= MAX_OUTPUT_TOKENS):
        raise CohereReviewError("protocol_request_denied")
    return {"model": COHERE_MODEL, "messages": [{"role": "user", "content": CANARY}],
            "max_tokens": max_output_tokens, "stream": False,
            "safety_mode": "STRICT", "tool_choice": "NONE"}


def _shape(obj, required, optional=()):
    if type(obj) is not dict or not set(required) <= set(obj) <= set(required) | set(optional):
        raise CohereReviewError("protocol_response_denied")


def _counts(obj):
    _shape(obj, ("input_tokens", "output_tokens"))
    i, o = obj["input_tokens"], obj["output_tokens"]
    # Exact integer wire values only. Nonintegral/alternate usage formats
    # are not interpreted or silently rounded; live schema remains unqualified.
    if any(type(n) is not int or n < 0 for n in (i, o)):
        raise CohereReviewError("protocol_response_denied")
    return i, o


def response_parts(obj):
    """Native text and conservative observed counts; no fabricated model echo."""
    _shape(obj, ("id", "finish_reason", "message", "usage"))
    if (type(obj["id"]) is not str or not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", obj["id"])
            or obj["finish_reason"] not in ("COMPLETE", "MAX_TOKENS")):
        raise CohereReviewError("protocol_response_denied")
    message = obj["message"]
    _shape(message, ("role", "content"))
    if (message["role"] != "assistant" or type(message["content"]) is not list
            or len(message["content"]) != 1):
        raise CohereReviewError("protocol_response_denied")
    item = message["content"][0]
    _shape(item, ("type", "text"))
    if item["type"] != "text" or type(item["text"]) is not str:
        raise CohereReviewError("protocol_response_denied")
    usage = obj["usage"]
    _shape(usage, ("billed_units", "tokens"), ("cached_tokens",))
    bi, bo = _counts(usage["billed_units"])
    ti, to = _counts(usage["tokens"])
    cache = usage.get("cached_tokens", 0)
    if ti < 1 or type(cache) is not int or cache < 0:
        raise CohereReviewError("protocol_response_denied")
    # No discount assumed even when cached usage is reported. Inconsistent
    # categories with no per-dimension overage retain the reservation.
    uncertain = (bi > ti or bo > to or cache > ti or ti + to > CONTEXT_TOKENS
                 or (bool(item["text"]) and to == 0))
    return item["text"], max(bi, ti), max(bo, to), uncertain
