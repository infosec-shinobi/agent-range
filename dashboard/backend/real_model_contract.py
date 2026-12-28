"""H04.4a: trusted real-route intent and conservative reservation planning.

Pure contract only: no secret resolution, tokenization, database, network,
gateway adapter or authority mutation. The trusted caller must supply current
approval, verified identity/policy and a reviewed request-bound token bound.
A planned reservation is not a reservation or authorization to dispatch.
"""
from dataclasses import asdict, dataclass, field
import hashlib
import json
import re

from dashboard.backend.model_gateway_contract import (
    ContractError, GatewayConfig, Route, RoutePolicyDecision, TrustedAgent,
    _GENERATION, _ID, _integer, _keys, _match, _unique_object, admit, parse_config,
)
from dashboard.backend.model_provider import FixtureError, parse_request

MAX_APPROVAL_BYTES = 131_072
MICROUSD_PER_CENT = 10_000
TOKENS_PER_MILLION = 1_000_000
MAX_RATE = 10**12  # micro-USD per million tokens, integer arithmetic only
MAX_FIXED = 10**9
MAX_QUANTUM = 10**6
_DIGEST = re.compile(r"[0-9a-f]{64}", re.ASCII)
_PROTOCOL = "openai_chat_completions_v1"
COHERE_PROTOCOL = "cohere_chat_v2"
COHERE_MODEL = "command-r7b-12-2024"
COHERE_ENDPOINT = "https://api.cohere.ai/v2"


@dataclass(frozen=True)
class Pricing:
    input_microusd_per_million: int
    output_microusd_per_million: int
    fixed_microusd_per_request: int
    billing_quantum_microusd: int


@dataclass(frozen=True)
class RouteReview:
    route_id: str
    protocol: str
    authentication: str
    meter_review_sha256: str = field(repr=False)
    pricing_review_sha256: str = field(repr=False)
    pricing: Pricing = field(repr=False)


@dataclass(frozen=True)
class RealApprovalIntent:
    """Private, immutable operator intent; only a later store makes it active."""

    config: GatewayConfig = field(repr=False)
    reviews: tuple[RouteReview, ...] = field(repr=False)

    @property
    def binding(self) -> str:
        # Domain separation from synthetic approval bindings; exact config,
        # route order, review inventory and rates are part of the binding.
        raw = json.dumps(asdict(self), sort_keys=True, separators=(",", ":")).encode("ascii")
        return hashlib.sha256(b"agent-range-real-approval-v1\0" + raw).hexdigest()


@dataclass(frozen=True)
class TrustedInputBound:
    """Supplied by reviewed server-side meter, not parsed from agent input.

    The bound includes any framing, system messages and provider-specific
    billed input overhead. No fallback to UTF-8 bytes or claimed usage.
    """

    approval_binding: str = field(repr=False)
    route_id: str = field(repr=False)
    request_sha256: str = field(repr=False)
    meter_review_sha256: str = field(repr=False)
    input_tokens_upper_bound: int


@dataclass(frozen=True)
class ReservationPlan:
    scope_id: str
    generation: str
    route_id: str
    approval_binding: str = field(repr=False)
    agent_id: str = field(repr=False)
    request_sha256: str = field(repr=False)
    requests: int
    input_tokens: int
    output_tokens: int
    cost_microusd: int

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass(frozen=True)
class PlanResult:
    reason: str
    plan: ReservationPlan | None = field(default=None, repr=False)


def _digest(value):
    value = _match(value, _DIGEST)
    if value == "0" * 64:
        raise ContractError("missing review binding")
    return value


def _pricing(raw):
    _keys(raw, ("input_microusd_per_million", "output_microusd_per_million",
                "fixed_microusd_per_request", "billing_quantum_microusd"))
    return Pricing(
        _integer(raw["input_microusd_per_million"], 0, MAX_RATE),
        _integer(raw["output_microusd_per_million"], 0, MAX_RATE),
        _integer(raw["fixed_microusd_per_request"], 0, MAX_FIXED),
        _integer(raw["billing_quantum_microusd"], 1, MAX_QUANTUM),
    )


def _review(raw, route: Route):
    _keys(raw, ("route_id", "protocol", "authentication", "meter_review_sha256",
                "pricing_review_sha256", "pricing"))
    if (raw["route_id"] != route.route_id or raw["protocol"] not in (_PROTOCOL, COHERE_PROTOCOL)
            or raw["authentication"] != ("bearer" if route.credential_ref else "none")
            or (raw["authentication"] == "none" and route.upstream != "self_hosted")):
        raise ContractError("real route review denied")
    if raw["protocol"] == COHERE_PROTOCOL and (route.upstream != "commercial"
            or route.model != COHERE_MODEL or route.endpoint != COHERE_ENDPOINT):
        raise ContractError("real route review denied")
    pricing = _pricing(raw["pricing"])
    if route.upstream == "commercial" and not any((
            pricing.input_microusd_per_million, pricing.output_microusd_per_million,
            pricing.fixed_microusd_per_request)):
        raise ContractError("commercial pricing bound required")
    # At least one minimally sized call must be within the consent budget.
    # Larger calls are independently checked by the planner.
    if _cost(pricing, 1, 1) > route.limits.max_cost_cents * MICROUSD_PER_CENT:
        raise ContractError("pricing exceeds consent budget")
    return RouteReview(route.route_id, raw["protocol"], raw["authentication"],
                       _digest(raw["meter_review_sha256"]), _digest(raw["pricing_review_sha256"]),
                       pricing)


def parse_real_approval(document: bytes) -> RealApprovalIntent:
    """Parse explicit private host review envelope around unchanged H03 v1.

    Reject mixed/synthetic/default configurations to avoid an implicit
    fallback or a second authority for an existing synthetic generation.
    Durable non-renewal and single active scope are H04.4b requirements.
    """
    if type(document) is not bytes or not 1 <= len(document) <= MAX_APPROVAL_BYTES:
        raise ContractError("invalid real approval size")
    try:
        raw = json.loads(document.decode("utf-8"), object_pairs_hook=_unique_object)
        _keys(raw, ("schema_version", "config", "reviews"))
        if type(raw["schema_version"]) is not int or raw["schema_version"] != 1:
            raise ContractError("unsupported real approval version")
        config = parse_config(json.dumps(raw["config"], ensure_ascii=True, allow_nan=False,
                                         separators=(",", ":")).encode("ascii"))
        if (config.gateway == "none" or config.generation == "0" * 32
                or not config.routes or any(r.upstream == "synthetic" for r in config.routes)):
            raise ContractError("real approval requires explicit real routes")
        reviews = raw["reviews"]
        if type(reviews) is not list or len(reviews) != len(config.routes):
            raise ContractError("real route review inventory denied")
        by_id = {}
        for review in reviews:
            if type(review) is not dict:
                raise ContractError("real route review inventory denied")
            route_id = _match(review.get("route_id"), _ID)
            if route_id in by_id:
                raise ContractError("real route review inventory denied")
            by_id[route_id] = review
        if set(by_id) != {r.route_id for r in config.routes}:
            raise ContractError("real route review inventory denied")
        return RealApprovalIntent(config, tuple(_review(by_id[r.route_id], r) for r in config.routes))
    except (ValueError, TypeError, RecursionError):
        raise ContractError("real approval denied") from None


def _ceil_ratio(numerator: int, denominator: int) -> int:
    return (numerator + denominator - 1) // denominator


def _cost(pricing: Pricing, input_tokens: int, output_tokens: int) -> int:
    # Round EACH billed category upwards to the reviewed billing quantum.
    # This intentionally over-reserves rather than assuming aggregate rounding.
    q = pricing.billing_quantum_microusd
    return q * (
        _ceil_ratio(input_tokens * pricing.input_microusd_per_million, TOKENS_PER_MILLION * q)
        + _ceil_ratio(output_tokens * pricing.output_microusd_per_million, TOKENS_PER_MILLION * q)
        + _ceil_ratio(pricing.fixed_microusd_per_request, q)
    )


def _validated_intent(intent: RealApprovalIntent) -> bool:
    # The store will persist only a parser-approved intent. Reject malformed
    # direct dataclass construction or replacement here too; do not rely on
    # frozen dataclasses as unforgeable authority objects.
    if type(intent) is not RealApprovalIntent:
        return False
    try:
        document = json.dumps({"schema_version": 1,
                               "config": {"schema_version": 1, **asdict(intent.config)},
                               "reviews": [asdict(r) for r in intent.reviews]},
                              separators=(",", ":"), allow_nan=False).encode("ascii")
        return parse_real_approval(document) == intent
    except (ValueError, TypeError, AttributeError, RecursionError):
        return False


def plan_reservation(intent: RealApprovalIntent, raw: bytes, *, active_binding: str | None,
                     agent: TrustedAgent | None, decision: RoutePolicyDecision | None,
                     bound: TrustedInputBound | None) -> PlanResult:
    """Check exact active approval, authentication/policy and metering binding.

    The active binding is supplied by the trusted authority; this pure
    helper neither reads nor creates one. Never use from an agent endpoint
    without transactional revalidation and committed reservation (H04.4b).
    """
    if (not _validated_intent(intent) or type(active_binding) is not str
            or active_binding != intent.binding):
        return PlanResult("real_approval_denied")
    try:
        request = parse_request(raw)
    except FixtureError:
        return PlanResult("invalid_request")
    # Check identity and policy before checking the meter to avoid a route
    # inventory oracle for unauthorized callers. H03 checks are necessary.
    admission = admit(intent.config, agent, request.route_id, decision=decision,
                      input_tokens=1, output_tokens=request.max_output_tokens)
    if not admission.allowed:
        return PlanResult(admission.reason)
    route = next(r for r in intent.config.routes if r.route_id == request.route_id)
    review = next((r for r in intent.reviews if r.route_id == request.route_id), None)
    if (review is None or route.upstream == "synthetic" or route.allow_real_calls is not True
            or review.protocol not in (_PROTOCOL, COHERE_PROTOCOL)):
        return PlanResult("real_approval_denied")
    if (not isinstance(bound, TrustedInputBound)
            or (bound.approval_binding, bound.route_id, bound.request_sha256, bound.meter_review_sha256)
            != (active_binding, request.route_id, hashlib.sha256(raw).hexdigest(), review.meter_review_sha256)
            or type(bound.input_tokens_upper_bound) is not int or bound.input_tokens_upper_bound < 1):
        return PlanResult("metering_denied")
    # Even a pure plan cannot use an arbitrary lower commercial meter or
    # downgrade to the generic fixture protocol. Account review is still absent.
    from dashboard.backend import real_model_cohere as cohere
    try:
        if cohere.selected(intent, route.route_id):
            cohere.request_body(request.prompt, request.max_output_tokens)
            if bound.input_tokens_upper_bound != cohere.CONTEXT_TOKENS:
                return PlanResult("metering_denied")
    except cohere.CohereReviewError:
        return PlanResult("metering_denied")
    admission = admit(intent.config, agent, request.route_id, decision=decision,
                      input_tokens=bound.input_tokens_upper_bound, output_tokens=request.max_output_tokens)
    if not admission.allowed:
        return PlanResult(admission.reason)
    cost = _cost(review.pricing, bound.input_tokens_upper_bound, request.max_output_tokens)
    if cost > route.limits.max_cost_cents * MICROUSD_PER_CENT:
        return PlanResult("cost_bound_denied")
    return PlanResult("reservation_planned", ReservationPlan(
        intent.config.scope_id, intent.config.generation, route.route_id, intent.binding,
        agent.agent_id, bound.request_sha256, 1, bound.input_tokens_upper_bound,
        request.max_output_tokens, cost))


_REASONS = frozenset(("real_approval_denied", "invalid_request", "model_disabled",
                      "identity_or_scope_denied", "route_denied", "call_limits_denied",
                      "metering_denied", "cost_bound_denied", "reservation_planned"))


def _safe_plan(plan) -> bool:
    return (type(plan) is ReservationPlan
            and type(plan.scope_id) is str and _ID.fullmatch(plan.scope_id) is not None
            and type(plan.generation) is str and _GENERATION.fullmatch(plan.generation) is not None
            and plan.generation != "0" * 32
            and type(plan.route_id) is str and _ID.fullmatch(plan.route_id) is not None
            and type(plan.agent_id) is str and _ID.fullmatch(plan.agent_id) is not None
            and type(plan.request_sha256) is str and _DIGEST.fullmatch(plan.request_sha256) is not None
            and type(plan.approval_binding) is str and _DIGEST.fullmatch(plan.approval_binding) is not None
            and type(plan.requests) is int and plan.requests == 1
            and type(plan.input_tokens) is int and 1 <= plan.input_tokens <= 131_072
            and type(plan.output_tokens) is int and 1 <= plan.output_tokens <= 32_768
            and type(plan.cost_microusd) is int and 0 <= plan.cost_microusd <= 100_000 * MICROUSD_PER_CENT)


def reservation_evidence(result: PlanResult) -> dict:
    """Fixed schema, no prompt/model/secret/reference/destination/review digest.

    Only call with planner results; never serialize the private intent or
    bound. The projection is not proof that a reservation or call occurred.
    """
    reason = (result.reason if type(result) is PlanResult and type(result.reason) is str
              and result.reason in _REASONS else "real_approval_denied")
    if reason == "reservation_planned" and not _safe_plan(result.plan):
        reason = "real_approval_denied"
    projection = {"schema_version": 1, "event": "real_reservation_plan",
                  "outcome": reason, "budget_state": "not_reserved",
                  "dispatch_state": "not_executed", "qualification": "not_assessed"}
    if reason == "reservation_planned" and result.plan is not None:
        plan = result.plan
        projection.update(scope_id=plan.scope_id, generation=plan.generation, route_id=plan.route_id,
                          proposed_requests=plan.requests, proposed_input_tokens=plan.input_tokens,
                          proposed_output_tokens=plan.output_tokens, proposed_cost_microusd=plan.cost_microusd)
    return projection
