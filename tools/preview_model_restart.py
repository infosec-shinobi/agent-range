"""H05c3b1: read-only exact adopted-generation restart eligibility, no permit.

Trusted local owner only. Resolve history and current state independently;
accept no imported preview, resource IDs, generation, lease or Docker arguments.
No journal migration/write, review, confirmation, restart, cleanup or retry.
"""
from contextlib import contextmanager
from dataclasses import dataclass, replace
import hmac
import json
from pathlib import Path
import time

from dashboard.backend.model_management_contract import MAX_REVISION, offline_selection
from dashboard.backend.model_profile import _read
from tools import manage_model_deployment as d
from tools import observe_model_deployment as observe
from tools.model_operation_journal import (
    MAX_EVENTS, JournalDenied, OperationEvent, OperationJournal, _JournalParser,
    _UNCERTAIN_PHASES, _BASELINE_PHASES, _baseline_record, _adoption_inventory_digest, _commitment, _identifier, _integer, _inventory_resources,
)
from tools.plan_model_lifecycle import PlanDenied, _reviewed_preview


class RestartDenied(JournalDenied):
    """Closed diagnostics only, with no reflected private input."""


def _deny(reason):
    raise RestartDenied(reason)


@dataclass(frozen=True, repr=False)
class _Baseline:
    binding: str
    marker: bytes
    events: tuple[OperationEvent, ...]
    event: OperationEvent
    record: tuple
    witness: str
    pending_witness: str | None = None
    origin: OperationEvent | None = None


@dataclass(frozen=True, repr=False)
class _HeldRestart:
    plan: object
    registry_db: object
    engine: object
    baseline: _Baseline
    revalidate: object
    revalidate_authority: object


def _baseline(journal, db, row, events, active, snapshot, desired_revision, expected_revision,
              *, operation_id=None, pending_phase="reviewed_not_confirmed"):
    if snapshot.version not in (5, 6, 7, 8, 9):
        _deny("restart_history_required")
    if snapshot.revision != expected_revision:
        _deny("journal_revision_conflict")
    if any(e.phase in _UNCERTAIN_PHASES for e in active.values()):
        _deny("effect_reconciliation_required")
    pending = active.get(row["scope"])
    if operation_id is None:
        if pending is not None:
            _deny("operation_pending")
    else:
        if pending is None or pending.operation_id != operation_id:
            _deny("operation_not_pending")
        if pending.action != "restart":
            _deny("operation_not_restart")
        if pending.phase != pending_phase:
            _deny("operation_not_confirmed" if pending_phase == "confirmed_not_executed" else "operation_not_reviewed")
        if pending.desired_revision != desired_revision:
            _deny("selection_revision_conflict")
        if pending.gateway != row["provider"]:
            _deny("restart_review_changed")
    adopted = [e for e in snapshot.events if e.phase in _BASELINE_PHASES]
    if not adopted:
        _deny("restart_history_required")
    event = adopted[-1]
    if event.desired_revision != desired_revision or event.gateway != row["provider"]:
        _deny("restart_baseline_changed")
    record, origin = _baseline_record(db, events, event)
    # The full journal validator already verified the terminal commitment and
    # witness. Join the latest scoped baseline to this exact current lease.
    if (record[1], record[2]) != (row["generation"], row["lease"]):
        _deny("restart_baseline_changed")
    review = next(e for e in events if e.operation_id == origin.operation_id
                  and e.phase == "reviewed_not_confirmed")
    witness = db.execute("SELECT commitment FROM operation_witnesses WHERE review_seq=?", (review.seq,)).fetchone()[0]
    pending_review = (next(e for e in events if e.operation_id == operation_id
                          and e.phase == "reviewed_not_confirmed") if operation_id is not None else None)
    pending_witness = (db.execute("SELECT commitment FROM operation_witnesses WHERE review_seq=?",
                                  (pending_review.seq,)).fetchone()[0] if pending_review is not None else None)
    binding = db.execute("SELECT binding FROM journal_state WHERE id=1").fetchone()[0]
    return _Baseline(binding, journal._marker_bytes(binding), tuple(events), event, record, witness, pending_witness, origin)


@contextmanager
def _reviewed_restart(registry_root, selection_root, *, scope, desired_revision, expected_revision,
                      engine_factory=None, monotonic=time.monotonic, operation_id=None,
                      pending_phase="reviewed_not_confirmed"):
    """Private held eligibility; journal read transaction ends before handoff.

    The callback freshly rechecks current inventory/storage/authority while
    the original registry, desired and approval contexts remain held. Callers
    must independently validate their exact journal transaction before writing.
    """
    if (not _integer(desired_revision, MAX_REVISION) or not _integer(expected_revision, MAX_EVENTS)
            or (operation_id is not None and not _identifier(operation_id))
            or pending_phase not in ("reviewed_not_confirmed", "confirmed_not_executed")):
        _deny("invalid_restart_request")
    try:
        offline_selection(scope)
    except (TypeError, ValueError):
        _deny("invalid_restart_request")
    try:
        journal = OperationJournal(registry_root)
        # Reject missing history, scoped CAS and unresolved claims before any
        # engine query. Reopen under the fresh preview's retained registry lock.
        with journal._transaction(scope) as (db, row, events, active, snapshot):
            before = _baseline(journal, db, row, events, active, snapshot,
                               desired_revision, expected_revision, operation_id=operation_id, pending_phase=pending_phase)
        engines = []

        def engine():
            current = (engine_factory or observe._engine)()
            engines.append(current)
            return current

        with _reviewed_preview(journal.registry.path, selection_root, scope=scope, action="restart",
                               expected_revision=desired_revision, engine_factory=engine,
                               monotonic=monotonic) as (plan, reg, revalidate):
            with journal._locked_transaction(reg, scope) as (db, row, events, active, snapshot):
                current = _baseline(journal, db, row, events, active, snapshot,
                                    desired_revision, expected_revision, operation_id=operation_id, pending_phase=pending_phase)
                if current != before:
                    _deny("restart_history_changed")
                manifest_path = journal.registry.path/f"compose-{plan.registration.lease}.json"
                manifest = _read(manifest_path, 65536)
                if manifest != d._render(row):
                    _deny("manifest_mismatch")
                # Reconstruct only the historical empty first-apply review.
                # Current canonical storage/seal must still match that witness.
                original = replace(plan, action="apply", transition="start_registered_generation",
                                   registration=replace(plan.registration, lease=None),
                                   resources=((), (), observe._services({})))
                if not hmac.compare_digest(before.witness,
                                           _commitment(before.binding, before.origin.operation_id, original)):
                    _deny("restart_baseline_changed")
                # Adoption always required all services running/healthy. Use
                # that historical shape only to recover the old digest's exact
                # resource identities. Current readiness is reported separately;
                # stopped/unhealthy containers do not become historically healthy.
                historical_resources = (*plan.resources[:2],
                                        tuple((role, "running", "healthy") for role, _, _ in plan.resources[2]))
                if not hmac.compare_digest(before.record[3], _adoption_inventory_digest(
                        plan.registration, manifest, historical_resources)):
                    _deny("restart_resources_changed")
            # Release only the journal read transaction, retaining registry,
            # desired and approved seal. Never block our own later journal writer.
            active_context = True

            def check_authority():
                if not active_context:
                    _deny("held_restart_required")
                if len(engines) != 1 or d._daemon(engines[0]) != plan.registration.daemon:
                    _deny("inventory_denied")
                if (journal._check_paths() != before.binding
                        or journal._marker_bytes(before.binding) != before.marker
                        or _read(manifest_path, 65536) != manifest):
                    _deny("restart_history_changed")
                revalidate(row)

            def check_current():
                if not active_context:
                    _deny("held_restart_required")
                if len(engines) != 1 or d._daemon(engines[0]) != plan.registration.daemon:
                    _deny("inventory_denied")
                containers, networks = d._inventory(engines[0], row)
                if _inventory_resources(containers, networks) != plan.resources:
                    _deny("restart_inventory_changed")
                check_authority()
            try:
                check_current()
                yield _HeldRestart(plan, reg, engines[0], before, check_current, check_authority)
            finally:
                active_context = False
    except RestartDenied:
        raise
    except (JournalDenied, PlanDenied) as error:
        allowed = {"journal_revision_conflict", "selection_revision_conflict", "selection_disabled",
                   "selection_provider_conflict", "deployment_not_reserved", "daemon_slot_reserved",
                   "inventory_denied", "restart_inventory_incomplete", "registration_changed",
                   "canonical_binding_denied", "bundle_unsealed", "bundle_seal_changed", "inventory_stale"}
        _deny(str(error) if str(error) in allowed else "restart_prerequisite_denied")
    except Exception:
        _deny("restart_prerequisite_denied")


def preview(registry_root, selection_root, *, scope, desired_revision, expected_revision,
            engine_factory=None, monotonic=time.monotonic):
    """Fresh point-in-time eligibility only, never an operation or reusable token."""
    with _reviewed_restart(registry_root, selection_root, scope=scope, desired_revision=desired_revision,
                           expected_revision=expected_revision, engine_factory=engine_factory,
                           monotonic=monotonic) as held:
        healthy = all(state == "running" and health == "healthy" for _, state, health in held.plan.resources[2])
        return {
            "schema_version": 1, "state_kind": "model_gateway_restart_eligibility",
            "status": "reviewable_not_authorized", "action": "restart",
            "gateway": held.plan.provider, "desired_revision": desired_revision,
            "journal_revision": expected_revision,
            "historical_adopted_revision": held.baseline.event.desired_revision,
            "baseline_source": held.baseline.event.phase, "lease_attribution": "not_recorded",
            "transition": "recreate_registered_generation", "requires_downtime": True,
            "inventory": "complete", "readiness": "docker_healthy" if healthy else "not_established",
            "applied_revision": None, "operation_record": "not_recorded", "execution": "blocked",
            "runtime_qualification": "not_assessed", "control_effectiveness": "not_assessed",
        }


def main(argv=None):
    parser = _JournalParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--scope", required=True)
    parser.add_argument("--desired-revision", type=int, required=True)
    parser.add_argument("--expected-revision", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        result = preview(args.registry, args.selection, scope=args.scope,
                         desired_revision=args.desired_revision, expected_revision=args.expected_revision)
        print(json.dumps(result))
        return 0
    except RestartDenied as error:
        print(json.dumps({"status": "denied", "reason": str(error), "execution": "blocked"}))
        return 1
    except KeyboardInterrupt:
        print(json.dumps({"status": "denied", "reason": "operation_interrupted", "execution": "blocked"}))
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
