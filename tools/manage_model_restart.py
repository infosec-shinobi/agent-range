"""H05c3b2a: explicit baseline-bound restart review and confirmation, no effects."""
from dataclasses import asdict, replace
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import time

from dashboard.backend.model_management_contract import MAX_REVISION
from tools import model_operation_journal as journal
from tools.preview_model_restart import RestartDenied, _baseline, _reviewed_restart


def _deny(reason):
    raise RestartDenied(reason)


def _restart_commitment(binding, operation_id, plan, baseline):
    return _restart_commitment_value(binding, operation_id, journal._commitment(binding, operation_id, plan), baseline)


def _restart_commitment_value(binding, operation_id, plan_commitment, baseline):
    # New domain, existing opaque witness slot. Generic legacy restart reviews
    # cannot be promoted to this stronger contract by confirmation or migration.
    material = (binding, operation_id, plan_commitment,
                asdict(baseline.event), baseline.record, baseline.witness)
    return hashlib.sha256(b"agent-range/h05/restart-review/v1\0" +
                          json.dumps(material, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def _record(registry_root, selection_root, *, scope, desired_revision, expected_revision,
            operation_id=None, confirming=False, engine_factory=None, monotonic=time.monotonic):
    if (not journal._integer(desired_revision, MAX_REVISION)
            or not journal._integer(expected_revision, journal.MAX_EVENTS)
            or (confirming and not journal._identifier(operation_id))):
        _deny("invalid_restart_request")
    attempted = False
    try:
        j = journal.OperationJournal(registry_root)
        with _reviewed_restart(registry_root, selection_root, scope=scope,
                               desired_revision=desired_revision, expected_revision=expected_revision,
                               operation_id=operation_id if confirming else None,
                               engine_factory=engine_factory, monotonic=monotonic) as held:
            with j._locked_transaction(held.registry_db, scope, write=True) as (db, row, events, active, snap):
                current = _baseline(j, db, row, events, active, snap, desired_revision,
                                    expected_revision, operation_id=operation_id if confirming else None)
                if current != held.baseline:
                    _deny("restart_history_changed")
                if len(events)+len(active)+(1 if confirming else 2) > journal.MAX_EVENTS:
                    _deny("operation_history_limit")
                if confirming:
                    reviewed = active[scope]
                    if not hmac.compare_digest(current.pending_witness, _restart_commitment(
                            current.binding, operation_id, held.plan, current)):
                        _deny("restart_review_changed")
                    event = replace(reviewed, seq=len(events)+1, scope_revision=snap.revision+1,
                                    phase="confirmed_not_executed", recorded_ns=time.time_ns())
                else:
                    operation_id = secrets.token_hex(16)
                    if (not journal._identifier(operation_id)
                            or any(e.operation_id == operation_id for e in events)):
                        _deny("restart_operation_id_unavailable")
                    event = journal.OperationEvent(
                        len(events)+1, scope, snap.revision+1, row["binding"], row["root"],
                        operation_id, "restart", row["provider"], desired_revision,
                        "reviewed_not_confirmed", time.time_ns())
                j._append(db, event)
                if not confirming:
                    db.execute("INSERT INTO operation_witnesses VALUES(?,?)", (
                        event.seq, _restart_commitment(current.binding, operation_id, held.plan, current)))
                j._history(db, current.binding, snap.version)
                held.revalidate()
                attempted = True
                db.commit()
                return {**event.summary(), "review_kind": "exact_adopted_restart",
                        "applied_revision": None, "runtime_qualification": "not_assessed"}
    except Exception as error:
        if attempted:
            _deny("restart_confirmation_commit_unknown" if confirming else "restart_review_commit_unknown")
        allowed = {"invalid_restart_request", "restart_history_required", "journal_revision_conflict",
                   "effect_reconciliation_required", "operation_pending", "operation_not_pending",
                   "operation_not_restart", "operation_not_reviewed", "restart_baseline_changed",
                   "restart_history_changed", "manifest_mismatch", "restart_resources_changed",
                   "inventory_denied", "restart_inventory_changed", "selection_revision_conflict",
                   "selection_disabled", "selection_provider_conflict", "deployment_not_reserved",
                   "daemon_slot_reserved", "restart_inventory_incomplete", "registration_changed",
                   "canonical_binding_denied", "bundle_unsealed", "bundle_seal_changed", "inventory_stale",
                   "operation_history_limit", "restart_review_changed", "restart_operation_id_unavailable"}
        _deny(str(error) if isinstance(error, RestartDenied) and str(error) in allowed
              else "restart_prerequisite_denied")


def review(registry_root, selection_root, *, scope, desired_revision, expected_revision,
           engine_factory=None, monotonic=time.monotonic):
    return _record(registry_root, selection_root, scope=scope, desired_revision=desired_revision,
                   expected_revision=expected_revision, engine_factory=engine_factory, monotonic=monotonic)


def confirm(registry_root, selection_root, *, scope, operation_id, desired_revision, expected_revision,
            engine_factory=None, monotonic=time.monotonic):
    return _record(registry_root, selection_root, scope=scope, desired_revision=desired_revision,
                   expected_revision=expected_revision, operation_id=operation_id, confirming=True,
                   engine_factory=engine_factory, monotonic=monotonic)


def main(argv=None):
    parser = journal._JournalParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--registry", type=Path, required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("review", "confirm"):
        command = sub.add_parser(action, allow_abbrev=False)
        command.add_argument("scope")
        if action == "confirm":
            command.add_argument("operation_id")
        command.add_argument("--selection", type=Path, required=True)
        command.add_argument("--desired-revision", type=int, required=True)
        command.add_argument("--expected-revision", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        fn = confirm if args.action == "confirm" else review
        result = fn(args.registry, args.selection, scope=args.scope, desired_revision=args.desired_revision,
                    expected_revision=args.expected_revision,
                    **({"operation_id": args.operation_id} if args.action == "confirm" else {}))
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
