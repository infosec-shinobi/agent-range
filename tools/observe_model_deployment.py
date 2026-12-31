"""H05b1: trusted read-only registered gateway inventory; never a lifecycle permit.

The caller independently selects the local registry and expected scope. No
desired configuration, approval, role secret, model call or arbitrary target.
Only the existing H04 registered project and daemon can be inspected.
"""
import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import time

from dashboard.backend.model_management_contract import offline_selection
from dashboard.backend.model_profile import ProfileError
from dashboard.backend.service_observation import FRESH_SECONDS
from tools import manage_model_deployment as d
from tools.manage_model_binding import _identity


_CONFLICTS = frozenset({
    "container_ownership_denied", "network_ownership_denied",
    "network_membership_denied", "runtime_boundary_denied",
    "runtime_mount_denied", "runtime_network_denied", "runtime_provider_denied",
})
_READ_FAILURES = (*d._IO, ProfileError, IndexError, OverflowError)


@dataclass(frozen=True, repr=False)
class RegisteredIdentity:
    """Private exact identity for later host-side joins; never portable evidence."""
    registry_root: tuple
    registry_db: tuple
    scope: str
    provider: str
    generation: str
    lease: str | None
    root: str
    authority_binding: str
    daemon: str
    project: str

    @staticmethod
    def registry_provenance(registry):
        def identity(path):
            item = _identity(path)
            return item["path"], item["device"], item["inode"]
        return identity(registry.path), identity(registry.db)

    @classmethod
    def from_row(cls, registry, row):
        return cls(*cls.registry_provenance(registry), row["scope"],
                   row["provider"], row["generation"], row["lease"], row["root"],
                   row["binding"], row["daemon"], row["project"])


@dataclass(frozen=True, repr=False)
class DeploymentSnapshot:
    """In-process capture only; no serialization/import or caller supplied sample."""
    expected_scope: str
    registration: str
    identity: RegisteredIdentity | None
    result: str
    checked_at: datetime
    captured_tick: float
    services: tuple[tuple[str, str, str], ...] = ()
    networks: tuple[str, ...] = ()
    container_ids: tuple[tuple[str, str], ...] = ()
    network_ids: tuple[tuple[str, str], ...] = ()
    registry_provenance: tuple | None = None

    def summary(self, *, monotonic=time.monotonic):
        """Same capture never becomes fresh again on reread or wall-clock rollback."""
        elapsed = monotonic() - self.captured_tick
        fresh = math.isfinite(elapsed) and 0 <= elapsed < FRESH_SECONDS
        observed = self.result == "observed" and fresh
        stored = {role: (state, health) for role, state, health in self.services} if observed else {}
        networks = set(self.networks) if observed else set()
        known = {role: {"deployment": stored.get(role, ("unknown", "unknown"))[0],
                        "container_health": stored.get(role, ("unknown", "unknown"))[1]}
                 for role in d.SERVICES}
        if observed:
            count = sum(state != "absent" for _, state, _ in self.services) + len(networks)
            coverage = ("empty" if count == 0 else "complete"
                        if count == len(d.SERVICES) + len(d.NETS) else "partial")
        else:
            coverage = "unknown"
        return {
            "schema_version": 1,
            "state_kind": "registered_deployment_inventory",
            "registration": self.registration,
            "gateway": self.identity.provider if self.identity else None,
            "lease": ("reserved" if self.identity.lease is not None else "unreserved")
                     if self.identity else "unknown",
            "inventory": {
                "result": "stale" if self.result == "observed" and not fresh else self.result,
                "freshness": ("fresh" if fresh else "stale") if self.result == "observed" else "unknown",
                "checked_at": self.checked_at.isoformat(),
                "source": "trusted_docker_inventory" if self.result == "observed" else None,
                "coverage": coverage,
                "services": known,
                "networks": {role: ("present" if role in networks else "absent") if observed else "unknown"
                             for role in d.NETS},
            },
            "runtime_qualification": "not_assessed",
            "control_effectiveness": "not_assessed",
        }


def _services(containers):
    """Closed state mapping; Docker HEALTHCHECK metadata is not a live probe."""
    result = []
    for role in d.SERVICES:
        if role not in containers:
            result.append((role, "absent", "unknown"))
            continue
        state = containers[role]["State"]
        running, status = state["Running"], state["Status"]
        if (type(running) is not bool or type(status) is not str
                or status not in {"running", "created", "exited", "dead", "paused",
                                  "restarting", "removing"}
                or (status == "running" and not running)
                or (status in {"created", "exited", "dead"} and running)):
            raise ValueError("invalid container state")
        deployment = ("running" if status == "running" else "stopped"
                      if status in {"created", "exited", "dead"} else "unknown")
        health = state.get("Health")
        if health is not None and type(health) is not dict:
            raise ValueError("invalid container health")
        condition = health.get("Status") if health is not None else None
        if condition is not None and (type(condition) is not str or
                condition not in {"healthy", "unhealthy", "starting", "none"}):
            raise ValueError("invalid container health")
        result.append((role, deployment, condition if deployment == "running" and
                       condition in {"healthy", "unhealthy", "starting"} else "unknown"))
    return tuple(result)


def _engine():
    # Import/create only after explicit read of a validated registered scope.
    from dashboard.backend.free_lab_engine import Engine
    return Engine()


def capture(registry_root: Path, *, scope: str, engine_factory=None,
            wall=lambda: datetime.now(timezone.utc), monotonic=time.monotonic):
    """Collect one scoped private observation under the existing registry lock.

    An unavailable/corrupt registry cannot imply no registration. A valid but
    unregistered scope never queries the daemon. No authority/desired store
    access is needed, including when role files were removed or approval revoked.
    """
    offline_selection(scope)  # validate independent scope, not a request body
    tick, checked = monotonic(), wall()

    provenance = None

    def record(registration, identity=None, result="unavailable", services=(), networks=(),
               container_ids=(), network_ids=()):
        return DeploymentSnapshot(scope, registration, identity, result, checked, tick,
                                  services, networks, container_ids, network_ids, provenance)

    try:
        d._posix()
        registry = d.Registry(registry_root)
        with registry.locked() as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            provenance = RegisteredIdentity.registry_provenance(registry)
            try:
                row = registry._row(db, scope)
            except d.DeploymentError as error:
                if str(error) == "scope_unregistered":
                    return record("unregistered", result="not_registered")
                raise
            identity = RegisteredIdentity.from_row(registry, row)
            try:
                engine = (engine_factory or _engine)()
                if d._daemon(engine) != identity.daemon:
                    return record("registered", identity, "conflict")
                containers, networks = d._inventory(engine, row)
                services = _services(containers)
                return record("registered", identity, "observed", services, tuple(sorted(networks)),
                              tuple(sorted((role, item["Id"]) for role, item in containers.items())),
                              tuple(sorted((role, item["Id"]) for role, item in networks.items())))
            except d.DeploymentError as error:
                return record("registered", identity, "conflict" if str(error) in _CONFLICTS else "unavailable")
            except _READ_FAILURES:
                return record("registered", identity)
    except _READ_FAILURES:
        return record("unavailable")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=Path.home()/".agent-range-model-deployments")
    parser.add_argument("--scope", required=True)
    args = parser.parse_args(argv)
    try:
        result = capture(args.registry, scope=args.scope).summary()
        print(json.dumps(result))
        # An empty, partial or unregistered observation is not a CLI failure;
        # it is distinct from inability to inspect or confirm ownership.
        return 0 if result["inventory"]["result"] in {"observed", "not_registered"} else 1
    except ValueError:
        print(json.dumps({"status": "denied", "reason": "invalid_observation_scope"}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
