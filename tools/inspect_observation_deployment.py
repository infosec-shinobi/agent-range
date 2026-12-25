"""Explicit trusted terminal inspection; never run from the dashboard API."""
from datetime import datetime, timezone
import hashlib
import subprocess

from dashboard.backend.deployment_observation import (
    Deployment, DeploymentError, normalize, PROJECT_LABEL, SERVICE_LABEL,
    GENERATION_LABEL, ONEOFF_LABEL,
)
from dashboard.backend.observation_registry import RegistryError


def _capture(scope, previous, *, engine_factory, clock):
    reg = scope.registration
    bound = previous.engine if previous else None
    identities = previous.identities if previous else ()
    try:
        engine = engine_factory()
        identity = engine.identity
        # Persist only a digest; neither context name nor daemon ID is public.
        fingerprint = hashlib.sha256(
            (identity.context + "\0" + identity.server_id).encode("utf-8")
        ).hexdigest()
        if bound and bound != fingerprint:
            return Deployment(reg.generation, clock(), bound, "identity_conflict", (), identities)
        engine.check_identity()
        fmt = ", ".join(['{{json .ID}}'] + [
            '{{json (.Label "' + key + '")}}'
            for key in (PROJECT_LABEL, SERVICE_LABEL, GENERATION_LABEL, ONEOFF_LABEL)
        ] + ['{{json .State}}'])
        raw = engine._run("ps", "--all", "--no-trunc", "--filter",
                          "label=" + PROJECT_LABEL + "=" + reg.scope_id,
                          "--format", fmt, timeout=10)
        engine.check_identity()
        return normalize(raw, scope, fingerprint, previous, clock())
    except DeploymentError:
        return Deployment(reg.generation, clock(), bound, "identity_conflict", (), identities)
    except (OSError, ValueError, subprocess.SubprocessError):
        return Deployment(reg.generation, clock(), bound, "inspection_unavailable", (), identities)


def inspect(registry, scope_id, expected_generation, *, engine_factory=None, clock=None):
    if engine_factory is None:
        # Only imported in the trusted terminal operation.
        from dashboard.backend.free_lab_engine import Engine
        engine_factory = Engine
    clock = clock or (lambda: datetime.now(timezone.utc))
    scope = registry.get(scope_id)
    if scope is None or scope.registration.generation != expected_generation:
        raise RegistryError("generation_conflict")
    previous = registry.deployment(scope)
    # Start time bounds freshness: a slow query cannot appear newly captured.
    started = clock()
    record = _capture(scope, previous, engine_factory=engine_factory, clock=lambda: started)
    registry.publish_deployment(scope, record, previous)
    return {"scope_id": scope_id, "generation": expected_generation,
            "result": record.result, "observed_at": started.isoformat(),
            "states": dict(record.states)}
