"""H04.4b1: private shared durable real-route approval and lifecycle.

Requires an existing protected ApprovalStore database and explicit upgrade.
No dispatch, secret resolution, budget reservation or public endpoint.
"""
from pathlib import Path

from dashboard.backend.model_approval import (
    ApprovalError, ApprovalStore, MAX_TTL_SECONDS, _TRANSITIONS,
    _activate, _identity_policy, _issue, _policy, _schema_version, _transition, _TOKEN,
)
from dashboard.backend.model_provider import FixtureError, parse_request
from dashboard.backend.real_model_contract import (
    PlanResult, RealApprovalIntent, TrustedInputBound, _validated_intent, plan_reservation,
)


class RealApprovalStore:
    """Use the SAME directory/active-generation namespace as synthetic authority."""

    def __init__(self, directory: Path):
        self._store = ApprovalStore(directory)

    def upgrade(self):
        """Explicit, atomic additive migration; does not activate any route."""
        with self._store._transaction() as db:
            if _schema_version(db) == 2:
                return
            # Verify required legacy tables/columns before updating version.
            for query in (
                "SELECT scope,generation,binding,active FROM approvals LIMIT 0",
                "SELECT scope,generation,agent,digest,expires,lifecycle FROM identities LIMIT 0",
                "SELECT scope,generation,agent,route,allowed FROM policies LIMIT 0",
                "SELECT scope,generation,route,requests,tokens FROM usage LIMIT 0",
            ):
                db.execute(query)
            db.execute("""CREATE TABLE real_approvals (
                scope TEXT NOT NULL, generation TEXT NOT NULL, binding TEXT NOT NULL,
                PRIMARY KEY(scope,generation))""")
            db.execute("UPDATE version SET schema_version=2")

    @staticmethod
    def _config(intent):
        if not _validated_intent(intent):
            raise ApprovalError("real_approval_denied")
        return intent.config

    @classmethod
    def _owned(cls, db, intent):
        config = cls._config(intent)
        if _schema_version(db) != 2:
            raise ApprovalError("authority_unavailable")
        row = db.execute("SELECT generation,binding FROM approvals WHERE scope=? AND active=1",
                         (config.scope_id,)).fetchall()
        marker = db.execute("SELECT binding FROM real_approvals WHERE scope=? AND generation=?",
                            (config.scope_id, config.generation)).fetchone()
        if row != [(config.generation, intent.binding)] or marker != (intent.binding,):
            raise ApprovalError("generation_denied")
        return config

    def approve(self, intent: RealApprovalIntent, *, previous: str | None = None):
        config = self._config(intent)
        with self._store._transaction() as db:
            if _schema_version(db) != 2:
                raise ApprovalError("authority_unavailable")
            _activate(db, config, intent.binding, previous)
            db.execute("INSERT INTO real_approvals VALUES (?,?,?)",
                       (config.scope_id, config.generation, intent.binding))

    def revoke(self, intent: RealApprovalIntent):
        with self._store._transaction() as db:
            config = self._owned(db, intent)
            db.execute("UPDATE approvals SET active=0 WHERE scope=? AND generation=?",
                       (config.scope_id, config.generation))

    def issue(self, intent: RealApprovalIntent, agent_id: str, *, ttl_seconds: int = MAX_TTL_SECONDS):
        with self._store._transaction() as db:
            config = self._owned(db, intent)
            if (type(ttl_seconds) is not int or not 1 <= ttl_seconds <= MAX_TTL_SECONDS
                    or not any(agent_id in route.agent_ids for route in config.routes)):
                raise ApprovalError("identity_denied")
            return _issue(db, config, agent_id, ttl_seconds)

    def transition(self, intent: RealApprovalIntent, agent_id: str, previous: str, state: str):
        if state not in _TRANSITIONS.get(previous, set()):
            raise ApprovalError("lifecycle_denied")
        with self._store._transaction() as db:
            config = self._owned(db, intent)
            _transition(db, config, agent_id, previous, state)

    def policy(self, intent: RealApprovalIntent, agent_id: str, route_id: str, allowed: bool):
        with self._store._transaction() as db:
            config = self._owned(db, intent)
            if (type(allowed) is not bool or not any(
                    route.route_id == route_id and agent_id in route.agent_ids for route in config.routes)):
                raise ApprovalError("route_denied")
            _policy(db, config, agent_id, route_id, allowed)

    def _plan(self, intent: RealApprovalIntent, raw: bytes, *, authorization: str | None,
              bound: TrustedInputBound | None) -> PlanResult:
        """Host-only observational planning. NOT a reservation or dispatch grant."""
        credential = _TOKEN.fullmatch(authorization) if type(authorization) is str and len(authorization) == 50 else None
        if credential is None:
            return PlanResult("identity_or_scope_denied")
        try:
            request = parse_request(raw)
        except FixtureError:
            return PlanResult("invalid_request")
        try:
            with self._store._transaction() as db:
                config = self._owned(db, intent)
                agent, decision = _identity_policy(db, config, credential.group(1), request.route_id)
                return plan_reservation(intent, raw, active_binding=intent.binding,
                                        agent=agent, decision=decision, bound=bound)
        except ApprovalError:
            # The existing plan projection has no storage-specific result.
            return PlanResult("real_approval_denied")
