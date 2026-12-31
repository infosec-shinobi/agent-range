"""H05a3: trusted local canonical selection/registered sealed authority join.

No Docker client, approval mutation, real route, deployment or key disclosure.
The fixed local H04 registry is resolved by the trusted terminal caller.
"""
import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import sqlite3

from dashboard.backend.model_management_contract import MAX_REVISION, offline_selection
from dashboard.backend.model_management_store import OwnerSelectionStore
from dashboard.backend.model_profile import _read, _write
from tools.manage_model_deployment import Registry, _posix, _profile_review

_MAX_BINDING = 4096


class ManagementBindingError(ValueError):
    """Fixed diagnostics, no scope, generation, path, binding or raw errors."""


@dataclass(frozen=True, repr=False)
class RegisteredSelection:
    revision: int
    gateway: str
    lease_reserved: bool
    sealed: bool

    def summary(self):
        return {
            "schema_version": 2, "revision": self.revision, "gateway": self.gateway,
            "state_kind": "registered_candidate_join",
            "lease": "reserved" if self.lease_reserved else "unreserved",
            "bundle_integrity": "verified" if self.sealed else "unsealed",
            "managed_apply": "blocked_lifecycle" if self.sealed else "blocked_unsealed",
            "runtime_qualification": "not_assessed",
        }


def _deny(reason="management_binding_denied"):
    raise ManagementBindingError(reason)


def _identity(path):
    # The exact trusted root or file must still have the same host identity.
    # Caller has already validated protected paths through existing stores.
    info = path.lstat()
    if path.resolve(strict=True) != path:
        _deny()
    return {"path": str(path), "device": info.st_dev, "inode": info.st_ino}


def _disjoint(*paths):
    for i, left in enumerate(paths):
        for right in paths[i+1:]:
            if left.is_relative_to(right) or right.is_relative_to(left):
                _deny()


def _canonical_record(registry, store, root, scope, row, store_binding, authority_binding):
    """Exact private enrollment bytes shared by verification and read-only view."""
    record = {
        "schema_version": 1, "scope": scope,
        "owner_uid": os.getuid(),
        "registry": _identity(registry.path),
        "registry_db": _identity(registry.db),
        "selection": _identity(store._root),
        "selection_binding": store_binding,
        "authority_root": _identity(root),
        "authority_db": _identity(root/"authority"/"model-approvals.sqlite"),
        "authority_binding": authority_binding,
        "daemon_binding": row["daemon"],
        "project": row["project"],
    }
    raw = json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if len(raw) > _MAX_BINDING:
        _deny()
    return raw


def review(registry_root: Path, selection_root: Path, *, scope: str,
           enroll: bool = False, expected_revision: int | None = None) -> RegisteredSelection:
    """Explicit one-time enrollment or read-only current registered join.

    Enrollment binds the canonical store, registry and H04 authority root,
    not a particular desired revision or approval generation. Subsequent
    inspection rechecks exact current registered provider/generation and
    desired revision; the result is not a transferable approval or plan.
    """
    if (type(enroll) is not bool or (expected_revision is not None and
            (enroll or type(expected_revision) is not int or not 0 <= expected_revision <= MAX_REVISION))):
        _deny()
    try:
        _posix()
        offline_selection(scope)  # validate before deriving a fixed filename
        registry = Registry(registry_root)
        store = OwnerSelectionStore(selection_root, expected_scope=scope)
        with registry.locked() as db:
            row = registry._row(db, scope)
            root = Path(row["root"])
            # Keep management records and selection database outside mounted
            # role/authority paths, and don't allow overlapping stores.
            _disjoint(registry.path, store._root, root)
            # Hold the desired read transaction across the local H04 checks.
            # Registry is locked first; H04 approval locks are innermost.
            with store._transaction() as (desired_db, history):
                snap = history[-1]
                store_binding = desired_db.execute(
                    "SELECT binding FROM owner_state WHERE id=1").fetchone()[0]
                if expected_revision is not None and snap.revision != expected_revision:
                    _deny("selection_revision_conflict")
                if snap.desired.gateway == "none":
                    _deny("selection_disabled")
                if snap.desired.gateway != row["provider"]:
                    _deny("selection_provider_conflict")
                if enroll and row["lease"] is not None:
                    _deny("management_enrollment_lease_reserved")
                # Existing H04 checks include exact scope/generation, provider,
                # staged role layout, current approved config and root binding.
                with _profile_review(root, scope, row["generation"], row["provider"],
                                     check_seal=True) as (verified_root, authority_binding, sealed):
                    if verified_root != root or authority_binding != row["binding"]:
                        _deny()
                    raw = _canonical_record(registry, store, root, scope, row,
                                            store_binding, authority_binding)
                    path = registry.path / f"management-{scope}.json"
                    if enroll:
                        # Exclusive file; no overwrite/adopt/recovery if interrupted.
                        _write(path, raw)
                    if _read(path, _MAX_BINDING) != raw:
                        _deny()
                    if expected_revision is not None and not sealed:
                        _deny("bundle_unsealed")
                    return RegisteredSelection(snap.revision, snap.desired.gateway,
                                               row["lease"] is not None, sealed)
    except ManagementBindingError:
        raise
    except (OSError, ValueError, sqlite3.Error, KeyError, TypeError, AttributeError,
            RecursionError):
        # Existing H04/owner helper diagnostics remain private at this boundary.
        _deny()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--scope", required=True)
    parser.add_argument("action", choices=("enroll", "inspect", "verify"))
    parser.add_argument("--expected-revision", type=int)
    args = parser.parse_args(argv)
    try:
        if (args.action == "verify") != (args.expected_revision is not None):
            _deny("verification_revision_required")
        result = review(args.registry, args.selection, scope=args.scope,
                        enroll=args.action == "enroll", expected_revision=args.expected_revision)
        print(json.dumps({"status": "ok", "selection": result.summary()}))
        return 0
    except ManagementBindingError as error:
        print(json.dumps({"status": "denied", "reason": str(error)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
