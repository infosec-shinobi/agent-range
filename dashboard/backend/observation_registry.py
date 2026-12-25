"""Host-owned H02.4a registration and read-only scoped observations.

Only a trusted local operator CLI may register/rotate/revoke. No Docker
or browser-supplied filesystem paths, profiles or deployment state.
Trusted inventory inspection is performed separately by the local CLI.
"""
from __future__ import annotations

from contextlib import closing, contextmanager
from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3
import stat
from threading import Lock
from uuid import uuid4

from dashboard.backend.deployment_observation import Deployment, DeploymentError, DeploymentReader
from dashboard.backend.observation_collector import OPA_ADAPTERS, IDENTITY_ADAPTERS
from dashboard.backend.service_observation import (
    ObservationError, ObservationReader, Registration, _directory, _linked, _unique,
)

PROFILES = {"opa": OPA_ADAPTERS, "opa-spire": IDENTITY_ADAPTERS}
MAX_SCOPES = 64
MAX_RECORD_BYTES = 4096


class RegistryError(ValueError):
    """Fixed failure codes, safe for local diagnostics and API responses."""


def _scope(value):
    Registration(value, "0"*32, frozenset(), frozenset(), frozenset())
    return value


def _ensure_directory(path):
    try:
        return _directory(path)
    except FileNotFoundError:
        _ensure_directory(path.parent)
        path.mkdir(mode=0o700, exist_ok=True)
        return _directory(path)


def _regular_or_missing(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if _linked(info) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise RegistryError("registry_unavailable")
    return True


@dataclass(frozen=True)
class Scope:
    registration: Registration
    profile: str

    def __post_init__(self):
        if self.profile not in PROFILES or self.registration.adapters != PROFILES[self.profile]:
            raise RegistryError("registry_unavailable")

    def public(self):
        reg = self.registration
        return dict(schema_version=1, scope_id=reg.scope_id, generation=reg.generation,
                    profile=self.profile, intent_source="local_operator",
                    enabled=sorted(reg.enabled), disabled=sorted(reg.disabled),
                    adapters=sorted(reg.adapters))


def _load_scope(scope_id, body):
    if not isinstance(body, str) or len(body.encode("utf-8")) > MAX_RECORD_BYTES:
        raise RegistryError("registry_unavailable")
    try:
        obj = json.loads(body, object_pairs_hook=_unique)
        if (type(obj) is not dict or obj.keys() != {
            "schema_version", "scope_id", "generation", "profile", "intent_source",
            "enabled", "disabled", "adapters",
        } or type(obj["schema_version"]) is not int or obj["schema_version"] != 1
            or obj["scope_id"] != scope_id or obj["intent_source"] != "local_operator"
            or not isinstance(obj["profile"], str)):
            raise RegistryError("registry_unavailable")
        for field in ("enabled", "disabled", "adapters"):
            items = obj[field]
            if (type(items) is not list or any(type(item) is not str for item in items)
                or len(items) != len(set(items))):
                raise RegistryError("registry_unavailable")
        reg = Registration(scope_id, obj["generation"], frozenset(obj["enabled"]),
                           frozenset(obj["disabled"]), frozenset(obj["adapters"]))
        return Scope(reg, obj["profile"])
    except (ValueError, TypeError, KeyError, RecursionError):
        raise RegistryError("registry_unavailable") from None


class Registry:
    """SQLite active metadata outside the collector's exact writable mount."""

    def __init__(self, directory: Path):
        self.directory = Path(directory)
        self.path = self.directory / "registry.sqlite3"

    @contextmanager
    def _db(self, *, write=False):
        try:
            if write:
                _ensure_directory(self.directory)
            else:
                try:
                    _directory(self.directory)
                except FileNotFoundError:
                    yield None
                    return
            exists = _regular_or_missing(self.path)
            for suffix in ("-journal", "-wal", "-shm"):
                _regular_or_missing(self.path.with_name(self.path.name+suffix))
            if not exists and not write:
                yield None
                return
            mode = "rwc" if write else "ro"
            uri = self.path.as_uri()+"?mode="+mode
            with closing(sqlite3.connect(uri, uri=True, timeout=1.0)) as db, db:
                if write:
                    db.execute("CREATE TABLE IF NOT EXISTS scopes (id TEXT PRIMARY KEY, body TEXT NOT NULL)")
                    db.execute("CREATE TABLE IF NOT EXISTS deployments (id TEXT PRIMARY KEY, body TEXT NOT NULL)")
                    db.execute("BEGIN IMMEDIATE")
                yield db
        except (OSError, sqlite3.Error, ObservationError):
            raise RegistryError("registry_unavailable") from None

    def directory_for(self, scope):
        reg = scope.registration
        return self.directory/"snapshots"/reg.scope_id/reg.generation

    @staticmethod
    def _get(db, scope_id):
        row = None if db is None else db.execute(
            "SELECT body FROM scopes WHERE id = ?", (scope_id,)).fetchone()
        return None if row is None else _load_scope(scope_id, row[0])

    def get(self, scope_id):
        _scope(scope_id)
        with self._db() as db:
            return self._get(db, scope_id)

    def list(self):
        with self._db() as db:
            rows = [] if db is None else db.execute(
                "SELECT id, body FROM scopes ORDER BY id LIMIT ?", (MAX_SCOPES+1,)).fetchall()
            if len(rows) > MAX_SCOPES:
                raise RegistryError("registry_unavailable")
            return [_load_scope(scope_id, body) for scope_id, body in rows]

    def register(self, scope_id, profile, *, enabled=(), disabled=(), previous=None):
        """Create or rotate one declared plan; generation never comes from input."""
        _scope(scope_id)
        if profile not in PROFILES:
            raise RegistryError("profile_unknown")
        adapters = PROFILES[profile]
        reg = Registration(scope_id, uuid4().hex, adapters | frozenset(enabled),
                           frozenset(disabled), adapters)
        scope = Scope(reg, profile)
        with self._db(write=True) as db:
            current = self._get(db, scope_id)
            if previous is None:
                if current is not None:
                    raise RegistryError("scope_exists")
                if db.execute("SELECT count(*) FROM scopes").fetchone()[0] >= MAX_SCOPES:
                    raise RegistryError("scope_limit")
            elif current is None or current.registration.generation != previous:
                raise RegistryError("generation_conflict")
            # Exclusive empty generation directory. A failed transaction can
            # leave an orphan, never a registered path or reused generation.
            target = self.directory_for(scope)
            _ensure_directory(target.parent)
            target.mkdir(mode=0o700, exist_ok=False)
            _directory(target)
            db.execute("DELETE FROM deployments WHERE id = ?", (scope_id,))
            db.execute("INSERT OR REPLACE INTO scopes(id, body) VALUES (?, ?)",
                       (scope_id, json.dumps(scope.public(), separators=(",", ":"))))
        return scope

    def revoke(self, scope_id, previous):
        _scope(scope_id)
        with self._db(write=True) as db:
            current = self._get(db, scope_id)
            if current is None or current.registration.generation != previous:
                raise RegistryError("generation_conflict")
            db.execute("DELETE FROM deployments WHERE id = ?", (scope_id,))
            db.execute("DELETE FROM scopes WHERE id = ?", (scope_id,))
        # Never delete a possibly mounted directory or stop any container.

    @staticmethod
    def _deployment(db, scope):
        # Read old H02.4a databases without writing/migrating from the API.
        if db is None or db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='deployments'"
        ).fetchone() is None:
            return None
        row = db.execute("SELECT body FROM deployments WHERE id = ?",
                         (scope.registration.scope_id,)).fetchone()
        try:
            return None if row is None else Deployment.decode(row[0], scope.registration.generation)
        except DeploymentError:
            raise RegistryError("registry_unavailable") from None

    def deployment(self, scope):
        with self._db() as db:
            if self._get(db, scope.registration.scope_id) != scope:
                raise RegistryError("generation_conflict")
            return self._deployment(db, scope)

    def publish_deployment(self, scope, record, previous):
        """CAS against both the registered generation and prior inspection."""
        reg = scope.registration
        with self._db(write=True) as db:
            if self._get(db, reg.scope_id) != scope:
                raise RegistryError("generation_conflict")
            current = self._deployment(db, scope)
            if current != previous:
                raise RegistryError("inventory_conflict")
            try:
                candidate = Deployment.decode(record.encode(), reg.generation)
            except (DeploymentError, ObservationError):
                raise RegistryError("registry_unavailable") from None
            if current and (candidate.checked_at <= current.checked_at
                            or (current.engine is not None and candidate.engine != current.engine)
                            or not set(current.identities) <= set(candidate.identities)):
                raise RegistryError("inventory_conflict")
            if candidate.result != "observed" and (candidate.engine != (current.engine if current else None)
                or candidate.identities != (current.identities if current else ())):
                raise RegistryError("inventory_conflict")
            db.execute("INSERT OR REPLACE INTO deployments(id, body) VALUES (?, ?)",
                       (reg.scope_id, candidate.encode()))


class ObservationInventory:
    """Serialized process-local cache; registry is re-read on every request."""

    def __init__(self, registry, *, wall=None, monotonic=None):
        self.registry = registry
        self.wall = wall
        self.monotonic = monotonic
        self._lock = Lock()
        self._readers = {}

    def _active(self):
        active = {scope.registration.scope_id: scope for scope in self.registry.list()}
        for key in tuple(self._readers):
            if key not in active or self._readers[key][0] != active[key]:
                del self._readers[key]
        return active

    def list(self):
        with self._lock:
            return [scope.public() for scope in self._active().values()]

    def read(self, scope_id):
        _scope(scope_id)
        with self._lock:
            scope = self._active().get(scope_id)
            if scope is None:
                self._readers.pop(scope_id, None)
                raise RegistryError("scope_unknown")
            entry = self._readers.get(scope_id)
            if entry is None or entry[0] != scope:
                reader = ObservationReader(self.registry.directory_for(scope), scope.registration,
                                           wall=self.wall, monotonic=self.monotonic)
                deployment_reader = DeploymentReader(wall=self.wall, monotonic=self.monotonic)
                self._readers[scope_id] = (scope, reader, deployment_reader)
            else:
                reader, deployment_reader = entry[1:]
            ingestion = reader.refresh()
            rows = reader.observations()
            deployments = deployment_reader.project(self.registry.deployment(scope))
            for row in rows:
                row["deployment"] = deployments[row["service_id"]]
            # CLI mutations are external to the in-process lock. Recheck the
            # durable registration after reading before projecting the sample.
            if self.registry.get(scope_id) != scope:
                self._readers.pop(scope_id, None)
                raise RegistryError("generation_conflict")
            return dict(schema_version=1, scope=scope.public(), ingestion=ingestion,
                        observations=rows)
