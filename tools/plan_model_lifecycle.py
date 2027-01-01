"""H05c1a: trusted owner read-only lifecycle preview, not an operation permit.

Only a current canonical sealed synthetic registration can be reviewed for
first apply or explicit same-generation restart. No operation record or
effects. Rollback requires future independently recorded applied history.
"""
import argparse
from contextlib import contextmanager
from dataclasses import dataclass, replace
import json
import math
from pathlib import Path
import time

from dashboard.backend.model_management_contract import MAX_REVISION, offline_selection
from dashboard.backend.model_management_store import OwnerSelectionStore
from dashboard.backend.model_profile import _read
from dashboard.backend.service_observation import FRESH_SECONDS
from tools import manage_model_deployment as d
from tools import observe_model_deployment as observe
from tools.manage_model_binding import _canonical_record, _disjoint, _identity, _MAX_BINDING
from tools.view_model_management import _desired_snapshot


class PlanDenied(ValueError):
    """Fixed reasons only; never reflect private input or exception text."""


def _deny(reason):
    raise PlanDenied(reason)


@dataclass(frozen=True, repr=False)
class Preview:
    action: str
    revision: int
    provider: str
    transition: str
    # Private in-process reviewed context, never a portable token.
    registration: observe.RegisteredIdentity
    selection_identity: tuple
    canonical_record: bytes
    resources: tuple
    seal_commitment: str
    captured_tick: float

    def summary(self):
        return {
            "schema_version": 1,
            "state_kind": "model_gateway_lifecycle_preview",
            "status": "reviewable_not_authorized",
            "action": self.action,
            "desired_revision": self.revision,
            "gateway": self.provider,
            "transition": self.transition,
            "requires_downtime": self.action == "restart",
            "applied_revision": None,
            "operation_record": "not_recorded",
            "execution": "blocked",
            "runtime_qualification": "not_assessed",
        }


def _token(store, db, history):
    snap, binding, token = _desired_snapshot(store, db, history)
    root, _, revision = token
    file = _identity(store._path)
    return snap, binding, (root["path"], root["device"], root["inode"],
                           file["path"], file["device"], file["inode"], binding, revision)


@contextmanager
def _reviewed_preview(registry_root: Path, selection_root: Path, *, scope: str,
            action: str, expected_revision: int, engine_factory=None,
            monotonic=time.monotonic):
    """Resolve a new preview; never accept a prior summary or arbitrary target.

    Hold the existing registry lock through fixed read-only inventory, then
    the desired and approval transactions. Capture the desired revision before
    the Docker queries and recheck its exact store identity afterwards. No
    record, approval, lease, budget, provider call or Docker mutation occurs.
    """
    if (type(action) is not str or action not in ("apply", "restart", "rollback")
            or type(expected_revision) is not int
            or not 0 <= expected_revision <= MAX_REVISION):
        _deny("invalid_plan_request")
    yielded = False
    try:
        offline_selection(scope)
        d._posix()
        store = OwnerSelectionStore(selection_root, expected_scope=scope)
        with store._transaction() as (desired_db, history):
            initial, _, before = _token(store, desired_db, history)
            if initial.revision != expected_revision:
                _deny("selection_revision_conflict")
        # No prior applied history exists; never convert a registered
        # generation or prior desired revision into a rollback target.
        if action == "rollback":
            _deny("rollback_history_unavailable")
        if not initial.desired.opt_in:
            _deny("selection_disabled")
        registry = d.Registry(registry_root)
        with registry.locked() as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            try:
                row = registry._row(db, scope)
            except d.DeploymentError as error:
                if str(error) == "scope_unregistered":
                    _deny("registration_required")
                raise
            identity = observe.RegisteredIdentity.from_row(registry, row)
            root = Path(row["root"])
            _disjoint(registry.path, store._root, root)
            if initial.desired.gateway != identity.provider:
                _deny("selection_provider_conflict")
            if action == "apply" and identity.lease is not None:
                _deny("deployment_already_reserved")
            if action == "restart" and identity.lease is None:
                _deny("deployment_not_reserved")
            # The registry reserves one live slot per daemon. An interrupted
            # neighbor can own that slot even with no Docker resources.
            if db.execute("SELECT 1 FROM deployments WHERE daemon=? AND scope<>? "
                          "AND lease IS NOT NULL LIMIT 1",
                          (identity.daemon, scope)).fetchone() is not None:
                _deny("daemon_slot_reserved")
            # The apply preflight also rejects foreign network overlap.
            # Restart checks the exact currently reserved project inventory.
            tick = monotonic()
            engine = (engine_factory or observe._engine)()
            if d._daemon(engine) != identity.daemon:
                _deny("inventory_denied")
            try:
                containers, networks = d._inventory(engine, row, preflight=action == "apply")
                services = observe._services(containers)
            except observe._READ_FAILURES:
                _deny("inventory_denied")
            if action == "apply":
                if containers or networks:
                    _deny("inventory_denied")
            elif (set(containers) != set(d.SERVICES) or set(networks) != set(d.NETS)
                  or any(state not in ("running", "stopped") for _, state, _ in services)):
                _deny("restart_inventory_incomplete")
            resources = (tuple(sorted((role, item["Id"]) for role, item in containers.items())),
                         tuple(sorted((role, item["Id"]) for role, item in networks.items())),
                         services)
            # The exact protected registry is still current after queries.
            if observe.RegisteredIdentity.from_row(registry, registry._row(db, scope)) != identity:
                _deny("registration_changed")
            with store._transaction() as (desired_db, history):
                snap, binding, token = _token(store, desired_db, history)
                if token != before or snap.revision != expected_revision or snap.desired != initial.desired:
                    _deny("selection_revision_conflict")
                # Use strict H04 role/mount review, not the public joined
                # management report. Legacy/unsealed and stale approval deny.
                with d._profile_authority(root, scope, identity.generation, identity.provider) as authority:
                    verified_root, authority_binding, sealed, seal = d._profile_check_held(
                        authority, scope, identity.generation, check_seal=True)
                    if verified_root != root or authority_binding != identity.authority_binding:
                        _deny("canonical_binding_denied")
                    marker = _canonical_record(registry, store, root, scope, row,
                                               binding, authority_binding)
                    if _read(registry.path/f"management-{scope}.json", _MAX_BINDING) != marker:
                        _deny("canonical_binding_denied")
                    if not sealed:
                        _deny("bundle_unsealed")
                    elapsed = monotonic() - tick
                    if not math.isfinite(elapsed) or not 0 <= elapsed < FRESH_SECONDS:
                        _deny("inventory_stale")
                    result = Preview(action, snap.revision, identity.provider,
                                   "start_registered_generation" if action == "apply"
                                   else "recreate_registered_generation",
                                   identity, token, marker, resources, seal, tick)
                    # Only valid during this context. Reuse both transactions;
                    # no second approval writer acquisition or imported witness.
                    def revalidate(expected_row):
                        registry._require_active(db)
                        if not desired_db.in_transaction or not authority[4].in_transaction:
                            _deny("held_preview_required")
                        current = registry._row(db, scope)
                        if current != expected_row or observe.RegisteredIdentity.from_row(
                                registry, current) != replace(identity, lease=expected_row["lease"]):
                            _deny("registration_changed")
                        if store._check_paths()!=binding:
                            _deny("selection_revision_conflict")
                        fresh_history = store._history(desired_db, binding)
                        fresh, _, fresh_token = _token(store, desired_db, fresh_history)
                        if fresh_token != token or fresh_history != history or fresh != snap:
                            _deny("selection_revision_conflict")
                        current_marker = _canonical_record(registry, store, root, scope, current,
                                                           binding, authority_binding)
                        if (current_marker != marker or
                                _read(registry.path/f"management-{scope}.json", _MAX_BINDING) != marker):
                            _deny("canonical_binding_denied")
                        if d._profile_check_held(authority, scope, identity.generation,
                                                 check_seal=True) != (root, authority_binding, True, seal):
                            _deny("bundle_seal_changed")
                        elapsed = monotonic() - tick
                        if not math.isfinite(elapsed) or not 0 <= elapsed < FRESH_SECONDS:
                            _deny("inventory_stale")
                        return root, authority_binding

                    yielded = True
                    yield result, db, revalidate
    except PlanDenied:
        raise
    except observe._READ_FAILURES:
        if yielded:
            raise
        _deny("plan_prerequisite_denied")


def preview(registry_root: Path, selection_root: Path, *, scope: str,
            action: str, expected_revision: int, engine_factory=None,
            monotonic=time.monotonic) -> Preview:
    """Read-only public summary source; no retained operation or permit."""
    try:
        with _reviewed_preview(registry_root, selection_root, scope=scope, action=action,
                               expected_revision=expected_revision, engine_factory=engine_factory,
                               monotonic=monotonic) as (result, _, _):
            return result
    except PlanDenied:
        raise
    except observe._READ_FAILURES:
        _deny("plan_prerequisite_denied")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--scope", required=True)
    parser.add_argument("--expected-revision", type=int, required=True)
    parser.add_argument("action", choices=("apply", "restart", "rollback"))
    args = parser.parse_args(argv)
    try:
        result = preview(args.registry, args.selection, scope=args.scope,
                         action=args.action, expected_revision=args.expected_revision)
        print(json.dumps(result.summary()))
        return 0
    except PlanDenied as error:
        print(json.dumps({"status": "denied", "reason": str(error), "execution": "blocked"}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
