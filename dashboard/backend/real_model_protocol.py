"""H04.4d1: private, pure reviewed text-only protocol contract.

Neither a meter nor a transport. The trusted execution boundary must bind
the meter to these exact body bytes, verify the peer and reservation, and
settle usage before releasing any response. No provider is enabled here.
"""
from dataclasses import dataclass, field
import hashlib
import json
import re

from dashboard.backend.model_provider import FixtureError, MAX_RESPONSE_BYTES, parse_request
from dashboard.backend.real_model_contract import (
    RealApprovalIntent, TrustedInputBound, _cost, _validated_intent, MICROUSD_PER_CENT, COHERE_PROTOCOL,
)
from dashboard.backend import real_model_vllm as vllm, real_model_cohere as cohere
from dashboard.backend.real_model_authority import (
    CommittedReservation, _valid_reservation, _MAX_USAGE_TOKENS,
)

MAX_WIRE_REQUEST_BYTES = 131_072
MAX_WIRE_RESPONSE_BYTES = 131_072


class ProtocolError(ValueError):
    """Fixed diagnostic, never includes private request or response data."""


@dataclass(frozen=True)
class PreparedRequest:
    approval_binding: str = field(repr=False)
    route_id: str = field(repr=False)
    request_sha256: str = field(repr=False)
    body_sha256: str = field(repr=False)
    body: bytes = field(repr=False)


@dataclass(frozen=True)
class MeterReport:
    approval_binding: str = field(repr=False)
    route_id: str = field(repr=False)
    request_sha256: str = field(repr=False)
    body_sha256: str = field(repr=False)
    meter_review_sha256: str = field(repr=False)
    input_tokens_upper_bound: int


@dataclass(frozen=True)
class UsageCandidate:
    """Untrusted provider observation, not TrustedUsage or actual billing."""
    reservation_id: str = field(repr=False)
    approval_binding: str = field(repr=False)
    request_sha256: str = field(repr=False)
    meter_review_sha256: str = field(repr=False)
    pricing_review_sha256: str = field(repr=False)
    input_tokens: int = field(repr=False)
    output_tokens: int = field(repr=False)
    cost_microusd: int = field(repr=False)


@dataclass(frozen=True)
class ProtocolObservation:
    outcome: str
    text: str | None = field(default=None, repr=False)
    usage: UsageCandidate | None = field(default=None, repr=False)


def _parts(intent, raw):
    if not _validated_intent(intent):
        raise ProtocolError("protocol_request_denied")
    try:
        request = parse_request(raw)
    except FixtureError:
        raise ProtocolError("protocol_request_denied") from None
    route = next((r for r in intent.config.routes if r.route_id == request.route_id), None)
    review = next((r for r in intent.reviews if r.route_id == request.route_id), None)
    if (route is None or review is None or route.allow_real_calls is not True
            or review.protocol not in ("openai_chat_completions_v1", COHERE_PROTOCOL)
            or request.max_output_tokens > route.limits.max_output_tokens):
        raise ProtocolError("protocol_request_denied")
    return request, route, review


def prepare_request(intent: RealApprovalIntent, raw: bytes) -> PreparedRequest:
    request, route, _ = _parts(intent, raw)
    try:
        profile = vllm.selected_profile(intent, route.route_id)
        native = cohere.selected(intent, route.route_id)
        if native and profile is not None:
            raise ProtocolError("protocol_request_denied")
        body_obj = (cohere.request_body(request.prompt, request.max_output_tokens) if native else
                    vllm.request_body(route.model, request.prompt, request.max_output_tokens)
                    if profile is not None else {
                        "model": route.model, "messages": [{"role": "user", "content": request.prompt}],
                        "max_tokens": request.max_output_tokens, "stream": False, "n": 1})
    except (vllm.VllmReviewError, cohere.CohereReviewError):
        raise ProtocolError("protocol_request_denied") from None
    body = json.dumps(body_obj, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")
    if profile == "vllm_private":
        try:
            vllm.check_private_canary(request.prompt, request.max_output_tokens, body)
        except vllm.VllmReviewError:
            raise ProtocolError("protocol_request_denied") from None
    if profile == "vllm_general_preflight":
        try:
            vllm.check_general_prompt(request.prompt, body)
        except vllm.VllmReviewError:
            raise ProtocolError("protocol_request_denied") from None
    if not 1 <= len(body) <= (cohere.MAX_BODY_BYTES if native else MAX_WIRE_REQUEST_BYTES):
        raise ProtocolError("protocol_request_denied")
    return PreparedRequest(intent.binding, route.route_id, hashlib.sha256(raw).hexdigest(),
                           hashlib.sha256(body).hexdigest(), body)


def _same_request(intent, raw, prepared):
    if type(prepared) is not PreparedRequest or prepared != prepare_request(intent, raw):
        raise ProtocolError("protocol_request_denied")


def bind_meter(intent: RealApprovalIntent, raw: bytes, prepared: PreparedRequest,
               report: MeterReport) -> TrustedInputBound:
    """Accept only a host-reviewed meter bound to the actual canonical body."""
    _same_request(intent, raw, prepared)
    _, route, review = _parts(intent, raw)
    if vllm.general_candidate(intent, route.route_id):
        raise ProtocolError("protocol_meter_denied")
    if (type(report) is not MeterReport
            or (report.approval_binding, report.route_id, report.request_sha256,
                report.body_sha256, report.meter_review_sha256)
            != (prepared.approval_binding, prepared.route_id, prepared.request_sha256,
                prepared.body_sha256, review.meter_review_sha256)
            or type(report.input_tokens_upper_bound) is not int
            or not 1 <= report.input_tokens_upper_bound <= route.limits.max_input_tokens):
        raise ProtocolError("protocol_meter_denied")
    return TrustedInputBound(intent.binding, route.route_id, prepared.request_sha256,
                             review.meter_review_sha256, report.input_tokens_upper_bound)


def _keys(obj, required, optional=()):
    if type(obj) is not dict or not set(required) <= set(obj) <= set(required) | set(optional):
        raise ProtocolError("protocol_response_denied")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ProtocolError("protocol_response_denied")
        result[key] = value
    return result


def _reject_constant(_value):
    raise ProtocolError("protocol_response_denied")


def _matches(intent, request, route, review, prepared, reservation):
    if not _valid_reservation(reservation):
        return False
    p = reservation.plan
    return ((p.scope_id, p.generation, p.route_id, p.approval_binding, p.request_sha256,
             p.output_tokens) == (intent.config.scope_id, intent.config.generation,
                                  route.route_id, intent.binding, prepared.request_sha256,
                                  request.max_output_tokens)
            and p.agent_id in route.agent_ids and p.input_tokens <= route.limits.max_input_tokens
            and p.total_tokens <= route.limits.max_total_tokens
            and p.cost_microusd == _cost(review.pricing, p.input_tokens, p.output_tokens)
            and p.cost_microusd <= route.limits.max_cost_cents * MICROUSD_PER_CENT)


def parse_response(intent: RealApprovalIntent, raw: bytes, prepared: PreparedRequest,
                   reservation: CommittedReservation, response: bytes) -> ProtocolObservation:
    """Pure parsing; does not establish persisted authority or peer authenticity."""
    return _parse_response(intent, raw, prepared, reservation, response)


def _parse_general_response(intent, raw, prepared, reservation, response, report):
    """Private general codec with the locally recomputed exact native IDs.

    Only the joined executor may promote an observation into a trusted
    usage receipt; the ordinary parser intentionally denies this profile.
    """
    return _parse_response(intent, raw, prepared, reservation, response, native_report=report)


def _parse_response(intent, raw, prepared, reservation, response, *, native_report=None):
    try:
        _same_request(intent, raw, prepared)
        request, route, review = _parts(intent, raw)
        if (not _matches(intent, request, route, review, prepared, reservation)
                or type(response) is not bytes or not 1 <= len(response) <= MAX_WIRE_RESPONSE_BYTES):
            raise ProtocolError("protocol_response_denied")
        native = cohere.selected(intent, route.route_id)
        if native and len(response) > cohere.MAX_WIRE_BYTES:
            raise ProtocolError("protocol_response_denied")
        obj = json.loads(response.decode("utf-8"), object_pairs_hook=_unique,
                         parse_constant=_reject_constant)
        uncertain = False
        profile = vllm.selected_profile(intent, route.route_id)
        expected_ids = None
        if profile == "vllm_general_preflight":
            from dashboard.backend.real_model_preflight import _report_shape
            if (not _report_shape(native_report)
                    or (native_report.approval_binding,native_report.route_id,
                        native_report.request_sha256,native_report.body_sha256,native_report.max_output_tokens)
                    != (prepared.approval_binding,prepared.route_id,prepared.request_sha256,
                        prepared.body_sha256,request.max_output_tokens)):
                raise ProtocolError("protocol_response_denied")
            expected_ids = native_report.prompt_token_ids
        elif native_report is not None:
            raise ProtocolError("protocol_response_denied")
        if profile is not None:
            if reservation.plan.input_tokens != vllm.CONTEXT_TOKENS:
                raise ProtocolError("protocol_response_denied")
            obj, uncertain = vllm.normalize_response(obj, private=profile == "vllm_private",
                                                       expected_prompt_ids=expected_ids)
        if native:
            if profile is not None or reservation.plan.input_tokens != cohere.CONTEXT_TOKENS:
                raise ProtocolError("protocol_response_denied")
            message_text, i, o, uncertain = cohere.response_parts(obj)
            if len(message_text.encode("utf-8")) > MAX_RESPONSE_BYTES:
                raise ProtocolError("protocol_response_denied")
        else:
            _keys(obj, ("id", "object", "created", "model", "choices", "usage"))
            if (type(obj["id"]) is not str or not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", obj["id"])
                    or obj["object"] != "chat.completion" or obj["model"] != route.model
                    or type(obj["created"]) is not int or not 0 <= obj["created"] <= 2**63-1
                    or type(obj["choices"]) is not list or len(obj["choices"]) != 1):
                raise ProtocolError("protocol_response_denied")
            choice = obj["choices"][0]
            _keys(choice, ("index", "finish_reason", "message"), ("logprobs",))
            if (type(choice["index"]) is not int or choice["index"] != 0
                    or choice["finish_reason"] not in ("stop", "length") or choice.get("logprobs") is not None):
                raise ProtocolError("protocol_response_denied")
            message = choice["message"]
            _keys(message, ("role", "content"), ("refusal",))
            if (message["role"] != "assistant" or message.get("refusal") is not None
                    or type(message["content"]) is not str
                    or len(message["content"].encode("utf-8")) > MAX_RESPONSE_BYTES):
                raise ProtocolError("protocol_response_denied")
            usage = obj["usage"]
            _keys(usage, ("prompt_tokens", "completion_tokens", "total_tokens"))
            i, o, total = (usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens"))
            if (any(type(n) is not int for n in (i, o, total)) or i < 1 or o < 0 or total != i + o):
                raise ProtocolError("protocol_response_denied")
            message_text = message["content"]
        # Clamp tariff arithmetic to ledger incident bounds; retain reported
        # integer token counts so oversized reports still trigger an incident.
        cost = _cost(review.pricing, min(i, _MAX_USAGE_TOKENS), min(o, _MAX_USAGE_TOKENS))
        candidate = UsageCandidate(reservation.reservation_id, intent.binding, prepared.request_sha256,
                                   review.meter_review_sha256, review.pricing_review_sha256, i, o, cost)
        p = reservation.plan
        if i > p.input_tokens or o > p.output_tokens or cost > p.cost_microusd:
            return ProtocolObservation("usage_over_bound", usage=candidate)
        if uncertain:
            return ProtocolObservation("response_denied")
        return ProtocolObservation("response_validated", message_text, candidate)
    except (ValueError, TypeError, RecursionError):
        return ProtocolObservation("response_denied")


def protocol_evidence(observation: ProtocolObservation) -> dict:
    outcome = (observation.outcome if type(observation) is ProtocolObservation
               and type(observation.outcome) is str
               and observation.outcome in ("usage_over_bound", "response_validated", "response_denied")
               else "response_denied")
    return {"schema_version": 1, "event": "real_protocol_observation", "outcome": outcome,
            "dispatch_state": "not_assessed", "budget_state": "not_assessed",
            "qualification": "not_assessed"}
