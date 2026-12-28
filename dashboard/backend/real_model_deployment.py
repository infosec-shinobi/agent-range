"""H04.4d2b2b2: explicit private vLLM canary deployment authority.

The trusted local operator reviews actual artifacts, runtime configuration,
provenance, advisories, independent effects and endpoint ownership out of band.
Registration binds that review; it is not remote attestation or qualification.
Never create an approval from provider/agent-supplied data or a health check.
"""
from dataclasses import asdict, dataclass, field
import hashlib
import json
import re
import time

from dashboard.backend.model_approval import ApprovalError, _schema_version
from dashboard.backend.real_model_authority import _scope_incident
from dashboard.backend.real_model_destination import _peer, _tls_context
from dashboard.backend.real_model_contract import _validated_intent
from dashboard.backend import real_model_vllm as vllm

MAX_REVIEW_SECONDS = 24 * 60 * 60
_DIGEST = re.compile(r"[0-9a-f]{64}", re.ASCII)


class DeploymentError(ValueError):
    """Fixed sanitized diagnostic."""


@dataclass(frozen=True)
class PrivateDeploymentReview:
    """Exact private operator-reviewed inventory; no provider-controlled input.

    Review references identify externally inspected artifacts and evidence.
    Actual evidence contents are not persisted or accepted from the workload.
    """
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
    provenance_review_sha256: str = field(repr=False)
    advisory_review_sha256: str = field(repr=False)
    effects_review_sha256: str = field(repr=False)
    reviewed_at: int
    expires_at: int
    allow_private_canary: bool

    @property
    def binding(self):
        raw = json.dumps(asdict(self), sort_keys=True, separators=(",", ":"),
                         ensure_ascii=True).encode("ascii")
        return hashlib.sha256(b"agent-range-private-deployment-v1\0" + raw).hexdigest()


def _digest(value):
    return type(value) is str and _DIGEST.fullmatch(value) is not None and value != "0" * 64


def _now():
    return int(time.time())


def _fresh(reviewed, expires):
    now = _now()
    return (type(reviewed) is int and type(expires) is int
            and 0 < reviewed <= now < expires <= reviewed + MAX_REVIEW_SECONDS)


def _validate(intent, destination, review, ca_pem):
    if (not _validated_intent(intent) or type(review) is not PrivateDeploymentReview
            or type(review.route_id) is not str):
        raise DeploymentError("deployment_denied")
    try:
        peer = _peer(intent, destination)
        _tls_context(peer, destination, ca_pem)
        if vllm.selected_profile(intent, review.route_id) != "vllm_private":
            raise DeploymentError("deployment_denied")
    except ValueError:
        raise DeploymentError("deployment_denied") from None
    if (review.approval_binding != intent.binding or review.route_id != destination.route_id
            or review.destination_binding != destination.binding
            or review.allow_private_canary is not True
            or review.source_revision != vllm.VLLM_REVISION
            or review.model_revision != vllm.TINYLLAMA_REVISION
            or type(review.source_artifacts) is not tuple or review.source_artifacts != vllm.SOURCE_ARTIFACTS
            or type(review.model_artifacts) is not tuple or review.model_artifacts != vllm.MODEL_ARTIFACTS
            or review.config_review_sha256 != vllm.PRIVATE_CONFIG_REVIEW
            or not all(_digest(value) for value in (review.approval_binding, review.destination_binding,
                    review.leaf_der_sha256, review.runtime_artifact_sha256,
                    review.weights_inventory_sha256, review.provenance_review_sha256,
                    review.advisory_review_sha256, review.effects_review_sha256))
            or not _fresh(review.reviewed_at, review.expires_at)):
        raise DeploymentError("deployment_denied")


def _current_deployment(db, intent, route_id):
    """Read exact active deployment under the shared authority transaction.

    Caller already checked current intent/identity/policy; no trust in a
    caller-supplied review or an independently registered destination alone.
    """
    if _schema_version(db) < 8:
        raise DeploymentError("deployment_denied")
    key = (intent.config.scope_id, intent.config.generation, route_id)
    row = db.execute("""SELECT binding,destination_binding,leaf_der_sha256,
        reviewed_at,expires_at,active FROM real_private_deployments
        WHERE scope=? AND generation=? AND route=?""", key).fetchone()
    if (row is None or row[5] != 1 or not all(_digest(v) for v in row[:3])
            or not _fresh(row[3], row[4])
            or db.execute("SELECT binding FROM real_destinations WHERE scope=? AND generation=? AND route=?",
                          key).fetchone() != (row[1],)):
        raise DeploymentError("deployment_denied")
    return row[:3]


@dataclass(frozen=True)
class DeploymentObservation:
    outcome: str


def deployment_evidence(observation):
    reason = (observation.outcome if type(observation) is DeploymentObservation
              and type(observation.outcome) is str and observation.outcome in
              ("review_active", "review_not_confirmed", "authority_unavailable") else "review_not_confirmed")
    return {"schema_version": 1, "event": "private_model_deployment_review",
            "outcome": reason, "dispatch_state": "not_executed",
            "qualification": "not_assessed"}


class PrivateDeploymentStore:
    """One explicit v8 review per existing scope/generation/route, no renewal."""

    def __init__(self, authority):
        self._authority = authority

    def upgrade(self):
        with self._authority._store._transaction() as db:
            version = _schema_version(db)
            if version == 8:
                return
            if version != 7:
                raise ApprovalError("authority_unavailable")
            db.execute("""CREATE TABLE real_private_deployments (
                scope TEXT NOT NULL,generation TEXT NOT NULL,route TEXT NOT NULL,
                binding TEXT NOT NULL,destination_binding TEXT NOT NULL,leaf_der_sha256 TEXT NOT NULL,
                reviewed_at INTEGER NOT NULL,expires_at INTEGER NOT NULL,
                active INTEGER NOT NULL CHECK(active IN (0,1)),
                CHECK(reviewed_at>0 AND expires_at>reviewed_at AND expires_at-reviewed_at<=86400),
                PRIMARY KEY(scope,generation,route)) STRICT""")
            db.execute("""CREATE TABLE real_private_dispatch_reviews (
                reservation_id TEXT NOT NULL PRIMARY KEY,deployment_binding TEXT NOT NULL) STRICT""")
            db.execute("UPDATE version SET schema_version=8")

    def register(self, intent, destination, review, *, ca_pem):
        # CA check never connects. Compare again under lock with registration.
        _validate(intent, destination, review, ca_pem)
        with self._authority._store._transaction() as db:
            if _schema_version(db) != 8:
                raise ApprovalError("authority_unavailable")
            config = self._authority._owned(db, intent)
            if _scope_incident(db, config.scope_id) or not _fresh(review.reviewed_at, review.expires_at):
                raise DeploymentError("deployment_denied")
            key = (config.scope_id,config.generation,review.route_id)
            if db.execute("SELECT binding FROM real_destinations WHERE scope=? AND generation=? AND route=?",
                          key).fetchone() != (destination.binding,):
                raise DeploymentError("deployment_denied")
            row = db.execute("""SELECT binding,destination_binding,leaf_der_sha256,reviewed_at,expires_at,active
                FROM real_private_deployments WHERE scope=? AND generation=? AND route=?""", key).fetchone()
            expected = (review.binding, destination.binding, review.leaf_der_sha256,
                        review.reviewed_at, review.expires_at, 1)
            if row is not None:
                # Same generation cannot rotate trust, resurrect or extend TTL.
                if row != expected:
                    raise DeploymentError("deployment_denied")
                return
            db.execute("INSERT INTO real_private_deployments VALUES (?,?,?,?,?,?,?,?,?)", (*key,*expected))

    def observe(self, intent, route_id):
        """Read-only host observation of authority, not a runtime probe."""
        try:
            with self._authority._store._transaction() as db:
                config = self._authority._owned(db, intent)
                if (vllm.selected_profile(intent, route_id) != "vllm_private"
                        or _scope_incident(db, config.scope_id)):
                    return DeploymentObservation("review_not_confirmed")
                _current_deployment(db, intent, route_id)
                return DeploymentObservation("review_active")
        except ApprovalError as exc:
            return DeploymentObservation("authority_unavailable" if str(exc) == "authority_unavailable"
                                         else "review_not_confirmed")
        except ValueError:
            return DeploymentObservation("review_not_confirmed")

    def revoke(self, intent, route_id):
        """Emergency revocation independent of credential, expiry or effects."""
        with self._authority._store._transaction() as db:
            if _schema_version(db) != 8:
                raise ApprovalError("authority_unavailable")
            config = self._authority._owned(db, intent)
            if type(route_id) is not str or db.execute("""UPDATE real_private_deployments
                    SET active=0 WHERE scope=? AND generation=? AND route=?""",
                    (config.scope_id,config.generation,route_id)).rowcount != 1:
                raise DeploymentError("deployment_denied")
