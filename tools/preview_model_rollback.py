"""H05c3c1a: read-only rollback source assessment, no target or permit."""
import json
from pathlib import Path
import time

from tools import model_operation_journal as journal
from tools.preview_model_restart import RestartDenied, _reviewed_restart

_DENIALS = frozenset({
    "invalid_restart_request", "restart_history_required", "journal_revision_conflict",
    "effect_reconciliation_required", "operation_pending", "restart_baseline_changed",
    "restart_history_changed", "restart_resources_changed", "manifest_mismatch",
    "selection_revision_conflict", "selection_disabled", "selection_provider_conflict",
    "deployment_not_reserved", "daemon_slot_reserved", "inventory_denied",
    "restart_inventory_incomplete", "registration_changed", "canonical_binding_denied",
    "bundle_unsealed", "bundle_seal_changed", "inventory_stale", "restart_inventory_changed",
    "restart_prerequisite_denied",
})


def preview(registry_root, selection_root, *, scope, desired_revision, expected_revision,
            engine_factory=None, monotonic=time.monotonic):
    """Join the latest historical source independently; never choose a target.

    Reuse the private held source checks, not an imported public restart result.
    Both first-apply and restart-adopted baselines retain original authority.
    A complete stopped/unhealthy source has separate readiness metadata.
    """
    try:
        with _reviewed_restart(registry_root, selection_root, scope=scope,
                desired_revision=desired_revision, expected_revision=expected_revision,
                engine_factory=engine_factory, monotonic=monotonic) as held:
            healthy = all(state == "running" and health == "healthy" for _, state, health in held.plan.resources[2])
            return {
                "schema_version": 1, "state_kind": "model_rollback_source_assessment",
                "status": "source_reviewable_target_required", "action": "rollback",
                "gateway": held.plan.provider, "desired_revision": desired_revision,
                "journal_revision": expected_revision, "baseline_source": held.baseline.event.phase,
                "historical_adopted_revision": held.baseline.event.desired_revision,
                "inventory": "complete", "readiness": "docker_healthy" if healthy else "not_established",
                "target": "not_selected", "target_generation": "fresh_generation_required",
                "target_approval": "new_approval_required", "target_plan": "not_recorded",
                "applied_revision": None, "operation_record": "not_recorded", "execution": "blocked",
                "effect_attribution": "not_established", "runtime_qualification": "not_assessed",
                "control_effectiveness": "not_assessed",
            }
    except Exception as error:
        reason = str(error) if isinstance(error, RestartDenied) and str(error) in _DENIALS else "rollback_source_unavailable"
        raise RestartDenied(reason) from None


def main(argv=None):
    parser = journal._JournalParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--scope", required=True)
    parser.add_argument("--desired-revision", type=int, required=True)
    parser.add_argument("--expected-revision", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(preview(args.registry, args.selection, scope=args.scope,
            desired_revision=args.desired_revision, expected_revision=args.expected_revision)))
        return 0
    except RestartDenied as error:
        print(json.dumps({"status": "denied", "reason": str(error), "execution": "blocked"}))
        return 1
    except KeyboardInterrupt:
        print(json.dumps({"status": "denied", "reason": "operation_interrupted", "execution": "blocked"}))
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
