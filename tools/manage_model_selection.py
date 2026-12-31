"""Trusted terminal-only desired model intent; no model, runtime or Docker effects."""
import argparse
import json
from pathlib import Path
import sys

from dashboard.backend.model_management_contract import MAX_SELECTION_BYTES, SelectionError
from dashboard.backend.model_management_store import ManagementStoreError, OwnerSelectionStore


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Dedicated new private owner root")
    parser.add_argument("--scope", required=True, help="Independently selected local owner scope")
    parser.add_argument("action", choices=("init", "show", "edit", "history"),
                        help="edit reads a bounded version-1 JSON document from stdin")
    args = parser.parse_args(argv)
    try:
        store = OwnerSelectionStore(args.root, expected_scope=args.scope)
        if args.action == "init":
            store = OwnerSelectionStore.initialize(args.root, expected_scope=args.scope)
        if args.action == "edit":
            snap = store.edit(sys.stdin.buffer.read(MAX_SELECTION_BYTES + 1))
        elif args.action == "history":
            print(json.dumps({"status": "ok", "history": [
                row.summary() | {"recorded_ns": row.recorded_ns} for row in store.history()
            ]}))
            return 0
        else:
            snap = store.read()
        print(json.dumps({"status": "ok", "selection": snap.summary()}))
        return 0
    except (ManagementStoreError, SelectionError, OSError) as error:
        reason = str(error) if isinstance(error, (ManagementStoreError, SelectionError)) else "input_unavailable"
        print(json.dumps({"status": "denied", "reason": reason}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
