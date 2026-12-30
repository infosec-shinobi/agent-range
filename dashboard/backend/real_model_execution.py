"""H04.4d2b1: private joined one-attempt controlled local execution.

No ingress or gateway registration. Legacy literal-loopback DIY and explicit
v8 reviewed private vLLM and v10 joined Cohere account canary routes,
and the separate explicit v12 general DIY consent join are eligible.
Nothing enables default network or public ingress.
"""
from dataclasses import dataclass, field
import hashlib
import ipaddress
from pathlib import Path
import secrets
import time

from dashboard.backend.model_approval import ApprovalError, _schema_version, _TOKEN, _identity_policy
from dashboard.backend.real_model_authority import (
    RealApprovalStore, ReservationResult, TrustedUsage, _matches_reservation, _scope_incident, _valid_reservation,
)
from dashboard.backend.real_model_credentials import RealCredentialStore, CredentialError, _route_review
from dashboard.backend.real_model_destination import DestinationError, _connect, _peer, _general_review_peer, _tls_context
from dashboard.backend.real_model_http import ExchangeError, _frame, _remaining, _read_response
from dashboard.backend.real_model_deployment import DeploymentError, _current_deployment
from dashboard.backend.real_model_vllm import private_candidate, general_candidate, PRIVATE_MAX_WIRE_BYTES
from dashboard.backend import real_model_cohere as cohere, real_model_vllm as vllm
from dashboard.backend import real_model_preflight as pf
from dashboard.backend.real_model_contract import TrustedInputBound, plan_reservation
from dashboard.backend.real_model_egress import (
    EgressReviewError, _general_claim_digest, _general_reservation_review,
)
from dashboard.backend.real_model_commercial import CommercialReviewError, _reservation_review
from dashboard.backend.real_model_meter import (
    reference_usage, reviewed_meter_report, validate_execution_meter,
)
from dashboard.backend.real_model_protocol import (
    ProtocolError, bind_meter, prepare_request, parse_response, _parse_general_response,
)


@dataclass(frozen=True)
class ExecutionResult:
    reason: str
    text: str | None = field(default=None, repr=False)


def execution_evidence(result: ExecutionResult) -> dict:
    outcomes = {"execution_denied", "attempt_already_claimed", "credential_unavailable",
                "authority_unavailable", "usage_retained", "usage_incident",
                "response_released", "response_withheld"}
    reason = (result.reason if type(result) is ExecutionResult and type(result.reason) is str
              and result.reason in outcomes else "execution_denied")
    return {"schema_version": 1, "event": "controlled_real_execution", "outcome": reason,
            "qualification": "not_assessed"}


class _Denied(ValueError):
    pass


class ControlledRealModelExecutor:
    """Trusted host only; real canaries require exact current review and claim."""

    def __init__(self, authority: RealApprovalStore, credential_directory: Path):
        self._authority = authority
        self._credentials = RealCredentialStore(authority, credential_directory)

    def upgrade(self):
        with self._authority._store._transaction() as db:
            version = _schema_version(db)
            if version >= 7:
                return
            if version != 6:
                raise ApprovalError("authority_unavailable")
            db.execute("""CREATE TABLE real_dispatch_attempts (
                reservation_id TEXT NOT NULL PRIMARY KEY,
                destination_binding TEXT NOT NULL, body_sha256 TEXT NOT NULL,
                claim_sha256 TEXT NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('claimed','sent','complete'))
            ) STRICT""")
            db.execute("UPDATE version SET schema_version=7")

    def _current(self, db, intent, raw, token, bound, item, *, general_report=None):
        if _schema_version(db) < (12 if general_report is not None else 7):
            raise ApprovalError("authority_unavailable")
        if general_report is None:
            planned = self._authority._plan_owned(db, intent, raw, token, item.plan.route_id, bound)
        else:
            # The generic planner deliberately denies the general profile.
            # Only this explicit joined path may use its fixed full-context
            # bound; the current persisted review is independently checked.
            config = self._authority._owned(db, intent)
            agent, decision = _identity_policy(db,config,token,item.plan.route_id)
            planned = plan_reservation(intent,raw,active_binding=intent.binding,
                                       agent=agent,decision=decision,bound=bound)
        if (planned.reason != "reservation_planned" or planned.plan != item.plan
                or not _matches_reservation(db, item)
                or _scope_incident(db, item.plan.scope_id)):
            raise _Denied("execution_denied")

    @staticmethod
    def _pending(db, item, destination_binding):
        p = item.plan
        if (db.execute("SELECT binding FROM real_destinations WHERE scope=? AND generation=? AND route=?",
                       (p.scope_id,p.generation,p.route_id)).fetchone() != (destination_binding,)
                or db.execute("SELECT 1 FROM real_reconciliations WHERE reservation_id=?",
                              (item.reservation_id,)).fetchone()):
            raise _Denied("execution_denied")

    @staticmethod
    def _deployment(db, intent, item, destination):
        if not private_candidate(intent, item.plan.route_id):
            return None
        try:
            deployment = _current_deployment(db, intent, item.plan.route_id)
        except DeploymentError:
            raise _Denied("execution_denied") from None
        if deployment[1] != destination.binding:
            raise _Denied("execution_denied")
        return deployment

    @staticmethod
    def _commercial(db, intent, item, destination, prepared):
        if not cohere.candidate(intent,item.plan.route_id):
            return None
        try:
            return _reservation_review(db,intent,item,prepared,destination)
        except (CommercialReviewError,cohere.CohereReviewError):
            raise _Denied("execution_denied") from None

    @staticmethod
    def _general(db, intent, item, destination, prepared, report):
        if report is None:
            return None
        try:
            return _general_reservation_review(db,intent,item,prepared,report,destination)
        except (EgressReviewError,vllm.VllmReviewError):
            raise _Denied("execution_denied") from None

    def _claim(self, intent, raw, token, bound, item, destination, prepared, route, review, claim,
               *, general_report=None):
        with self._authority._store._transaction() as db:
            self._current(db,intent,raw,token,bound,item,general_report=general_report)
            # Check duplicates before secret access, including legacy separate
            # probes and claims. A completed or crashed joined attempt is final.
            for table in ("real_peer_attempts","real_credential_claims","real_dispatch_attempts"):
                if db.execute(f"SELECT 1 FROM {table} WHERE reservation_id=?",
                              (item.reservation_id,)).fetchone():
                    raise _Denied("attempt_already_claimed")
            self._pending(db,item,destination.binding)
            deployment = self._deployment(db,intent,item,destination)
            commercial = self._commercial(db,intent,item,destination,prepared)
            general = self._general(db,intent,item,destination,prepared,general_report)
            if general is not None:
                state,value = self._credentials._resolve_general_value(intent,route,general)
                digest = _general_claim_digest(claim,item,general)
            else:
                digest = hashlib.sha256(claim.encode("ascii")).hexdigest()
                if commercial is not None:
                    state,value = self._credentials._resolve_commercial_value(intent,route,commercial)
                else:
                    state,value = self._credentials._resolve_value(intent,route,review)
            db.execute("INSERT INTO real_credential_claims VALUES (?,?)",(item.reservation_id,state))
            db.execute("INSERT INTO real_peer_attempts VALUES (?,?)",(item.reservation_id,destination.binding))
            db.execute("INSERT INTO real_dispatch_attempts VALUES (?,?,?,?, 'claimed')",
                       (item.reservation_id,destination.binding,prepared.body_sha256,digest))
            if deployment is not None:
                db.execute("INSERT INTO real_private_dispatch_reviews VALUES (?,?)",
                           (item.reservation_id,deployment[0]))
        return state,value,deployment,commercial,general,digest

    def _send(self, connection, peer, intent, raw, token, bound, item, destination, prepared,
              value, digest, credential_state, deadline, deployment, commercial,
              *, general=None, general_report=None):
        wire = _frame(peer,prepared,value)
        if deployment is not None:
            # Check the actual leaf on this socket, after normal CA/SAN
            # verification and before transmitting any application bytes.
            der = connection.getpeercert(binary_form=True)
            if (type(der) is not bytes or hashlib.sha256(der).hexdigest() != deployment[2]
                    or len(wire) > PRIVATE_MAX_WIRE_BYTES or credential_state != "resolved"):
                raise _Denied("execution_denied")
        if commercial is not None:
            der = connection.getpeercert(binary_form=True)
            if (type(der) is not bytes or hashlib.sha256(der).hexdigest() != commercial.account.leaf_der_sha256
                    or len(wire) > cohere.MAX_ACCOUNT_REQUEST_WIRE_BYTES or credential_state != "resolved"
                    or (peer.scheme,peer.host,peer.port,peer.path) != ("https","api.cohere.ai",443,"/v2/chat")):
                raise _Denied("execution_denied")
        if general is not None:
            der = connection.getpeercert(binary_form=True)
            if (type(der) is not bytes or hashlib.sha256(der).hexdigest() != general.review.leaf_der_sha256
                    or len(wire) > general.review.wire_ceiling_bytes
                    or credential_state != "resolved"
                    or (peer.scheme,peer.path) != ("https","/v1/chat/completions")
                    or peer.host != peer.address):
                raise _Denied("execution_denied")
        # Short, bounded write under the same authority lock as lifecycle,
        # policy and rotation. Never hold the lock while receiving a response.
        # Crash after send but before commit leaves the permanent claim.
        with self._authority._store._transaction() as db:
            self._current(db,intent,raw,token,bound,item,general_report=general_report)
            self._pending(db,item,destination.binding)
            if (self._deployment(db,intent,item,destination) != deployment
                    or self._commercial(db,intent,item,destination,prepared) != commercial
                    or self._general(db,intent,item,destination,prepared,general_report) != general):
                raise _Denied("execution_denied")
            if deployment is not None and db.execute(
                    "SELECT deployment_binding FROM real_private_dispatch_reviews WHERE reservation_id=?",
                    (item.reservation_id,)).fetchone() != (deployment[0],):
                raise _Denied("execution_denied")
            if (db.execute("""SELECT destination_binding,body_sha256,claim_sha256,state
                    FROM real_dispatch_attempts WHERE reservation_id=?""",
                    (item.reservation_id,)).fetchone() != (destination.binding,prepared.body_sha256,digest,"claimed")
                    or db.execute("SELECT binding FROM real_peer_attempts WHERE reservation_id=?",
                                  (item.reservation_id,)).fetchone() != (destination.binding,)
                    or db.execute("SELECT state FROM real_credential_claims WHERE reservation_id=?",
                                  (item.reservation_id,)).fetchone() != (credential_state,)):
                raise _Denied("execution_denied")
            if commercial is not None or general is not None:
                # Revalidate both sealed credential profiles at the same
                # pre-send boundary. File deletion alone cannot undo a prior
                # send; explicit review revocation remains authoritative.
                route, _ = _route_review(intent,prepared.route_id)
                current = (self._credentials._resolve_general_value(intent,route,general)
                           if general is not None else
                           self._credentials._resolve_commercial_value(intent,route,commercial))
                if current != (credential_state,value):
                    raise _Denied("execution_denied")
            _remaining(connection,deadline)
            connection.sendall(wire)
            db.execute("UPDATE real_dispatch_attempts SET state='sent' WHERE reservation_id=?",
                       (item.reservation_id,))

    def _settle(self, intent, item, claim, usage=None):
        return self._authority._reconcile(intent,item,usage=usage,claim=claim).reason

    def reserve_reviewed(self, intent, raw: bytes, *, authorization: str | None) -> ReservationResult:
        """Explicit closed reviewed reservation with no caller-supplied meter."""
        try:
            prepared = prepare_request(intent, raw)
            report = reviewed_meter_report(intent, raw, prepared)
            bound = bind_meter(intent, raw, prepared, report)
        except ProtocolError:
            return ReservationResult("metering_denied")
        return self._authority.reserve(intent, raw, authorization=authorization, bound=bound)

    def execute_reviewed(self, intent, raw: bytes, *, authorization: str | None,
                         reservation, destination, ca_pem: bytes | None = None) -> ExecutionResult:
        """Explicit closed reviewed path; never accepts a caller-supplied token count."""
        try:
            report = reviewed_meter_report(intent, raw)
        except ProtocolError:
            return ExecutionResult("execution_denied")
        return self.execute(intent, raw, authorization=authorization, meter_report=report,
                            reservation=reservation, destination=destination, ca_pem=ca_pem)

    def execute_general(self, intent, raw: bytes, *, authorization: str | None,
                        reservation, destination, ca_pem: bytes, tokenizer_json: bytes,
                        tokenizer_config: bytes) -> ExecutionResult:
        """Host-only v12 general DIY join; no caller counts, reports or secret return."""
        auth = _TOKEN.fullmatch(authorization) if type(authorization) is str and len(authorization)==50 else None
        if auth is None or not _valid_reservation(reservation):
            return ExecutionResult("execution_denied")
        try:
            prepared = prepare_request(intent,raw)
            if (vllm.selected_profile(intent,prepared.route_id) != "vllm_general_preflight"
                    or reservation.plan.route_id != prepared.route_id):
                return ExecutionResult("execution_denied")
            result = pf.preflight(intent,raw,tokenizer_json=tokenizer_json,tokenizer_config=tokenizer_config)
            report = result.report
            if result.outcome != "preflight_fit" or not pf._report_shape(report):
                return ExecutionResult("execution_denied")
            peer = _general_review_peer(intent,destination)
            route,review = _route_review(intent,prepared.route_id)
            if destination.route_id != prepared.route_id:
                return ExecutionResult("execution_denied")
            context = _tls_context(peer,destination,ca_pem)
            bound = TrustedInputBound(intent.binding,prepared.route_id,prepared.request_sha256,
                                      vllm.GENERAL_METER_REVIEW,vllm.CONTEXT_TOKENS)
        except (ProtocolError,DestinationError,CredentialError,ValueError):
            return ExecutionResult("execution_denied")
        return self._run_joined(intent,raw,auth.group(1),bound,reservation,destination,prepared,
                                route,review,peer,context,"vllm_general_preflight",report,
                                general_inputs=(tokenizer_json,tokenizer_config))

    def execute(self, intent, raw: bytes, *, authorization: str | None, meter_report,
                reservation, destination, ca_pem: bytes | None = None) -> ExecutionResult:
        """Controlled fixture dispatch; meter report is trusted host input only.

        No model token count is inferred from bytes. Actual reviewed provider
        meter and usage semantics remain outside this local execution increment.
        """
        auth = _TOKEN.fullmatch(authorization) if type(authorization) is str and len(authorization)==50 else None
        if auth is None or not _valid_reservation(reservation):
            return ExecutionResult("execution_denied")
        try:
            prepared=prepare_request(intent,raw)
            if general_candidate(intent, prepared.route_id):
                return ExecutionResult("execution_denied")
            bound=bind_meter(intent,raw,prepared,meter_report)
            profile=validate_execution_meter(intent,raw,prepared,meter_report)
            peer=_peer(intent,destination)
            route,review=_route_review(intent,prepared.route_id)
            # Explicit account profile only; public-list and legacy commercial
            # routes cannot dispatch. Legacy DIY remains literal-loopback;
            # private DIY and commercial each require their own durable review.
            eligible = ((route.upstream == "commercial" and profile == "cohere_account")
                        or (route.upstream == "self_hosted" and (profile == "vllm_private"
                            or ipaddress.ip_address(peer.address).is_loopback)))
            if (not eligible or destination.route_id!=prepared.route_id
                    or reservation.plan.route_id!=prepared.route_id):
                return ExecutionResult("execution_denied")
            context=_tls_context(peer,destination,ca_pem)
        except (ProtocolError,DestinationError,CredentialError,ValueError):
            return ExecutionResult("execution_denied")
        return self._run_joined(intent,raw,auth.group(1),bound,reservation,destination,prepared,
                                route,review,peer,context,profile,meter_report)

    def _run_joined(self,intent,raw,token,bound,reservation,destination,prepared,route,review,
                    peer,context,profile,meter_report,*,general_inputs=None):
        claim=secrets.token_hex(32)
        general_report = meter_report if general_inputs is not None else None
        deadline=time.monotonic()+peer.timeout_seconds
        try:
            state,value,deployment,commercial,general,digest=self._claim(
                intent,raw,token,bound,reservation,destination,prepared,route,review,claim,
                general_report=general_report)
        except _Denied as exc:
            return ExecutionResult(str(exc))
        except ApprovalError:
            return ExecutionResult("authority_unavailable")
        # From here onwards the claim is consumed even on exception or exit.
        if state=="unavailable":
            outcome=self._settle(intent,reservation,claim)
            return ExecutionResult("credential_unavailable" if outcome=="usage_retained" else "authority_unavailable")
        try:
            with _connect(peer,context,deadline=deadline) as connection:
                if general is not None:
                    # Re-run native fit from the exact artifact bytes at
                    # dispatch, not just an earlier observational report.
                    recheck = pf.preflight(intent,raw,tokenizer_json=general_inputs[0],
                                           tokenizer_config=general_inputs[1])
                    if recheck.outcome != "preflight_fit" or recheck.report != general_report:
                        raise _Denied("execution_denied")
                self._send(connection,peer,intent,raw,token,bound,reservation,destination,prepared,
                           value,digest,state,deadline,deployment,commercial,
                           general=general,general_report=general_report)
                body=(_read_response(connection,deadline,max_body_bytes=cohere.MAX_WIRE_BYTES)
                      if commercial is not None else _read_response(connection,deadline))
        except (OSError,ValueError,ApprovalError):
            outcome=self._settle(intent,reservation,claim)
            return ExecutionResult("usage_retained" if outcome=="usage_retained" else "authority_unavailable")
        observed=(_parse_general_response(intent,raw,prepared,reservation,body,general_report)
                  if general is not None else parse_response(intent,raw,prepared,reservation,body))
        candidate=observed.usage
        # A peer may report smaller, syntactically valid usage. The reference
        # adapter has independently computable exact semantics; never release
        # text or refund an in-bound mismatch. Preserve actual over-bound
        # reports for the scope-wide incident path.
        if profile == "reference":
            candidate = reference_usage(meter_report, observed, reservation.plan.output_tokens)
        # Promotion is restricted to the controlled, exact verified peer
        # exchange; this is not a claim of real vendor billing semantics.
        usage=(TrustedUsage(candidate.reservation_id,candidate.approval_binding,candidate.request_sha256,
                            candidate.meter_review_sha256,candidate.pricing_review_sha256,
                            candidate.input_tokens,candidate.output_tokens,candidate.cost_microusd)
               if candidate is not None else None)
        outcome=self._settle(intent,reservation,claim,usage)
        if outcome=="usage_incident":
            return ExecutionResult("usage_incident")
        if outcome=="usage_retained":
            return ExecutionResult("usage_retained")
        if outcome!="usage_reconciled" or observed.outcome!="response_validated":
            return ExecutionResult("authority_unavailable")
        # Settlement is already durable. Recheck lifecycle and scope hold at
        # release linearization; revoked or rotated callers get no text.
        try:
            with self._authority._store._transaction() as db:
                self._current(db,intent,raw,token,bound,reservation,general_report=general_report)
                if (self._commercial(db,intent,reservation,destination,prepared) != commercial
                        or self._general(db,intent,reservation,destination,prepared,general_report) != general):
                    raise _Denied("execution_denied")
                if general is not None and (
                        db.execute("""SELECT destination_binding,body_sha256,claim_sha256,state
                            FROM real_dispatch_attempts WHERE reservation_id=?""",
                            (reservation.reservation_id,)).fetchone()
                            != (destination.binding,prepared.body_sha256,digest,"complete")
                        or db.execute("""SELECT state,input_tokens,output_tokens,cost_microusd
                            FROM real_reconciliations WHERE reservation_id=?""",
                            (reservation.reservation_id,)).fetchone()
                            != ("settled",usage.input_tokens,usage.output_tokens,usage.cost_microusd)):
                    raise _Denied("execution_denied")
        except (ApprovalError,_Denied):
            return ExecutionResult("response_withheld")
        return ExecutionResult("response_released",observed.text)
