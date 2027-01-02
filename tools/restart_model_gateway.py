"""H05c3b2b2: explicit exact owner restart; every possible claim needs reconciliation."""
from dataclasses import dataclass
import json
from pathlib import Path
import time

from tools import manage_model_deployment as deployment
from tools import model_operation_journal as journal
from tools.model_restart_claim import _claim_entry
from tools.preview_model_restart import RestartDenied


@dataclass(frozen=True, repr=False)
class RestartAttempt:
    claim_state: str
    outcome: str
    reason: str | None = None
    event: journal.OperationEvent | None = None

    @property
    def exit_code(self):
        return 130 if self.outcome == "interrupted" else 0 if self.outcome == "restart_returned" else 1

    def summary(self):
        committed = self.claim_state == "committed"
        event = self.event if committed else None
        needs_review = self.claim_state != "not_attempted"
        return {
            "schema_version": 1, "state_kind": "model_gateway_managed_restart",
            "status": "reconciliation_required" if needs_review else "denied",
            "outcome": self.outcome, "reason": self.reason, "claim_state": self.claim_state,
            "operation_id": event.operation_id if event else None,
            "gateway": event.gateway if event else None,
            "desired_revision": event.desired_revision if event else None,
            "journal_revision": event.scope_revision if event else None,
            "phase": "restart_claimed_uncertain" if committed else None,
            "applied_revision": None, "runtime_qualification": "not_assessed",
            "control_effectiveness": "not_assessed",
            "execution": "reconciliation_required" if needs_review else "blocked",
        }


def restart(registry_root, selection_root, *, scope, operation_id, desired_revision, expected_revision,
            engine_factory=None, monotonic=time.monotonic):
    """One explicit owner attempt. No imported plan, auto-upgrade, retry or cleanup."""
    progress = journal._ClaimProgress()
    try:
        with _claim_entry(registry_root, selection_root, scope=scope, operation_id=operation_id,
                          desired_revision=desired_revision, expected_revision=expected_revision,
                          engine_factory=engine_factory, monotonic=monotonic, _progress=progress) as held:
            held._restart()
        return RestartAttempt(progress.state, "restart_returned", event=progress.event)
    except KeyboardInterrupt:
        return RestartAttempt(progress.state, "interrupted", "operation_interrupted", progress.event)
    except Exception as error:
        allowed = {
            "invalid_restart_request", "journal_restart_claim_upgrade_required", "journal_revision_conflict",
            "effect_reconciliation_required", "operation_not_pending", "operation_not_confirmed",
            "operation_not_restart", "selection_revision_conflict", "restart_history_required",
            "restart_baseline_changed", "operation_history_limit", "restart_history_changed",
            "restart_review_changed", "restart_resources_changed", "restart_inventory_changed",
            "inventory_stale", "inventory_denied", "manifest_mismatch", "canonical_binding_denied",
            "selection_disabled", "selection_provider_conflict", "deployment_not_reserved",
            "daemon_slot_reserved", "restart_inventory_incomplete", "registration_changed",
            "bundle_unsealed", "bundle_seal_changed", "restart_claim_commit_unknown",
            "restart_claim_unavailable", "restart_prerequisite_denied", "held_restart_claim_required",
            "effect_entry_consumed", "deployment_restart_context_required", "deployment_restart_identity_changed",
            "deployment_restart_incomplete", "deployment_restart_resources_changed",
        }
        reason = (str(error) if isinstance(error, (RestartDenied, journal.JournalDenied, deployment.DeploymentError))
                  and str(error) in allowed else "restart_effect_unavailable")
        return RestartAttempt(progress.state, "denied", reason, progress.event)


def main(argv=None):
    parser = journal._JournalParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--scope", required=True)
    parser.add_argument("--desired-revision", type=int, required=True)
    parser.add_argument("--expected-revision", type=int, required=True)
    parser.add_argument("operation_id")
    args = parser.parse_args(argv)
    result = restart(args.registry, args.selection, scope=args.scope, operation_id=args.operation_id,
                     desired_revision=args.desired_revision, expected_revision=args.expected_revision)
    print(json.dumps(result.summary()))
    return result.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
