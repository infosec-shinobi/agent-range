"""Trusted host deployment inventory, separate from collector health."""
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re
import time

from dashboard.backend.service_observation import (
    SERVICES, FRESH_SECONDS, FUTURE_SECONDS, _parse_time, _format_time, _unique, _utc,
)

PROJECT_LABEL = "com.docker.compose.project"
SERVICE_LABEL = "com.docker.compose.service"
ONEOFF_LABEL = "com.docker.compose.oneoff"
GENERATION_LABEL = "io.agentrange.observation.generation"
AUXILIARY = frozenset(("observation-collector", "spire-bootstrap"))
STATES = {"running": "running", "created": "stopped", "exited": "stopped",
          "dead": "stopped", "paused": "unknown", "restarting": "unknown",
          "removing": "unknown"}
RESULTS = frozenset(("observed", "unbound", "inspection_unavailable", "identity_conflict"))
MAX_OUTPUT = 262144
MAX_CONTAINERS = 32


class DeploymentError(ValueError):
    """Fixed diagnostic; no raw Docker output or metadata."""


def _invalid():
    raise DeploymentError("invalid_deployment")


@dataclass(frozen=True)
class Deployment:
    generation: str
    checked_at: datetime
    engine: str | None
    result: str
    states: tuple[tuple[str, str], ...]
    identities: tuple[tuple[str, str], ...] = ()

    def encode(self):
        return json.dumps(dict(schema_version=1, generation=self.generation,
                               checked_at=_format_time(self.checked_at), engine=self.engine,
                               result=self.result, states=dict(self.states), identities=dict(self.identities)),
                          sort_keys=True, separators=(",", ":"))

    @classmethod
    def decode(cls, body, generation):
        try:
            if type(body) is not str or len(body) > 4096:
                _invalid()
            obj = json.loads(body, object_pairs_hook=_unique)
            if (type(obj) is not dict or set(obj) != {
                "schema_version", "generation", "checked_at", "engine", "result", "states", "identities"}
                or type(obj["schema_version"]) is not int or obj["schema_version"] != 1
                or obj["generation"] != generation or type(obj["result"]) is not str
                or obj["result"] not in RESULTS or type(obj["states"]) is not dict
                or (obj["engine"] is not None and (type(obj["engine"]) is not str
                    or not re.fullmatch(r"[0-9a-f]{64}", obj["engine"])))):
                _invalid()
            identities = obj["identities"]
            if (type(identities) is not dict or not identities.keys() <= SERVICES
                or any(type(v) is not str or not re.fullmatch(r"[0-9a-f]{64}", v)
                       for v in identities.values())
                or (identities and obj["engine"] is None)):
                _invalid()
            states = obj["states"]
            if obj["result"] == "observed":
                if (obj["engine"] is None or set(states) != SERVICES
                    or any(type(v) is not str or v not in {"running", "stopped", "absent", "unknown"}
                           for v in states.values())
                    or any(state != "absent" and service not in identities
                           for service, state in states.items())):
                    _invalid()
            elif states:
                _invalid()
            return cls(generation, _parse_time(obj["checked_at"]), obj["engine"],
                       obj["result"], tuple(sorted(states.items())), tuple(sorted(identities.items())))
        except (ValueError, TypeError, RecursionError):
            _invalid()


def normalize(raw, scope, engine, previous, now):
    """Parse only fixed formatted fields from docker ps; fail the entire batch.

    The first successful observation requires a matching container anchor.
    Once bound, empty successful queries on that same daemon mean absent.
    """
    reg = scope.registration
    bound = previous.engine if previous else None
    identities = dict(previous.identities) if previous else {}
    if bound is not None and bound != engine:
        return Deployment(reg.generation, now, bound, "identity_conflict", (), tuple(sorted(identities.items())))
    if type(raw) is not str or len(raw.encode("utf-8")) > MAX_OUTPUT:
        _invalid()
    lines = raw.splitlines()
    if len(lines) > MAX_CONTAINERS:
        _invalid()
    rows = {}
    ids = set()
    for line in lines:
        try:
            fields = json.loads("[" + line + "]", object_pairs_hook=_unique)
        except (ValueError, RecursionError):
            _invalid()
        if (type(fields) is not list or len(fields) != 6
            or any(type(v) is not str for v in fields)):
            _invalid()
        cid, project, service, generation, oneoff, state = fields
        if (not re.fullmatch(r"[0-9a-f]{64}", cid) or cid in ids
            or project != reg.scope_id or generation != reg.generation
            or service not in SERVICES | AUXILIARY or service in rows
            or oneoff.lower() != "false" or state not in STATES):
            _invalid()
        ids.add(cid)
        if service in SERVICES:
            if service in identities and identities[service] != cid:
                _invalid()
            identities[service] = cid
        rows[service] = STATES[state]
    if not rows and bound is None:
        return Deployment(reg.generation, now, None, "unbound", ())
    states = tuple(sorted((service, rows.get(service, "absent")) for service in SERVICES))
    return Deployment(reg.generation, now, engine, "observed", states, tuple(sorted(identities.items())))


class DeploymentReader:
    """Independent freshness latch; rereads never refresh the capture time."""
    def __init__(self, *, wall=None, monotonic=None):
        self.wall = wall or (lambda: datetime.now(timezone.utc))
        self.monotonic = monotonic or time.monotonic
        self.previous = None
        self.deadline = 0
        self.expired = False

    def project(self, record):
        now, tick = _utc(self.wall()), self.monotonic()
        if record is not None:
            age = (now - record.checked_at).total_seconds()
            if age < -FUTURE_SECONDS:
                record = None
            elif record != self.previous:
                # Only a strictly newer observation can renew freshness.
                if self.previous and record.checked_at <= self.previous.checked_at:
                    record = None
                else:
                    self.previous = record
                    self.deadline = tick + max(0, FRESH_SECONDS - max(0, age))
                    self.expired = False
            if record is not None:
                self.expired |= tick >= self.deadline or age >= FRESH_SECONDS
        states = dict(record.states) if record and not self.expired else {}
        return {service: dict(state=states.get(service, "unknown"),
                              observed_at=_format_time(record.checked_at) if record else None,
                              source="trusted_docker_inventory" if record else None,
                              freshness=("stale" if self.expired else "fresh") if record else "unknown",
                              reason=("inventory_expired" if self.expired else record.result)
                              if record else "no_inventory")
                for service in SERVICES}
