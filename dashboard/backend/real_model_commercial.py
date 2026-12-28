"""H04.4d2b2b3b1: explicit host-only commercial account review authority.

The owner independently verifies the real account/model, key scope, all
billing dimensions, maximum liability and permission to disclose the exact
synthetic canary. This store binds that review; it does not attest vendor
identity, verify an invoice, provision a credential, reserve or dispatch.
"""
from dataclasses import asdict, dataclass, field
import hashlib
import json
import re
import time

from dashboard.backend import real_model_cohere as cohere
from dashboard.backend.model_approval import ApprovalError, _schema_version
from dashboard.backend.model_provider import parse_request
from dashboard.backend.real_model_authority import _scope_incident
from dashboard.backend.real_model_contract import MICROUSD_PER_CENT, _cost, _validated_intent
from dashboard.backend.real_model_destination import DestinationReview, _peer, _tls_context
from dashboard.backend.real_model_protocol import prepare_request

MAX_REVIEW_SECONDS = 3600
_DIGEST = re.compile(r"[0-9a-f]{64}", re.ASCII)


class CommercialReviewError(ValueError):
    """Fixed sanitized diagnostic."""


@dataclass(frozen=True)
class CommercialAccountReview:
    """Explicit private owner consent, not accepted from agents or providers.

    Digests reference independently reviewed private evidence, never raw
    account identifiers, secret bytes, invoices, or provider responses.
    The exact approval binding includes credential reference and upper tariff.
    """
    approval_binding: str = field(repr=False)
    route_id: str = field(repr=False)
    agent_id: str = field(repr=False)
    destination_binding: str = field(repr=False)
    leaf_der_sha256: str = field(repr=False)
    request_sha256: str = field(repr=False)
    body_sha256: str = field(repr=False)
    account_review_sha256: str = field(repr=False)
    key_scope_review_sha256: str = field(repr=False)
    tariff_review_sha256: str = field(repr=False)
    model_review_sha256: str = field(repr=False)
    destination_review_sha256: str = field(repr=False)
    consent_review_sha256: str = field(repr=False)
    cost_ceiling_microusd: int = field(repr=False)
    reviewed_at: int
    expires_at: int
    all_charges_bounded: bool
    account_limit_reviewed: bool
    allow_synthetic_data_egress: bool
    allow_one_paid_canary: bool

    @property
    def binding(self):
        raw = json.dumps(asdict(self), sort_keys=True, separators=(",", ":"),
                         ensure_ascii=True).encode("ascii")
        return hashlib.sha256(b"agent-range-commercial-account-review-v1\0" + raw).hexdigest()


@dataclass(frozen=True)
class _AccountBinding:
    binding: str = field(repr=False)
    approval_binding: str = field(repr=False)
    destination_binding: str = field(repr=False)
    leaf_der_sha256: str = field(repr=False)
    agent_id: str = field(repr=False)
    request_sha256: str = field(repr=False)
    body_sha256: str = field(repr=False)
    cost_ceiling_microusd: int = field(repr=False)
    reviewed_at: int
    expires_at: int
    consent_digest: str = field(repr=False)
    active: int


def _digest(value):
    return type(value) is str and _DIGEST.fullmatch(value) is not None and value != "0" * 64


def _now():
    return int(time.time())


def _fresh(reviewed, expires):
    now = _now()
    return (type(reviewed) is int and type(expires) is int
            and 0 < reviewed <= now < expires <= reviewed + MAX_REVIEW_SECONDS)


def _validate(intent, destination, raw, review, ca_pem):
    if (not _validated_intent(intent) or type(review) is not CommercialAccountReview
            or type(review.route_id) is not str or type(destination) is not DestinationReview):
        raise CommercialReviewError("commercial_review_denied")
    try:
        if cohere.selected_profile(intent, review.route_id) != "cohere_account":
            raise CommercialReviewError("commercial_review_denied")
        prepared = prepare_request(intent, raw)
        request = parse_request(raw)
        peer = _peer(intent, destination)
        _tls_context(peer, destination, ca_pem)
    except ValueError:
        raise CommercialReviewError("commercial_review_denied") from None
    route = next(r for r in intent.config.routes if r.route_id == review.route_id)
    tariff = next(r.pricing for r in intent.reviews if r.route_id == review.route_id)
    if (review.approval_binding != intent.binding
            or review.route_id != prepared.route_id or review.route_id != destination.route_id
            or type(review.agent_id) is not str or route.agent_ids != (review.agent_id,)
            or review.destination_binding != destination.binding
            or peer.scheme != "https" or peer.host != "api.cohere.ai" or peer.port != 443
            or peer.path != "/v2/chat"
            or review.request_sha256 != prepared.request_sha256 or review.body_sha256 != prepared.body_sha256
            or not all(_digest(v) for v in (
                review.approval_binding, review.destination_binding, review.leaf_der_sha256,
                review.request_sha256, review.body_sha256, review.account_review_sha256,
                review.key_scope_review_sha256, review.tariff_review_sha256, review.model_review_sha256,
                review.destination_review_sha256, review.consent_review_sha256))
            or not all(v is True for v in (review.all_charges_bounded, review.account_limit_reviewed,
                                            review.allow_synthetic_data_egress, review.allow_one_paid_canary))
            or type(review.cost_ceiling_microusd) is not int
            or not _cost(tariff, cohere.CONTEXT_TOKENS, request.max_output_tokens)
                   <= review.cost_ceiling_microusd <= min(cohere.MAX_ACCOUNT_COST_MICROUSD,
                                                          route.limits.max_cost_cents * MICROUSD_PER_CENT)
            or not _fresh(review.reviewed_at, review.expires_at)):
        raise CommercialReviewError("commercial_review_denied")


_COLUMNS = """binding,approval_binding,destination_binding,leaf_der_sha256,agent,
              request_sha256,body_sha256,cost_ceiling_microusd,reviewed_at,expires_at,consent_digest,active"""


def _row(db, key):
    row = db.execute(f"SELECT {_COLUMNS} FROM real_commercial_reviews WHERE scope=? AND generation=? AND route=?",
                     key).fetchone()
    return _AccountBinding(*row) if row is not None else None


def _current_account(db, intent, route_id, *, prepared=None, agent_id=None, cost_microusd=None):
    """Read exact fresh owner review inside the shared write transaction.

    Caller checks current approval, policy and identity. When supplied, the
    exact prepared bytes, admitted agent and calculated upper cost must match.
    Read-only: no transfer of credential, dispatch, or reservation authority.
    """
    if _schema_version(db) < 9 or cohere.selected_profile(intent, route_id) != "cohere_account":
        raise CommercialReviewError("commercial_review_denied")
    key = (intent.config.scope_id, intent.config.generation, route_id)
    row = _row(db, key)
    route = next(r for r in intent.config.routes if r.route_id == route_id)
    if (row is None or row.active != 1 or row.approval_binding != intent.binding
            or route.agent_ids != (row.agent_id,) or not _fresh(row.reviewed_at, row.expires_at)
            or not all(_digest(v) for v in (
                row.binding, row.approval_binding, row.destination_binding, row.leaf_der_sha256,
                row.request_sha256, row.body_sha256, row.consent_digest))
            or type(row.cost_ceiling_microusd) is not int
            or not 1 <= row.cost_ceiling_microusd <= min(cohere.MAX_ACCOUNT_COST_MICROUSD,
                                                       route.limits.max_cost_cents * MICROUSD_PER_CENT)
            or db.execute("SELECT binding FROM real_destinations WHERE scope=? AND generation=? AND route=?",
                          key).fetchone() != (row.destination_binding,)
            or (prepared is not None and (prepared.approval_binding != row.approval_binding
                or prepared.route_id != route_id or prepared.request_sha256 != row.request_sha256
                or prepared.body_sha256 != row.body_sha256))
            or (agent_id is not None and agent_id != row.agent_id)
            or (cost_microusd is not None and (type(cost_microusd) is not int
                or not 1 <= cost_microusd <= row.cost_ceiling_microusd))):
        raise CommercialReviewError("commercial_review_denied")
    return row


@dataclass(frozen=True)
class _CommercialKeyBinding:
    binding: str = field(repr=False)
    root_digest: str = field(repr=False)
    slot_digest: str = field(repr=False)


@dataclass(frozen=True)
class _CommercialExecutionReview:
    account: _AccountBinding = field(repr=False)
    key: _CommercialKeyBinding = field(repr=False)


def _key_binding(review_binding, root_digest, slot_digest):
    raw = json.dumps((review_binding, root_digest, slot_digest), separators=(",", ":")).encode("ascii")
    return hashlib.sha256(b"agent-range-commercial-key-binding-v1\0" + raw).hexdigest()


def _commercial_key(db, review_binding):
    if _schema_version(db) < 10 or not _digest(review_binding):
        raise CommercialReviewError("commercial_review_denied")
    row = db.execute("SELECT binding,root_digest,slot_digest FROM real_commercial_keys WHERE review_binding=?",
                     (review_binding,)).fetchone()
    if (row is None or not all(_digest(v) for v in row)
            or row[0] != _key_binding(review_binding, row[1], row[2])):
        raise CommercialReviewError("commercial_review_denied")
    return _CommercialKeyBinding(*row)


def _reservation_review(db, intent, item, prepared, destination):
    plan = item.plan
    account = _current_account(db, intent, plan.route_id, prepared=prepared,
                               agent_id=plan.agent_id, cost_microusd=plan.cost_microusd)
    key = _commercial_key(db, account.binding)
    if (destination.binding != account.destination_binding
            or db.execute("""SELECT review_binding,key_binding FROM real_commercial_reservation_reviews
                             WHERE reservation_id=?""", (item.reservation_id,)).fetchone()
                              != (account.binding,key.binding)):
        raise CommercialReviewError("commercial_review_denied")
    return _CommercialExecutionReview(account,key)


def _historical_reservation_review(db, item):
    """Verify the immutable review/key link without requiring current consent.

    Revoke/expire/rotate prevents new effects, not settlement of the exact
    already-claimed attempt. No key file or credential is read here.
    """
    if _schema_version(db) < 10:
        raise CommercialReviewError("commercial_review_denied")
    plan = item.plan
    account = _row(db,(plan.scope_id,plan.generation,plan.route_id))
    if (account is None or account.approval_binding != plan.approval_binding
            or account.agent_id != plan.agent_id or account.request_sha256 != plan.request_sha256
            or not all(_digest(v) for v in (account.binding, account.destination_binding,
                                             account.body_sha256, account.leaf_der_sha256))
            or type(account.cost_ceiling_microusd) is not int
            or not 1 <= plan.cost_microusd <= account.cost_ceiling_microusd):
        raise CommercialReviewError("commercial_review_denied")
    key = _commercial_key(db, account.binding)
    if db.execute("""SELECT review_binding,key_binding FROM real_commercial_reservation_reviews
                      WHERE reservation_id=?""",(item.reservation_id,)).fetchone() != (account.binding,key.binding):
        raise CommercialReviewError("commercial_review_denied")
    return _CommercialExecutionReview(account,key)


@dataclass(frozen=True)
class CommercialReviewObservation:
    outcome: str


def commercial_review_evidence(observation):
    outcome = (observation.outcome if type(observation) is CommercialReviewObservation
               and type(observation.outcome) is str and observation.outcome in
               ("review_active", "review_not_confirmed", "authority_unavailable") else "review_not_confirmed")
    return {"schema_version": 1, "event": "commercial_account_review",
            "outcome": outcome, "budget_state": "not_assessed",
            "dispatch_state": "not_assessed", "qualification": "not_assessed"}


class CommercialAccountStore:
    """Explicit v9 immutable one-canary consent and destination registration."""

    def __init__(self, authority):
        self._authority = authority

    def upgrade(self):
        with self._authority._store._transaction() as db:
            version = _schema_version(db)
            if version >= 9:
                return
            if version != 8:
                raise ApprovalError("authority_unavailable")
            db.execute("""CREATE TABLE real_commercial_reviews (
                scope TEXT NOT NULL,generation TEXT NOT NULL,route TEXT NOT NULL,
                binding TEXT NOT NULL,approval_binding TEXT NOT NULL,destination_binding TEXT NOT NULL,
                leaf_der_sha256 TEXT NOT NULL,agent TEXT NOT NULL,request_sha256 TEXT NOT NULL,
                body_sha256 TEXT NOT NULL,cost_ceiling_microusd INTEGER NOT NULL
                    CHECK(cost_ceiling_microusd BETWEEN 1 AND 1000000),
                reviewed_at INTEGER NOT NULL,expires_at INTEGER NOT NULL,
                consent_digest TEXT NOT NULL UNIQUE,active INTEGER NOT NULL CHECK(active IN (0,1)),
                CHECK(reviewed_at>0 AND expires_at>reviewed_at AND expires_at-reviewed_at<=3600),
                PRIMARY KEY(scope,generation,route)) STRICT""")
            db.execute("UPDATE version SET schema_version=9")

    def upgrade_execution(self):
        """Explicit v9 -> v10 joined eligibility; no key, debit or attempt created."""
        with self._authority._store._transaction() as db:
            version = _schema_version(db)
            if version == 10:
                return
            if version != 9:
                raise ApprovalError("authority_unavailable")
            db.execute("""CREATE TABLE real_commercial_keys (
                review_binding TEXT NOT NULL PRIMARY KEY,binding TEXT NOT NULL UNIQUE,
                root_digest TEXT NOT NULL,slot_digest TEXT NOT NULL) STRICT""")
            db.execute("""CREATE TABLE real_commercial_reservation_reviews (
                reservation_id TEXT NOT NULL PRIMARY KEY,review_binding TEXT NOT NULL UNIQUE,
                key_binding TEXT NOT NULL) STRICT""")
            db.execute("UPDATE version SET schema_version=10")

    def register(self, intent, destination, raw: bytes, review, *, ca_pem: bytes):
        """Atomically register owner review and exact peer, without connecting."""
        _validate(intent, destination, raw, review, ca_pem)
        with self._authority._store._transaction() as db:
            if _schema_version(db) < 9:
                raise ApprovalError("authority_unavailable")
            config = self._authority._owned(db, intent)
            if _scope_incident(db, config.scope_id) or not _fresh(review.reviewed_at, review.expires_at):
                raise CommercialReviewError("commercial_review_denied")
            key = (config.scope_id, config.generation, review.route_id)
            expected = _AccountBinding(review.binding, intent.binding, destination.binding,
                review.leaf_der_sha256, review.agent_id, review.request_sha256, review.body_sha256,
                review.cost_ceiling_microusd, review.reviewed_at, review.expires_at, review.consent_review_sha256, 1)
            old = _row(db, key)
            if old is not None:
                if old != expected:
                    raise CommercialReviewError("commercial_review_denied")
                _current_account(db, intent, review.route_id)
                return
            # Never join a pre-existing standalone destination or reuse owner
            # consent across routes, generations or scopes, even after revocation.
            if (db.execute("SELECT 1 FROM real_destinations WHERE scope=? AND generation=? AND route=?", key).fetchone()
                    or db.execute("SELECT 1 FROM real_commercial_reviews WHERE consent_digest=?",
                                  (review.consent_review_sha256,)).fetchone()):
                raise CommercialReviewError("commercial_review_denied")
            db.execute("INSERT INTO real_destinations VALUES (?,?,?,?)", (*key, destination.binding))
            db.execute("INSERT INTO real_commercial_reviews VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (*key, *asdict(expected).values()))

    def observe(self, intent, route_id):
        """Sanitized host account review observation, not a vendor call."""
        try:
            with self._authority._store._transaction() as db:
                config = self._authority._owned(db, intent)
                if _scope_incident(db, config.scope_id):
                    return CommercialReviewObservation("review_not_confirmed")
                _current_account(db, intent, route_id)
                return CommercialReviewObservation("review_active")
        except ApprovalError as exc:
            return CommercialReviewObservation("authority_unavailable" if str(exc) == "authority_unavailable"
                                               else "review_not_confirmed")
        except ValueError:
            return CommercialReviewObservation("review_not_confirmed")

    def revoke(self, intent, route_id):
        """Permanent review revocation, no renewal or deletion."""
        with self._authority._store._transaction() as db:
            if _schema_version(db) < 9:
                raise ApprovalError("authority_unavailable")
            config = self._authority._owned(db, intent)
            if type(route_id) is not str or db.execute("""UPDATE real_commercial_reviews SET active=0
                    WHERE scope=? AND generation=? AND route=?""",
                    (config.scope_id, config.generation, route_id)).rowcount != 1:
                raise CommercialReviewError("commercial_review_denied")
