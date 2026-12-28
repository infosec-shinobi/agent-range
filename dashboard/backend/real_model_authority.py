"""H04.4b1/b2: private shared durable real-route approval and reservation.

Requires an existing protected ApprovalStore database and explicit upgrade.
No dispatch, secret resolution, reconciliation or public endpoint.
"""
from dataclasses import dataclass, field
from pathlib import Path
import secrets
import re

from dashboard.backend.model_approval import (
    ApprovalError, ApprovalStore, MAX_TTL_SECONDS, _TRANSITIONS,
    _activate, _identity_policy, _issue, _policy, _schema_version, _transition, _TOKEN,
)
from dashboard.backend.model_provider import FixtureError, parse_request
from dashboard.backend.real_model_contract import (
    MICROUSD_PER_CENT, PlanResult, RealApprovalIntent, ReservationPlan, TrustedInputBound,
    _REASONS, _safe_plan, _validated_intent, plan_reservation,
)


_RESERVATION_ID = re.compile(r"[0-9a-f]{32}", re.ASCII)
_RESERVATION_REASONS = (_REASONS - {"reservation_planned"}) | {
    "reserved", "budget_denied", "authority_unavailable",
}


@dataclass(frozen=True)
class CommittedReservation:
    reservation_id: str = field(repr=False)
    plan: ReservationPlan = field(repr=False)


@dataclass(frozen=True)
class ReservationResult:
    reason: str
    reservation: CommittedReservation | None = field(default=None, repr=False)


def committed_reservation_evidence(result: ReservationResult) -> dict:
    """Separate fixed projection; private identifiers and digests never exported.

    Only project actual store results. Like plan evidence this is not independent
    proof of database state, nor evidence of provider dispatch or usage.
    """
    reason = (result.reason if type(result) is ReservationResult
              and type(result.reason) is str and result.reason in _RESERVATION_REASONS
              else "real_approval_denied")
    item = result.reservation if type(result) is ReservationResult else None
    if reason == "reserved" and not (type(item) is CommittedReservation
            and type(item.reservation_id) is str and _RESERVATION_ID.fullmatch(item.reservation_id)
            and _safe_plan(item.plan)):
        reason = "real_approval_denied"
    evidence = {"schema_version": 1, "event": "real_reservation_commit", "outcome": reason,
                "budget_state": "reserved" if reason == "reserved" else "not_confirmed",
                "dispatch_state": "not_executed", "qualification": "not_assessed"}
    if reason == "reserved":
        plan = item.plan
        evidence.update(scope_id=plan.scope_id, generation=plan.generation, route_id=plan.route_id,
                        reserved_requests=plan.requests, reserved_input_tokens=plan.input_tokens,
                        reserved_output_tokens=plan.output_tokens, reserved_cost_microusd=plan.cost_microusd)
    return evidence


class RealApprovalStore:
    """Use the SAME directory/active-generation namespace as synthetic authority."""

    def __init__(self, directory: Path):
        self._store = ApprovalStore(directory)

    def upgrade(self):
        """Explicit, atomic additive migration; does not activate any route."""
        with self._store._transaction() as db:
            if _schema_version(db) >= 2:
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

    def upgrade_reservations(self):
        """Explicit v2 -> v3 migration; never silently create or reset a ledger."""
        with self._store._transaction() as db:
            version = _schema_version(db)
            if version == 3:
                return
            if version != 2:
                raise ApprovalError("authority_unavailable")
            # v2 could observe plans but never reserve or dispatch anything.
            db.execute("""CREATE TABLE real_reservations (
                reservation_id TEXT NOT NULL PRIMARY KEY,
                scope TEXT NOT NULL, generation TEXT NOT NULL, route TEXT NOT NULL,
                binding TEXT NOT NULL, agent TEXT NOT NULL, request_sha256 TEXT NOT NULL,
                input_tokens INTEGER NOT NULL CHECK(input_tokens BETWEEN 1 AND 131072),
                output_tokens INTEGER NOT NULL CHECK(output_tokens BETWEEN 1 AND 32768),
                cost_microusd INTEGER NOT NULL CHECK(cost_microusd BETWEEN 0 AND 1000000000)
            ) STRICT""")
            db.execute("""CREATE INDEX real_reservations_route
                ON real_reservations(scope,generation,route)""")
            db.execute("UPDATE version SET schema_version=3")

    @staticmethod
    def _config(intent):
        if not _validated_intent(intent):
            raise ApprovalError("real_approval_denied")
        return intent.config

    @classmethod
    def _owned(cls, db, intent):
        config = cls._config(intent)
        if _schema_version(db) < 2:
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
            if _schema_version(db) < 2:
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
                return self._plan_owned(db, intent, raw, credential.group(1), request.route_id, bound)
        except ApprovalError:
            # The existing plan projection has no storage-specific result.
            return PlanResult("real_approval_denied")


    def _plan_owned(self, db, intent, raw, token, route_id, bound):
        config = self._owned(db, intent)
        agent, decision = _identity_policy(db, config, token, route_id)
        return plan_reservation(intent, raw, active_binding=intent.binding,
                                agent=agent, decision=decision, bound=bound)

    def reserve(self, intent: RealApprovalIntent, raw: bytes, *, authorization: str | None,
                bound: TrustedInputBound | None) -> ReservationResult:
        """Commit one conservative reservation; no dispatch or release path.

        Recompute the plan under the same write lock as the aggregate check
        and insertion. Never accept a precomputed plan or a caller-supplied ID.
        A successful return follows the SQLite commit, not merely insertion.
        """
        credential = _TOKEN.fullmatch(authorization) if type(authorization) is str and len(authorization) == 50 else None
        if credential is None:
            return ReservationResult("identity_or_scope_denied")
        try:
            request = parse_request(raw)
        except FixtureError:
            return ReservationResult("invalid_request")
        try:
            with self._store._transaction() as db:
                if _schema_version(db) != 3:
                    raise ApprovalError("authority_unavailable")
                planned = self._plan_owned(db, intent, raw, credential.group(1), request.route_id, bound)
                if planned.reason != "reservation_planned":
                    return ReservationResult(planned.reason)
                plan = planned.plan
                if not _safe_plan(plan):
                    raise ApprovalError("authority_unavailable")
                route = next(r for r in intent.config.routes if r.route_id == plan.route_id)
                limits = route.limits
                # Each immutable row represents exactly one reserved request.
                # No separate mutable counter to drift or reset. The route cap
                # is at most 1000 rows per approved generation.
                requests, tokens, cost, foreign = db.execute("""SELECT COUNT(*),
                    COALESCE(SUM(input_tokens+output_tokens),0),COALESCE(SUM(cost_microusd),0),
                    COALESCE(SUM(CASE WHEN binding<>? THEN 1 ELSE 0 END),0)
                    FROM real_reservations WHERE scope=? AND generation=? AND route=?""",
                    (plan.approval_binding, plan.scope_id, plan.generation, plan.route_id)).fetchone()
                if foreign or any(type(n) is not int or n < 0 for n in (requests,tokens,cost)):
                    raise ApprovalError("authority_unavailable")
                if (requests + 1 > limits.max_requests
                        or tokens + plan.total_tokens > limits.max_total_tokens
                        or cost + plan.cost_microusd > limits.max_cost_cents * MICROUSD_PER_CENT):
                    return ReservationResult("budget_denied")
                reservation_id = secrets.token_hex(16)
                db.execute("INSERT INTO real_reservations VALUES (?,?,?,?,?,?,?,?,?,?)",
                           (reservation_id, plan.scope_id, plan.generation, plan.route_id,
                            plan.approval_binding, plan.agent_id, plan.request_sha256,
                            plan.input_tokens, plan.output_tokens, plan.cost_microusd))
                committed = CommittedReservation(reservation_id, plan)
            return ReservationResult("reserved", committed)
        except ApprovalError as exc:
            reason = str(exc)
            return ReservationResult("authority_unavailable" if reason == "authority_unavailable"
                                     else "real_approval_denied")
