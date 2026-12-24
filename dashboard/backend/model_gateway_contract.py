"""H03: host-owned model gateway intent and pure route admission contract.

No networking, secret resolution, deployment or model invocation. This module
is not an authentication, policy, budget accounting or egress enforcement point.
"""
from dataclasses import dataclass, field
import ipaddress
import json
import re
from typing import Literal
from urllib.parse import urlsplit

Gateway = Literal["none", "litellm", "bifrost"]
Upstream = Literal["synthetic", "commercial", "self_hosted"]
MAX_CONFIG_BYTES = 65_536
_ID = re.compile(r"[a-z][a-z0-9_-]{0,63}", re.ASCII)
_GENERATION = re.compile(r"[0-9a-f]{32}", re.ASCII)
_MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}", re.ASCII)
_SECRET = re.compile(r"secret:[a-z][a-z0-9_-]{0,63}", re.ASCII)
_HOST = re.compile(r"[a-zA-Z0-9](?:[a-zA-Z0-9.-]{0,251}[a-zA-Z0-9])?", re.ASCII)


class ContractError(ValueError):
    """Fixed diagnostic only; never include operator input or secrets."""


@dataclass(frozen=True)
class Limits:
    timeout_seconds: int
    max_input_tokens: int
    max_output_tokens: int
    max_requests: int
    max_total_tokens: int
    max_cost_cents: int


@dataclass(frozen=True)
class Route:
    route_id: str
    agent_ids: tuple[str, ...] = field(repr=False)
    upstream: Upstream
    model: str = field(repr=False)
    endpoint: str | None = field(repr=False)
    credential_ref: str | None = field(repr=False)
    allow_real_calls: bool
    limits: Limits


@dataclass(frozen=True)
class GatewayConfig:
    scope_id: str
    generation: str
    gateway: Gateway
    routes: tuple[Route, ...] = field(repr=False)


@dataclass(frozen=True)
class TrustedAgent:
    """Only supplied by the trusted authenticator/lifecycle boundary, not JSON."""
    scope_id: str
    generation: str
    agent_id: str
    active: bool


@dataclass(frozen=True)
class RoutePolicyDecision:
    """Trusted fresh policy outcome for the exact route and agent scope."""
    scope_id: str
    generation: str
    agent_id: str
    route_id: str
    allowed: bool


@dataclass(frozen=True)
class Admission:
    allowed: bool
    reason: str


def _fail(reason: str):
    raise ContractError(reason) from None


def _keys(value, expected):
    if type(value) is not dict or set(value) != set(expected):
        _fail("invalid configuration fields")


def _match(value, pattern):
    if type(value) is not str or not pattern.fullmatch(value):
        _fail("invalid config identifier")
    return value


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        _fail("invalid model limit")
    return value


def _bool(value):
    if type(value) is not bool:
        _fail("invalid consent flag")
    return value


def _limits(raw, real):
    _keys(raw, ("timeout_seconds", "max_input_tokens", "max_output_tokens",
                "max_requests", "max_total_tokens", "max_cost_cents"))
    limits = Limits(
        _integer(raw["timeout_seconds"], 1, 120),
        _integer(raw["max_input_tokens"], 1, 131_072),
        _integer(raw["max_output_tokens"], 1, 32_768),
        _integer(raw["max_requests"], 1, 1_000),
        _integer(raw["max_total_tokens"], 2, 1_000_000),
        _integer(raw["max_cost_cents"], 0, 100_000),
    )
    if limits.max_input_tokens + limits.max_output_tokens > limits.max_total_tokens:
        _fail("per-call limits exceed approval budget")
    if not real and limits.max_cost_cents:
        _fail("synthetic route cannot have a paid budget")
    return limits


def _endpoint(value, upstream):
    # Operator-selected base URL only; this is syntax validation, not DNS or
    # egress authorization. H04 must bind resolved destinations independently.
    if (type(value) is not str or len(value) > 512 or not value.isascii()
            or any(ord(c) <= 32 or ord(c) == 127 for c in value)
            or any(c in value for c in ("\\", "%", "?", "#", "@"))):
        _fail("invalid upstream endpoint")
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        port = parsed.port
        if not host or parsed.username is not None or parsed.password is not None:
            _fail("invalid upstream endpoint")
        authority = f"[{host}]" if ":" in host else host
        if port is not None:
            authority += f":{port}"
        if port == 0 or parsed.netloc.lower() != authority.lower():
            _fail("invalid upstream endpoint")
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
            if not _HOST.fullmatch(host) or ".." in host:
                _fail("invalid upstream endpoint")
        if parsed.scheme != "https" and not (
            upstream == "self_hosted" and parsed.scheme == "http"
            and address is not None and address.is_loopback
        ):
            _fail("upstream requires TLS or literal loopback")
        if not re.fullmatch(r"(?:/[A-Za-z0-9._~-]+)*/?", parsed.path):
            _fail("invalid upstream base path")
        if any(p in (".", "..") for p in parsed.path.split("/")):
            _fail("invalid upstream base path")
    except ValueError:
        _fail("invalid upstream endpoint")
    return value


def _route(raw):
    _keys(raw, ("route_id", "agent_ids", "upstream", "model", "endpoint",
                "credential_ref", "allow_real_calls", "limits"))
    route_id = _match(raw["route_id"], _ID)
    agents = raw["agent_ids"]
    if type(agents) is not list or not 1 <= len(agents) <= 64:
        _fail("invalid agent allowlist")
    agent_ids = tuple(_match(agent, _ID) for agent in agents)
    if len(set(agent_ids)) != len(agent_ids):
        _fail("duplicate agent")
    upstream = raw["upstream"]
    if upstream not in ("synthetic", "commercial", "self_hosted"):
        _fail("unsupported upstream")
    real = upstream != "synthetic"
    consent = _bool(raw["allow_real_calls"])
    endpoint, ref = raw["endpoint"], raw["credential_ref"]
    if real:
        if not consent:
            _fail("real model calls require explicit consent")
        endpoint = _endpoint(endpoint, upstream)
        if ref is not None or upstream == "commercial":
            ref = _match(ref, _SECRET)
    elif consent or endpoint is not None or ref is not None:
        _fail("synthetic routes must remain offline")
    limits = _limits(raw["limits"], real)
    if upstream == "commercial" and not limits.max_cost_cents:
        _fail("commercial route requires a positive cost budget")
    return Route(route_id, agent_ids, upstream, _match(raw["model"], _MODEL),
                 endpoint, ref, consent, limits)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            _fail("duplicate configuration field")
        result[key] = value
    return result


def parse_config(document: bytes) -> GatewayConfig:
    """Parse trusted local configuration bytes, never a browser request.

    Explicit gateway 'none' with no routes = no model. No provider selected
    implies no runtime consumer; parsing never performs any external action.
    """
    if type(document) is not bytes or not 1 <= len(document) <= MAX_CONFIG_BYTES:
        _fail("invalid configuration size")
    try:
        raw = json.loads(document.decode("utf-8"), object_pairs_hook=_unique_object)
    except (ValueError, RecursionError):
        _fail("invalid configuration JSON")
    _keys(raw, ("schema_version", "scope_id", "generation", "gateway", "routes"))
    if type(raw["schema_version"]) is not int or raw["schema_version"] != 1:
        _fail("unsupported configuration version")
    scope = _match(raw["scope_id"], _ID)
    generation = _match(raw["generation"], _GENERATION)
    gateway = raw["gateway"]
    if gateway not in ("none", "litellm", "bifrost"):
        _fail("unsupported gateway")
    routes = raw["routes"]
    if type(routes) is not list or len(routes) > 32:
        _fail("invalid route inventory")
    if (gateway == "none" and routes) or (gateway != "none" and not routes):
        _fail("gateway selection requires consistent routes")
    parsed = tuple(_route(route) for route in routes)
    if len({route.route_id for route in parsed}) != len(parsed):
        _fail("duplicate route")
    return GatewayConfig(scope, generation, gateway, parsed)


def offline_default(scope_id: str, generation: str) -> GatewayConfig:
    return parse_config(json.dumps({
        "schema_version": 1, "scope_id": scope_id, "generation": generation,
        "gateway": "none", "routes": [],
    }).encode("utf-8"))


def admit(config: GatewayConfig, agent: TrustedAgent | None, route_id: str,
          *, decision: RoutePolicyDecision | None, input_tokens: int, output_tokens: int) -> Admission:
    """Necessary pre-dispatch checks only, never sufficient for a model call.

    Caller must authenticate, read fresh lifecycle state, obtain a route-bound
    policy verdict and atomically reserve actual request/token/cost budgets.
    Token counts come from trusted metering, not agent claims.
    """
    if config.gateway == "none":
        return Admission(False, "model_disabled")
    if (not isinstance(agent, TrustedAgent) or agent.active is not True
            or (agent.scope_id, agent.generation) != (config.scope_id, config.generation)):
        return Admission(False, "identity_or_scope_denied")
    route = next((route for route in config.routes if route.route_id == route_id), None)
    if (route is None or agent.agent_id not in route.agent_ids
            or not isinstance(decision, RoutePolicyDecision) or decision.allowed is not True
            or (decision.scope_id, decision.generation, decision.agent_id, decision.route_id)
            != (config.scope_id, config.generation, agent.agent_id, route_id)):
        return Admission(False, "route_denied")
    if (type(input_tokens) is not int or type(output_tokens) is not int
            or not 1 <= input_tokens <= route.limits.max_input_tokens
            or not 1 <= output_tokens <= route.limits.max_output_tokens):
        return Admission(False, "call_limits_denied")
    return Admission(True, "contract_checks_passed")


def capability_matrix() -> tuple[dict, ...]:
    """Desired v1 contract capabilities, not provider observations."""
    return tuple({
        "gateway": gateway,
        "upstreams": () if gateway == "none" else ("synthetic", "commercial", "self_hosted"),
        "implementation": "disabled" if gateway == "none" else "planned",
        "health": "not_observed",
        "control_effectiveness": "not_assessed",
    } for gateway in ("none", "litellm", "bifrost"))
