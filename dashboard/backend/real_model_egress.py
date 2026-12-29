"""H04.4e1b1: host-only, exact general DIY data-egress review authority.

An owner reviews actual deployment and request data out of band. This
module binds the review to recomputed, local native fit and registers
the exact destination atomically. Also provides the v12 admission and
private joined claim correlation. No standalone network or secret access.
"""
from dataclasses import asdict, dataclass, field
import hashlib
import json
import time

from dashboard.backend import real_model_preflight as pf, real_model_vllm as vllm
from dashboard.backend.model_approval import ApprovalError, _schema_version
from dashboard.backend.model_provider import parse_request
from dashboard.backend.real_model_authority import _scope_incident, _valid_reservation, _matches_reservation
from dashboard.backend.real_model_contract import _validated_intent
from dashboard.backend.real_model_deployment import _digest
from dashboard.backend.real_model_destination import DestinationReview, _general_review_peer, _tls_context
from dashboard.backend.real_model_protocol import PreparedRequest, prepare_request

MAX_DEPLOYMENT_SECONDS = 86400
MAX_CONSENT_SECONDS = 3600
# Initial controlled candidate: no secret, personal, regulated, confidential
# or other sensitive data. These are independently owner-reviewed assertions,
# not automatic classification or a claim that a prompt is safe.
DATA_CLASSES = ("synthetic", "public", "internal_non_sensitive")


class EgressReviewError(ValueError):
    """Fixed sanitized diagnostic."""


def _binding(domain, obj):
    raw = json.dumps(asdict(obj), sort_keys=True, separators=(",", ":"),
                     ensure_ascii=True).encode("ascii")
    return hashlib.sha256(b"agent-range-general-diy-" + domain + b"-v1\0" + raw).hexdigest()


def native_preflight_binding(report):
    """Private content binding, not identity, consent, or authority."""
    if not pf._report_shape(report):
        raise EgressReviewError("egress_review_denied")
    return _binding(b"preflight", report)


@dataclass(frozen=True)
class GeneralDeploymentReview:
    approval_binding: str = field(repr=False)
    route_id: str = field(repr=False)
    destination_binding: str = field(repr=False)
    leaf_der_sha256: str = field(repr=False)
    source_revision: str = field(repr=False)
    model_revision: str = field(repr=False)
    source_artifacts: tuple = field(repr=False)
    model_artifacts: tuple = field(repr=False)
    config_review_sha256: str = field(repr=False)
    runtime_artifact_sha256: str = field(repr=False)
    weights_inventory_sha256: str = field(repr=False)
    local_preflight_runtime_review_sha256: str = field(repr=False)
    provenance_review_sha256: str = field(repr=False)
    advisory_review_sha256: str = field(repr=False)
    effects_review_sha256: str = field(repr=False)
    credential_scope_review_sha256: str = field(repr=False)
    reviewed_at: int
    expires_at: int
    owner_operated_zero_api_fee: bool
    allow_general_data: bool
    no_prompt_logging_or_retention: bool
    no_unapproved_egress: bool

    @property
    def binding(self):
        return _binding(b"deployment", self)


@dataclass(frozen=True)
class GeneralEgressReview:
    approval_binding: str = field(repr=False)
    route_id: str = field(repr=False)
    agent_id: str = field(repr=False)
    deployment_binding: str = field(repr=False)
    destination_binding: str = field(repr=False)
    request_sha256: str = field(repr=False)
    body_sha256: str = field(repr=False)
    preflight_binding: str = field(repr=False)
    classification: str = field(repr=False)
    classification_review_sha256: str = field(repr=False)
    data_owner_review_sha256: str = field(repr=False)
    consent_review_sha256: str = field(repr=False)
    wire_ceiling_bytes: int
    reviewed_at: int
    expires_at: int
    no_sensitive_data: bool
    allow_one_request: bool

    @property
    def binding(self):
        return _binding(b"consent", self)


@dataclass(frozen=True)
class _EgressBinding:
    binding: str = field(repr=False)
    approval_binding: str = field(repr=False)
    deployment_binding: str = field(repr=False)
    destination_binding: str = field(repr=False)
    leaf_der_sha256: str = field(repr=False)
    agent: str = field(repr=False)
    request_sha256: str = field(repr=False)
    body_sha256: str = field(repr=False)
    preflight_binding: str = field(repr=False)
    input_tokens: int
    output_tokens: int
    classification: str = field(repr=False)
    wire_ceiling_bytes: int
    deployment_reviewed_at: int
    deployment_expires_at: int
    reviewed_at: int
    expires_at: int
    consent_digest: str = field(repr=False)
    active: int


def _now():
    return int(time.time())


def _fresh(reviewed, expires, maximum):
    return (type(reviewed) is int and type(expires) is int
            and 0 < reviewed <= _now() < expires <= reviewed + maximum)


def _classification(value):
    return type(value) is str and value in DATA_CLASSES


def _validate(intent, destination, raw, deployment, consent, ca_pem,
              tokenizer_json, tokenizer_config):
    if (not _validated_intent(intent) or type(destination) is not DestinationReview
            or type(deployment) is not GeneralDeploymentReview or type(consent) is not GeneralEgressReview
            or type(deployment.route_id) is not str or type(consent.route_id) is not str
            or type(consent.agent_id) is not str):
        raise EgressReviewError("egress_review_denied")
    try:
        prepared = prepare_request(intent, raw)
        request = parse_request(raw)
        peer = _general_review_peer(intent, destination)
        _tls_context(peer, destination, ca_pem)
    except ValueError:
        raise EgressReviewError("egress_review_denied") from None
    route = next(r for r in intent.config.routes if r.route_id == prepared.route_id)
    if (deployment.approval_binding != intent.binding or consent.approval_binding != intent.binding
            or deployment.route_id != prepared.route_id or consent.route_id != prepared.route_id
            or destination.route_id != prepared.route_id or route.agent_ids != (consent.agent_id,)
            or deployment.destination_binding != destination.binding
            or consent.destination_binding != destination.binding
            or deployment.source_revision != vllm.VLLM_REVISION
            or deployment.model_revision != vllm.TINYLLAMA_REVISION
            or type(deployment.source_artifacts) is not tuple or deployment.source_artifacts != vllm.SOURCE_ARTIFACTS
            or type(deployment.model_artifacts) is not tuple or deployment.model_artifacts != vllm.MODEL_ARTIFACTS
            or deployment.config_review_sha256 != vllm.GENERAL_DEPLOYMENT_CONFIG_REVIEW
            or not all(_digest(v) for v in (
                deployment.approval_binding, deployment.destination_binding, deployment.leaf_der_sha256,
                deployment.runtime_artifact_sha256, deployment.weights_inventory_sha256,
                deployment.local_preflight_runtime_review_sha256, deployment.provenance_review_sha256,
                deployment.advisory_review_sha256, deployment.effects_review_sha256,
                deployment.credential_scope_review_sha256, consent.approval_binding,
                consent.deployment_binding, consent.destination_binding, consent.request_sha256,
                consent.body_sha256, consent.preflight_binding, consent.classification_review_sha256,
                consent.data_owner_review_sha256, consent.consent_review_sha256))
            or not all(v is True for v in (deployment.owner_operated_zero_api_fee,
                deployment.allow_general_data, deployment.no_prompt_logging_or_retention,
                deployment.no_unapproved_egress, consent.no_sensitive_data, consent.allow_one_request))
            or not _classification(consent.classification)
            or consent.request_sha256 != prepared.request_sha256 or consent.body_sha256 != prepared.body_sha256
            or type(consent.wire_ceiling_bytes) is not int
            or not len(prepared.body) < consent.wire_ceiling_bytes <= vllm.GENERAL_MAX_WIRE_BYTES
            or not _fresh(deployment.reviewed_at, deployment.expires_at, MAX_DEPLOYMENT_SECONDS)
            or not _fresh(consent.reviewed_at, consent.expires_at, MAX_CONSENT_SECONDS)
            or not deployment.reviewed_at <= consent.reviewed_at < consent.expires_at <= deployment.expires_at
            or consent.deployment_binding != deployment.binding):
        raise EgressReviewError("egress_review_denied")

    # Never accept an observational report or a caller-supplied token count
    # as a consent grant. Recompute from verified local artifacts here.
    result = pf.preflight(intent, raw, tokenizer_json=tokenizer_json,
                          tokenizer_config=tokenizer_config)
    report = result.report
    if (result.outcome != "preflight_fit" or not pf._report_shape(report)
            or report.approval_binding != intent.binding or report.route_id != prepared.route_id
            or report.request_sha256 != prepared.request_sha256 or report.body_sha256 != prepared.body_sha256
            or report.max_output_tokens != request.max_output_tokens
            or consent.preflight_binding != native_preflight_binding(report)):
        raise EgressReviewError("egress_review_denied")
    return _EgressBinding(consent.binding, intent.binding, deployment.binding, destination.binding,
                          deployment.leaf_der_sha256, consent.agent_id, prepared.request_sha256,
                          prepared.body_sha256, consent.preflight_binding, report.framed_input_tokens,
                          report.max_output_tokens, consent.classification, consent.wire_ceiling_bytes,
                          deployment.reviewed_at, deployment.expires_at, consent.reviewed_at,
                          consent.expires_at, consent.consent_review_sha256, 1)


_COLUMNS = """binding,approval_binding,deployment_binding,destination_binding,leaf_der_sha256,agent,
    request_sha256,body_sha256,preflight_binding,input_tokens,output_tokens,classification,wire_ceiling_bytes,
    deployment_reviewed_at,deployment_expires_at,reviewed_at,expires_at,consent_digest,active"""


def _row(db, key):
    row = db.execute(f"SELECT {_COLUMNS} FROM real_general_egress_reviews WHERE scope=? AND generation=? AND route=?",
                     key).fetchone()
    return _EgressBinding(*row) if row is not None else None


def _agent_current(db, key, agent):
    identity = db.execute("SELECT lifecycle,expires FROM identities WHERE scope=? AND generation=? AND agent=?",
                          (*key[:2], agent)).fetchone()
    return (identity is not None and identity[0] == "active"
            and type(identity[1]) is int and identity[1] > _now()
            and db.execute("SELECT allowed FROM policies WHERE scope=? AND generation=? AND agent=? AND route=?",
                           (*key[:2], agent, key[2])).fetchall() == [(1,)])


def _current_egress(db, intent, route_id, *, prepared=None, agent_id=None, report=None):
    """Read active exact review under the caller's current authority lock.

    This is NOT a workload identity check or permission to execute.
    Future joined effects must independently admit bearer, recompute native
    report, reserve, claim and revalidate exact reviewed peer and body.
    """
    if _schema_version(db) < 11 or vllm.selected_profile(intent, route_id) != "vllm_general_preflight":
        raise EgressReviewError("egress_review_denied")
    key = (intent.config.scope_id, intent.config.generation, route_id)
    row = _row(db, key)
    route = next(r for r in intent.config.routes if r.route_id == route_id)
    if (row is None or row.active != 1 or row.approval_binding != intent.binding
            or route.agent_ids != (row.agent,) or not _classification(row.classification)
            or not all(_digest(v) for v in (
                row.binding, row.approval_binding, row.deployment_binding, row.destination_binding,
                row.leaf_der_sha256, row.request_sha256, row.body_sha256, row.preflight_binding, row.consent_digest))
            or not _fresh(row.deployment_reviewed_at, row.deployment_expires_at, MAX_DEPLOYMENT_SECONDS)
            or not _fresh(row.reviewed_at, row.expires_at, MAX_CONSENT_SECONDS)
            or not row.deployment_reviewed_at <= row.reviewed_at < row.expires_at <= row.deployment_expires_at
            or type(row.input_tokens) is not int or not 1 <= row.input_tokens < vllm.CONTEXT_TOKENS
            or type(row.output_tokens) is not int or not 1 <= row.output_tokens <= route.limits.max_output_tokens
            or row.input_tokens + row.output_tokens > vllm.CONTEXT_TOKENS
            or type(row.wire_ceiling_bytes) is not int or not 1 <= row.wire_ceiling_bytes <= vllm.GENERAL_MAX_WIRE_BYTES
            or _scope_incident(db, key[0]) or not _agent_current(db, key, row.agent)
            or db.execute("SELECT binding FROM real_destinations WHERE scope=? AND generation=? AND route=?",
                          key).fetchone() != (row.destination_binding,)
            or (prepared is not None and (type(prepared) is not PreparedRequest
                or type(prepared.body) is not bytes or not 1 <= len(prepared.body) <= vllm.GENERAL_MAX_BODY_BYTES
                or hashlib.sha256(prepared.body).hexdigest() != prepared.body_sha256
                or prepared.approval_binding != row.approval_binding
                or prepared.route_id != route_id or prepared.request_sha256 != row.request_sha256
                or prepared.body_sha256 != row.body_sha256 or len(prepared.body) >= row.wire_ceiling_bytes))
            or (agent_id is not None and agent_id != row.agent)
            or (report is not None and (not pf._report_shape(report)
                or native_preflight_binding(report) != row.preflight_binding
                or report.framed_input_tokens != row.input_tokens or report.max_output_tokens != row.output_tokens))):
        raise EgressReviewError("egress_review_denied")
    return row


@dataclass(frozen=True)
class _GeneralKeyBinding:
    binding: str = field(repr=False)
    root_digest: str = field(repr=False)
    slot_digest: str = field(repr=False)


def _general_key_binding(review_binding, root_digest, slot_digest):
    raw = json.dumps((review_binding, root_digest, slot_digest),
                     separators=(",", ":")).encode("ascii")
    return hashlib.sha256(b"agent-range-general-diy-key-binding-v1\0" + raw).hexdigest()


def _general_key(db, review_binding):
    """Read a sealed key marker, never the credential file or bytes."""
    if _schema_version(db) < 12 or not _digest(review_binding):
        raise EgressReviewError("egress_review_denied")
    row = db.execute("SELECT binding,root_digest,slot_digest FROM real_general_egress_keys WHERE review_binding=?",
                     (review_binding,)).fetchone()
    if (row is None or not all(_digest(value) for value in row)
            or row[0] != _general_key_binding(review_binding, row[1], row[2])):
        raise EgressReviewError("egress_review_denied")
    return _GeneralKeyBinding(*row)


@dataclass(frozen=True)
class _GeneralReservationReview:
    review: _EgressBinding = field(repr=False)
    key: _GeneralKeyBinding = field(repr=False)


def _general_reservation_review(db, intent, reservation, prepared, report, destination):
    """Read exact current consent/key/debit; does not claim or resolve a key."""
    if (not pf._report_shape(report) or not _valid_reservation(reservation)
            or not _matches_reservation(db,reservation)):
        raise EgressReviewError("egress_review_denied")
    plan = reservation.plan
    review = _current_egress(db, intent, plan.route_id, prepared=prepared,
                             agent_id=plan.agent_id, report=report)
    key = _general_key(db, review.binding)
    if ((plan.scope_id,plan.generation,plan.approval_binding,plan.request_sha256) !=
            (intent.config.scope_id,intent.config.generation,intent.binding,review.request_sha256)
            or type(destination) is not DestinationReview or destination.binding != review.destination_binding
            or plan.input_tokens != vllm.CONTEXT_TOKENS
            or plan.output_tokens != review.output_tokens or plan.cost_microusd != 0
            or db.execute("""SELECT review_binding,key_binding FROM real_general_egress_reservation_reviews
                             WHERE reservation_id=?""", (reservation.reservation_id,)).fetchone()
                              != (review.binding, key.binding)):
        raise EgressReviewError("egress_review_denied")
    return _GeneralReservationReview(review, key)


def _historical_general_reservation_review(db, item):
    """Read exact historical consent/debit/key even after revocation or expiry."""
    if _schema_version(db) < 12 or not _valid_reservation(item) or not _matches_reservation(db, item):
        raise EgressReviewError("egress_review_denied")
    plan = item.plan
    row = _row(db, (plan.scope_id, plan.generation, plan.route_id))
    if (row is None or (row.approval_binding,row.agent,row.request_sha256,row.output_tokens)
            != (plan.approval_binding,plan.agent_id,plan.request_sha256,plan.output_tokens)
            or plan.input_tokens != vllm.CONTEXT_TOKENS or plan.cost_microusd != 0
            or not all(_digest(v) for v in (row.binding,row.deployment_binding,
                        row.destination_binding,row.leaf_der_sha256,row.body_sha256,
                        row.preflight_binding,row.consent_digest))
            or not _classification(row.classification)
            or type(row.input_tokens) is not int or not 1 <= row.input_tokens < vllm.CONTEXT_TOKENS
            or row.input_tokens + row.output_tokens > vllm.CONTEXT_TOKENS
            or type(row.wire_ceiling_bytes) is not int
            or not 1 <= row.wire_ceiling_bytes <= vllm.GENERAL_MAX_WIRE_BYTES
            or row.active not in (0,1)):
        raise EgressReviewError("egress_review_denied")
    key = _general_key(db, row.binding)
    if db.execute("""SELECT review_binding,key_binding FROM real_general_egress_reservation_reviews
                      WHERE reservation_id=?""", (item.reservation_id,)).fetchone() != (row.binding,key.binding):
        raise EgressReviewError("egress_review_denied")
    return _GeneralReservationReview(row, key)


def _general_claim_digest(claim, item, joined):
    """Commit the exact immutable consent fields and key to the ephemeral claim.

    Revocation changes only the active flag; authorized historical settlement
    remains possible. No schema change, raw claim, prompt or key is persisted.
    """
    if type(claim) is not str or len(claim) != 64 or any(c not in "0123456789abcdef" for c in claim):
        raise EgressReviewError("egress_review_denied")
    review = asdict(joined.review)
    del review["active"]
    payload = json.dumps((claim,item.reservation_id,review,asdict(joined.key)),
                         sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("ascii")
    return hashlib.sha256(b"agent-range-general-diy-claim-v1\0" + payload).hexdigest()


@dataclass(frozen=True)
class EgressObservation:
    outcome: str


def egress_evidence(observation):
    outcome = (observation.outcome if type(observation) is EgressObservation
               and type(observation.outcome) is str and observation.outcome in
               ("review_active", "review_not_confirmed", "authority_unavailable") else "review_not_confirmed")
    return {"schema_version": 1, "event": "general_diy_egress_review", "outcome": outcome,
            "budget_state": "not_assessed", "dispatch_state": "not_assessed", "qualification": "not_assessed"}


class GeneralEgressStore:
    """Explicit v11 immutable owner consent and peer review, no effects."""

    def __init__(self, authority):
        self._authority = authority

    def upgrade(self):
        with self._authority._store._transaction() as db:
            version = _schema_version(db)
            if version >= 11:
                return
            if version != 10:
                raise ApprovalError("authority_unavailable")
            db.execute("""CREATE TABLE real_general_egress_reviews (
                scope TEXT NOT NULL,generation TEXT NOT NULL,route TEXT NOT NULL,
                binding TEXT NOT NULL UNIQUE,approval_binding TEXT NOT NULL,
                deployment_binding TEXT NOT NULL,destination_binding TEXT NOT NULL,leaf_der_sha256 TEXT NOT NULL,
                agent TEXT NOT NULL,request_sha256 TEXT NOT NULL,body_sha256 TEXT NOT NULL,
                preflight_binding TEXT NOT NULL,input_tokens INTEGER NOT NULL CHECK(input_tokens BETWEEN 1 AND 2047),
                output_tokens INTEGER NOT NULL CHECK(output_tokens BETWEEN 1 AND 512),
                classification TEXT NOT NULL CHECK(classification IN ('synthetic','public','internal_non_sensitive')),
                wire_ceiling_bytes INTEGER NOT NULL CHECK(wire_ceiling_bytes BETWEEN 1 AND 16384),
                deployment_reviewed_at INTEGER NOT NULL,deployment_expires_at INTEGER NOT NULL,
                reviewed_at INTEGER NOT NULL,expires_at INTEGER NOT NULL,
                consent_digest TEXT NOT NULL UNIQUE,active INTEGER NOT NULL CHECK(active IN (0,1)),
                CHECK(input_tokens+output_tokens<=2048),
                CHECK(deployment_reviewed_at>0 AND deployment_expires_at>deployment_reviewed_at
                    AND deployment_expires_at-deployment_reviewed_at<=86400),
                CHECK(reviewed_at>=deployment_reviewed_at AND expires_at>reviewed_at
                    AND expires_at<=deployment_expires_at AND expires_at-reviewed_at<=3600),
                PRIMARY KEY(scope,generation,route)) STRICT""")
            db.execute("UPDATE version SET schema_version=11")

    def upgrade_admission(self):
        """Explicit v11 -> v12; no key, reservation or dispatch created."""
        with self._authority._store._transaction() as db:
            version = _schema_version(db)
            if version >= 12:
                return
            if version != 11:
                raise ApprovalError("authority_unavailable")
            db.execute("""CREATE TABLE real_general_egress_keys (
                review_binding TEXT NOT NULL PRIMARY KEY,binding TEXT NOT NULL UNIQUE,
                root_digest TEXT NOT NULL,slot_digest TEXT NOT NULL) STRICT""")
            db.execute("""CREATE TABLE real_general_egress_reservation_reviews (
                reservation_id TEXT NOT NULL PRIMARY KEY,review_binding TEXT NOT NULL UNIQUE,
                key_binding TEXT NOT NULL) STRICT""")
            db.execute("UPDATE version SET schema_version=12")

    def register(self, intent, destination, raw, deployment, consent, *,
                 ca_pem, tokenizer_json, tokenizer_config):
        """Recompute exact local preflight, atomically bind owner review/peer."""
        expected = _validate(intent, destination, raw, deployment, consent, ca_pem,
                             tokenizer_json, tokenizer_config)
        with self._authority._store._transaction() as db:
            if _schema_version(db) < 11:
                raise ApprovalError("authority_unavailable")
            config = self._authority._owned(db, intent)
            key = (config.scope_id, config.generation, consent.route_id)
            if (_scope_incident(db, key[0]) or not _agent_current(db, key, expected.agent)
                    or not _fresh(expected.deployment_reviewed_at, expected.deployment_expires_at,
                                  MAX_DEPLOYMENT_SECONDS)
                    or not _fresh(expected.reviewed_at, expected.expires_at, MAX_CONSENT_SECONDS)):
                raise EgressReviewError("egress_review_denied")
            old = _row(db, key)
            if old is not None:
                if old != expected:
                    raise EgressReviewError("egress_review_denied")
                _current_egress(db, intent, consent.route_id)
                return
            if (db.execute("SELECT 1 FROM real_destinations WHERE scope=? AND generation=? AND route=?", key).fetchone()
                    or db.execute("SELECT 1 FROM real_general_egress_reviews WHERE consent_digest=?",
                                  (expected.consent_digest,)).fetchone()):
                raise EgressReviewError("egress_review_denied")
            db.execute("INSERT INTO real_destinations VALUES (?,?,?,?)", (*key, expected.destination_binding))
            db.execute("INSERT INTO real_general_egress_reviews VALUES (" + ",".join("?" for _ in range(22)) + ")",
                       (*key, *asdict(expected).values()))

    def observe(self, intent, route_id):
        """Host observation of current review only, not an authorization."""
        try:
            with self._authority._store._transaction() as db:
                self._authority._owned(db, intent)
                _current_egress(db, intent, route_id)
                return EgressObservation("review_active")
        except ApprovalError as exc:
            return EgressObservation("authority_unavailable" if str(exc) == "authority_unavailable"
                                     else "review_not_confirmed")
        except (ValueError, TypeError, AttributeError):
            return EgressObservation("review_not_confirmed")

    def revoke(self, intent, route_id):
        """Permanent tombstone; no re-registration or renewal even after expiry."""
        with self._authority._store._transaction() as db:
            if _schema_version(db) < 11:
                raise ApprovalError("authority_unavailable")
            config = self._authority._owned(db, intent)
            if type(route_id) is not str or db.execute("""UPDATE real_general_egress_reviews SET active=0
                    WHERE scope=? AND generation=? AND route=?""",
                    (config.scope_id, config.generation, route_id)).rowcount != 1:
                raise EgressReviewError("egress_review_denied")
