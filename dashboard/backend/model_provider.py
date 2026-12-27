"""H04.1: explicitly invoked, local synthetic model path; no HTTP or LLM.

This is a trusted-host fixture, not an agent ingress or an authenticator.
The caller must supply freshly verified H03 identity and policy objects.
No adapter is registered with the dashboard, Compose, or Free Lab.
"""
from contextlib import closing
from dataclasses import asdict, dataclass, field
import hashlib
import json
import os
import re
from pathlib import Path
import sqlite3
from threading import Lock
from typing import Protocol

from dashboard.backend.model_gateway_contract import (
    GatewayConfig, Route, RoutePolicyDecision, TrustedAgent, admit,
)

MAX_REQUEST_BYTES = 65_536
MAX_RESPONSE_BYTES = 32_768
FIXTURE_TEXT = "Synthetic fixture response."


class FixtureError(ValueError):
    """Fixed diagnostic; never includes request, destination or provider data."""


@dataclass(frozen=True)
class ModelRequest:
    route_id: str = field(repr=False)
    prompt: str = field(repr=False)
    max_output_tokens: int


@dataclass(frozen=True)
class ProviderRequest:
    """Server-resolved dispatch; never deserialize this type at agent ingress."""
    scope_id: str
    generation: str
    route_id: str
    model: str = field(repr=False)
    prompt: str = field(repr=False)
    max_output_tokens: int
    timeout_seconds: int
    gateway: str


@dataclass(frozen=True)
class ProviderResponse:
    text: str = field(repr=False)
    input_tokens: int
    output_tokens: int


class ProviderAdapter(Protocol):
    """Single bounded, non-streaming call; no implicit fallback or retry."""

    def dispatch(self, request: ProviderRequest) -> ProviderResponse: ...


@dataclass(frozen=True)
class ModelResult:
    outcome: str
    response: ProviderResponse | None = field(default=None, repr=False)


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise FixtureError("invalid_request")
        obj[key] = value
    return obj


def parse_request(raw: bytes) -> ModelRequest:
    """Agent-facing payload shape; no caller-selected transport/model/identity."""
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_REQUEST_BYTES:
        raise FixtureError("invalid_request")
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        if type(obj) is not dict or set(obj) != {"route_id", "prompt", "max_output_tokens"}:
            raise FixtureError("invalid_request")
        route, prompt, limit = obj["route_id"], obj["prompt"], obj["max_output_tokens"]
        if (type(route) is not str or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", route, re.ASCII)
                or type(prompt) is not str or not 1 <= len(prompt.encode("utf-8")) <= MAX_REQUEST_BYTES
                or type(limit) is not int or not 1 <= limit <= MAX_RESPONSE_BYTES):
            raise FixtureError("invalid_request")
    except (ValueError, RecursionError):
        raise FixtureError("invalid_request") from None
    return ModelRequest(route, prompt, limit)


def _synthetic(route: Route) -> bool:
    return (route.upstream == "synthetic" and route.endpoint is None
            and route.credential_ref is None and route.allow_real_calls is False
            and route.limits.max_cost_cents == 0)


def _binding(config: GatewayConfig) -> str:
    # Bind the whole trusted configuration, not just scope/route names.
    # Only synthetic configurations may reach this function.
    return hashlib.sha256(json.dumps(asdict(config), sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


class SyntheticBudget:
    """Host-owned durable reservation ledger; never created on invocation.

    One path per owned approval generation, provisioned explicitly in a
    trusted private directory. No prompts, outputs or secret references stored.
    Reservations charge the full upper bound, with no refund or renewal.
    """

    @staticmethod
    def provision(path: Path, config: GatewayConfig) -> None:
        if (config.gateway not in ("litellm", "bifrost") or not config.routes
                or not all(_synthetic(route) for route in config.routes)):
            raise FixtureError("fixture_config_denied")
        path = Path(path)
        try:
            # Exclusive creation: never reset an existing approval window.
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
            with closing(sqlite3.connect(path, timeout=0.5)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE binding (digest TEXT NOT NULL)")
                db.execute("INSERT INTO binding VALUES (?)", (_binding(config),))
                db.execute("""CREATE TABLE usage (
                    route TEXT PRIMARY KEY,
                    requests INTEGER NOT NULL CHECK(requests >= 0),
                    tokens INTEGER NOT NULL CHECK(tokens >= 0))""")
                db.executemany("INSERT INTO usage VALUES (?, 0, 0)",
                               [(route.route_id,) for route in config.routes])
        except (OSError, sqlite3.Error):
            # Leave failed provisioning artifacts in place for trusted review;
            # do not delete/recreate a potentially consumed ledger.
            raise FixtureError("budget_unavailable") from None

    def __init__(self, path: Path, config: GatewayConfig):
        self._path = Path(path).resolve()
        self._config = config

    def reserve(self, route: Route, tokens: int) -> str:
        """Atomic across threads/processes; commit before any dispatch."""
        if (route not in self._config.routes or not _synthetic(route)
                or type(tokens) is not int or not 2 <= tokens <=
                route.limits.max_input_tokens + route.limits.max_output_tokens):
            return "budget_denied"
        try:
            with closing(sqlite3.connect(self._path.as_uri() + "?mode=rw", uri=True,
                                         timeout=0.5)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                if db.execute("SELECT digest FROM binding").fetchall() != [(_binding(self._config),)]:
                    return "budget_unavailable"
                updated = db.execute(
                    """UPDATE usage SET requests=requests+1, tokens=tokens+?
                       WHERE route=? AND requests>=0 AND tokens>=0 AND requests<?
                       AND tokens<=?""",
                    (tokens, route.route_id, route.limits.max_requests,
                     route.limits.max_total_tokens - tokens),
                )
                if updated.rowcount != 1:
                    return "budget_denied"
                # Connection context commits before function returns.
                return "reserved"
        except sqlite3.Error:
            return "budget_unavailable"


class SyntheticModelBackend:
    """Local deterministic implementation, independently counts dispatches.

    UTF-8 byte units are a conservative synthetic meter, not a real tokenizer.
    Fixed ASCII response is bounded by the approved output unit count.
    """

    def __init__(self, config: GatewayConfig):
        self._config = config
        self._counts = {route.route_id: 0 for route in config.routes if _synthetic(route)}
        self._lock = Lock()

    def request_count(self, route_id: str) -> int:
        with self._lock:
            return self._counts.get(route_id, 0)

    def dispatch(self, request: ProviderRequest) -> ProviderResponse:
        route = next((r for r in self._config.routes if r.route_id == request.route_id), None)
        if (self._config.gateway not in ("litellm", "bifrost") or route is None
                or not _synthetic(route)
                or (request.scope_id, request.generation, request.model, request.gateway)
                != (self._config.scope_id, self._config.generation, route.model, self._config.gateway)
                or type(request.prompt) is not str or len(request.prompt) > MAX_REQUEST_BYTES
                or type(request.max_output_tokens) is not int
                or not 1 <= request.max_output_tokens <= min(route.limits.max_output_tokens, MAX_RESPONSE_BYTES)
                or request.timeout_seconds != route.limits.timeout_seconds):
            raise FixtureError("fixture_dispatch_denied")
        try:
            size = len(request.prompt.encode("utf-8"))
        except UnicodeError:
            raise FixtureError("fixture_dispatch_denied") from None
        if not 1 <= size <= min(MAX_REQUEST_BYTES, route.limits.max_input_tokens):
            raise FixtureError("fixture_dispatch_denied")
        with self._lock:
            self._counts[route.route_id] += 1
        text = FIXTURE_TEXT[:request.max_output_tokens]
        return ProviderResponse(text, size, len(text))


class SyntheticModelRunner:
    """Trusted orchestration for the fixture only, never a live provider router."""

    def __init__(self, config: GatewayConfig, budget_path: Path | None = None):
        self._config = config
        self._backend = SyntheticModelBackend(config)
        self._adapter: ProviderAdapter = self._backend
        self._budget = None if budget_path is None else SyntheticBudget(budget_path, config)

    def request_count(self, route_id: str) -> int:
        """Independent fixture-side dispatch count (this process only)."""
        return self._backend.request_count(route_id)

    def invoke(self, raw: bytes, *, agent: TrustedAgent | None,
               decision: RoutePolicyDecision | None) -> ModelResult:
        if self._config.gateway == "none":
            return ModelResult("model_disabled")
        try:
            request = parse_request(raw)
        except FixtureError:
            return ModelResult("invalid_request")
        size = len(request.prompt.encode("utf-8"))
        admission = admit(self._config, agent, request.route_id, decision=decision,
                          input_tokens=size, output_tokens=request.max_output_tokens)
        if not admission.allowed:
            return ModelResult(admission.reason)
        route = next(r for r in self._config.routes if r.route_id == request.route_id)
        # Do not fall through to real APIs, even if they are valid H03 intent.
        if not all(_synthetic(r) for r in self._config.routes):
            return ModelResult("fixture_config_denied")
        if self._budget is None:
            return ModelResult("budget_unavailable")
        reservation = self._budget.reserve(route, size + request.max_output_tokens)
        if reservation != "reserved":
            return ModelResult(reservation)
        try:
            response = self._adapter.dispatch(ProviderRequest(
                self._config.scope_id, self._config.generation, route.route_id,
                route.model, request.prompt, request.max_output_tokens, route.limits.timeout_seconds,
                self._config.gateway,
            ))
        except FixtureError:
            return ModelResult("fixture_dispatch_denied")
        return ModelResult("synthetic_response", response)
