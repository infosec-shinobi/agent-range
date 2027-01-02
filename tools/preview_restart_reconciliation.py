"""H05c3b2c1: independent read-only restart reconciliation, never claim release.

Current observation and exact claim binding do not prove effect attribution
or per-resource continuity. Public preview never writes; shared private capture
also backs the separate explicit owner adoption command. No import or retry.
"""
from dataclasses import dataclass, replace
import hmac
import json
import math
from pathlib import Path
import time

from dashboard.backend.model_management_contract import MAX_REVISION, offline_selection
from dashboard.backend.model_management_store import OwnerSelectionStore
from dashboard.backend.model_profile import _read
from dashboard.backend.service_observation import FRESH_SECONDS
from tools import model_operation_journal as journal
from tools import manage_model_deployment as d
from tools import observe_model_deployment as observe
from tools.manage_model_binding import _canonical_record, _disjoint, _MAX_BINDING
from tools.manage_model_restart import _restart_commitment_value
from tools.plan_model_lifecycle import Preview, _token
from tools.preview_model_restart import RestartDenied, _Baseline


def _deny(reason):
    raise RestartDenied(reason)


@dataclass(frozen=True, repr=False)
class _Target:
    claim: journal.OperationEvent
    record: tuple
    baseline: _Baseline


def _target(j, db, row, events, active, snap, scope, operation_id, desired_revision, expected_revision):
    if snap.version not in (8, 9):
        _deny("restart_claim_history_required")
    if snap.revision != expected_revision:
        _deny("journal_revision_conflict")
    event = active.get(scope)
    if event is None or event.operation_id != operation_id:
        _deny("operation_not_pending")
    if event.action != "restart" or event.phase != "restart_claimed_uncertain":
        _deny("operation_not_restart_claimed")
    if event.desired_revision != desired_revision:
        _deny("selection_revision_conflict")
    record = db.execute("SELECT * FROM operation_restart_claims WHERE claim_seq=?", (event.seq,)).fetchone()
    if (record[2], record[3]) != (row["generation"], row["lease"]):
        _deny("restart_claim_identity_changed")
    adopted = next(e for e in events if e.seq == record[1])
    adoption, origin = journal._baseline_record(db, events, adopted)
    original_review = next(e for e in events if e.operation_id == origin.operation_id
                           and e.phase == "reviewed_not_confirmed")
    reviewed = next(e for e in events if e.operation_id == operation_id and e.phase == "reviewed_not_confirmed")
    original_witness = db.execute("SELECT commitment FROM operation_witnesses WHERE review_seq=?",
                                  (original_review.seq,)).fetchone()[0]
    witness = db.execute("SELECT commitment FROM operation_witnesses WHERE review_seq=?", (reviewed.seq,)).fetchone()[0]
    binding = db.execute("SELECT binding FROM journal_state WHERE id=1").fetchone()[0]
    baseline = _Baseline(binding, j._marker_bytes(binding), tuple(events), adopted, adoption, original_witness, witness, origin)
    if not hmac.compare_digest(witness, _restart_commitment_value(binding, operation_id, record[4], baseline)):
        _deny("restart_review_changed")
    return _Target(event, record, baseline)


def preview(registry_root, selection_root, *, scope, operation_id, desired_revision, expected_revision,
            engine_factory=None, monotonic=time.monotonic):
    return _reconcile(registry_root, selection_root, scope=scope, operation_id=operation_id,
                      desired_revision=desired_revision, expected_revision=expected_revision,
                      engine_factory=engine_factory, monotonic=monotonic, adopt=False)


def _reconcile(registry_root, selection_root, *, scope, operation_id, desired_revision, expected_revision,
               engine_factory, monotonic, adopt):
    """Shared fresh capture; only the separate explicit owner command writes."""
    commit_attempted = False
    if (not journal._identifier(operation_id) or not journal._integer(desired_revision, MAX_REVISION)
            or not journal._integer(expected_revision, journal.MAX_EVENTS)):
        _deny("invalid_restart_reconciliation_request")
    try:
        offline_selection(scope)
        j = journal.OperationJournal(registry_root)
        with j.registry.locked() as reg:
            reg.execute("PRAGMA query_only=ON")
            reg.execute("BEGIN")
            with j._locked_transaction(reg, scope, write=adopt) as (db, row, events, active, snap):
                if adopt and snap.version != 9:
                    _deny("journal_restart_reconciliation_upgrade_required")
                target = _target(j, db, row, events, active, snap, scope, operation_id,
                                 desired_revision, expected_revision)
                expected_history = (events, active)
                identity = observe.RegisteredIdentity.from_row(j.registry, row)
                root = Path(row["root"])
                store = OwnerSelectionStore(selection_root, expected_scope=scope)
                _disjoint(j.registry.path, store._root, root)
                with store._transaction() as (desired_db, history):
                    desired, store_binding, token = _token(store, desired_db, history)
                    if desired.revision != desired_revision:
                        _deny("selection_revision_conflict")
                    if not desired.desired.opt_in or desired.desired.gateway != identity.provider:
                        _deny("selection_provider_conflict")
                    with d._profile_authority(root, scope, identity.generation, identity.provider) as authority:
                        verified = d._profile_check_held(authority, scope, identity.generation, check_seal=True)
                        if verified[:3] != (root, identity.authority_binding, True):
                            _deny("canonical_binding_denied")
                        marker = _canonical_record(j.registry, store, root, scope, row,
                                                   store_binding, identity.authority_binding)
                        marker_path = j.registry.path/f"management-{scope}.json"
                        if _read(marker_path, _MAX_BINDING) != marker:
                            _deny("canonical_binding_denied")
                        tick = monotonic()
                        original = Preview("apply", desired_revision, identity.provider, "start_registered_generation",
                                           replace(identity, lease=None), token, marker,
                                           ((), (), observe._services({})), verified[3], tick)
                        if not hmac.compare_digest(target.baseline.witness, journal._commitment(
                                target.baseline.binding, target.baseline.origin.operation_id, original)):
                            _deny("restart_review_changed")
                        if reg.execute("SELECT 1 FROM deployments WHERE daemon=? AND scope<>? "
                                       "AND lease IS NOT NULL LIMIT 1", (identity.daemon, scope)).fetchone():
                            _deny("daemon_slot_reserved")
                        rendered = d._render(row)
                        manifest_path = j.registry.path/f"compose-{identity.lease}.json"

                        def manifest_state():
                            try:
                                manifest_path.lstat()
                            except FileNotFoundError:
                                return "missing"
                            if _read(manifest_path, 65536) != rendered:
                                _deny("manifest_mismatch")
                            return "verified"

                        manifest = manifest_state()
                        engine = (engine_factory or observe._engine)()
                        if d._daemon(engine) != identity.daemon:
                            _deny("inventory_denied")
                        containers, networks = d._inventory(engine, row)
                        resources = journal._inventory_resources(containers, networks)

                        def revalidate():
                            j.registry._require_active(reg)
                            if (j.registry._row(reg, scope) != row
                                    or j._check_paths() != target.baseline.binding
                                    or j._marker_bytes(target.baseline.binding) != target.baseline.marker
                                    or j._history(db, target.baseline.binding, snap.version) != expected_history
                                    # Rejoin the immutable original claim/witness rows even
                                    # after appending our own terminal event in this writer.
                                    or _target(j, db, row, events, active, snap, scope, operation_id,
                                               desired_revision, expected_revision) != target
                                    or store._check_paths() != store_binding
                                    or store._history(desired_db, store_binding) != history
                                    or _token(store, desired_db, history) != (desired, store_binding, token)
                                    or _canonical_record(j.registry, store, root, scope, row,
                                                         store_binding, identity.authority_binding) != marker
                                    or _read(marker_path, _MAX_BINDING) != marker
                                    or d._profile_check_held(authority, scope, identity.generation,
                                                             check_seal=True) != verified
                                    or manifest_state() != manifest):
                                _deny("restart_reconciliation_state_changed")
                            elapsed = monotonic() - tick
                            if not math.isfinite(elapsed) or not 0 <= elapsed < FRESH_SECONDS:
                                _deny("inventory_stale")

                        revalidate()
                        if d._daemon(engine) != identity.daemon:
                            _deny("inventory_denied")
                        current_containers, current_networks = d._inventory(engine, row)
                        if journal._inventory_resources(current_containers, current_networks) != resources:
                            _deny("restart_reconciliation_inventory_changed")
                        revalidate()
                        complete = set(containers) == set(d.SERVICES) and set(networks) == set(d.NETS)
                        coverage = "complete" if complete else "partial" if containers or networks else "empty"
                        ready = complete and all(state == "running" and health == "healthy" for _, state, health in resources[2])
                        comparison = "not_comparable"
                        if complete and manifest == "verified":
                            # Compare only the aggregate historical snapshot. V8
                            # does not retain separate old container/network IDs;
                            # a different digest cannot establish which changed.
                            historical_shape = (*resources[:2], tuple((role, "running", "healthy")
                                                                      for role, _, _ in resources[2]))
                            same = hmac.compare_digest(target.baseline.record[3], journal._adoption_inventory_digest(
                                identity, rendered, historical_shape))
                            comparison = "matches_adopted_snapshot" if same else "differs_from_adopted_snapshot"
                        result = {
                            "schema_version": 1, "state_kind": "model_restart_reconciliation_preview",
                            "status": "reconciliation_review_only", "operation_id": operation_id,
                            "gateway": identity.provider, "desired_revision": desired_revision,
                            "journal_revision": expected_revision, "phase": target.claim.phase,
                            "lease": "reserved", "lease_binding": "recorded_in_claim",
                            "manifest": manifest, "inventory": coverage,
                            "readiness": "docker_healthy" if ready else "not_established",
                            "candidate": "matching_ready_observation" if ready and manifest == "verified" else "not_established",
                            "adopted_snapshot_comparison": comparison, "resource_continuity": "not_recorded",
                            "network_continuity": "not_recorded", "effect_attribution": "not_established",
                            "applied_revision": None, "execution": "blocked",
                            "runtime_qualification": "not_assessed", "control_effectiveness": "not_assessed",
                        }
                        if not adopt:
                            return result
                        if not ready or manifest != "verified" or comparison not in journal._COMPARISONS:
                            _deny("restart_adoption_candidate_required")
                        terminal = replace(target.claim, seq=len(events)+1, scope_revision=snap.revision+1,
                                           phase=journal._RESTART_TERMINAL, recorded_ns=time.time_ns())
                        digest = journal._adoption_inventory_digest(identity, rendered, resources)
                        j._append(db, terminal)
                        db.execute("INSERT INTO operation_restart_observations VALUES(?,?,?,?,?,?,?)",
                                   (terminal.seq, target.claim.seq, identity.generation, identity.lease, digest,
                                    comparison, journal._restart_observation_commitment(
                                        target.baseline.binding, terminal, target.record, digest, comparison)))
                        expected_history = ((*events, terminal), {k: v for k, v in active.items() if k != scope})
                        revalidate()
                        if d._daemon(engine) != identity.daemon:
                            _deny("inventory_denied")
                        final_containers, final_networks = d._inventory(engine, row)
                        if journal._inventory_resources(final_containers, final_networks) != resources:
                            _deny("restart_reconciliation_inventory_changed")
                        revalidate()
                        commit_attempted = True
                        db.commit()
                        return {**result, "state_kind": "model_restart_owner_adoption",
                                "status": "owner_restart_adoption_recorded", "phase": terminal.phase,
                                "journal_revision": terminal.scope_revision,
                                "recorded_applied_revision": desired_revision,
                                "applied_state_source": terminal.phase, "retry": "new_review_required"}
    except Exception as error:
        if commit_attempted:
            _deny("restart_adoption_commit_unknown")
        allowed = {"invalid_restart_reconciliation_request", "restart_claim_history_required",
                   "journal_revision_conflict", "operation_not_pending", "operation_not_restart_claimed",
                   "selection_revision_conflict", "restart_claim_identity_changed", "restart_review_changed",
                   "selection_provider_conflict", "canonical_binding_denied", "daemon_slot_reserved",
                   "manifest_mismatch", "inventory_denied", "restart_reconciliation_state_changed",
                   "inventory_stale", "restart_reconciliation_inventory_changed",
                   "journal_restart_reconciliation_upgrade_required", "restart_adoption_candidate_required"}
        _deny(str(error) if isinstance(error, RestartDenied) and str(error) in allowed
              else "restart_reconciliation_unavailable")


def main(argv=None):
    parser = journal._JournalParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--scope", required=True)
    parser.add_argument("--desired-revision", type=int, required=True)
    parser.add_argument("--expected-revision", type=int, required=True)
    parser.add_argument("operation_id")
    args = parser.parse_args(argv)
    try:
        result = preview(args.registry, args.selection, scope=args.scope, operation_id=args.operation_id,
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
