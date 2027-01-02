"""Protected lifecycle journal, owner adoption/recovery and private restart claims.

The trusted local host chooses an existing H04 registry and registered scope.
Drafts are unreviewed bookkeeping; confirmed records are not execution permits.
No preview import, automatic execution, desired, approval or budget modification.
Only the private claimed start may reserve the existing H04 deployment lease.
Independent preview never releases a claim; explicit adoption records a historical
baseline without claiming that the operation caused the observed deployment.
Empty-state recovery records only current absence, not historical effect.
V9 restart adoption retains the claimed lease and original adoption lineage.
"""
import argparse
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass, replace
import hashlib
import hmac
import math
import re
import json
import os
from pathlib import Path
import secrets
import sqlite3
import time

from dashboard.backend.model_approval import _file
from dashboard.backend.model_management_contract import MAX_REVISION, offline_selection
from dashboard.backend.model_management_store import OwnerSelectionStore, _owner
from dashboard.backend.model_profile import _directory, _mkdir, _read, _write
from tools import manage_model_deployment as d
from tools import observe_model_deployment as observe
from tools.manage_model_binding import _canonical_record, _disjoint, _identity, _MAX_BINDING
from tools.observe_model_deployment import _READ_FAILURES
from tools.plan_model_lifecycle import PlanDenied, Preview, _reviewed_preview, _token
from dashboard.backend.service_observation import FRESH_SECONDS

MAX_EVENTS = 4096
MAX_DB_BYTES = 32 * 1024 * 1024
MAX_ROOT_BYTES = 2048
MAX_MARKER = 32768
_UNCERTAIN_PHASES = frozenset({"effect_claimed_uncertain", "restart_claimed_uncertain"})
_META = """CREATE TABLE journal_state (
    id INTEGER PRIMARY KEY CHECK(id=1), binding TEXT NOT NULL,
    head INTEGER NOT NULL CHECK(head>=0))"""
_EVENTS = """CREATE TABLE operation_events (
    seq INTEGER PRIMARY KEY, scope TEXT NOT NULL, scope_revision INTEGER NOT NULL,
    authority_binding TEXT NOT NULL, authority_root TEXT NOT NULL,
    operation_id TEXT NOT NULL, action TEXT NOT NULL, gateway TEXT NOT NULL,
    desired_revision INTEGER NOT NULL, phase TEXT NOT NULL, recorded_ns INTEGER NOT NULL)"""


_WITNESSES = """CREATE TABLE operation_witnesses (
    review_seq INTEGER PRIMARY KEY, commitment TEXT NOT NULL)"""


_ADOPTIONS = """CREATE TABLE operation_adoptions (
    terminal_seq INTEGER PRIMARY KEY, generation TEXT NOT NULL, lease TEXT NOT NULL,
    observation_digest TEXT NOT NULL, commitment TEXT NOT NULL)"""


_RECOVERIES = """CREATE TABLE operation_recoveries (
    terminal_seq INTEGER PRIMARY KEY, generation TEXT NOT NULL,
    observation_digest TEXT NOT NULL, commitment TEXT NOT NULL)"""


_CHANGED_RECOVERIES = """CREATE TABLE operation_changed_recoveries (
    terminal_seq INTEGER PRIMARY KEY, generation TEXT NOT NULL,
    current_desired_revision INTEGER NOT NULL, approval_state TEXT NOT NULL,
    observation_digest TEXT NOT NULL, commitment TEXT NOT NULL)"""


_RESTART_CLAIMS = """CREATE TABLE operation_restart_claims (
    claim_seq INTEGER PRIMARY KEY, adoption_seq INTEGER NOT NULL,
    generation TEXT NOT NULL, lease TEXT NOT NULL,
    plan_commitment TEXT NOT NULL, commitment TEXT NOT NULL)"""


_RESTART_OBSERVATIONS = """CREATE TABLE operation_restart_observations (
    terminal_seq INTEGER PRIMARY KEY, claim_seq INTEGER NOT NULL,
    generation TEXT NOT NULL, lease TEXT NOT NULL,
    observation_digest TEXT NOT NULL, comparison TEXT NOT NULL, commitment TEXT NOT NULL)"""

_RESTART_TERMINAL = "owner_adopted_restart_observation"
_BASELINE_PHASES = frozenset({"owner_adopted_observation", _RESTART_TERMINAL})
_COMPARISONS = frozenset({"matches_adopted_snapshot", "differs_from_adopted_snapshot"})


def _restart_observation_commitment(binding, event, claim_record, observation_digest, comparison):
    material = (binding, asdict(event), claim_record, observation_digest, comparison)
    return hashlib.sha256(b"agent-range/h05/owner-restart-observation/v1\0" +
                          json.dumps(material, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def _baseline_record(db, events, event):
    """Read a fully validated baseline and follow its retained original adoption.

    Keep the five-field historical record shape used by the strong review
    encoding. Every predecessor strictly precedes its claim in full history.
    """
    current, record = event, None
    by_seq = {e.seq: e for e in events}
    for _ in range(MAX_EVENTS):
        if current.phase == "owner_adopted_observation":
            original = db.execute("SELECT * FROM operation_adoptions WHERE terminal_seq=?", (current.seq,)).fetchone()
            return record or original, current
        if current.phase != _RESTART_TERMINAL:
            _deny()
        row = db.execute("SELECT * FROM operation_restart_observations WHERE terminal_seq=?", (current.seq,)).fetchone()
        if record is None:
            record = (row[0], row[2], row[3], row[4], row[6])
        predecessor = db.execute("SELECT adoption_seq FROM operation_restart_claims WHERE claim_seq=?", (row[1],)).fetchone()[0]
        if predecessor >= current.seq:
            _deny()
        current = by_seq[predecessor]
    _deny()


def _restart_claim_commitment(binding, event, adoption_seq, generation, lease, plan_commitment, witness):
    material = (binding, asdict(event), adoption_seq, generation, lease, plan_commitment, witness)
    return hashlib.sha256(b"agent-range/h05/restart-claim/v1\0" +
                          json.dumps(material, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def _changed_recovery_commitment(binding, event, witness, generation, revision, state, observation_digest):
    material = (binding, asdict(event), witness, generation, revision, state, observation_digest)
    return hashlib.sha256(b"agent-range/h05/owner-changed-empty-recovery/v1\0" +
                          json.dumps(material, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def _recovery_commitment(binding, event, witness, generation, observation_digest):
    material = (binding, asdict(event), witness, generation, observation_digest)
    return hashlib.sha256(b"agent-range/h05/owner-empty-recovery/v1\0" +
                          json.dumps(material, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def _digest(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _adoption_commitment(binding, event, witness, generation, lease, observation_digest):
    material = (binding, asdict(event), witness, generation, lease, observation_digest)
    return hashlib.sha256(b"agent-range/h05/owner-adoption/v1\0" +
                          json.dumps(material, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def _inventory_resources(containers, networks):
    return (tuple(sorted((role, item["Id"]) for role, item in containers.items())),
            tuple(sorted((role, item["Id"]) for role, item in networks.items())),
            observe._services(containers))


def _adoption_inventory_digest(identity, manifest, resources):
    # Preserve ADR-106's v1 encoding across later journal versions. Private equality
    # evidence only; never an authorization or a running-image attestation.
    material = (asdict(identity), hashlib.sha256(manifest).hexdigest(), *resources)
    return hashlib.sha256(b"agent-range/h05/adopted-inventory/v1\0" +
                          json.dumps(material, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def _commitment(binding, operation_id, preview):
    # Domain-separated, private equality witness; not a signature or permit.
    material = {
        "journal": binding, "operation": operation_id,
        "registration": asdict(preview.registration),
        "selection": preview.selection_identity,
        "canonical": preview.canonical_record.hex(),
        "seal": preview.seal_commitment, "resources": preview.resources,
        "action": preview.action, "revision": preview.revision,
        "provider": preview.provider, "transition": preview.transition,
    }
    return hashlib.sha256(b"agent-range/h05/operation-review/v1\0" +
                          json.dumps(material, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


class JournalDenied(ValueError):
    """Fixed errors only, never reflect raw input, paths or SQLite diagnostics."""


def _deny(reason="operation_journal_unavailable"):
    raise JournalDenied(reason)


def _integer(value, maximum):
    return type(value) is int and 0 <= value <= maximum


def _identifier(value):
    return type(value) is str and d._GEN.fullmatch(value) and value != "0"*32


def _platform():
    d._posix()
    _owner()


@dataclass(frozen=True, repr=False)
class OperationEvent:
    seq: int
    scope: str
    scope_revision: int
    authority_binding: str
    authority_root: str
    operation_id: str
    action: str
    gateway: str
    desired_revision: int
    phase: str
    recorded_ns: int

    def summary(self):
        return {"operation_id": self.operation_id, "action": self.action,
                "gateway": self.gateway, "desired_revision": self.desired_revision,
                "phase": self.phase, "journal_revision": self.scope_revision,
                "execution": "blocked"}


@dataclass(frozen=True, repr=False)
class JournalSnapshot:
    events: tuple[OperationEvent, ...]
    version: int = 1
    changed_recoveries: tuple[tuple[int, int, str], ...] = ()
    restart_observations: tuple[tuple[int, str], ...] = ()

    @property
    def revision(self):
        return len(self.events)

    def summary(self):
        result = {"schema_version": self.version, "state_kind": "model_operation_journal",
                  "journal_revision": self.revision,
                  "events": [event.summary() for event in self.events],
                  "applied_revision": None, "execution": "blocked",
                  "runtime_qualification": "not_assessed"}
        if self.version in (5, 6, 7, 8, 9):
            adopted = [event for event in self.events if event.phase in _BASELINE_PHASES]
            result["applied_history"] = [
                {"operation_id": event.operation_id, "gateway": event.gateway,
                 "desired_revision": event.desired_revision, "journal_revision": event.scope_revision,
                 "source": event.phase, "lease_attribution": "not_recorded",
                 **({"lease_binding": "recorded_in_claim", "resource_continuity": "not_recorded",
                     "network_continuity": "not_recorded", "effect_attribution": "not_established",
                     "adopted_snapshot_comparison": dict(self.restart_observations)[event.seq]}
                    if event.phase == _RESTART_TERMINAL else {})}
                for event in adopted]
            result["last_adopted_revision"] = adopted[-1].desired_revision if adopted else None
        if self.version in (6, 7, 8, 9):
            result["recovery_history"] = [
                {"operation_id": event.operation_id, "gateway": event.gateway,
                 "desired_revision": event.desired_revision, "journal_revision": event.scope_revision,
                 "disposition": "owner_acknowledged_no_current_deployment", "past_effect": "unknown"}
                for event in self.events if event.phase == "owner_acknowledged_no_current_deployment"]
        if self.version in (7, 8, 9):
            changed = {seq: (revision, state) for seq, revision, state in self.changed_recoveries}
            old = {r["journal_revision"]: r for r in result["recovery_history"]}
            result["recovery_history"] = [
                old[event.scope_revision] if event.scope_revision in old else
                {"operation_id": event.operation_id, "gateway": event.gateway,
                 "desired_revision": event.desired_revision, "journal_revision": event.scope_revision,
                 "disposition": event.phase, "past_effect": "unknown",
                 "current_desired_revision": changed[event.seq][0], "approval_state": changed[event.seq][1]}
                for event in self.events if event.scope_revision in old or event.seq in changed]
        return result


@dataclass(frozen=True, repr=False)
class _EffectEntry:
    """Private context-bound handoff, not a reusable token or public permit."""
    event: OperationEvent
    plan: Preview
    registry_db: sqlite3.Connection
    engine: object
    _start: object


@dataclass(repr=False)
class _ClaimProgress:
    """Local attempt classification; never an authorization or recovery record."""
    state: str = "not_attempted"
    event: OperationEvent | None = None


# The explicit command never publishes arbitrary exception text, even from an
# ostensibly typed denial. Keep only known precondition/effect diagnostics.
_APPLY_DENIALS = frozenset({
    "invalid_journal_request", "operation_journal_unavailable",
    "journal_effect_upgrade_required", "journal_revision_conflict",
    "operation_not_pending", "operation_not_confirmed",
    "effect_reconciliation_required", "operation_effect_not_supported",
    "selection_revision_conflict", "operation_history_limit",
    "operation_review_changed", "inventory_stale", "registration_changed",
    "effect_revalidation_denied", "effect_write_context_denied",
    "effect_entry_consumed", "invalid_plan_request", "selection_disabled",
    "registration_required", "selection_provider_conflict",
    "deployment_already_reserved", "daemon_slot_reserved", "inventory_denied",
    "canonical_binding_denied", "bundle_unsealed", "bundle_seal_changed",
    "held_preview_required", "plan_prerequisite_denied",
})


@dataclass(frozen=True, repr=False)
class ManagedApplyResult:
    """Closed attempt result, never evidence of an applied revision."""
    claim_state: str
    outcome: str
    reason: str | None = None
    event: OperationEvent | None = None

    @property
    def exit_code(self):
        if self.outcome == "interrupted":
            return 130
        return 0 if self.outcome == "start_returned" else 1

    def summary(self):
        committed = self.claim_state == "committed"
        event = self.event if committed else None
        needs_review = self.claim_state != "not_attempted"
        return {
            "schema_version": 1, "state_kind": "model_gateway_managed_apply",
            "status": "reconciliation_required" if needs_review else "denied",
            "outcome": self.outcome, "reason": self.reason,
            "claim_state": self.claim_state,
            "operation_id": event.operation_id if event else None,
            "gateway": event.gateway if event else None,
            "desired_revision": event.desired_revision if event else None,
            "journal_revision": event.scope_revision if event else None,
            "phase": "effect_claimed_uncertain" if committed else None,
            "applied_revision": None,
            "execution": "reconciliation_required" if needs_review else "blocked",
            "runtime_qualification": "not_assessed",
            "control_effectiveness": "not_assessed",
        }


class OperationJournal:
    """Fixed registry child, serialized by the existing registry lock.

    No alternate journal path, automatic initialization, recovery, migration,
    pruning or operation replay. The owner controls their own files; coherent
    trusted-owner rewrites and backups are not cryptographically prevented.
    """

    def __init__(self, registry_root):
        self.registry = d.Registry(registry_root)
        self.root = self.registry.path/"management-operations"
        self.path = self.root/"operations.sqlite"
        self.marker = self.root/"journal.json"

    def _marker_bytes(self, binding):
        encoded = json.dumps({
            "schema_version": 1, "owner_uid": _owner(), "binding": binding,
            "registry": _identity(self.registry.path),
            "registry_db": _identity(self.registry.db),
            "registry_lock": _identity(self.registry.path/"lock"),
            "journal": _identity(self.root), "journal_db": _identity(self.path),
        }, sort_keys=True, separators=(",", ":")).encode("ascii")
        if len(encoded) > MAX_MARKER:
            _deny()
        return encoded

    def _check_registry_roots(self, db):
        # The companion must never enter an H04 profile/authority/role mount.
        # Recheck all currently registered roots including absent historic ones.
        for scope, in db.execute("SELECT scope FROM deployments"):
            row = self.registry._row(db, scope)
            root = row["root"]
            if (not _identifier(row["binding"]) or type(root) is not str
                    or not 1 <= len(root.encode("utf-8")) <= MAX_ROOT_BYTES):
                _deny()
            _disjoint(self.registry.path, Path(root).resolve(strict=False))

    @classmethod
    def initialize(cls, registry_root):
        try:
            _platform()
            journal = cls(registry_root)
            with journal.registry.locked() as reg:
                reg.execute("PRAGMA query_only=ON")
                reg.execute("BEGIN")
                journal._check_registry_roots(reg)
                _mkdir(journal.root)
                _write(journal.path, b"")
                binding = secrets.token_hex(16)
                if not _identifier(binding):
                    _deny()
                with closing(sqlite3.connect(journal.path, timeout=.5)) as db, db:
                    db.execute("PRAGMA synchronous=FULL")
                    db.execute("BEGIN IMMEDIATE")
                    db.execute(_META)
                    db.execute(_EVENTS)
                    db.execute("PRAGMA user_version=1")
                    db.execute("INSERT INTO journal_state VALUES(1,?,0)", (binding,))
                # Exclusive completion marker; interrupted initialization
                # stays unavailable and is never implicitly repaired.
                _write(journal.marker, journal._marker_bytes(binding))
            return journal
        except JournalDenied:
            raise
        except _READ_FAILURES:
            _deny()

    def _check_paths(self):
        _directory(self.root)
        _file(self.path)
        for suffix in ("-journal", "-wal", "-shm"):
            sidecar = self.path.with_name(self.path.name+suffix)
            _file(sidecar, missing=True)
            if suffix != "-journal" and sidecar.exists():
                _deny()
        if self.path.stat().st_size > MAX_DB_BYTES:
            _deny()
        raw = _read(self.marker, MAX_MARKER)
        binding = json.loads(raw)["binding"]
        if not _identifier(binding) or raw != self._marker_bytes(binding):
            _deny()
        return binding

    @contextmanager
    def _transaction(self, scope, *, write=False):
        try:
            offline_selection(scope)
            _platform()
            with self.registry.locked() as reg:
                reg.execute("PRAGMA query_only=ON")
                reg.execute("BEGIN")
                with self._locked_transaction(reg, scope, write=write) as transaction:
                    yield transaction
        except JournalDenied:
            raise
        except _READ_FAILURES:
            _deny()

    @contextmanager
    def _locked_transaction(self, reg, scope, *, write=False):
        """Caller holds this exact registry lock; no second acquisition."""
        self._check_registry_roots(reg)
        row = self.registry._row(reg, scope)
        binding = self._check_paths()
        with closing(sqlite3.connect(self.path.as_uri()+"?mode="+("rw" if write else "ro"),
                                     uri=True, timeout=.5)) as db, db:
            db.execute("PRAGMA trusted_schema=OFF")
            if db.execute("PRAGMA journal_mode").fetchone() != ("delete",):
                _deny()
            if write:
                db.execute("PRAGMA synchronous=FULL")
                db.execute("BEGIN IMMEDIATE")
            else:
                db.execute("PRAGMA query_only=ON")
                db.execute("BEGIN")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            schema = [("table", "journal_state", _META), ("table", "operation_events", _EVENTS)]
            if version in (5, 6, 7, 8, 9):
                schema.insert(1, ("table", "operation_adoptions", _ADOPTIONS))
            if version in (7, 8, 9):
                schema.insert(2, ("table", "operation_changed_recoveries", _CHANGED_RECOVERIES))
            if version in (6, 7, 8, 9):
                schema.append(("table", "operation_recoveries", _RECOVERIES))
            if version in (8, 9):
                schema.append(("table", "operation_restart_claims", _RESTART_CLAIMS))
            if version == 9:
                schema.append(("table", "operation_restart_observations", _RESTART_OBSERVATIONS))
            if version in (2, 3, 4, 5, 6, 7, 8, 9):
                schema.append(("table", "operation_witnesses", _WITNESSES))
            if (version not in (1, 2, 3, 4, 5, 6, 7, 8, 9) or
                    db.execute("SELECT type,name,sql FROM sqlite_schema ORDER BY name").fetchall() != schema):
                _deny()
            events, active = self._history(db, binding, version)
            scoped = tuple(event for event in events if event.scope == scope)
            if any((event.authority_binding, event.authority_root) != (row["binding"], row["root"])
                   for event in scoped):
                _deny()
            changed = ()
            if version in (7, 8, 9):
                seqs = {e.seq for e in scoped}
                changed = tuple(r for r in db.execute(
                    "SELECT terminal_seq,current_desired_revision,approval_state FROM operation_changed_recoveries "
                    "ORDER BY terminal_seq") if r[0] in seqs)
            restart_observations = ()
            if version == 9:
                seqs = {e.seq for e in scoped}
                restart_observations = tuple((seq, comparison) for seq, comparison in db.execute(
                    "SELECT terminal_seq,comparison FROM operation_restart_observations ORDER BY terminal_seq")
                    if seq in seqs)
            yield db, row, events, active, JournalSnapshot(scoped, version, changed, restart_observations)

    def _history(self, db, binding, version):
        meta = db.execute("SELECT id,binding,head FROM journal_state LIMIT 2").fetchall()
        if (len(meta) != 1 or meta[0][:2] != (1, binding)
                or not _integer(meta[0][2], MAX_EVENTS)):
            _deny()
        rows = db.execute("SELECT * FROM operation_events ORDER BY seq LIMIT ?", (MAX_EVENTS+1,)).fetchall()
        if len(rows) != meta[0][2]:
            _deny()
        events, seen, active, scopes = [], {}, {}, {}
        for index, row in enumerate(rows, 1):
            event = OperationEvent(*row)
            offline_selection(event.scope)
            previous = scopes.get(event.scope, (0, event.authority_binding, event.authority_root))
            if (not _integer(event.seq, MAX_EVENTS) or event.seq != index
                    or not _integer(event.scope_revision, MAX_EVENTS)
                    or event.scope_revision != previous[0]+1
                    or not _identifier(event.authority_binding)
                    or (event.authority_binding, event.authority_root) != previous[1:]
                    or type(event.authority_root) is not str or not 1 <= len(event.authority_root.encode("utf-8")) <= MAX_ROOT_BYTES
                    or not Path(event.authority_root).is_absolute()
                    or not _identifier(event.operation_id)
                    or event.action not in ("apply", "restart")
                    or event.gateway not in ("litellm", "bifrost")
                    or not _integer(event.desired_revision, MAX_REVISION)
                    or type(event.recorded_ns) is not int or event.recorded_ns <= 0):
                _deny()
            if event.phase == "draft_not_reviewed" or (version in (2, 3, 4, 5, 6, 7, 8, 9) and event.phase == "reviewed_not_confirmed"):
                if event.operation_id in seen or event.scope in active:
                    _deny()
                seen[event.operation_id] = event
                active[event.scope] = event
            elif version in (3, 4, 5, 6, 7, 8, 9) and event.phase == "confirmed_not_executed":
                reviewed = active.get(event.scope)
                if (reviewed is None or reviewed.phase != "reviewed_not_confirmed"
                        or event != replace(reviewed, seq=event.seq,
                                            scope_revision=event.scope_revision,
                                            phase="confirmed_not_executed",
                                            recorded_ns=event.recorded_ns)):
                    _deny()
                active[event.scope] = event
            elif version in (4, 5, 6, 7, 8, 9) and event.phase == "effect_claimed_uncertain":
                confirmed = active.get(event.scope)
                if (confirmed is None or confirmed.phase != "confirmed_not_executed"
                        or confirmed.action != "apply"
                        or any(e.phase in _UNCERTAIN_PHASES for e in active.values())
                        or event != replace(confirmed, seq=event.seq,
                                            scope_revision=event.scope_revision,
                                            phase="effect_claimed_uncertain",
                                            recorded_ns=event.recorded_ns)):
                    _deny()
                active[event.scope] = event
            elif version in (8, 9) and event.phase == "restart_claimed_uncertain":
                confirmed = active.get(event.scope)
                if (confirmed is None or confirmed.phase != "confirmed_not_executed"
                        or confirmed.action != "restart"
                        or any(e.phase in _UNCERTAIN_PHASES for e in active.values())
                        or event != replace(confirmed, seq=event.seq, scope_revision=event.scope_revision,
                                            phase="restart_claimed_uncertain", recorded_ns=event.recorded_ns)):
                    _deny()
                active[event.scope] = event
            elif version == 9 and event.phase == _RESTART_TERMINAL:
                claim = active.get(event.scope)
                if (claim is None or claim.phase != "restart_claimed_uncertain" or claim.action != "restart"
                        or event != replace(claim, seq=event.seq, scope_revision=event.scope_revision,
                                            phase=_RESTART_TERMINAL, recorded_ns=event.recorded_ns)):
                    _deny()
                del active[event.scope]
            elif ((version in (5, 6, 7, 8, 9) and event.phase == "owner_adopted_observation")
                  or (version in (6, 7, 8, 9) and event.phase == "owner_acknowledged_no_current_deployment")
                  or (version in (7, 8, 9) and event.phase == "owner_acknowledged_changed_context_empty")):
                claim = active.get(event.scope)
                if (claim is None or claim.phase != "effect_claimed_uncertain"
                        or event != replace(claim, seq=event.seq, scope_revision=event.scope_revision,
                                            phase=event.phase, recorded_ns=event.recorded_ns)):
                    _deny()
                del active[event.scope]
            elif event.phase == "abandoned":
                draft = active.get(event.scope)
                if draft is None or draft.phase in _UNCERTAIN_PHASES or event != replace(draft, seq=event.seq,
                        scope_revision=event.scope_revision, phase="abandoned", recorded_ns=event.recorded_ns):
                    _deny()
                del active[event.scope]
            else:
                _deny()
            scopes[event.scope] = (event.scope_revision, event.authority_binding, event.authority_root)
            events.append(event)
        if version in (2, 3, 4, 5, 6, 7, 8, 9):
            witnesses = db.execute("SELECT review_seq,commitment FROM operation_witnesses "
                                   "ORDER BY review_seq LIMIT ?", (MAX_EVENTS+1,)).fetchall()
            expected = [event.seq for event in events if event.phase == "reviewed_not_confirmed"]
            if ([seq for seq, _ in witnesses] != expected or
                    any(type(value) is not str or not re.fullmatch(r"[0-9a-f]{64}", value)
                        for _, value in witnesses)):
                _deny()
        if version in (5, 6, 7, 8, 9):
            adopted = [event for event in events if event.phase == "owner_adopted_observation"]
            records = db.execute("SELECT * FROM operation_adoptions ORDER BY terminal_seq LIMIT ?",
                                 (MAX_EVENTS+1,)).fetchall()
            if [r[0] for r in records] != [event.seq for event in adopted]:
                _deny()
            witness_map = dict(witnesses)
            leases = set()
            for event, (_, generation, lease, observation_digest, commitment) in zip(adopted, records, strict=True):
                if (not _identifier(generation) or not _identifier(lease) or lease in leases
                        or not _digest(observation_digest) or not _digest(commitment)
                        or not hmac.compare_digest(commitment, _adoption_commitment(
                            binding, event, witness_map[seen[event.operation_id].seq],
                            generation, lease, observation_digest))):
                    _deny()
                leases.add(lease)
        if version in (6, 7, 8, 9):
            recovered = [event for event in events if event.phase == "owner_acknowledged_no_current_deployment"]
            records = db.execute("SELECT * FROM operation_recoveries ORDER BY terminal_seq LIMIT ?",
                                 (MAX_EVENTS+1,)).fetchall()
            if [r[0] for r in records] != [event.seq for event in recovered]:
                _deny()
            for event, (_, generation, observation_digest, commitment) in zip(recovered, records, strict=True):
                if (not _identifier(generation) or not _digest(observation_digest) or not _digest(commitment)
                        or not hmac.compare_digest(commitment, _recovery_commitment(
                            binding, event, witness_map[seen[event.operation_id].seq],
                            generation, observation_digest))):
                    _deny()
        if version in (7, 8, 9):
            recovered = [e for e in events if e.phase == "owner_acknowledged_changed_context_empty"]
            records = db.execute("SELECT * FROM operation_changed_recoveries ORDER BY terminal_seq LIMIT ?",
                                 (MAX_EVENTS+1,)).fetchall()
            if [r[0] for r in records] != [e.seq for e in recovered]:
                _deny()
            for event, (_, generation, revision, state, digest, commitment) in zip(recovered, records, strict=True):
                if (not _identifier(generation) or not _integer(revision, MAX_REVISION)
                        or revision < event.desired_revision or state not in ("active", "revoked")
                        or (revision == event.desired_revision and state != "revoked")
                        or not _digest(digest) or not _digest(commitment)
                        or not hmac.compare_digest(commitment, _changed_recovery_commitment(
                            binding, event, witness_map[seen[event.operation_id].seq],
                            generation, revision, state, digest))):
                    _deny()
        if version in (8, 9):
            claims = [e for e in events if e.phase == "restart_claimed_uncertain"]
            records = db.execute("SELECT * FROM operation_restart_claims ORDER BY claim_seq LIMIT ?",
                                 (MAX_EVENTS+1,)).fetchall()
            if [r[0] for r in records] != [e.seq for e in claims]:
                _deny()
            adoptions = {r[0]: r for r in db.execute("SELECT * FROM operation_adoptions")}
            if version == 9:
                adoptions.update({r[0]: (r[0], r[2], r[3], r[4], r[6])
                                  for r in db.execute("SELECT * FROM operation_restart_observations")})
            for event, (_, adoption_seq, generation, lease, plan_commitment, commitment) in zip(claims, records, strict=True):
                prior = [e for e in events if e.scope == event.scope and e.seq < event.seq
                         and e.phase in _BASELINE_PHASES]
                if (not prior or type(adoption_seq) is not int or adoption_seq != prior[-1].seq
                        or prior[-1].desired_revision != event.desired_revision
                        or prior[-1].gateway != event.gateway
                        or not _identifier(generation) or not _identifier(lease)
                        or (generation, lease) != adoptions[adoption_seq][1:3]
                        or not _digest(plan_commitment) or not _digest(commitment)
                        or not hmac.compare_digest(commitment, _restart_claim_commitment(
                            binding, event, adoption_seq, generation, lease, plan_commitment,
                            witness_map[seen[event.operation_id].seq]))):
                    _deny()
        if version == 9:
            terminals = [e for e in events if e.phase == _RESTART_TERMINAL]
            records = db.execute("SELECT * FROM operation_restart_observations ORDER BY terminal_seq LIMIT ?",
                                 (MAX_EVENTS+1,)).fetchall()
            claims_by_id = {e.operation_id: e for e in events if e.phase == "restart_claimed_uncertain"}
            claim_records = {r[0]: r for r in db.execute("SELECT * FROM operation_restart_claims")}
            if ([r[0] for r in records] != [e.seq for e in terminals]
                    or len({r[1] for r in records}) != len(records)):
                _deny()
            for event, (_, claim_seq, generation, lease, digest, comparison, commitment) in zip(terminals, records, strict=True):
                claim = claims_by_id[event.operation_id]
                record = claim_records[claim.seq]
                if (type(claim_seq) is not int or claim_seq != claim.seq
                        or (generation, lease) != record[2:4]
                        or not _digest(digest) or comparison not in _COMPARISONS or not _digest(commitment)
                        or not hmac.compare_digest(commitment, _restart_observation_commitment(
                            binding, event, record, digest, comparison))):
                    _deny()
        # Every unresolved operation reserves room for abandonment or future reconciliation.
        if len(events)+len(active) > MAX_EVENTS:
            _deny()
        return tuple(events), active

    def history(self, scope):
        with self._transaction(scope) as (_, _, _, _, snapshot):
            return snapshot

    @staticmethod
    def _append(db, event):
        if type(event.recorded_ns) is not int or event.recorded_ns <= 0:
            _deny()
        db.execute("INSERT INTO operation_events VALUES(?,?,?,?,?,?,?,?,?,?,?)", (
            event.seq, event.scope, event.scope_revision, event.authority_binding,
            event.authority_root, event.operation_id, event.action, event.gateway,
            event.desired_revision, event.phase, event.recorded_ns))
        if db.execute("UPDATE journal_state SET head=? WHERE id=1 AND head=?",
                      (event.seq, event.seq-1)).rowcount != 1:
            _deny()

    def record_draft(self, scope, *, action, desired_revision, expected_revision):
        """Trusted internal bookkeeping, not proof of current intent or review."""
        if (type(action) is not str or action not in ("apply", "restart")
                or not _integer(desired_revision, MAX_REVISION)
                or not _integer(expected_revision, MAX_EVENTS)):
            _deny("invalid_journal_request")
        with self._transaction(scope, write=True) as (db, row, events, active, snapshot):
            if snapshot.revision != expected_revision:
                _deny("journal_revision_conflict")
            if scope in active:
                _deny("operation_pending")
            if len(events)+len(active)+2 > MAX_EVENTS:
                _deny("operation_history_limit")
            operation_id = secrets.token_hex(16)
            if not _identifier(operation_id) or any(e.operation_id == operation_id for e in events):
                _deny()
            event = OperationEvent(len(events)+1, scope, snapshot.revision+1, row["binding"],
                                   row["root"], operation_id, action, row["provider"],
                                   desired_revision, "draft_not_reviewed", time.time_ns())
            self._append(db, event)
            return event

    def upgrade(self, scope):
        """Explicit atomic v1-to-v2 schema upgrade, preserving every prior event."""
        with self._transaction(scope, write=True) as (db, _, _, _, snapshot):
            if snapshot.version != 1:
                _deny("journal_upgrade_not_required")
            db.execute(_WITNESSES)
            db.execute("PRAGMA user_version=2")

    def upgrade_confirmation(self, scope):
        """Explicit v2-to-v3 phase-contract upgrade; no event or witness changes."""
        with self._transaction(scope, write=True) as (db, _, _, _, snapshot):
            if snapshot.version != 2:
                _deny("journal_confirmation_upgrade_denied")
            db.execute("PRAGMA user_version=3")

    def _confirmation_target(self, db, events, active, snapshot, scope, *,
                             operation_id, desired_revision, expected_revision):
        if snapshot.version not in (3, 4, 5, 6, 7, 8, 9):
            _deny("journal_confirmation_upgrade_required")
        if snapshot.revision != expected_revision:
            _deny("journal_revision_conflict")
        reviewed = active.get(scope)
        if reviewed is None or reviewed.operation_id != operation_id:
            _deny("operation_not_pending")
        if reviewed.phase != "reviewed_not_confirmed":
            _deny("operation_not_reviewed")
        if reviewed.desired_revision != desired_revision:
            _deny("selection_revision_conflict")
        # Preserve room for abandonment of every still-pending operation.
        if len(events)+len(active)+1 > MAX_EVENTS:
            _deny("operation_history_limit")
        binding = db.execute("SELECT binding FROM journal_state WHERE id=1").fetchone()[0]
        witness = db.execute("SELECT commitment FROM operation_witnesses WHERE review_seq=?",
                             (reviewed.seq,)).fetchone()[0]
        return reviewed, binding, witness, self._marker_bytes(binding)

    def confirm(self, scope, selection_root, *, operation_id, desired_revision,
                expected_revision, engine_factory=None, monotonic=time.monotonic):
        """Explicit confirmation of one reviewed operation, never a launch permit."""
        if (not _identifier(operation_id) or not _integer(desired_revision, MAX_REVISION)
                or not _integer(expected_revision, MAX_EVENTS)):
            _deny("invalid_journal_request")
        request = {"operation_id": operation_id, "desired_revision": desired_revision,
                   "expected_revision": expected_revision}
        try:
            # Read-only precheck avoids daemon access for foreign, stale, legacy
            # or replayed requests. Release the registry lock before fresh preview
            # then rejoin the exact same pending record and private storage.
            with self._transaction(scope) as (db, _, events, active, snapshot):
                before = self._confirmation_target(db, events, active, snapshot, scope, **request)
            reviewed, binding, witness, _ = before
            with _reviewed_preview(self.registry.path, selection_root, scope=scope,
                                   action=reviewed.action, expected_revision=desired_revision,
                                   engine_factory=engine_factory, monotonic=monotonic) as (plan, reg, _):
                with self._locked_transaction(reg, scope, write=True) as (db, _, events, active, snapshot):
                    current = self._confirmation_target(db, events, active, snapshot, scope, **request)
                    if current != before:
                        _deny("operation_review_changed")
                    if (reviewed.gateway != plan.provider or
                            not hmac.compare_digest(witness, _commitment(binding, operation_id, plan))):
                        _deny("operation_review_changed")
                    event = replace(reviewed, seq=len(events)+1, scope_revision=snapshot.revision+1,
                                    phase="confirmed_not_executed", recorded_ns=time.time_ns())
                    self._append(db, event)
                    elapsed = monotonic() - plan.captured_tick
                    if not math.isfinite(elapsed) or not 0 <= elapsed < FRESH_SECONDS:
                        _deny("inventory_stale")
                    return event
        except JournalDenied:
            raise
        except PlanDenied as error:
            _deny(str(error))
        except _READ_FAILURES:
            _deny()

    def upgrade_effect_entry(self, scope):
        """Explicit v3-to-v4 phase upgrade, preserving events and witnesses."""
        with self._transaction(scope, write=True) as (db, _, _, _, snapshot):
            if snapshot.version != 3:
                _deny("journal_effect_upgrade_denied")
            db.execute("PRAGMA user_version=4")

    def upgrade_reconciliation(self, scope):
        """Explicit atomic v4-to-v5 adoption history upgrade, no effect or release."""
        with self._transaction(scope, write=True) as (db, _, _, _, snapshot):
            if snapshot.version != 4:
                _deny("journal_reconciliation_upgrade_denied")
            db.execute(_ADOPTIONS)
            db.execute("PRAGMA user_version=5")

    def upgrade_recovery(self, scope):
        """Explicit atomic v5-to-v6 recovery history upgrade, no claim release."""
        with self._transaction(scope, write=True) as (db, _, _, _, snapshot):
            if snapshot.version != 5:
                _deny("journal_recovery_upgrade_denied")
            db.execute(_RECOVERIES)
            db.execute("PRAGMA user_version=6")

    def upgrade_changed_recovery(self, scope):
        """Explicit v6-to-v7 upgrade; no authority or claim changes."""
        with self._transaction(scope, write=True) as (db, _, _, _, snapshot):
            if snapshot.version != 6:
                _deny("journal_changed_recovery_upgrade_denied")
            db.execute(_CHANGED_RECOVERIES)
            db.execute("PRAGMA user_version=7")

    def upgrade_restart_claim(self, scope):
        """Explicit atomic v7-to-v8 upgrade; no claim, lease or effect."""
        with self._transaction(scope, write=True) as (db, _, _, _, snapshot):
            if snapshot.version != 7:
                _deny("journal_restart_claim_upgrade_denied")
            db.execute(_RESTART_CLAIMS)
            db.execute("PRAGMA user_version=8")

    def upgrade_restart_reconciliation(self, scope):
        """Explicit atomic v8-to-v9 observation history upgrade; no claim release."""
        with self._transaction(scope, write=True) as (db, _, _, _, snapshot):
            if snapshot.version != 8:
                _deny("journal_restart_reconciliation_upgrade_denied")
            db.execute(_RESTART_OBSERVATIONS)
            db.execute("PRAGMA user_version=9")
            self._history(db, self._check_paths(), 9)

    def _effect_target(self, db, events, active, snapshot, scope, *,
                       operation_id, desired_revision, expected_revision):
        if snapshot.version not in (4, 5, 6, 7, 8, 9):
            _deny("journal_effect_upgrade_required")
        if snapshot.revision != expected_revision:
            _deny("journal_revision_conflict")
        confirmed = active.get(scope)
        if confirmed is None or confirmed.operation_id != operation_id:
            _deny("operation_not_pending")
        # The first claim is uncertain until separately reconciled. Block
        # all managed effects in this registry, even if no lease exists yet.
        if any(event.phase in _UNCERTAIN_PHASES for event in active.values()):
            _deny("effect_reconciliation_required")
        if confirmed.phase != "confirmed_not_executed":
            _deny("operation_not_confirmed")
        if confirmed.action != "apply":
            _deny("operation_effect_not_supported")
        if confirmed.desired_revision != desired_revision:
            _deny("selection_revision_conflict")
        if len(events)+len(active)+1 > MAX_EVENTS:
            _deny("operation_history_limit")
        review = next(event for event in events if event.operation_id == operation_id
                      and event.phase == "reviewed_not_confirmed")
        binding = db.execute("SELECT binding FROM journal_state WHERE id=1").fetchone()[0]
        witness = db.execute("SELECT commitment FROM operation_witnesses WHERE review_seq=?",
                             (review.seq,)).fetchone()[0]
        return confirmed, review, binding, witness, self._marker_bytes(binding)

    @contextmanager
    def _effect_entry(self, scope, selection_root, *, operation_id, desired_revision,
                      expected_revision, engine_factory=None, monotonic=time.monotonic, _progress=None):
        """Private coordinator context; no caller-facing claim or execution command.

        The private one-shot start uses the exact locked connection and engine
        within this context, never re-enters Registry.start or reuses the claim.
        Once the claim commits, all exits retain uncertainty until reconciliation.
        """
        if (not _identifier(operation_id) or not _integer(desired_revision, MAX_REVISION)
                or not _integer(expected_revision, MAX_EVENTS)):
            _deny("invalid_journal_request")
        request = {"operation_id": operation_id, "desired_revision": desired_revision,
                   "expected_revision": expected_revision}
        engine = None
        progress = _progress if _progress is not None else _ClaimProgress()

        def resolve_engine():
            nonlocal engine
            engine = (engine_factory or observe._engine)()
            return engine

        yielded = False
        try:
            with self._transaction(scope) as (db, _, events, active, snapshot):
                before = self._effect_target(db, events, active, snapshot, scope, **request)
            confirmed, _, binding, witness, _ = before
            with _reviewed_preview(self.registry.path, selection_root, scope=scope,
                                   action=confirmed.action, expected_revision=desired_revision,
                                   engine_factory=resolve_engine, monotonic=monotonic) as (plan, reg, revalidate):
                with self._locked_transaction(reg, scope, write=True) as (db, _, events, active, snapshot):
                    current = self._effect_target(db, events, active, snapshot, scope, **request)
                    if (current != before or confirmed.gateway != plan.provider
                            or not hmac.compare_digest(witness, _commitment(binding, operation_id, plan))):
                        _deny("operation_review_changed")
                    event = replace(confirmed, seq=len(events)+1, scope_revision=snapshot.revision+1,
                                    phase="effect_claimed_uncertain", recorded_ns=time.time_ns())
                    self._append(db, event)
                    elapsed = monotonic() - plan.captured_tick
                    if not math.isfinite(elapsed) or not 0 <= elapsed < FRESH_SECONDS:
                        _deny("inventory_stale")
                    # Once commit is attempted, an exception cannot prove
                    # rollback. Only a normal context exit proves this commit.
                    progress.event = event
                    progress.state = "commit_unknown"
                progress.state = "committed"
                # A commit delay can consume the freshness window. Keep the
                # durable claim but do not hand off when the capture has expired.
                elapsed = monotonic() - plan.captured_tick
                if not math.isfinite(elapsed) or not 0 <= elapsed < FRESH_SECONDS:
                    _deny("inventory_stale")
                # The closure is a one-shot private handoff, bound to the
                # exact live preview and committed claim. No caller inputs.
                active_entry, used = True, False

                def checked(row):
                    self.registry._require_active(reg)
                    with self._locked_transaction(reg, scope) as (
                            claim_db, _, current_events, current_active, current_snapshot):
                        if (current_snapshot.version not in (4, 5, 6, 7, 8, 9) or current_active.get(scope) != event
                                or current_events != (*events, event)
                                or self._check_paths() != binding
                                or self._marker_bytes(binding) != before[4]
                                or claim_db.execute("SELECT commitment FROM operation_witnesses WHERE review_seq=?",
                                                     (before[1].seq,)).fetchall() != [(witness,)]):
                            _deny("operation_review_changed")
                    try:
                        return revalidate(row)
                    except PlanDenied as error:
                        _deny(str(error))
                    except _READ_FAILURES:
                        _deny("effect_revalidation_denied")

                def start_claimed():
                    nonlocal used
                    if not active_entry or used:
                        _deny("effect_entry_consumed")
                    used = True
                    self.registry._require_active(reg)
                    if not reg.in_transaction or reg.execute("PRAGMA query_only").fetchone()[0] != 1:
                        _deny("effect_write_context_denied")
                    original = self.registry._row(reg, scope)
                    if original["lease"] is not None:
                        _deny("registration_changed")
                    checked(original)
                    # End only the registry read snapshot. The actual flock,
                    # desired and approval transactions remain held. Freshly
                    # compare the original row after enabling writes.
                    reg.rollback()
                    try:
                        reg.execute("PRAGMA query_only=OFF")
                        reg.execute("PRAGMA synchronous=FULL")
                        self.registry._require_locked(reg)
                        if self.registry._row(reg, scope) != original:
                            _deny("registration_changed")
                        checked(original)
                        return self.registry._start_locked(
                            reg, engine, scope, plan.registration.generation,
                            provider=plan.provider, _revalidate=checked)
                    finally:
                        reg.rollback()
                        reg.execute("PRAGMA query_only=ON")
                        reg.execute("BEGIN")

                yielded = True
                try:
                    yield _EffectEntry(event, plan, reg, engine, start_claimed)
                finally:
                    active_entry = False
        except JournalDenied:
            raise
        except PlanDenied as error:
            _deny(str(error))
        except _READ_FAILURES:
            if yielded:
                raise
            _deny()

    def apply(self, scope, selection_root, *, operation_id, desired_revision,
              expected_revision, engine_factory=None, monotonic=time.monotonic):
        """Explicit trusted-owner first apply; no caller-controlled target or replay.

        The result classifies this invocation only. The protected journal is
        authoritative for reconciliation, not the command's return or exit code.
        """
        progress = _ClaimProgress()
        try:
            with self._effect_entry(scope, selection_root, operation_id=operation_id,
                                    desired_revision=desired_revision, expected_revision=expected_revision,
                                    engine_factory=engine_factory, monotonic=monotonic,
                                    _progress=progress) as entry:
                if progress.state != "committed" or progress.event != entry.event:
                    _deny("operation_review_changed")
                # Deliberately discard the private H04 observation. A normal
                # return cannot establish independent applied-state evidence.
                entry._start()
            return ManagedApplyResult(progress.state, "start_returned", event=progress.event)
        except KeyboardInterrupt:
            outcome, reason = "interrupted", "operation_interrupted"
        except JournalDenied as error:
            reason = str(error) if str(error) in _APPLY_DENIALS else "managed_apply_unavailable"
            outcome = "denied"
        except Exception:
            # The operator boundary must not emit subprocess arguments,
            # database diagnostics, credentials, or traceback content.
            outcome, reason = "denied", "managed_apply_unavailable"
        if outcome != "interrupted":
            if progress.state == "committed":
                outcome = "start_uncertain"
            elif progress.state == "commit_unknown":
                outcome = "claim_commit_unknown"
        return ManagedApplyResult(progress.state, outcome, reason, progress.event)

    def preview_reconciliation(self, scope, selection_root, *, operation_id, desired_revision,
                               expected_revision, engine_factory=None, monotonic=time.monotonic):
        """Read-only exact claim reconciliation; no result is an applied revision."""
        return self._reconcile(scope, selection_root, operation_id=operation_id,
                               desired_revision=desired_revision, expected_revision=expected_revision,
                               engine_factory=engine_factory, monotonic=monotonic, decision="preview")

    def adopt_observed(self, scope, selection_root, *, operation_id, desired_revision,
                       expected_revision, engine_factory=None, monotonic=time.monotonic):
        """Explicit owner adoption of a fresh matching deployment, not execution attribution."""
        return self._reconcile(scope, selection_root, operation_id=operation_id,
                               desired_revision=desired_revision, expected_revision=expected_revision,
                               engine_factory=engine_factory, monotonic=monotonic, decision="adopt")

    def recover_empty(self, scope, selection_root, *, operation_id, desired_revision,
                      expected_revision, engine_factory=None, monotonic=time.monotonic):
        """Explicit owner closure of current empty/unreserved state, not proof of no past effect."""
        return self._reconcile(scope, selection_root, operation_id=operation_id,
                               desired_revision=desired_revision, expected_revision=expected_revision,
                               engine_factory=engine_factory, monotonic=monotonic, decision="recover")

    def recover_changed_empty(self, scope, selection_root, *, operation_id, desired_revision,
                              current_desired_revision, expected_revision, engine_factory=None,
                              monotonic=time.monotonic):
        """Close an exact unreserved historical claim without restoring approval or intent."""
        return self._reconcile(scope, selection_root, operation_id=operation_id,
                               desired_revision=desired_revision, expected_revision=expected_revision,
                               engine_factory=engine_factory, monotonic=monotonic, decision="recover_changed",
                               current_desired_revision=current_desired_revision)

    def _reconcile(self, scope, selection_root, *, operation_id, desired_revision,
                   expected_revision, engine_factory, monotonic, decision, current_desired_revision=None):
        commit_attempted = False
        changed = decision == "recover_changed"
        recovering = decision in ("recover", "recover_changed")
        if decision not in ("preview", "adopt", "recover", "recover_changed"):
            _deny("invalid_journal_request")
        if (not _identifier(operation_id) or not _integer(desired_revision, MAX_REVISION)
                or not _integer(expected_revision, MAX_EVENTS)
                or (changed and (not _integer(current_desired_revision, MAX_REVISION)
                                 or current_desired_revision < desired_revision))):
            _deny("invalid_journal_request")
        try:
            offline_selection(scope)
            _platform()
            with self.registry.locked() as reg:
                reg.execute("PRAGMA query_only=ON")
                reg.execute("BEGIN")
                with self._locked_transaction(reg, scope, write=decision != "preview") as (db, row, events, active, snapshot):
                    if snapshot.version not in (4, 5, 6, 7, 8, 9):
                        _deny("journal_effect_upgrade_required")
                    if decision == "adopt" and snapshot.version not in (5, 6, 7, 8, 9):
                        _deny("journal_reconciliation_upgrade_required")
                    if changed and snapshot.version not in (7, 8, 9):
                        _deny("journal_changed_recovery_upgrade_required")
                    if decision == "recover" and snapshot.version not in (6, 7, 8, 9):
                        _deny("journal_recovery_upgrade_required")
                    if snapshot.revision != expected_revision:
                        _deny("journal_revision_conflict")
                    claim = active.get(scope)
                    if claim is None or claim.operation_id != operation_id:
                        _deny("operation_not_pending")
                    if claim.phase != "effect_claimed_uncertain" or claim.action != "apply":
                        _deny("operation_not_claimed")
                    if claim.desired_revision != desired_revision:
                        _deny("selection_revision_conflict")
                    review = next(e for e in events if e.operation_id == operation_id
                                  and e.phase == "reviewed_not_confirmed")
                    binding = db.execute("SELECT binding FROM journal_state WHERE id=1").fetchone()[0]
                    witness = db.execute("SELECT commitment FROM operation_witnesses WHERE review_seq=?",
                                         (review.seq,)).fetchone()[0]
                    journal_marker = self._marker_bytes(binding)
                    identity = observe.RegisteredIdentity.from_row(self.registry, row)
                    if changed and identity.lease is not None:
                        _deny("recovery_candidate_required")
                    root = Path(row["root"])
                    store = OwnerSelectionStore(selection_root, expected_scope=scope)
                    _disjoint(self.registry.path, store._root, root)
                    with store._transaction() as (desired_db, history):
                        snap, store_binding, token = _token(store, desired_db, history)
                        if snap.revision != (current_desired_revision if changed else desired_revision):
                            _deny("selection_revision_conflict")
                        original_selection = history[desired_revision] if changed else snap
                        if not original_selection.desired.opt_in or original_selection.desired.gateway != identity.provider:
                            _deny("operation_review_changed")
                        with d._profile_authority(root, scope, identity.generation, identity.provider) as authority:
                            def verify_profile():
                                if changed:
                                    return d._profile_history_held(authority, scope, identity.generation)
                                return d._profile_check_held(authority, scope, identity.generation, check_seal=True)
                            verified = verify_profile()
                            if changed and snap.revision == desired_revision and verified[4] != "revoked":
                                _deny("recovery_context_unchanged")
                            if verified[:3] != (root, identity.authority_binding, True):
                                _deny("operation_review_changed")
                            marker = _canonical_record(self.registry, store, root, scope, row,
                                                       store_binding, identity.authority_binding)
                            marker_path = self.registry.path/f"management-{scope}.json"
                            if _read(marker_path, _MAX_BINDING) != marker:
                                _deny("operation_review_changed")
                            tick = monotonic()
                            original = Preview("apply", desired_revision, identity.provider,
                                               "start_registered_generation", replace(identity, lease=None),
                                               (*token[:-1], desired_revision) if changed else token, marker, ((), (), observe._services({})), verified[3], tick)
                            if not hmac.compare_digest(witness, _commitment(binding, operation_id, original)):
                                _deny("operation_review_changed")
                            if reg.execute("SELECT 1 FROM deployments WHERE daemon=? AND scope<>? "
                                           "AND lease IS NOT NULL LIMIT 1",
                                           (identity.daemon, scope)).fetchone():
                                _deny("daemon_slot_reserved")

                            def manifest_state():
                                if identity.lease is None:
                                    return "not_applicable"
                                path = self.registry.path/f"compose-{identity.lease}.json"
                                try:
                                    path.lstat()
                                except FileNotFoundError:
                                    return "missing"
                                if _read(path, 65536) != d._render(row):
                                    _deny("manifest_mismatch")
                                return "verified"

                            manifest = manifest_state()
                            engine = (engine_factory or observe._engine)()
                            if d._daemon(engine) != identity.daemon:
                                _deny("inventory_denied")
                            try:
                                containers, networks = d._inventory(engine, row, preflight=identity.lease is None)
                                services = observe._services(containers)
                            except _READ_FAILURES:
                                _deny("inventory_denied")
                            if identity.lease is None and (containers or networks):
                                _deny("inventory_denied")

                            def revalidate_held():
                                if (self.registry._row(reg, scope) != row
                                        or observe.RegisteredIdentity.from_row(self.registry, row) != identity):
                                    _deny("registration_changed")
                                self.registry._require_active(reg)
                                if (store._check_paths() != store_binding
                                        or store._history(desired_db, store_binding) != history
                                        or _token(store, desired_db, history) != (snap, store_binding, token)
                                        or _canonical_record(self.registry, store, root, scope, row,
                                                             store_binding, identity.authority_binding) != marker
                                        or _read(marker_path, _MAX_BINDING) != marker
                                        or verify_profile() != verified
                                        or self._check_paths() != binding
                                        or self._marker_bytes(binding) != journal_marker
                                        or manifest_state() != manifest):
                                    _deny("operation_review_changed")
                                elapsed = monotonic() - tick
                                if not math.isfinite(elapsed) or not 0 <= elapsed < FRESH_SECONDS:
                                    _deny("inventory_stale")
                            revalidate_held()
                            complete = set(containers) == set(d.SERVICES) and set(networks) == set(d.NETS)
                            coverage = "complete" if complete else "partial" if containers or networks else "empty"
                            ready = complete and all(state == "running" and health == "healthy"
                                                     for _, state, health in services)
                            result = {
                                "schema_version": 1, "state_kind": "model_claim_reconciliation_preview",
                                "status": "reconciliation_review_only", "operation_id": operation_id,
                                "gateway": identity.provider, "desired_revision": desired_revision,
                                "journal_revision": expected_revision, "phase": claim.phase,
                                "lease": "unreserved" if identity.lease is None else "reserved",
                                "lease_attribution": "not_recorded", "manifest": manifest,
                                "inventory": coverage,
                                "readiness": "docker_healthy" if ready else "not_established",
                                "candidate": "matching_ready_observation" if ready and manifest == "verified"
                                             else "not_established",
                                "applied_revision": None, "execution": "blocked",
                                "runtime_qualification": "not_assessed", "control_effectiveness": "not_assessed",
                            }
                            empty_candidate = identity.lease is None and coverage == "empty"
                            if snapshot.version in (6, 7, 8, 9):
                                result["recovery_candidate"] = ("verified_unreserved_empty" if empty_candidate
                                                                else "not_established")
                            if decision == "preview":
                                return result
                            if recovering:
                                if not empty_candidate:
                                    _deny("recovery_candidate_required")
                                # Only strict current unreserved/empty evidence; a
                                # retained lease is never implicitly released.
                                observation_digest = hashlib.sha256(
                                    b"agent-range/h05/empty-inventory/v1\0" +
                                    json.dumps((asdict(identity), (), (), services),
                                               sort_keys=True, separators=(",", ":")).encode("ascii")
                                ).hexdigest()
                                terminal = replace(claim, seq=len(events)+1,
                                                   scope_revision=snapshot.revision+1,
                                                   phase=("owner_acknowledged_changed_context_empty" if changed
                                                          else "owner_acknowledged_no_current_deployment"),
                                                   recorded_ns=time.time_ns())
                                self._append(db, terminal)
                                if changed:
                                    db.execute("INSERT INTO operation_changed_recoveries VALUES(?,?,?,?,?,?)",
                                               (terminal.seq, identity.generation, snap.revision, verified[4],
                                                observation_digest, _changed_recovery_commitment(
                                                    binding, terminal, witness, identity.generation,
                                                    snap.revision, verified[4], observation_digest)))
                                    result.update(current_desired_revision=snap.revision, approval_state=verified[4])
                                else:
                                    db.execute("INSERT INTO operation_recoveries VALUES(?,?,?,?)",
                                               (terminal.seq, identity.generation, observation_digest,
                                                _recovery_commitment(binding, terminal, witness,
                                                                     identity.generation, observation_digest)))
                                self._history(db, binding, snapshot.version)
                                if d._daemon(engine) != identity.daemon:
                                    _deny("inventory_denied")
                                try:
                                    current_containers, current_networks = d._inventory(engine, row, preflight=True)
                                except _READ_FAILURES:
                                    _deny("inventory_denied")
                                if current_containers or current_networks:
                                    _deny("recovery_inventory_changed")
                                revalidate_held()
                                commit_attempted = True
                                db.commit()
                                return {**result, "state_kind": "model_claim_owner_recovery",
                                        "status": "owner_recovery_recorded", "phase": terminal.phase,
                                        "journal_revision": terminal.scope_revision,
                                        "past_effect": "unknown", "retry": "new_review_required"}
                            if result["candidate"] != "matching_ready_observation" or identity.lease is None:
                                _deny("adoption_candidate_required")
                            if db.execute("SELECT 1 FROM operation_adoptions WHERE lease=?",
                                          (identity.lease,)).fetchone():
                                _deny("adoption_lease_already_recorded")
                            # The record is private, domain-separated retained equality
                            # evidence. No IDs, manifest bytes or seal leave the owner store.
                            def inventory_digest(containers, networks):
                                return _adoption_inventory_digest(identity, d._render(row),
                                                                  _inventory_resources(containers, networks))

                            observation_digest = inventory_digest(containers, networks)
                            terminal = replace(claim, seq=len(events)+1, scope_revision=snapshot.revision+1,
                                               phase="owner_adopted_observation", recorded_ns=time.time_ns())
                            self._append(db, terminal)
                            db.execute("INSERT INTO operation_adoptions VALUES(?,?,?,?,?)",
                                       (terminal.seq, identity.generation, identity.lease, observation_digest,
                                        _adoption_commitment(binding, terminal, witness, identity.generation,
                                                             identity.lease, observation_digest)))
                            # Recheck complete journal contract before committing,
                            # while registry, desired and sealed authority are held.
                            self._history(db, binding, snapshot.version)
                            # Fresh second inspection, not a caller-supplied token
                            # or a cached success from the first apply.
                            if d._daemon(engine) != identity.daemon:
                                _deny("inventory_denied")
                            try:
                                current_containers, current_networks = d._inventory(engine, row)
                                current_digest = inventory_digest(current_containers, current_networks)
                            except _READ_FAILURES:
                                _deny("inventory_denied")
                            if not hmac.compare_digest(observation_digest, current_digest):
                                _deny("adoption_inventory_changed")
                            revalidate_held()
                            commit_attempted = True
                            db.commit()
                            return {**result, "state_kind": "model_claim_owner_adoption",
                                    "status": "owner_adoption_recorded", "phase": terminal.phase,
                                    "journal_revision": terminal.scope_revision,
                                    "recorded_applied_revision": desired_revision,
                                    "applied_state_source": "owner_adopted_observation"}
        except JournalDenied as error:
            if commit_attempted:
                _deny("recovery_commit_unknown" if recovering else "adoption_commit_unknown")
            # Never surface arbitrary errors from an injected dependency.
            allowed = {"invalid_journal_request", "journal_effect_upgrade_required",
                       "journal_revision_conflict", "operation_not_pending", "operation_not_claimed",
                       "selection_revision_conflict", "operation_review_changed", "daemon_slot_reserved",
                       "manifest_mismatch", "inventory_denied", "registration_changed", "inventory_stale",
                       "journal_reconciliation_upgrade_required", "adoption_candidate_required",
                       "adoption_lease_already_recorded", "adoption_inventory_changed",
                       "journal_recovery_upgrade_required", "recovery_candidate_required",
                       "recovery_inventory_changed", "journal_changed_recovery_upgrade_required",
                       "recovery_context_unchanged"}
            _deny(str(error) if str(error) in allowed else "reconciliation_unavailable")
        except Exception:
            if commit_attempted:
                _deny("recovery_commit_unknown" if recovering else "adoption_commit_unknown")
            _deny("reconciliation_unavailable")

    def review(self, scope, selection_root, *, action, desired_revision, expected_revision,
               engine_factory=None, monotonic=time.monotonic):
        """Fresh owner review; no caller-provided plan, authorization or effects."""
        if (type(action) is not str or action not in ("apply", "restart")
                or not _integer(desired_revision, MAX_REVISION)
                or not _integer(expected_revision, MAX_EVENTS)):
            _deny("invalid_journal_request")
        try:
            with _reviewed_preview(self.registry.path, selection_root, scope=scope, action=action,
                                   expected_revision=desired_revision, engine_factory=engine_factory,
                                   monotonic=monotonic) as (plan, reg, _):
                with self._locked_transaction(reg, scope, write=True) as (db, row, events, active, snapshot):
                    if snapshot.version not in (2, 3, 4, 5, 6, 7, 8, 9):
                        _deny("journal_upgrade_required")
                    if snapshot.revision != expected_revision:
                        _deny("journal_revision_conflict")
                    if scope in active:
                        _deny("operation_pending")
                    if len(events)+len(active)+2 > MAX_EVENTS:
                        _deny("operation_history_limit")
                    operation_id = secrets.token_hex(16)
                    if not _identifier(operation_id) or any(e.operation_id == operation_id for e in events):
                        _deny()
                    event = OperationEvent(len(events)+1, scope, snapshot.revision+1, row["binding"],
                                           row["root"], operation_id, action, row["provider"],
                                           desired_revision, "reviewed_not_confirmed", time.time_ns())
                    binding = db.execute("SELECT binding FROM journal_state WHERE id=1").fetchone()[0]
                    self._append(db, event)
                    db.execute("INSERT INTO operation_witnesses VALUES(?,?)",
                               (event.seq, _commitment(binding, operation_id, plan)))
                    elapsed = monotonic() - plan.captured_tick
                    if not math.isfinite(elapsed) or not 0 <= elapsed < FRESH_SECONDS:
                        _deny("inventory_stale")
                    return event
        except JournalDenied:
            raise
        except PlanDenied as error:
            _deny(str(error))
        except _READ_FAILURES:
            _deny()

    def abandon(self, scope, *, operation_id, expected_revision):
        """Explicit abandonment of any pending operation before effects; no resource cleanup."""
        if not _identifier(operation_id) or not _integer(expected_revision, MAX_EVENTS):
            _deny("invalid_journal_request")
        with self._transaction(scope, write=True) as (db, _, events, active, snapshot):
            if snapshot.revision != expected_revision:
                _deny("journal_revision_conflict")
            draft = active.get(scope)
            if draft is None or draft.operation_id != operation_id:
                _deny("operation_not_pending")
            if draft.phase in _UNCERTAIN_PHASES:
                _deny("effect_reconciliation_required")
            event = replace(draft, seq=len(events)+1, scope_revision=snapshot.revision+1,
                            phase="abandoned", recorded_ns=time.time_ns())
            self._append(db, event)
            return event


class _JournalParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse's default diagnostic repeats malformed caller values.
        # Journal commands never need to echo arbitrary paths or arguments.
        super().error("invalid command arguments")


def main(argv=None):
    parser = _JournalParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--registry", type=Path, required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("init")
    upgrade = sub.add_parser("upgrade")
    upgrade.add_argument("scope")
    review = sub.add_parser("review")
    review.add_argument("scope")
    review.add_argument("--selection", type=Path, required=True)
    review.add_argument("--action", dest="lifecycle_action", choices=("apply", "restart"), required=True)
    review.add_argument("--desired-revision", type=int, required=True)
    review.add_argument("--expected-revision", type=int, required=True)
    upgrade_confirmation = sub.add_parser("upgrade-confirmation")
    upgrade_confirmation.add_argument("scope")
    upgrade_effect = sub.add_parser("upgrade-effect-entry")
    upgrade_effect.add_argument("scope")
    upgrade_reconciliation = sub.add_parser("upgrade-reconciliation")
    upgrade_reconciliation.add_argument("scope")
    upgrade_recovery = sub.add_parser("upgrade-recovery")
    upgrade_recovery.add_argument("scope")
    upgrade_changed = sub.add_parser("upgrade-changed-recovery")
    upgrade_changed.add_argument("scope")
    confirm = sub.add_parser("confirm")
    confirm.add_argument("scope")
    confirm.add_argument("operation_id")
    confirm.add_argument("--selection", type=Path, required=True)
    confirm.add_argument("--desired-revision", type=int, required=True)
    confirm.add_argument("--expected-revision", type=int, required=True)
    apply = sub.add_parser("apply", allow_abbrev=False)
    apply.add_argument("scope")
    apply.add_argument("operation_id")
    apply.add_argument("--selection", type=Path, required=True)
    apply.add_argument("--desired-revision", type=int, required=True)
    apply.add_argument("--expected-revision", type=int, required=True)
    reconciliation = sub.add_parser("preview-reconciliation", allow_abbrev=False)
    reconciliation.add_argument("scope")
    reconciliation.add_argument("operation_id")
    reconciliation.add_argument("--selection", type=Path, required=True)
    reconciliation.add_argument("--desired-revision", type=int, required=True)
    reconciliation.add_argument("--expected-revision", type=int, required=True)
    adoption = sub.add_parser("adopt-observed", allow_abbrev=False)
    adoption.add_argument("scope")
    adoption.add_argument("operation_id")
    adoption.add_argument("--selection", type=Path, required=True)
    adoption.add_argument("--desired-revision", type=int, required=True)
    adoption.add_argument("--expected-revision", type=int, required=True)
    recovery = sub.add_parser("recover-empty", allow_abbrev=False)
    recovery.add_argument("scope")
    recovery.add_argument("operation_id")
    recovery.add_argument("--selection", type=Path, required=True)
    recovery.add_argument("--desired-revision", type=int, required=True)
    recovery.add_argument("--expected-revision", type=int, required=True)
    changed = sub.add_parser("recover-changed-empty", allow_abbrev=False)
    changed.add_argument("scope")
    changed.add_argument("operation_id")
    changed.add_argument("--selection", type=Path, required=True)
    changed.add_argument("--desired-revision", type=int, required=True)
    changed.add_argument("--current-desired-revision", type=int, required=True)
    changed.add_argument("--expected-revision", type=int, required=True)
    history = sub.add_parser("history")
    history.add_argument("scope")
    abandon = sub.add_parser("abandon")
    abandon.add_argument("scope")
    abandon.add_argument("operation_id")
    abandon.add_argument("--expected-revision", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "init":
            OperationJournal.initialize(args.registry)
            result = {"status": "initialized", "execution": "blocked"}
        elif args.action == "upgrade":
            OperationJournal(args.registry).upgrade(args.scope)
            result = {"status": "upgraded", "schema_version": 2, "execution": "blocked"}
        elif args.action == "upgrade-confirmation":
            OperationJournal(args.registry).upgrade_confirmation(args.scope)
            result = {"status": "upgraded", "schema_version": 3, "execution": "blocked"}
        elif args.action == "upgrade-effect-entry":
            OperationJournal(args.registry).upgrade_effect_entry(args.scope)
            result = {"status": "upgraded", "schema_version": 4, "execution": "blocked"}
        elif args.action == "upgrade-reconciliation":
            OperationJournal(args.registry).upgrade_reconciliation(args.scope)
            result = {"status": "upgraded", "schema_version": 5, "execution": "blocked"}
        elif args.action == "upgrade-recovery":
            OperationJournal(args.registry).upgrade_recovery(args.scope)
            result = {"status": "upgraded", "schema_version": 6, "execution": "blocked"}
        elif args.action == "upgrade-changed-recovery":
            OperationJournal(args.registry).upgrade_changed_recovery(args.scope)
            result = {"status": "upgraded", "schema_version": 7, "execution": "blocked"}
        elif args.action == "confirm":
            result = OperationJournal(args.registry).confirm(
                args.scope, args.selection, operation_id=args.operation_id,
                desired_revision=args.desired_revision, expected_revision=args.expected_revision).summary()
        elif args.action == "apply":
            attempt = OperationJournal(args.registry).apply(
                args.scope, args.selection, operation_id=args.operation_id,
                desired_revision=args.desired_revision, expected_revision=args.expected_revision)
            print(json.dumps(attempt.summary()))
            return attempt.exit_code
        elif args.action in ("preview-reconciliation", "adopt-observed", "recover-empty", "recover-changed-empty"):
            try:
                journal = OperationJournal(args.registry)
                reconcile = {"adopt-observed": journal.adopt_observed,
                             "preview-reconciliation": journal.preview_reconciliation,
                             "recover-empty": journal.recover_empty,
                             "recover-changed-empty": journal.recover_changed_empty}[args.action]
                result = reconcile(
                    args.scope, args.selection, operation_id=args.operation_id,
                    desired_revision=args.desired_revision, expected_revision=args.expected_revision,
                    **({"current_desired_revision": args.current_desired_revision}
                       if args.action == "recover-changed-empty" else {}))
            except KeyboardInterrupt:
                print(json.dumps({"status": "denied", "reason": "operation_interrupted",
                                  "execution": "blocked"}))
                return 130
        elif args.action == "review":
            result = OperationJournal(args.registry).review(
                args.scope, args.selection, action=args.lifecycle_action,
                desired_revision=args.desired_revision, expected_revision=args.expected_revision).summary()
        elif args.action == "history":
            result = OperationJournal(args.registry).history(args.scope).summary()
        else:
            result = OperationJournal(args.registry).abandon(
                args.scope, operation_id=args.operation_id,
                expected_revision=args.expected_revision).summary()
        print(json.dumps(result))
        return 0
    except JournalDenied as error:
        print(json.dumps({"status": "denied", "reason": str(error), "execution": "blocked"}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
