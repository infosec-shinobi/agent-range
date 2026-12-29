"""H04.4b1/b2/b3: private durable real-route authority, reservation and reconciliation.

Requires an existing protected ApprovalStore database and explicit upgrade.
No dispatch, secret resolution or public endpoint.
"""
from dataclasses import dataclass, field
from pathlib import Path
import hashlib
import json
import secrets
import re

from dashboard.backend.model_approval import (
    ApprovalError, ApprovalStore, MAX_TTL_SECONDS, _TRANSITIONS,
    _activate, _identity_policy, _issue, _policy, _schema_version, _transition, _TOKEN,
)
from dashboard.backend.model_provider import FixtureError, parse_request
from dashboard.backend.real_model_contract import (
    MICROUSD_PER_CENT, PlanResult, RealApprovalIntent, ReservationPlan, TrustedInputBound,
    _REASONS, _cost, _safe_plan, _validated_intent, plan_reservation,
)


_RESERVATION_ID = re.compile(r"[0-9a-f]{32}", re.ASCII)
_RESERVATION_REASONS = (_REASONS - {"reservation_planned"}) | {
    "reserved", "budget_denied", "authority_unavailable", "usage_incident",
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


# Bounded incident observations: 1000 maximum reservations per generation/route,
# so even worst-case recorded costs fit an SQLite signed 64-bit aggregate.
_MAX_USAGE_TOKENS = 1_000_000_000
_MAX_USAGE_COST = 3_000_000_000_000_000


@dataclass(frozen=True)
class TrustedUsage:
    """Only a reviewed host adapter may construct this from validated usage.

    No assertion of provider authenticity or actual billing is made here.
    The reported charge is a conservative upper bound independently reviewed
    by that adapter; the store also calculates the approved tariff.
    """
    reservation_id: str = field(repr=False)
    approval_binding: str = field(repr=False)
    request_sha256: str = field(repr=False)
    meter_review_sha256: str = field(repr=False)
    pricing_review_sha256: str = field(repr=False)
    input_tokens: int
    output_tokens: int
    cost_microusd: int


@dataclass(frozen=True)
class ReconciliationResult:
    reason: str
    reservation: CommittedReservation | None = field(default=None, repr=False)
    charged_input_tokens: int = 0
    charged_output_tokens: int = 0
    charged_cost_microusd: int = 0


def _valid_reservation(item):
    return (type(item) is CommittedReservation and type(item.reservation_id) is str
            and _RESERVATION_ID.fullmatch(item.reservation_id) is not None and _safe_plan(item.plan))


def _matches_reservation(db, reservation):
    plan = reservation.plan
    row = db.execute("""SELECT scope,generation,route,binding,agent,request_sha256,
        input_tokens,output_tokens,cost_microusd FROM real_reservations WHERE reservation_id=?""",
        (reservation.reservation_id,)).fetchone()
    return row == (plan.scope_id,plan.generation,plan.route_id,plan.approval_binding,
                   plan.agent_id,plan.request_sha256,plan.input_tokens,plan.output_tokens,plan.cost_microusd)


def _scope_incident(db, scope):
    return db.execute("""SELECT 1 FROM real_reconciliations c
        JOIN real_reservations r USING(reservation_id)
        WHERE r.scope=? AND c.state='incident' LIMIT 1""",(scope,)).fetchone() is not None


def _valid_charges(values):
    return all(type(n) is int and 0 <= n <= cap for n, cap in
               zip(values, (_MAX_USAGE_TOKENS, _MAX_USAGE_TOKENS, _MAX_USAGE_COST), strict=True))


def reconciliation_evidence(result: ReconciliationResult) -> dict:
    """Sanitized local authority observation, never proof of provider billing."""
    allowed = {"usage_retained", "usage_reconciled", "usage_incident",
               "reconciliation_denied", "authority_unavailable"}
    reason = (result.reason if type(result) is ReconciliationResult
              and type(result.reason) is str and result.reason in allowed
              else "reconciliation_denied")
    positive = reason in {"usage_retained", "usage_reconciled", "usage_incident"}
    if positive and not (_valid_reservation(result.reservation) and _valid_charges(
            (result.charged_input_tokens, result.charged_output_tokens, result.charged_cost_microusd))):
        reason, positive = "reconciliation_denied", False
    if positive:
        plan = result.reservation.plan
        reserved = (plan.input_tokens, plan.output_tokens, plan.cost_microusd)
        charged = (result.charged_input_tokens, result.charged_output_tokens, result.charged_cost_microusd)
        if ((reason == "usage_retained" and charged != reserved)
                or (reason == "usage_reconciled" and (charged[0] == 0 or
                    any(a > b for a,b in zip(charged,reserved,strict=True))))
                or (reason == "usage_incident" and any(a < b for a,b in zip(charged,reserved,strict=True)))):
            reason, positive = "reconciliation_denied", False
    evidence = {"schema_version": 1, "event": "real_usage_reconciliation", "outcome": reason,
                "budget_state": {"usage_retained":"reserved", "usage_reconciled":"reconciled",
                                 "usage_incident":"incident"}.get(reason, "not_confirmed"),
                "dispatch_state": "not_assessed", "qualification": "not_assessed"}
    if positive:
        plan = result.reservation.plan
        evidence.update(scope_id=plan.scope_id, generation=plan.generation, route_id=plan.route_id,
                        charged_requests=1, charged_input_tokens=result.charged_input_tokens,
                        charged_output_tokens=result.charged_output_tokens,
                        charged_cost_microusd=result.charged_cost_microusd)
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
            if version >= 3:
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

    def upgrade_reconciliation(self):
        """Explicit v3 -> v4; old reservations remain fully charged."""
        with self._store._transaction() as db:
            version = _schema_version(db)
            if version >= 4:
                return
            if version != 3:
                raise ApprovalError("authority_unavailable")
            db.execute("""CREATE TABLE real_reconciliations (
                reservation_id TEXT NOT NULL PRIMARY KEY,
                state TEXT NOT NULL CHECK(state IN ('retained','settled','incident')),
                input_tokens INTEGER NOT NULL CHECK(input_tokens BETWEEN 0 AND 1000000000),
                output_tokens INTEGER NOT NULL CHECK(output_tokens BETWEEN 0 AND 1000000000),
                cost_microusd INTEGER NOT NULL CHECK(cost_microusd BETWEEN 0 AND 3000000000000000),
                receipt_digest TEXT,
                CHECK((state='retained' AND receipt_digest IS NULL)
                    OR (state='settled' AND receipt_digest IS NOT NULL)
                    OR state='incident')
            ) STRICT""")
            db.execute("UPDATE version SET schema_version=4")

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
        planned = plan_reservation(intent, raw, active_binding=intent.binding,
                                   agent=agent, decision=decision, bound=bound)
        if planned.reason == "reservation_planned":
            # Lazy import: the private protocol module depends on reservation
            # types in this module. Check only after identity/policy admission.
            from dashboard.backend.real_model_meter import validate_authority_bound, ProtocolError
            from dashboard.backend.real_model_deployment import _current_deployment, DeploymentError
            from dashboard.backend.real_model_vllm import private_candidate
            from dashboard.backend import real_model_cohere as cohere
            from dashboard.backend.real_model_commercial import _current_account, CommercialReviewError
            from dashboard.backend.real_model_protocol import prepare_request
            try:
                validate_authority_bound(intent, raw, route_id, bound)
                if private_candidate(intent, route_id):
                    _current_deployment(db, intent, route_id)
                if cohere.selected_profile(intent, route_id) == "cohere_account":
                    if _scope_incident(db, config.scope_id):
                        return PlanResult("real_approval_denied")
                    _current_account(db, intent, route_id, prepared=prepare_request(intent, raw),
                                     agent_id=planned.plan.agent_id, cost_microusd=planned.plan.cost_microusd)
            except (ProtocolError, DeploymentError, CommercialReviewError, cohere.CohereReviewError):
                return PlanResult("metering_denied")
        return planned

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
                version = _schema_version(db)
                if version < 3:
                    raise ApprovalError("authority_unavailable")
                planned = self._plan_owned(db, intent, raw, credential.group(1), request.route_id, bound)
                if planned.reason != "reservation_planned":
                    return ReservationResult(planned.reason)
                # Only the distinct account profile, explicit v10 migration,
                # current review and owner-provisioned immutable key marker can
                # debit a commercial reservation. List-price planning stays denied.
                from dashboard.backend import real_model_cohere as cohere
                from dashboard.backend.real_model_commercial import (
                    _current_account, _commercial_key, CommercialReviewError,
                )
                from dashboard.backend.real_model_protocol import prepare_request
                plan = planned.plan
                commercial = None
                if cohere.candidate(intent, request.route_id):
                    if version < 10 or cohere.selected_profile(intent, request.route_id) != "cohere_account":
                        return ReservationResult("real_approval_denied")
                    try:
                        account = _current_account(db,intent,request.route_id,
                            prepared=prepare_request(intent,raw),agent_id=plan.agent_id,
                            cost_microusd=plan.cost_microusd)
                        key = _commercial_key(db,account.binding)
                    except CommercialReviewError:
                        return ReservationResult("real_approval_denied")
                    if db.execute("SELECT 1 FROM real_commercial_reservation_reviews WHERE review_binding=?",
                                  (account.binding,)).fetchone():
                        return ReservationResult("budget_denied")
                    commercial = (account.binding,key.binding)
                result = self._commit_owned_reservation(db,intent,plan,version,commercial=commercial)
            return result
        except ApprovalError as exc:
            reason = str(exc)
            return ReservationResult("authority_unavailable" if reason == "authority_unavailable"
                                     else "real_approval_denied")


    @staticmethod
    def _commit_owned_reservation(db, intent, plan, version, *, commercial=None, general=None):
        """Shared atomic route caps, immutable debit and optional exact review link."""
        if commercial is not None and general is not None:
            raise ApprovalError("authority_unavailable")
        if not _safe_plan(plan):
            raise ApprovalError("authority_unavailable")
        route = next(r for r in intent.config.routes if r.route_id == plan.route_id)
        limits = route.limits
        # Each immutable row represents exactly one reserved request.
        # No separate mutable counter to drift or reset. The route cap
        # is at most 1000 rows per approved generation.
        if version >= 4:
            # An incident freezes real inference for this scope, even
            # after rotation. There is deliberately no clear API.
            if _scope_incident(db, plan.scope_id):
                return ReservationResult("usage_incident")
            requests, tokens, cost, foreign = db.execute("""SELECT COUNT(*),
                COALESCE(SUM(COALESCE(c.input_tokens,r.input_tokens)
                           +COALESCE(c.output_tokens,r.output_tokens)),0),
                COALESCE(SUM(COALESCE(c.cost_microusd,r.cost_microusd)),0),
                COALESCE(SUM(CASE WHEN r.binding<>? OR
                    (c.state='retained' AND (c.input_tokens<>r.input_tokens OR
                        c.output_tokens<>r.output_tokens OR c.cost_microusd<>r.cost_microusd))
                    OR (c.state='settled' AND (c.input_tokens>r.input_tokens OR
                        c.output_tokens>r.output_tokens OR c.cost_microusd>r.cost_microusd))
                    THEN 1 ELSE 0 END),0)
                FROM real_reservations r LEFT JOIN real_reconciliations c USING(reservation_id)
                WHERE r.scope=? AND r.generation=? AND r.route=?""",
                (plan.approval_binding, plan.scope_id, plan.generation, plan.route_id)).fetchone()
        else:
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
        if commercial is not None:
            db.execute("INSERT INTO real_commercial_reservation_reviews VALUES (?,?,?)",
                       (reservation_id,*commercial))
        if general is not None:
            db.execute("INSERT INTO real_general_egress_reservation_reviews VALUES (?,?,?)",
                       (reservation_id,*general))
        return ReservationResult("reserved", CommittedReservation(reservation_id, plan))

    def reserve_general(self, intent: RealApprovalIntent, raw: bytes, *, authorization: str | None,
                        review_binding: str, tokenizer_json: bytes, tokenizer_config: bytes) -> ReservationResult:
        """Explicit host-only v12 debit, never a network or credential grant.

        Recompute native fit from pinned local artifact bytes before the write
        transaction. Under the lock revalidate exact current review, admitted
        identity/policy, immutable key marker, conservative full-context budget
        and one-shot consent. No caller-supplied count, plan, or receipt.
        """
        from dashboard.backend import real_model_vllm as vllm, real_model_preflight as pf
        from dashboard.backend.real_model_egress import _current_egress, _general_key, EgressReviewError
        from dashboard.backend.real_model_protocol import prepare_request, ProtocolError
        credential = _TOKEN.fullmatch(authorization) if type(authorization) is str and len(authorization) == 50 else None
        if credential is None:
            return ReservationResult("identity_or_scope_denied")
        try:
            request = parse_request(raw)
        except FixtureError:
            return ReservationResult("invalid_request")
        try:
            prepared = prepare_request(intent,raw)
            if vllm.selected_profile(intent,request.route_id) != "vllm_general_preflight":
                return ReservationResult("real_approval_denied")
            result = pf.preflight(intent,raw,tokenizer_json=tokenizer_json,tokenizer_config=tokenizer_config)
            report = result.report
            if (result.outcome != "preflight_fit" or not pf._report_shape(report)
                    or (report.approval_binding,report.route_id,report.request_sha256,report.body_sha256,
                        report.max_output_tokens) != (intent.binding,request.route_id,prepared.request_sha256,
                                                       prepared.body_sha256,request.max_output_tokens)):
                return ReservationResult("metering_denied")
        except (ProtocolError,vllm.VllmReviewError):
            return ReservationResult("metering_denied")
        try:
            with self._store._transaction() as db:
                version = _schema_version(db)
                if version < 12:
                    raise ApprovalError("authority_unavailable")
                config = self._owned(db,intent)
                agent, decision = _identity_policy(db,config,credential.group(1),request.route_id)
                # Even with exact local fit, reserve the full reviewed hard
                # context and requested output until deployed behavior is
                # independently qualified; no optimistic local-token refund.
                bound = TrustedInputBound(intent.binding,request.route_id,prepared.request_sha256,
                                          vllm.GENERAL_METER_REVIEW,vllm.CONTEXT_TOKENS)
                planned = plan_reservation(intent,raw,active_binding=intent.binding,
                                           agent=agent,decision=decision,bound=bound)
                if planned.reason != "reservation_planned":
                    return ReservationResult(planned.reason)
                if _scope_incident(db,config.scope_id):
                    return ReservationResult("usage_incident")
                plan = planned.plan
                try:
                    consent = _current_egress(db,intent,request.route_id,prepared=prepared,
                                              agent_id=plan.agent_id,report=report)
                    if (type(review_binding) is not str or consent.binding != review_binding
                            or plan.output_tokens != consent.output_tokens or plan.cost_microusd != 0):
                        return ReservationResult("real_approval_denied")
                    key = _general_key(db,consent.binding)
                except EgressReviewError:
                    return ReservationResult("real_approval_denied")
                if db.execute("SELECT 1 FROM real_general_egress_reservation_reviews WHERE review_binding=?",
                              (consent.binding,)).fetchone():
                    return ReservationResult("budget_denied")
                result = self._commit_owned_reservation(db,intent,plan,version,
                                                       general=(consent.binding,key.binding))
            return result
        except ApprovalError as exc:
            return ReservationResult("authority_unavailable" if str(exc) == "authority_unavailable"
                                     else "real_approval_denied")


    def reconcile(self, intent: RealApprovalIntent, reservation: CommittedReservation,
                  *, usage: TrustedUsage | None = None) -> ReconciliationResult:
        """Trusted host only; never accept agent-reported usage or issue a dispatch grant.

        Exact historical reservations may reconcile after revoke/rotation.
        None means uncertainty (retain full worst-case). A later exact receipt
        may settle that hold. Conflicting valid receipts or overages create a
        durable real-scope incident; no request refund, retry, or clear path.
        """
        return self._reconcile(intent, reservation, usage=usage)

    def _reconcile(self, intent, reservation, *, usage=None, claim=None):
        """Joined executions may settle only with their ephemeral claim."""
        if not _valid_reservation(reservation) or not _validated_intent(intent):
            return ReconciliationResult("reconciliation_denied")
        plan = reservation.plan
        config = intent.config
        if (plan.scope_id, plan.generation, plan.approval_binding) != (
                config.scope_id, config.generation, intent.binding):
            return ReconciliationResult("reconciliation_denied")
        review = next((r for r in intent.reviews if r.route_id == plan.route_id), None)
        if review is None:
            return ReconciliationResult("reconciliation_denied")
        from dashboard.backend.real_model_meter import _reviewed_profile, ProtocolError
        try:
            profile = _reviewed_profile(intent, plan.route_id)
        except ProtocolError:
            return ReconciliationResult("reconciliation_denied")
        # The general v12 profile never accepts independent receipts or
        # generic retained-state updates: only the exact joined claim.
        if profile == "vllm_general_preflight" and claim is None:
            return ReconciliationResult("reconciliation_denied")
        if profile is not None and claim is None and usage is not None:
            return ReconciliationResult("reconciliation_denied")
        reserved = (plan.input_tokens, plan.output_tokens, plan.cost_microusd)
        if usage is not None:
            if (type(usage) is not TrustedUsage or
                    (usage.reservation_id, usage.approval_binding, usage.request_sha256,
                     usage.meter_review_sha256, usage.pricing_review_sha256) !=
                    (reservation.reservation_id, plan.approval_binding, plan.request_sha256,
                     review.meter_review_sha256, review.pricing_review_sha256)):
                return ReconciliationResult("reconciliation_denied")
            reported = (usage.input_tokens, usage.output_tokens, usage.cost_microusd)
            if any(type(n) is not int or n < 0 for n in reported) or usage.input_tokens == 0:
                return ReconciliationResult("reconciliation_denied")
            # Oversized but otherwise exact reports are incidents, never
            # converted to a small/negative charge or passed to SQLite.
            oversized = not _valid_charges(reported)
            bounded = tuple(min(n, cap) for n, cap in zip(reported,
                (_MAX_USAGE_TOKENS, _MAX_USAGE_TOKENS, _MAX_USAGE_COST), strict=True))
            charges = (bounded[0], bounded[1], max(bounded[2], _cost(review.pricing,*bounded[:2])))
            over = oversized or any(a > b for a,b in zip(charges,reserved,strict=True))
            receipt = (None if oversized else hashlib.sha256(
                b"agent-range-real-usage-v1\0" + json.dumps(reported,separators=(",",":")).encode("ascii")
            ).hexdigest())
        try:
            with self._store._transaction() as db:
                version = _schema_version(db)
                if version < 4:
                    raise ApprovalError("authority_unavailable")
                joined = (db.execute("SELECT claim_sha256,state FROM real_dispatch_attempts WHERE reservation_id=?",
                                     (reservation.reservation_id,)).fetchone() if version >= 7 else None)
                if joined is not None:
                    if (type(claim) is not str or joined[1] not in ("claimed","sent")
                            or (usage is not None and joined[1]!="sent")):
                        return ReconciliationResult("reconciliation_denied")
                    if profile == "vllm_general_preflight":
                        from dashboard.backend.real_model_egress import (
                            _historical_general_reservation_review, _general_claim_digest, EgressReviewError,
                        )
                        try:
                            general = _historical_general_reservation_review(db,reservation)
                            claim_digest = _general_claim_digest(claim,reservation,general)
                        except EgressReviewError:
                            return ReconciliationResult("reconciliation_denied")
                        dispatch = db.execute("""SELECT destination_binding,body_sha256
                            FROM real_dispatch_attempts WHERE reservation_id=?""",
                            (reservation.reservation_id,)).fetchone()
                        peer = db.execute("SELECT binding FROM real_peer_attempts WHERE reservation_id=?",
                                          (reservation.reservation_id,)).fetchone()
                        credential = db.execute("SELECT state FROM real_credential_claims WHERE reservation_id=?",
                                                (reservation.reservation_id,)).fetchone()
                        if (dispatch != (general.review.destination_binding,general.review.body_sha256)
                                or peer != (general.review.destination_binding,)
                                or credential not in (("resolved",),("unavailable",))
                                or (usage is not None and (credential != ("resolved",)
                                    or (not over and usage.input_tokens != general.review.input_tokens)))):
                            return ReconciliationResult("reconciliation_denied")
                    else:
                        claim_digest = hashlib.sha256(claim.encode("utf-8")).hexdigest()
                    if claim_digest != joined[0]:
                        return ReconciliationResult("reconciliation_denied")
                elif claim is not None:
                    return ReconciliationResult("reconciliation_denied")
                if profile == "vllm_private" and claim is not None:
                    if version < 8:
                        return ReconciliationResult("reconciliation_denied")
                    historical = db.execute("""SELECT binding FROM real_private_deployments
                        WHERE scope=? AND generation=? AND route=?""",
                        (plan.scope_id,plan.generation,plan.route_id)).fetchone()
                    linked = db.execute("SELECT deployment_binding FROM real_private_dispatch_reviews WHERE reservation_id=?",
                                        (reservation.reservation_id,)).fetchone()
                    # Historical review survives expiry and revocation.
                    # Only its exact joined claim may settle already sent work.
                    if historical is None or linked != historical:
                        return ReconciliationResult("reconciliation_denied")
                if profile == "cohere_account":
                    from dashboard.backend.real_model_commercial import _historical_reservation_review, CommercialReviewError
                    try:
                        commercial = _historical_reservation_review(db,reservation)
                    except CommercialReviewError:
                        return ReconciliationResult("reconciliation_denied")
                    if joined is not None:
                        dispatch = db.execute("""SELECT destination_binding,body_sha256
                            FROM real_dispatch_attempts WHERE reservation_id=?""",
                            (reservation.reservation_id,)).fetchone()
                        peer = db.execute("SELECT binding FROM real_peer_attempts WHERE reservation_id=?",
                                          (reservation.reservation_id,)).fetchone()
                        credential = db.execute("SELECT state FROM real_credential_claims WHERE reservation_id=?",
                                                (reservation.reservation_id,)).fetchone()
                        if (dispatch != (commercial.account.destination_binding,commercial.account.body_sha256)
                                or peer != (commercial.account.destination_binding,)
                                or credential not in (("resolved",),("unavailable",))
                                or (usage is not None and credential != ("resolved",))):
                            return ReconciliationResult("reconciliation_denied")
                marker = db.execute("SELECT binding FROM real_approvals WHERE scope=? AND generation=?",
                                    (plan.scope_id,plan.generation)).fetchone()
                approval = db.execute("SELECT binding FROM approvals WHERE scope=? AND generation=?",
                                      (plan.scope_id,plan.generation)).fetchone()
                if marker != (plan.approval_binding,) or approval != marker or not _matches_reservation(db,reservation):
                    return ReconciliationResult("reconciliation_denied")
                existing = db.execute("""SELECT state,input_tokens,output_tokens,cost_microusd,receipt_digest
                    FROM real_reconciliations WHERE reservation_id=?""",
                    (reservation.reservation_id,)).fetchone()
                prior = existing[1:4] if existing else reserved
                if existing and (not _valid_charges(prior)
                    or (existing[0]=="retained" and prior != reserved)
                    or (existing[0]=="settled" and any(a>b for a,b in zip(prior,reserved,strict=True)))):
                    raise ApprovalError("authority_unavailable")
                if existing and existing[0]=="incident":
                    # A confirmed incident never clears; preserve larger
                    # observations from a later exact receipt as applicable.
                    state = "incident"
                    final = tuple(max(a,b) for a,b in zip(prior,charges if usage else reserved,strict=True))
                    digest = existing[4]
                elif usage is None:
                    if existing and existing[0]=="settled":
                        return ReconciliationResult("usage_reconciled",reservation,*prior)
                    state, final, digest = "retained", reserved, None
                elif over or (existing and existing[0]=="settled" and existing[4]!=receipt):
                    state = "incident"
                    final = tuple(max(a,b,c) for a,b,c in zip(reserved,prior,charges,strict=True))
                    digest = receipt
                else:
                    state, final, digest = "settled", charges, receipt
                db.execute("""INSERT INTO real_reconciliations VALUES (?,?,?,?,?,?)
                    ON CONFLICT(reservation_id) DO UPDATE SET state=excluded.state,
                    input_tokens=excluded.input_tokens,output_tokens=excluded.output_tokens,
                    cost_microusd=excluded.cost_microusd,receipt_digest=excluded.receipt_digest""",
                    (reservation.reservation_id,state,*final,digest))
                if joined is not None:
                    db.execute("UPDATE real_dispatch_attempts SET state='complete' WHERE reservation_id=?",
                               (reservation.reservation_id,))
            return ReconciliationResult({"retained":"usage_retained","settled":"usage_reconciled",
                                         "incident":"usage_incident"}[state],reservation,*final)
        except ApprovalError:
            return ReconciliationResult("authority_unavailable")
