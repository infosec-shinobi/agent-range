"""Explicit local owner adoption of current restart observation, never causality.

No imported observations, implicit upgrades, cleanup, retry or provider access.
All possible commit outcomes require consulting authoritative retained history.
"""
import json
from pathlib import Path
import time

from tools import model_operation_journal as journal
from tools.preview_model_restart import RestartDenied
from tools.preview_restart_reconciliation import _reconcile


def adopt_observed(registry_root, selection_root, *, scope, operation_id, desired_revision, expected_revision,
                   engine_factory=None, monotonic=time.monotonic):
    return _reconcile(registry_root, selection_root, scope=scope, operation_id=operation_id,
                      desired_revision=desired_revision, expected_revision=expected_revision,
                      engine_factory=engine_factory, monotonic=monotonic, adopt=True)


def main(argv=None):
    parser = journal._JournalParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--registry", type=Path, required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    upgrade = sub.add_parser("upgrade", allow_abbrev=False)
    upgrade.add_argument("scope")
    adopt = sub.add_parser("adopt-observed", allow_abbrev=False)
    adopt.add_argument("scope")
    adopt.add_argument("operation_id")
    adopt.add_argument("--selection", type=Path, required=True)
    adopt.add_argument("--desired-revision", type=int, required=True)
    adopt.add_argument("--expected-revision", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "upgrade":
            try:
                journal.OperationJournal(args.registry).upgrade_restart_reconciliation(args.scope)
            except journal.JournalDenied:
                raise RestartDenied("restart_reconciliation_upgrade_denied") from None
            result = {"status": "upgraded", "schema_version": 9, "execution": "blocked"}
        else:
            result = adopt_observed(args.registry, args.selection, scope=args.scope, operation_id=args.operation_id,
                                    desired_revision=args.desired_revision, expected_revision=args.expected_revision)
        print(json.dumps(result))
        return 0
    except RestartDenied as error:
        print(json.dumps({"status": "denied", "reason": str(error), "execution": "blocked"}))
        return 1
    except Exception:
        print(json.dumps({"status": "denied", "reason": "restart_reconciliation_unavailable", "execution": "blocked"}))
        return 1
    except KeyboardInterrupt:
        print(json.dumps({"status": "denied", "reason": "operation_interrupted", "execution": "blocked"}))
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
