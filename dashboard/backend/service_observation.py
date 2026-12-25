"""H02 scoped file handoff. No network targets or deployment claims from input."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import time

MAX_BYTES = 64 * 1024
MAX_SEQUENCE = 2**53 - 1
FRESH_SECONDS = 30
FUTURE_SECONDS = 5
SERVICES = frozenset(("keycloak", "registry", "gateway", "opa", "spire-server",
                      "spire-agent", "openbao"))
FILENAME = "observation.json"
REASONS = {
    "available": frozenset(("expected_response",)),
    "unavailable": frozenset(("timeout", "connection_failed", "not_ready")),
    "unknown": frozenset(("invalid_response",)),
}


class ObservationError(ValueError):
    """Fixed diagnostic; never include untrusted snapshot content."""


def reject():
    raise ObservationError("invalid_observation")


def _utc(value):
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() != timezone.utc.utcoffset(value):
        reject()
    return value


def _parse_time(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", value
    ):
        reject()
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        reject()


def _format_time(value):
    return _utc(value).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True)
class Registration:
    """Host-owned intent and adapter allowlist, not derived from a snapshot."""

    scope_id: str
    generation: str
    enabled: frozenset[str]
    disabled: frozenset[str]
    adapters: frozenset[str]

    def __post_init__(self):
        if (not isinstance(self.scope_id, str)
            or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", self.scope_id)
            or self.scope_id == "host-loopback"
            or not isinstance(self.generation, str)
            or not re.fullmatch(r"[0-9a-f]{32}", self.generation)
            or any(type(items) is not frozenset or not items <= SERVICES
                   for items in (self.enabled, self.disabled, self.adapters))
            or self.enabled & self.disabled
            or not self.adapters <= self.enabled):
            reject()


@dataclass(frozen=True)
class Sample:
    service_id: str
    checked_at: datetime
    state: str
    reason: str
    duration_ms: int
    http_status: int | None

    def wire(self):
        return dict(service_id=self.service_id, checked_at=_format_time(self.checked_at),
                    method="internal_http", state=self.state, reason=self.reason,
                    duration_ms=self.duration_ms, http_status=self.http_status)


@dataclass(frozen=True)
class Snapshot:
    sequence: int
    samples: tuple[Sample, ...]


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            reject()
        result[key] = value
    return result


def _keys(obj, expected):
    if type(obj) is not dict or obj.keys() != set(expected.split()):
        reject()


def decode(raw: bytes, reg: Registration, now: datetime) -> Snapshot:
    """Strict normalized schema with exact scope/generation and adapter IDs."""
    _utc(now)
    if type(raw) is not bytes or len(raw) > MAX_BYTES:
        reject()
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                         parse_constant=lambda _: reject())
    except (UnicodeError, ValueError, RecursionError):
        reject()
    _keys(obj, "schema_version scope_id generation sequence samples")
    seq = obj["sequence"]
    if (type(obj["schema_version"]) is not int or obj["schema_version"] != 1
        or obj["scope_id"] != reg.scope_id or obj["generation"] != reg.generation
        or type(seq) is not int or not 1 <= seq <= MAX_SEQUENCE
        or type(obj["samples"]) is not list or len(obj["samples"]) != len(reg.adapters)):
        reject()
    samples = {}
    for row in obj["samples"]:
        _keys(row, "service_id checked_at method state reason duration_ms http_status")
        service, state, reason = row["service_id"], row["state"], row["reason"]
        duration, status = row["duration_ms"], row["http_status"]
        checked = _parse_time(row["checked_at"])
        if (type(service) is not str or service not in reg.adapters or service in samples
            or row["method"] != "internal_http"
            or type(state) is not str or state not in REASONS
            or type(reason) is not str or reason not in REASONS[state]
            or type(duration) is not int or not 0 <= duration <= 3000
            or (status is not None and (type(status) is not int or not 100 <= status <= 599))
            or (now - checked).total_seconds() < -FUTURE_SECONDS
            or (reason == "expected_response" and status != 200)
            or (reason == "not_ready" and (status is None or status == 200))
            or (reason in ("timeout", "connection_failed") and status is not None)):
            reject()
        samples[service] = Sample(service, checked, state, reason, duration, status)
    return Snapshot(seq, tuple(samples[key] for key in sorted(samples)))


def encode(reg, sequence, samples, now):
    raw = json.dumps(dict(schema_version=1, scope_id=reg.scope_id,
                          generation=reg.generation, sequence=sequence,
                          samples=[sample.wire() for sample in samples]),
                     separators=(",", ":"), allow_nan=False).encode("utf-8")
    decode(raw, reg, now)
    return raw


def _linked(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0)
        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    )


def _directory(path):
    # Trusted lifecycle supplies an existing absolute, canonical directory.
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts:
        reject()
    for part in (*reversed(path.parents), path):
        info = part.lstat()
        if _linked(info) or not stat.S_ISDIR(info.st_mode):
            reject()
    return path


def _file_info(path):
    info = path.lstat()
    if (_linked(info) or not stat.S_ISREG(info.st_mode)
        or info.st_nlink != 1 or info.st_size > MAX_BYTES):
        reject()
    return info


def _read(directory):
    path = _directory(directory) / FILENAME
    before = _file_info(path)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        opened = os.fstat(stream.fileno())
        if (not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1
            or opened.st_size > MAX_BYTES
            or (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino)):
            reject()
        raw = stream.read(MAX_BYTES + 1)
        after = os.fstat(stream.fileno())
        if (len(raw) > MAX_BYTES or after.st_nlink != 1
            or len(raw) != opened.st_size or after.st_size != opened.st_size
            or after.st_mtime_ns != opened.st_mtime_ns):
            reject()
    return raw


class SnapshotWriter:
    """Single registered writer; supervisor owns exclusive writer lifecycle."""

    def __init__(self, directory, registration, *, resume, now):
        self.directory = _directory(directory)
        self.registration = registration
        self.previous = None
        try:
            raw = _read(self.directory)
        except FileNotFoundError:
            if resume:
                reject()
        else:
            if not resume:
                reject()
            self.previous = decode(raw, registration, now)

    def publish(self, samples, now):
        seq = 1 if self.previous is None else self.previous.sequence + 1
        raw = encode(self.registration, seq, samples, now)
        candidate = decode(raw, self.registration, now)
        _check_progress(self.previous, candidate)
        directory = _directory(self.directory)
        target = directory / FILENAME
        # Do not replace a linked or non-regular destination. Require a matching
        # previous snapshot when resuming; missing/corrupt state needs new generation.
        try:
            existing = decode(_read(directory), self.registration, now)
        except FileNotFoundError:
            existing = None
        if existing != self.previous:
            reject()
        fd, name = tempfile.mkstemp(prefix=".observation-", dir=directory)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, target)
        finally:
            Path(name).unlink(missing_ok=True)
        self.previous = candidate
        return seq


def _check_progress(previous, candidate):
    if previous is not None and (
        candidate.sequence <= previous.sequence
        or any(new.checked_at <= old.checked_at
               for old, new in zip(previous.samples, candidate.samples))
    ):
        reject()


class ObservationReader:
    """Cache one registered generation. Poll sequentially from host lifecycle."""

    def __init__(self, directory, registration, *, wall=None, monotonic=None):
        self.directory = Path(directory)
        self.registration = registration
        self.wall = wall or (lambda: datetime.now(timezone.utc))
        self.monotonic = monotonic or time.monotonic
        self.previous = None
        self.deadlines = {}
        self.expired = set()

    def refresh(self):
        """Return fixed ingestion result; invalid input never overwrites cache."""
        now, tick = _utc(self.wall()), self.monotonic()
        self._expire(now, tick)
        try:
            candidate = decode(_read(self.directory), self.registration, now)
            if candidate == self.previous:
                return "duplicate"
            _check_progress(self.previous, candidate)
        except FileNotFoundError:
            return "missing"
        except (OSError, ObservationError):
            return "rejected"
        self.previous = candidate
        self.expired = set()
        self.deadlines = {
            sample.service_id: tick + max(0, FRESH_SECONDS - max(0, (now - sample.checked_at).total_seconds()))
            for sample in candidate.samples
        }
        self._expire(now, tick)
        return "accepted"

    def _expire(self, now, tick):
        for sample in self.previous.samples if self.previous else ():
            if (tick >= self.deadlines[sample.service_id]
                or (now - sample.checked_at).total_seconds() >= FRESH_SECONDS):
                self.expired.add(sample.service_id)

    def observations(self):
        self._expire(_utc(self.wall()), self.monotonic())
        reg = self.registration
        cached = {sample.service_id: sample for sample in self.previous.samples} if self.previous else {}
        rows = []
        for service in sorted(SERVICES):
            intent = "enabled" if service in reg.enabled else "disabled" if service in reg.disabled else "unknown"
            sample = cached.get(service)
            health = dict(state="unknown", reason="no_sample", last_known_state=None,
                          checked_at=None, method=None, duration_ms=None, http_status=None)
            if intent == "disabled":
                health.update(state="disabled", reason="profile_disabled")
            elif service not in reg.adapters:
                health.update(reason="adapter_pending")
            elif sample:
                health.update(sample.wire())
                del health["service_id"]
                if service in self.expired:
                    health.update(state="stale", reason="sample_expired", last_known_state=sample.state)
            rows.append(dict(schema_version=1, scope_id=reg.scope_id, generation=reg.generation,
                             service_id=service, intent=intent,
                             coverage="implemented" if service in reg.adapters else "pending",
                             deployment=dict(state="unknown", observed_at=None, source=None),
                             health=health, control_effectiveness="not_assessed"))
        return rows
