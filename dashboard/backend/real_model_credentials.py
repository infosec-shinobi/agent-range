"""H04.4c1: private scoped credential provisioning and one-time resolution.

No network, destination qualification, gateway integration or public endpoint.
Only reviewed host code may operate this boundary.
"""
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import re
import secrets

from dashboard.backend.model_approval import ApprovalError, _TOKEN, _identity_policy, _schema_version
from dashboard.backend.model_gateway_contract import admit
from dashboard.backend.model_profile import ProfileError, _directory, _platform, _read, _write
from dashboard.backend.model_provider import FixtureError, parse_request
from dashboard.backend.real_model_authority import (
    CommittedReservation, RealApprovalStore, _matches_reservation, _scope_incident, _valid_reservation,
)
from dashboard.backend.real_model_contract import RealApprovalIntent, _validated_intent

MAX_BEARER_BYTES = 4096
_BEARER = re.compile(rb"[A-Za-z0-9._~+/-]+={0,2}", re.ASCII)
_OUTCOMES = frozenset(("credential_resolved","credential_not_required","credential_unavailable",
                       "credential_denied","credential_already_claimed","authority_unavailable",
                       "identity_or_scope_denied","route_denied","usage_incident"))


class CredentialError(ValueError):
    """Fixed sanitized operator diagnostic."""


@dataclass(frozen=True)
class ResolvedCredential:
    reservation: CommittedReservation = field(repr=False)
    authorization_value: bytes | None = field(repr=False)


@dataclass(frozen=True)
class CredentialResult:
    reason: str
    credential: ResolvedCredential | None = field(default=None, repr=False)


def _valid_bearer(value):
    return (type(value) is bytes and 1 <= len(value) <= MAX_BEARER_BYTES
            and _BEARER.fullmatch(value) is not None)


def credential_evidence(result: CredentialResult) -> dict:
    """Fixed local event, not proof of peer acceptance or network dispatch."""
    reason = (result.reason if type(result) is CredentialResult and type(result.reason) is str
              and result.reason in _OUTCOMES else "credential_denied")
    credential = result.credential if type(result) is CredentialResult else None
    if reason in ("credential_resolved","credential_not_required"):
        if not (type(credential) is ResolvedCredential and _valid_reservation(credential.reservation)
                and ((reason=="credential_not_required" and credential.authorization_value is None)
                     or (reason=="credential_resolved" and type(credential.authorization_value) is bytes
                         and credential.authorization_value.startswith(b"Bearer ")
                         and _valid_bearer(credential.authorization_value[7:])))):
            reason = "credential_denied"
    return {"schema_version":1,"event":"real_credential_resolution","outcome":reason,
            "credential_state":{"credential_resolved":"resolved",
                                "credential_not_required":"not_required"}.get(reason,"not_confirmed"),
            "dispatch_state":"not_executed","qualification":"not_assessed"}


def _route_review(intent, route_id):
    if not _validated_intent(intent) or type(route_id) is not str:
        raise CredentialError("credential_denied")
    route = next((r for r in intent.config.routes if r.route_id==route_id),None)
    review = next((r for r in intent.reviews if r.route_id==route_id),None)
    if route is None or review is None:
        raise CredentialError("credential_denied")
    # Never release a bearer for plaintext, even for a literal loopback DIY
    # endpoint syntactically permitted by H03. TLS peer qualification is c2.
    if review.authentication=="bearer" and not route.endpoint.startswith("https://"):
        raise CredentialError("credential_denied")
    return route,review


def _slot(intent, route):
    # Domain-separated slot name; no reference, endpoint or agent-controlled
    # path component. Exact reviewed intent binds scope/generation/route.
    raw=json.dumps((intent.binding,route.route_id,route.credential_ref),
                   separators=(",",":")).encode("ascii")
    return hashlib.sha256(b"agent-range-real-credential-v1\0"+raw).hexdigest()+".key"


class RealCredentialStore:
    """Trusted owner-selected private root, distinct from the authority DB.

    File backend is POSIX-only until a reviewed Windows ACL backend exists.
    Explicit unauthenticated DIY needs no file, including on Windows.
    """

    def __init__(self, authority: RealApprovalStore, directory: Path):
        self._authority=authority
        self._directory=Path(directory).absolute()

    def upgrade(self):
        """Explicit v4 -> v5; no credential, activation or claim created."""
        with self._authority._store._transaction() as db:
            version=_schema_version(db)
            if version>=5:
                return
            if version!=4:
                raise ApprovalError("authority_unavailable")
            db.execute("""CREATE TABLE real_credential_claims (
                reservation_id TEXT NOT NULL PRIMARY KEY,
                state TEXT NOT NULL CHECK(state IN ('resolved','none','unavailable'))
            ) STRICT""")
            db.execute("UPDATE version SET schema_version=5")

    def _path(self,intent,route):
        _platform()
        _directory(self._directory)
        # Never put secrets in the same directory as the authority database.
        if self._directory.samefile(self._authority._store._path.parent):
            raise CredentialError("credential_unavailable")
        return self._directory/_slot(intent,route)

    def provision(self,intent: RealApprovalIntent,route_id: str,secret: bytes):
        """Explicit protected host provisioning, no environment or key lookup.

        Publish complete bytes exclusively; partial or linked files cannot
        be resolved. No overwrite or rotation of an existing slot.
        """
        route,review=_route_review(intent,route_id)
        from dashboard.backend.real_model_cohere import candidate as commercial_candidate
        if (commercial_candidate(intent, route_id) or review.authentication!="bearer"
                or not _valid_bearer(secret)):
            raise CredentialError("credential_denied")
        try:
            with self._authority._store._transaction() as db:
                if _schema_version(db)<5:
                    raise ApprovalError("authority_unavailable")
                self._authority._owned(db,intent)
                if _scope_incident(db,intent.config.scope_id):
                    raise CredentialError("credential_denied")
                path=self._path(intent,route)
                temporary=path.with_name(".pending-"+secrets.token_hex(16))
                # Only unlink a temporary file that this invocation created.
                # _write is exclusive and fsyncs before atomic publication.
                try:
                    _write(temporary,secret)
                except FileExistsError:
                    raise CredentialError("credential_unavailable") from None
                try:
                    os.link(temporary,path,follow_symlinks=False)
                finally:
                    temporary.unlink(missing_ok=True)
        except (OSError,ProfileError,ApprovalError):
            raise CredentialError("credential_unavailable") from None

    def _resolve_value(self,intent,route,review):
        """Private shared lookup; caller must enforce authority and claim."""
        if review.authentication=="none":
            return "none",None
        try:
            secret=_read(self._path(intent,route),MAX_BEARER_BYTES)
            if not _valid_bearer(secret):
                raise CredentialError("credential_unavailable")
            return "resolved",b"Bearer "+secret
        except (OSError,ProfileError,CredentialError):
            return "unavailable",None

    def resolve(self,intent: RealApprovalIntent,reservation: CommittedReservation,raw: bytes,
                *,authorization: str | None) -> CredentialResult:
        """One durable claim after exact pending reservation and current authority.

        Failed private lookup consumes the claim too. No retry or refund.
        Returned bytes are private and NOT permission to transmit; c2/d must
        independently establish the authorized peer before any transmission.
        """
        if not _valid_reservation(reservation):
            return CredentialResult("credential_denied")
        credential=_TOKEN.fullmatch(authorization) if type(authorization) is str and len(authorization)==50 else None
        if credential is None:
            return CredentialResult("identity_or_scope_denied")
        plan=reservation.plan
        try:
            request=parse_request(raw)
            route,review=_route_review(intent,plan.route_id)
            from dashboard.backend.real_model_vllm import private_candidate
            from dashboard.backend.real_model_cohere import candidate as commercial_candidate
            if private_candidate(intent, plan.route_id) or commercial_candidate(intent, plan.route_id):
                return CredentialResult("credential_denied")
        except (FixtureError,CredentialError):
            return CredentialResult("credential_denied")
        if ((plan.scope_id,plan.generation,plan.approval_binding,plan.route_id,plan.request_sha256,
             plan.output_tokens) !=
                (intent.config.scope_id,intent.config.generation,intent.binding,request.route_id,
                 hashlib.sha256(raw).hexdigest(),request.max_output_tokens)):
            return CredentialResult("credential_denied")
        try:
            with self._authority._store._transaction() as db:
                if _schema_version(db)<5:
                    raise ApprovalError("authority_unavailable")
                config=self._authority._owned(db,intent)
                agent,decision=_identity_policy(db,config,credential.group(1),plan.route_id)
                if agent is None or agent.agent_id!=plan.agent_id:
                    return CredentialResult("identity_or_scope_denied")
                admission=admit(config,agent,plan.route_id,decision=decision,
                                input_tokens=plan.input_tokens,output_tokens=plan.output_tokens)
                if not admission.allowed:
                    return CredentialResult("route_denied")
                if not _matches_reservation(db,reservation):
                    return CredentialResult("credential_denied")
                if _scope_incident(db,plan.scope_id):
                    return CredentialResult("usage_incident")
                if db.execute("SELECT 1 FROM real_reconciliations WHERE reservation_id=?",
                              (reservation.reservation_id,)).fetchone():
                    return CredentialResult("credential_denied")
                # A closed peer-only probe is not a dispatch grant. The
                # future adapter must join peer and claim in one attempt.
                if _schema_version(db)>=6 and db.execute(
                        "SELECT 1 FROM real_peer_attempts WHERE reservation_id=?",
                        (reservation.reservation_id,)).fetchone():
                    return CredentialResult("credential_denied")
                if db.execute("SELECT 1 FROM real_credential_claims WHERE reservation_id=?",
                              (reservation.reservation_id,)).fetchone():
                    return CredentialResult("credential_already_claimed")
                state,value=self._resolve_value(intent,route,review)
                db.execute("INSERT INTO real_credential_claims VALUES (?,?)",(reservation.reservation_id,state))
            if state=="unavailable":
                return CredentialResult("credential_unavailable")
            return CredentialResult("credential_resolved" if state=="resolved" else "credential_not_required",
                                    ResolvedCredential(reservation,value))
        except ApprovalError as exc:
            return CredentialResult("authority_unavailable" if str(exc)=="authority_unavailable"
                                    else "credential_denied")
