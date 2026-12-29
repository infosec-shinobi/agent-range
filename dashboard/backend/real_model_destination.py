"""H04.4c2: host-only fixed peer review and one-time connection qualification.

No HTTP request, credentials, provider invocation, proxy or DNS resolver.
The probe closes its connection; it is not a transferable dispatch grant.
"""
from dataclasses import dataclass, field
import hashlib
import ipaddress
import json
import re
import socket
import ssl
import time
from urllib.parse import urlsplit

from dashboard.backend.model_approval import ApprovalError, _TOKEN, _identity_policy, _schema_version
from dashboard.backend.model_gateway_contract import admit
from dashboard.backend.model_provider import FixtureError, parse_request
from dashboard.backend.real_model_authority import (
    CommittedReservation, RealApprovalStore, _matches_reservation, _scope_incident, _valid_reservation,
)
from dashboard.backend.real_model_contract import RealApprovalIntent, _validated_intent

MAX_CA_BYTES = 262_144
_DIGEST = re.compile(r"[a-f0-9]{64}",re.ASCII)
_PRIVATE = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16","fc00::/7"))
_DENIED_ADDRESSES = frozenset(ipaddress.ip_address(n) for n in ("169.254.169.254","100.100.100.200","168.63.129.16","fd00:ec2::254","fd20:ce::254"))
_V6_GLOBAL = ipaddress.ip_network("2000::/3")
_V6_DENIED = tuple(ipaddress.ip_network(n) for n in ("2001::/23","2002::/16","3fff::/20"))


class DestinationError(ValueError):
    """Fixed sanitized diagnostic."""


@dataclass(frozen=True)
class DestinationReview:
    approval_binding: str = field(repr=False)
    route_id: str
    address: str = field(repr=False)
    ca_sha256: str | None = field(repr=False)

    @property
    def binding(self):
        raw=json.dumps((self.approval_binding,self.route_id,self.address,self.ca_sha256),
                       separators=(",",":")).encode("ascii")
        return hashlib.sha256(b"agent-range-destination-v1\0"+raw).hexdigest()


@dataclass(frozen=True)
class _Peer:
    address: str = field(repr=False)
    host: str = field(repr=False)
    port: int
    scheme: str
    path: str = field(repr=False)
    timeout_seconds: int


@dataclass(frozen=True)
class PeerResult:
    reason: str


def peer_evidence(result: PeerResult) -> dict:
    reasons={"peer_verified","loopback_connected","destination_denied","identity_or_scope_denied",
             "route_denied","usage_incident","peer_already_attempted","peer_unavailable","authority_unavailable"}
    reason=result.reason if type(result) is PeerResult and type(result.reason) is str and result.reason in reasons else "destination_denied"
    return {"schema_version":1,"event":"real_peer_probe","outcome":reason,
            "peer_state":{"peer_verified":"tls_verified","loopback_connected":"plaintext_loopback"}.get(reason,"not_confirmed"),
            "dispatch_state":"not_executed","qualification":"not_assessed"}


def _is_public(address):
    if (not address.is_global or address.is_multicast or address.is_reserved or address.is_unspecified
            or address.is_loopback or address.is_link_local):
        return False
    if address.version==6:
        return address in _V6_GLOBAL and not any(address in n for n in _V6_DENIED)
    return True


def _review_peer(intent, review):
    if (not _validated_intent(intent) or type(review) is not DestinationReview
            or type(review.approval_binding) is not str or review.approval_binding!=intent.binding
            or type(review.route_id) is not str or type(review.address) is not str
            or len(review.address)>45 or "%" in review.address):
        raise DestinationError("destination_denied")
    route=next((r for r in intent.config.routes if r.route_id==review.route_id),None)
    if route is None:
        raise DestinationError("destination_denied")
    try:
        address=ipaddress.ip_address(review.address)
        if (str(address)!=review.address or address in _DENIED_ADDRESSES
                or (address.version==6 and address.ipv4_mapped is not None)):
            raise ValueError
        parsed=urlsplit(route.endpoint)
        host=parsed.hostname
        try:
            literal=ipaddress.ip_address(host)
        except ValueError:
            literal=None
        # Reject ambiguous numeric host syntax rather than allowing alternate
        # interpretations by a resolver or another HTTP stack.
        if literal is None and (not any(c.isalpha() for c in host) or "." not in host
                                or host.endswith(".") or host.lower().startswith("0x")):
            raise ValueError
        if literal is not None and literal!=address:
            raise ValueError
        local=(address.is_loopback or any(address in n for n in _PRIVATE))
        if not _is_public(address) and not (route.upstream=="self_hosted" and local and literal==address):
            raise ValueError
        if parsed.scheme=="http":
            if not (route.upstream=="self_hosted" and literal==address and address.is_loopback
                    and route.credential_ref is None and review.ca_sha256 is None):
                raise ValueError
        elif (parsed.scheme!="https" or type(review.ca_sha256) is not str
              or not _DIGEST.fullmatch(review.ca_sha256) or review.ca_sha256=="0"*64):
            raise ValueError
        from dashboard.backend import real_model_cohere as cohere
        native = cohere.selected(intent, route.route_id)
        path = "/v2/chat" if native else parsed.path.rstrip("/")+"/chat/completions"
        return _Peer(str(address),host,parsed.port or (443 if parsed.scheme=="https" else 80),
                     parsed.scheme,path,route.limits.timeout_seconds)
    except (ValueError,TypeError,AttributeError):
        raise DestinationError("destination_denied") from None


def _peer(intent, review):
    peer = _review_peer(intent, review)
    from dashboard.backend.real_model_vllm import general_candidate
    if general_candidate(intent, review.route_id):
        raise DestinationError("destination_denied")
    return peer


def _general_review_peer(intent, review):
    """Host-only review validation, never connects or grants probe access."""
    peer = _review_peer(intent, review)
    from dashboard.backend import real_model_vllm as vllm
    try:
        if (vllm.selected_profile(intent, review.route_id) != "vllm_general_preflight"
                or peer.scheme != "https" or peer.address != peer.host
                or peer.path != "/v1/chat/completions"):
            raise DestinationError("destination_denied")
    except ValueError:
        raise DestinationError("destination_denied") from None
    return peer


def _tls_context(peer,review,ca_pem):
    if peer.scheme=="http":
        if ca_pem is not None:
            raise DestinationError("destination_denied")
        return None
    if (type(ca_pem) is not bytes or not 1<=len(ca_pem)<=MAX_CA_BYTES
            or hashlib.sha256(ca_pem).hexdigest()!=review.ca_sha256):
        raise DestinationError("destination_denied")
    try:
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.minimum_version=ssl.TLSVersion.TLSv1_2
        context.verify_mode=ssl.CERT_REQUIRED
        context.check_hostname=True
        context.hostname_checks_common_name=False
        # No ambient CA file/dir, system fallback or TLS keylog environment.
        context.load_verify_locations(cadata=ca_pem.decode("ascii"))
        return context
    except (UnicodeError,ssl.SSLError,ValueError):
        raise DestinationError("destination_denied") from None


def _connect(peer,context,*,deadline=None):
    """One numeric socket connection; verifies actual peer and TLS identity.

    Returns a private socket only to trusted caller. No redirect handling,
    HTTP parsing or credential writes here. Caller must close it.
    """
    address=ipaddress.ip_address(peer.address)
    family=socket.AF_INET if address.version==4 else socket.AF_INET6
    target=(peer.address,peer.port) if address.version==4 else (peer.address,peer.port,0,0)
    # A caller performing an exchange can share one absolute deadline across
    # connect, TLS, send and receive. Never extend the reviewed route timeout.
    route_deadline=time.monotonic()+peer.timeout_seconds
    deadline=route_deadline if deadline is None else min(deadline,route_deadline)
    remaining=deadline-time.monotonic()
    if remaining<=0:
        raise DestinationError("peer_unavailable")
    sock=socket.socket(family,socket.SOCK_STREAM,socket.IPPROTO_TCP)
    try:
        sock.settimeout(remaining)
        sock.connect(target)
        def check(connection):
            remote=connection.getpeername()
            if ipaddress.ip_address(remote[0])!=address or remote[1]!=peer.port:
                raise DestinationError("peer_unavailable")
        check(sock)
        if context is not None:
            remaining=deadline-time.monotonic()
            if remaining<=0:
                raise DestinationError("peer_unavailable")
            sock.settimeout(remaining)
            sock=context.wrap_socket(sock,server_hostname=peer.host,suppress_ragged_eofs=False)
            check(sock)
        return sock
    except BaseException:
        sock.close()
        raise


class RealDestinationStore:
    """Explicit per-generation route review, one durable probe per reservation."""
    def __init__(self,authority: RealApprovalStore):
        self._authority=authority

    def upgrade(self):
        with self._authority._store._transaction() as db:
            version=_schema_version(db)
            if version>=6:
                return
            if version!=5:
                raise ApprovalError("authority_unavailable")
            db.execute("""CREATE TABLE real_destinations (
                scope TEXT NOT NULL,generation TEXT NOT NULL,route TEXT NOT NULL,binding TEXT NOT NULL,
                PRIMARY KEY(scope,generation,route)) STRICT""")
            db.execute("""CREATE TABLE real_peer_attempts (
                reservation_id TEXT NOT NULL PRIMARY KEY,binding TEXT NOT NULL) STRICT""")
            db.execute("UPDATE version SET schema_version=6")

    def register(self,intent: RealApprovalIntent,review: DestinationReview,*,ca_pem: bytes | None=None):
        peer=_peer(intent,review)
        from dashboard.backend.real_model_cohere import candidate as commercial_candidate
        if commercial_candidate(intent, review.route_id):
            raise DestinationError("destination_denied")
        _tls_context(peer,review,ca_pem)
        with self._authority._store._transaction() as db:
            if _schema_version(db)<6:
                raise ApprovalError("authority_unavailable")
            config=self._authority._owned(db,intent)
            if _scope_incident(db,config.scope_id):
                raise DestinationError("destination_denied")
            old=db.execute("SELECT binding FROM real_destinations WHERE scope=? AND generation=? AND route=?",
                           (config.scope_id,config.generation,review.route_id)).fetchone()
            if old is not None:
                if old!=(review.binding,):
                    raise DestinationError("destination_denied")
                return
            db.execute("INSERT INTO real_destinations VALUES (?,?,?,?)",
                       (config.scope_id,config.generation,review.route_id,review.binding))

    def probe(self,intent: RealApprovalIntent,review: DestinationReview,reservation: CommittedReservation,
              raw: bytes,*,authorization: str | None,ca_pem: bytes | None=None) -> PeerResult:
        if not _valid_reservation(reservation):
            return PeerResult("destination_denied")
        credential=_TOKEN.fullmatch(authorization) if type(authorization) is str and len(authorization)==50 else None
        if credential is None:
            return PeerResult("identity_or_scope_denied")
        plan=reservation.plan
        try:
            request=parse_request(raw)
            peer=_peer(intent,review)
            from dashboard.backend.real_model_vllm import private_candidate
            from dashboard.backend.real_model_cohere import candidate as commercial_candidate
            if private_candidate(intent, review.route_id) or commercial_candidate(intent, review.route_id):
                return PeerResult("destination_denied")
            context=_tls_context(peer,review,ca_pem)
        except (FixtureError,DestinationError):
            return PeerResult("destination_denied")
        if (plan.scope_id,plan.generation,plan.approval_binding,plan.route_id,plan.request_sha256,plan.output_tokens)!=(
                intent.config.scope_id,intent.config.generation,intent.binding,review.route_id,
                hashlib.sha256(raw).hexdigest(),request.max_output_tokens) or request.route_id!=review.route_id:
            return PeerResult("destination_denied")
        try:
            with self._authority._store._transaction() as db:
                if _schema_version(db)<6:
                    raise ApprovalError("authority_unavailable")
                config=self._authority._owned(db,intent)
                agent,decision=_identity_policy(db,config,credential.group(1),plan.route_id)
                if agent is None or agent.agent_id!=plan.agent_id:
                    return PeerResult("identity_or_scope_denied")
                if not admit(config,agent,plan.route_id,decision=decision,input_tokens=plan.input_tokens,
                             output_tokens=plan.output_tokens).allowed:
                    return PeerResult("route_denied")
                if not _matches_reservation(db,reservation):
                    return PeerResult("destination_denied")
                if _scope_incident(db,plan.scope_id):
                    return PeerResult("usage_incident")
                if db.execute("SELECT 1 FROM real_reconciliations WHERE reservation_id=?",
                              (reservation.reservation_id,)).fetchone():
                    return PeerResult("destination_denied")
                registered=db.execute("SELECT binding FROM real_destinations WHERE scope=? AND generation=? AND route=?",
                                      (plan.scope_id,plan.generation,plan.route_id)).fetchone()
                if registered!=(review.binding,):
                    return PeerResult("destination_denied")
                if db.execute("SELECT 1 FROM real_peer_attempts WHERE reservation_id=?",
                              (reservation.reservation_id,)).fetchone():
                    return PeerResult("peer_already_attempted")
                if db.execute("SELECT 1 FROM real_credential_claims WHERE reservation_id=?",
                              (reservation.reservation_id,)).fetchone():
                    return PeerResult("destination_denied")
                db.execute("INSERT INTO real_peer_attempts VALUES (?,?)",
                           (reservation.reservation_id,review.binding))
            # Commit before any socket; failed handshake consumes attempt.
            # No application bytes or credentials, and no retries/fallback.
            with _connect(peer,context):
                return PeerResult("peer_verified" if context is not None else "loopback_connected")
        except ApprovalError as exc:
            return PeerResult("authority_unavailable" if str(exc)=="authority_unavailable" else "destination_denied")
        except (OSError,ValueError,DestinationError):
            return PeerResult("peer_unavailable")
