"""Private durable restart claim and one-shot effect; this CLI only upgrades schema.

No standalone claim command, lease transition or runtime qualification. Only
the explicit owner restart coordinator consumes this exact private context.
"""
from contextlib import contextmanager
from dataclasses import dataclass, replace
import hmac
import json
from pathlib import Path
import time

from dashboard.backend.model_management_contract import MAX_REVISION
from tools import model_operation_journal as journal
from tools.manage_model_restart import _restart_commitment
from tools.preview_model_restart import RestartDenied, _baseline, _reviewed_restart


def _deny(reason):
    raise RestartDenied(reason)


@dataclass(frozen=True, repr=False)
class _ClaimedRestart:
    event: journal.OperationEvent
    plan: object
    registry_db: object
    engine: object
    revalidate: object
    _restart: object


def _target(j, db, row, events, active, snapshot, scope, operation_id, desired_revision, expected_revision):
    if snapshot.version not in (8, 9):
        _deny("journal_restart_claim_upgrade_required")
    baseline = _baseline(j, db, row, events, active, snapshot, desired_revision, expected_revision,
                         operation_id=operation_id, pending_phase="confirmed_not_executed")
    if len(events)+len(active)+1 > journal.MAX_EVENTS:
        _deny("operation_history_limit")
    return active[scope], baseline


@contextmanager
def _claim_entry(registry_root, selection_root, *, scope, operation_id, desired_revision, expected_revision,
                 engine_factory=None, monotonic=time.monotonic, _progress=None):
    """Commit exact uncertainty before private handoff, retaining existing lease.

    No public claim result, reusable token or caller-supplied plan.
    The held callback is for pre-effect revalidation only; it rejects drift and
    expires when this context closes. The fixed restart closure is one-shot;
    post-effect authority checks do not reuse original resource IDs. Every
    exit retains the committed claim until independent reconciliation.
    """
    if (not journal._identifier(operation_id) or not journal._integer(desired_revision, MAX_REVISION)
            or not journal._integer(expected_revision, journal.MAX_EVENTS)):
        _deny("invalid_restart_request")
    progress = _progress if _progress is not None else journal._ClaimProgress()
    attempted, committed, yielded = False, False, False
    try:
        j = journal.OperationJournal(registry_root)
        with j._transaction(scope) as (db, row, events, active, snapshot):
            before = _target(j, db, row, events, active, snapshot, scope, operation_id,
                             desired_revision, expected_revision)
        confirmed, baseline = before
        with _reviewed_restart(registry_root, selection_root, scope=scope, operation_id=operation_id,
                               pending_phase="confirmed_not_executed", desired_revision=desired_revision,
                               expected_revision=expected_revision, engine_factory=engine_factory,
                               monotonic=monotonic) as held:
            if held.baseline != baseline:
                _deny("restart_history_changed")
            with j._locked_transaction(held.registry_db, scope, write=True) as (db, row, events, active, snap):
                current = _target(j, db, row, events, active, snap, scope, operation_id,
                                  desired_revision, expected_revision)
                if current != before:
                    _deny("restart_history_changed")
                if not hmac.compare_digest(baseline.pending_witness, _restart_commitment(
                        baseline.binding, operation_id, held.plan, baseline)):
                    _deny("restart_review_changed")
                event = replace(confirmed, seq=len(events)+1, scope_revision=snap.revision+1,
                                phase="restart_claimed_uncertain", recorded_ns=time.time_ns())
                plan_commitment = journal._commitment(baseline.binding, operation_id, held.plan)
                record = (event.seq, baseline.event.seq, held.plan.registration.generation,
                          held.plan.registration.lease, plan_commitment,
                          journal._restart_claim_commitment(
                              baseline.binding, event, baseline.event.seq, held.plan.registration.generation,
                              held.plan.registration.lease, plan_commitment, baseline.pending_witness))
                j._append(db, event)
                db.execute("INSERT INTO operation_restart_claims VALUES(?,?,?,?,?,?)", record)
                j._history(db, baseline.binding, snap.version)
                held.revalidate()
                progress.event = event
                progress.state = "commit_unknown"
                attempted = True
                db.commit()
            committed = True
            progress.state = "committed"
            active_context, used = True, False

            def check_claim():
                if not active_context:
                    _deny("held_restart_claim_required")
                with j._locked_transaction(held.registry_db, scope) as (db, _, fresh_events, fresh_active, fresh):
                    if (fresh.version not in (8, 9) or fresh_active.get(scope) != event
                            or fresh_events != (*events, event)
                            or db.execute("SELECT * FROM operation_restart_claims WHERE claim_seq=?",
                                          (event.seq,)).fetchall() != [record]
                            or j._check_paths() != baseline.binding
                            or j._marker_bytes(baseline.binding) != baseline.marker):
                        _deny("restart_history_changed")

            def checked():
                check_claim()
                held.revalidate()

            def authority():
                check_claim()
                held.revalidate_authority()

            def restart_claimed():
                nonlocal used
                if not active_context:
                    _deny("held_restart_claim_required")
                if used:
                    _deny("effect_entry_consumed")
                used = True
                checked()
                try:
                    return j.registry._restart_locked(
                        held.registry_db, held.engine, scope, held.plan.registration.generation,
                        provider=held.plan.provider, _expected_row=j.registry._row(held.registry_db, scope),
                        _resources=held.plan.resources, _revalidate=checked, _authority=authority)
                except journal.d.DeploymentError as error:
                    allowed = {"deployment_restart_context_required", "deployment_restart_identity_changed",
                               "deployment_restart_incomplete", "deployment_restart_resources_changed"}
                    _deny(str(error) if str(error) in allowed else "restart_effect_unavailable")

            try:
                # A commit delay/drift must not hand off an expired context.
                # Its already durable uncertainty remains authoritative.
                checked()
                yielded = True
                yield _ClaimedRestart(event, held.plan, held.registry_db, held.engine, checked, restart_claimed)
            finally:
                active_context = False
    except Exception as error:
        if attempted and not committed:
            _deny("restart_claim_commit_unknown")
        if isinstance(error, RestartDenied):
            raise
        if yielded:
            raise
        _deny("restart_claim_unavailable")


def main(argv=None):
    parser = journal._JournalParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--registry", type=Path, required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    upgrade = sub.add_parser("upgrade", allow_abbrev=False)
    upgrade.add_argument("scope")
    args = parser.parse_args(argv)
    try:
        journal.OperationJournal(args.registry).upgrade_restart_claim(args.scope)
        print(json.dumps({"status": "upgraded", "schema_version": 8, "execution": "blocked"}))
        return 0
    except journal.JournalDenied:
        print(json.dumps({"status": "denied", "reason": "restart_claim_upgrade_denied", "execution": "blocked"}))
        return 1
    except KeyboardInterrupt:
        print(json.dumps({"status": "denied", "reason": "operation_interrupted", "execution": "blocked"}))
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
