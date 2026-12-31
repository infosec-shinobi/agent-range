"""H05b2: read-only joined desired, registered and independently observed state.

Trusted host selects the two existing stores and scope. No prior summary,
arbitrary generation, Docker mutation, approval mutation or lifecycle permit.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import time

from dashboard.backend.model_approval import ApprovalError
from dashboard.backend.model_management_contract import offline_selection
from dashboard.backend.model_management_store import OwnerSelectionStore
from dashboard.backend.model_profile import ProfileError, _read
from tools import manage_model_deployment as d
from tools import observe_model_deployment as observe
from tools.manage_model_binding import _canonical_record, _disjoint, _identity, _MAX_BINDING


_FAILURES = observe._READ_FAILURES


def _desired_snapshot(store, db, history):
    snap = history[-1]
    binding = db.execute("SELECT binding FROM owner_state WHERE id=1").fetchone()[0]
    # Selection root binding survives intentional edits, not alternate stores.
    token = (_identity(store._root), binding, snap.revision)
    return snap, binding, token


def _before(store):
    try:
        with store._transaction() as (db, history):
            return _desired_snapshot(store, db, history)
    except _FAILURES:
        return None


def _desired(snap=None, *, state="unavailable"):
    return {"state": state, "revision": snap.revision if snap else None,
            "gateway": snap.desired.gateway if snap else None,
            "upstream": snap.desired.upstream if snap else None,
            "opt_in": snap.desired.opt_in if snap else None}


def _candidate(registry, store, row, binding):
    """Review canonical association independently of desired provider/consent.

    No approval claim if the exact role bytes cannot be verified. The
    canonical record is checked under the authority transaction before
    reading role bytes; missing/replaced authorities never become canonical.
    """
    canonical, approval, integrity = "unavailable", "unknown", "unknown"
    root, scope, generation, provider = (Path(row["root"]), row["scope"],
                                         row["generation"], row["provider"])
    try:
        _disjoint(registry.path, store._root, root)
        with d._profile_authority(root, scope, generation, provider) as (
                checked_root, authority_binding, profile, authority, db, alias):
            if checked_root != root or authority_binding != row["binding"]:
                return "conflict", approval, integrity
            expected = _canonical_record(registry, store, root, scope, row,
                                         binding, authority_binding)
            marker = registry.path / f"management-{scope}.json"
            try:
                existing = _read(marker, _MAX_BINDING)
            except FileNotFoundError:
                return "not_enrolled", approval, integrity
            if existing != expected:
                return "conflict", approval, integrity
            canonical = "verified"
            try:
                config, sealed = profile._load_for_review(db, scope, generation, authority_binding)
            except ProfileError as error:
                integrity = "invalid" if str(error) == "profile_seal_denied" else "unknown"
                return canonical, approval, integrity
            integrity = "verified" if sealed else "unsealed"
            if not alias.fullmatch(config.routes[0].model):
                return canonical, approval, integrity
            try:
                authority._owned(db, config)
                approval = "current"
            except ApprovalError as error:
                # Exact config no longer approved (revoked, stale or mismatch).
                if str(error) == "generation_denied":
                    approval = "not_current"
            return canonical, approval, integrity
    except _FAILURES:
        return "unavailable", "unknown", "unknown"


def view(registry_root: Path, selection_root: Path, *, scope: str,
         engine_factory=None, monotonic=time.monotonic):
    """Collect internally, then compare exact current private provenance.

    Docker calls occur only during the independent capture, before the joined
    desired/approval transactions. The subsequent registry lock, desired
    transaction and authority lock follow H05a order. Never import a sample.
    """
    offline_selection(scope)
    store = None
    before = None
    try:
        d._posix()
        store = OwnerSelectionStore(selection_root, expected_scope=scope)
        before = _before(store)
    except _FAILURES:
        pass

    snapshot = observe.capture(registry_root, scope=scope, engine_factory=engine_factory,
                               monotonic=monotonic)
    registered = {"state": "unavailable", "gateway": None, "lease": "unknown"}
    canonical, approval, integrity = "unavailable", "unknown", "unknown"
    desired = _desired()
    revision = "unknown"
    provenance = "unavailable"
    relation = "unknown"

    def read_desired(registry=None, row=None):
        nonlocal desired, revision, canonical, approval, integrity, relation
        desired, revision = _desired(), "unknown"
        canonical, approval, integrity, relation = "unavailable", "unknown", "unknown", "unknown"
        if store is None:
            return
        try:
            with store._transaction() as (db, history):
                snap, binding, token = _desired_snapshot(store, db, history)
                revision = ("unchanged" if before[2] == token else "changed") if before else "unknown"
                if row is not None:
                    canonical, approval, integrity = _candidate(registry, store, row, binding)
                elif registered["state"] == "unregistered":
                    canonical = "not_registered"
                # An alternate or unavailable canonical association is not an
                # authorized joined desired state. Local intent is useful but
                # clearly unbound; a known conflict hides its details.
                if canonical == "conflict":
                    desired = _desired(state="conflict")
                    return
                desired = _desired(snap, state="canonical" if canonical == "verified" else "local_only")
                if canonical == "verified":
                    relation = ("disabled" if snap.desired.gateway == "none" else
                                "provider_match" if snap.desired.gateway == row["provider"] else
                                "provider_mismatch")
                elif canonical == "not_registered":
                    relation = "not_registered"
        except _FAILURES:
            desired = _desired()
            canonical, approval, integrity, relation = "unavailable", "unknown", "unknown", "unknown"
            revision = "unknown"

    try:
        d._posix()
        registry = d.Registry(registry_root)
        with registry.locked() as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            reg_provenance = observe.RegisteredIdentity.registry_provenance(registry)
            try:
                row = registry._row(db, scope)
            except d.DeploymentError as error:
                if str(error) != "scope_unregistered":
                    raise
                row = None
            if row is None:
                registered = {"state": "unregistered", "gateway": None, "lease": "unknown"}
                exact = snapshot.registration == "unregistered" and snapshot.identity is None
            else:
                current = observe.RegisteredIdentity.from_row(registry, row)
                registered = {"state": "registered", "gateway": current.provider,
                              "lease": "reserved" if current.lease is not None else "unreserved"}
                exact = snapshot.registration == "registered" and snapshot.identity == current
            if snapshot.registration != "unavailable":
                provenance = ("matched" if exact and snapshot.expected_scope == scope and
                              snapshot.registry_provenance == reg_provenance else "changed")
            read_desired(registry, row)
    except _FAILURES:
        # Do not infer absence or retain possibly mismatched runtime state.
        registered = {"state": "unavailable", "gateway": None, "lease": "unknown"}
        provenance = "unavailable"
        read_desired()

    if provenance != "matched":
        # Exact new row and old capture are never combined. Keep capture time
        # as context only, with all role/health/network values unknown.
        snapshot = replace(snapshot, result="conflict" if provenance == "changed" else "unavailable",
                           services=(), networks=(), container_ids=(), network_ids=())
    inventory = snapshot.summary(monotonic=monotonic)["inventory"]

    drift = []
    if revision == "changed":
        drift.append("desired_changed_during_capture")
    if provenance == "changed":
        drift.append("registration_changed_during_capture")
    if canonical == "conflict":
        drift.append("canonical_binding_conflict")
    if relation == "provider_mismatch":
        drift.append("desired_provider_mismatch")
    if approval == "not_current":
        drift.append("registered_approval_not_current")
    if integrity == "unsealed":
        drift.append("registered_bundle_unsealed")
    elif integrity == "invalid":
        drift.append("registered_bundle_invalid")
    if inventory["result"] == "observed":
        if inventory["coverage"] == "partial":
            drift.append("inventory_partial")
        if relation == "disabled" and inventory["coverage"] in {"partial", "complete"}:
            drift.append("disabled_intent_resources_present")
        if relation in {"provider_match", "provider_mismatch"} and inventory["coverage"] == "empty":
            drift.append("enabled_intent_inventory_empty")
    elif inventory["result"] != "not_registered":
        drift.append("inventory_" + inventory["result"])

    return {
        "schema_version": 1,
        "state_kind": "model_gateway_management_state",
        "desired": desired,
        "registered": registered,
        "canonical_binding": canonical,
        "registered_approval": approval,
        "bundle_integrity": integrity,
        "intent_relation": relation,
        "desired_revision_check": revision,
        # H04 registration/lease is not durable H05 apply history. Do not
        # invent applied intent or revision or label provider match in sync.
        "applied": {"state": "not_recorded", "revision": None},
        "observed": inventory | {"provenance": provenance},
        "drift": drift,
        "managed_apply": "blocked_lifecycle",
        "runtime_qualification": "not_assessed",
        "control_effectiveness": "not_assessed",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=Path.home()/".agent-range-model-deployments")
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--scope", required=True)
    args = parser.parse_args(argv)
    try:
        result = view(args.registry, args.selection, scope=args.scope)
        print(json.dumps(result))
        # Read-only reporting of conflicts is a valid result, but these
        # conditions are not a successful canonical/observed join.
        return 0 if (result["desired"]["state"] in {"canonical", "local_only"}
                     and result["canonical_binding"] in {"verified", "not_registered"}
                     and result["observed"]["result"] in {"observed", "not_registered"}) else 1
    except ValueError:
        print(json.dumps({"status": "denied", "reason": "invalid_management_scope"}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
