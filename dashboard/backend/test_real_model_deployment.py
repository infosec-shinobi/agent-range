"""Private deployment authority: only synthetic canary, no real remote provider."""
from contextlib import closing
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import ssl
import subprocess
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

from dashboard.backend.model_approval import ApprovalError, ApprovalStore
from dashboard.backend.real_model_authority import RealApprovalStore
from dashboard.backend.real_model_credentials import RealCredentialStore
from dashboard.backend.real_model_deployment import (
    DeploymentError, PrivateDeploymentReview, PrivateDeploymentStore, MAX_REVIEW_SECONDS, deployment_evidence,
)
from dashboard.backend.real_model_destination import DestinationError, RealDestinationStore
from dashboard.backend.real_model_execution import ControlledRealModelExecutor, execution_evidence
from dashboard.backend.real_model_meter import reviewed_meter_report
from dashboard.backend.real_model_protocol import ProtocolError, prepare_request, bind_meter
from dashboard.backend import real_model_vllm as vllm
from dashboard.backend.test_real_model_contract import payload
from dashboard.backend.test_real_model_destination import review_for
from dashboard.backend.test_real_model_http import response
from dashboard.backend.test_real_model_vllm import vllm_intent, vendor_response, HELLO_IDS


def private_intent(endpoint="https://192.168.10.9:8443/v1", **updates):
    return vllm_intent(endpoint, review_updates={
        "meter_review_sha256": vllm.PRIVATE_METER_REVIEW,
        "pricing_review_sha256": vllm.PRIVATE_PRICING_REVIEW} | updates)


class PrivateProtocolTests(unittest.TestCase):
    def test_closed_distinct_private_meter_and_preflight(self):
        intent = private_intent()
        raw = payload(prompt="Hello")
        self.assertEqual(reviewed_meter_report(intent, raw).meter_review_sha256, vllm.PRIVATE_METER_REVIEW)
        self.assertEqual(reviewed_meter_report(intent, raw).input_tokens_upper_bound, 2048)
        self.assertEqual(tuple(HELLO_IDS), vllm.PRIVATE_CANARY_IDS)
        self.assertLessEqual(len(prepare_request(intent, raw).body), vllm.PRIVATE_MAX_BODY_BYTES)
        # Whitespace/JSON escapes in the *raw* request do not enter wire body.
        alternative = raw.replace(b"Hello", b"\\u0048ello") + b" "
        self.assertEqual(prepare_request(intent, alternative).body, prepare_request(intent, raw).body)
        for prompt in ("Hello ", "hello", "Hello!", "Hello\nprivate", "Ｈello", "Hello" * 600,
                       "A\u0301😀中", "<|user|>Hello"):
            with self.subTest(prompt=prompt[:12]), self.assertRaises(ProtocolError):
                reviewed_meter_report(intent, payload(prompt=prompt))

    def test_public_named_special_and_mixed_profiles_denied(self):
        for endpoint in ("https://8.8.8.8/v1", "https://model.example.invalid/v1",
                         "https://169.254.169.254/v1", "https://100.64.0.1/v1",
                         "https://[::ffff:192.168.1.1]/v1", "https://192.168.10.9/other"):
            with self.subTest(endpoint=endpoint), self.assertRaises(ProtocolError):
                reviewed_meter_report(private_intent(endpoint), payload(prompt="Hello"))
        for intent in (vllm_intent("https://192.168.10.9/v1"),
                       private_intent(meter_review_sha256=vllm.VLLM_METER_REVIEW),
                       private_intent(pricing_review_sha256=vllm.VLLM_PRICING_REVIEW)):
            with self.assertRaises(ProtocolError):
                reviewed_meter_report(intent, payload(prompt="Hello"))
        # Private literal IPv6 allowed only via the same independent peer gate.
        self.assertEqual(vllm.selected_profile(private_intent("https://[fd12::9]/v1"),"chat"),"vllm_private")


class PrivateAuthorityTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.dbdir, self.secret_dir = self.root / "authority", self.root / "secrets"
        self.dbdir.mkdir(mode=0o700)
        self.secret_dir.mkdir(mode=0o700)
        ApprovalStore.initialize(self.dbdir)
        self.authority = RealApprovalStore(self.dbdir)
        self.authority.upgrade()
        self.authority.upgrade_reservations()
        self.authority.upgrade_reconciliation()
        self.credentials = RealCredentialStore(self.authority, self.secret_dir)
        self.credentials.upgrade()
        self.destinations = RealDestinationStore(self.authority)
        self.destinations.upgrade()
        self.executor = ControlledRealModelExecutor(self.authority, self.secret_dir)
        self.executor.upgrade()
        self.deployments = PrivateDeploymentStore(self.authority)
        self.raw = payload(prompt="Hello")

    def rows(self, query):
        with closing(sqlite3.connect(self.dbdir / "model-approvals.sqlite")) as db:
            return db.execute(query).fetchall()

    def activate(self, endpoint="https://192.168.10.9:8443/v1", address="192.168.10.9",
                 ca=b"fixture-ca", pin="a"*64):
        self.intent = private_intent(endpoint)
        self.authority.approve(self.intent)
        self.auth = "Bearer " + self.authority.issue(self.intent, "agent-one")
        self.authority.transition(self.intent, "agent-one", "draft", "active")
        self.authority.policy(self.intent, "agent-one", "chat", True)
        self.ca = ca
        self.destination = review_for(self.intent, address, ca)
        now = int(time.time())
        self.review = PrivateDeploymentReview(self.intent.binding, "chat", self.destination.binding,
            pin, vllm.VLLM_REVISION, vllm.TINYLLAMA_REVISION, vllm.SOURCE_ARTIFACTS,
            vllm.MODEL_ARTIFACTS, vllm.PRIVATE_CONFIG_REVIEW,
            "b"*64, "c"*64, "d"*64, "e"*64, "f"*64, now, now+3600, True)

    def register_destination(self):
        # Pure authority tests only: fake CA is not a qualified TLS context.
        with patch("dashboard.backend.real_model_destination._tls_context"):
            self.destinations.register(self.intent,self.destination,ca_pem=self.ca)

    def register(self, review=None):
        with patch("dashboard.backend.real_model_deployment._tls_context"):
            self.deployments.register(self.intent,self.destination,review or self.review,ca_pem=self.ca)

    def reserve(self, raw=None):
        return self.executor.reserve_reviewed(self.intent, self.raw if raw is None else raw, authorization=self.auth)

    def run_call(self, item, **changes):
        args = dict(intent=self.intent,raw=self.raw,authorization=self.auth,reservation=item,
                    destination=self.destination,ca_pem=self.ca)
        return self.executor.execute_reviewed(**(args | changes))

    def no_effects(self):
        self.assertEqual(self.rows("SELECT * FROM real_dispatch_attempts"),[])
        self.assertEqual(self.rows("SELECT * FROM real_peer_attempts"),[])
        self.assertEqual(self.rows("SELECT * FROM real_credential_claims"),[])

    def test_explicit_migration_and_unregistered_cannot_reserve_even_with_exact_meter(self):
        self.activate()
        self.register_destination()
        with patch("socket.socket",side_effect=AssertionError("unexpected network")):
            self.assertEqual(self.reserve().reason,"metering_denied")
            with self.assertRaises(ApprovalError):
                self.register()
        self.deployments.upgrade()
        self.deployments.upgrade()
        self.executor.upgrade()
        self.assertEqual(self.rows("SELECT schema_version FROM version"),[(8,)])
        prepared = prepare_request(self.intent,self.raw)
        bound = bind_meter(self.intent,self.raw,prepared,reviewed_meter_report(self.intent,self.raw))
        self.assertEqual(self.authority.reserve(self.intent,self.raw,authorization=self.auth,bound=bound).reason,
                         "metering_denied")
        self.assertEqual(self.rows("SELECT * FROM real_reservations"),[])
        self.no_effects()

    def test_registration_requires_exact_destination_and_review_inventory(self):
        self.deployments.upgrade()
        self.activate()
        with self.assertRaises(DeploymentError):
            self.register()
        self.register_destination()
        for changes in ({"allow_private_canary":False},{"approval_binding":"9"*64},
                        {"destination_binding":"9"*64},{"source_revision":"wrong"},
                        {"model_revision":"wrong"},{"source_artifacts":()},
                        {"model_artifacts":()},{"config_review_sha256":"9"*64},
                        {"leaf_der_sha256":"0"*64},{"runtime_artifact_sha256":"0"*64},
                        {"weights_inventory_sha256":"invalid"},{"effects_review_sha256":"0"*64},
                        {"advisory_review_sha256":"0"*64},{"provenance_review_sha256":"0"*64},
                        {"reviewed_at":self.review.reviewed_at+60},
                        {"expires_at":self.review.reviewed_at+MAX_REVIEW_SECONDS+1}):
            with self.subTest(changes=changes), self.assertRaises(DeploymentError):
                self.register(replace(self.review,**changes))
        self.assertEqual(self.rows("SELECT * FROM real_private_deployments"),[])
        self.register()
        self.register()
        self.assertEqual(self.rows("SELECT binding,active FROM real_private_deployments"),[(self.review.binding,1)])
        evidence = deployment_evidence(self.deployments.observe(self.intent,"chat"))
        self.assertEqual(evidence,{"schema_version":1,"event":"private_model_deployment_review",
                                   "outcome":"review_active","dispatch_state":"not_executed",
                                   "qualification":"not_assessed"})
        self.assertNotIn(self.review.binding,json.dumps(evidence))
        for changes in ({"leaf_der_sha256":"9"*64},{"expires_at":self.review.expires_at+1},
                        {"runtime_artifact_sha256":"9"*64}):
            with self.assertRaises(DeploymentError):
                self.register(replace(self.review,**changes))

    def test_metadata_destination_denied_even_with_private_profile(self):
        self.deployments.upgrade()
        self.activate("https://[fd00:ec2::254]/v1","fd00:ec2::254")
        with self.assertRaises(DestinationError):
            self.register_destination()
        with self.assertRaises(DeploymentError):
            self.register()
        self.assertEqual(self.reserve().reason,"metering_denied")

    def ready(self):
        self.deployments.upgrade()
        self.activate()
        self.register_destination()
        self.register()
        result = self.reserve()
        self.assertEqual(result.reason,"reserved")
        return result.reservation

    def test_egress_denied_before_debit_and_old_standalone_paths_denied(self):
        item = self.ready()
        with patch("socket.socket",side_effect=AssertionError("unexpected network")), \
             patch.object(self.credentials,"_resolve_value",side_effect=AssertionError("unexpected secret")):
            self.assertEqual(self.reserve(payload(prompt="Hello private")).reason,"metering_denied")
            self.assertEqual(self.credentials.resolve(self.intent,item,self.raw,authorization=self.auth).reason,
                             "credential_denied")
            self.assertEqual(self.destinations.probe(self.intent,self.destination,item,self.raw,
                authorization=self.auth,ca_pem=self.ca).reason,"destination_denied")
        self.assertEqual(self.rows("SELECT input_tokens,output_tokens FROM real_reservations"),[(2048,7)])
        self.no_effects()

    def test_revocation_and_expiry_prevent_new_claims_and_cannot_renew(self):
        item = self.ready()
        with patch("dashboard.backend.real_model_deployment._now",return_value=self.review.expires_at), \
             patch("dashboard.backend.real_model_execution._tls_context"), \
             patch("socket.socket",side_effect=AssertionError("unexpected network")):
            self.assertEqual(self.reserve().reason,"metering_denied")
            self.assertEqual(self.run_call(item).reason,"execution_denied")
        self.deployments.revoke(self.intent,"chat")
        self.deployments.revoke(self.intent,"chat")
        with self.assertRaises(DeploymentError):
            self.register()
        with patch("dashboard.backend.real_model_execution._tls_context"), \
             patch("socket.socket",side_effect=AssertionError("unexpected network")):
            self.assertEqual(self.reserve().reason,"metering_denied")
            self.assertEqual(self.run_call(item).reason,"execution_denied")
        self.assertEqual(self.rows("SELECT active FROM real_private_deployments"),[(0,)])
        self.assertEqual(self.deployments.observe(self.intent,"chat").outcome,"review_not_confirmed")
        self.no_effects()

    def test_rotation_and_cross_scope_cannot_inherit_deployment(self):
        item = self.ready()
        old = self.intent
        foreign = replace(old,config=replace(old.config,scope_id="lab-two"))
        self.authority.approve(foreign)
        foreign_auth = "Bearer " + self.authority.issue(foreign,"agent-one")
        self.authority.transition(foreign,"agent-one","draft","active")
        self.authority.policy(foreign,"agent-one","chat",True)
        with patch("dashboard.backend.real_model_execution._tls_context"), \
             patch("socket.socket",side_effect=AssertionError("unexpected network")):
            self.assertEqual(self.executor.reserve_reviewed(foreign,self.raw,
                authorization=foreign_auth).reason,"metering_denied")
            self.assertEqual(self.run_call(item,authorization=foreign_auth).reason,"execution_denied")
        rotated = replace(old,config=replace(old.config,generation="7"*32))
        self.authority.approve(rotated,previous=old.config.generation)
        rotated_auth = "Bearer " + self.authority.issue(rotated,"agent-one")
        self.authority.transition(rotated,"agent-one","draft","active")
        self.authority.policy(rotated,"agent-one","chat",True)
        with patch("dashboard.backend.real_model_execution._tls_context"), \
             patch("socket.socket",side_effect=AssertionError("unexpected network")):
            self.assertEqual(self.executor.reserve_reviewed(rotated,self.raw,
                authorization=rotated_auth).reason,"metering_denied")
            self.assertEqual(self.run_call(item).reason,"authority_unavailable")
        self.assertEqual(self.rows("SELECT binding FROM real_private_deployments"),[(self.review.binding,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_reservations"),[(1,)])
        self.no_effects()

    def test_corrupt_or_downgraded_schema_fails_closed(self):
        item = self.ready()
        with closing(sqlite3.connect(self.dbdir / "model-approvals.sqlite")) as db, db:
            db.execute("UPDATE version SET schema_version=7")
        with patch("dashboard.backend.real_model_execution._tls_context"), \
             patch("socket.socket",side_effect=AssertionError("unexpected network")):
            self.assertEqual(self.reserve().reason,"authority_unavailable")
            self.assertEqual(self.run_call(item).reason,"authority_unavailable")
        self.no_effects()

    def mocked_exchange(self, item, candidate, *, change=None, cert=b"fixture-leaf"):
        """Controlled peer double, NO network, no claim of actual private IP traffic."""
        connection = MagicMock()
        connection.__enter__.return_value = connection
        connection.getpeercert.return_value = cert
        with patch("dashboard.backend.real_model_execution._tls_context"), \
             patch("dashboard.backend.real_model_execution._connect",return_value=connection) as connect, \
             patch.object(self.executor._credentials,"_resolve_value",return_value=("resolved",b"Bearer fixture-secret")), \
             patch("dashboard.backend.real_model_execution._read_response",
                   side_effect=change if change else lambda *_: json.dumps(candidate).encode()):
            result = self.run_call(item)
        self.assertEqual(connect.call_count,1)
        peer = connect.call_args.args[0]
        self.assertEqual((peer.address,peer.port,peer.path),("192.168.10.9",8443,"/v1/chat/completions"))
        return result, connection

    def mock_ready(self):
        self.deployments.upgrade()
        self.activate(pin=hashlib.sha256(b"fixture-leaf").hexdigest())
        self.register_destination()
        self.register()
        return self.reserve().reservation

    def test_private_route_joined_authorized_once_with_exact_wire(self):
        item = self.mock_ready()
        result,conn = self.mocked_exchange(item,vendor_response())
        self.assertEqual((result.reason,result.text),("response_released","Hello!"))
        self.assertEqual(conn.sendall.call_count,1)
        wire = conn.sendall.call_args.args[0]
        self.assertLessEqual(len(wire),vllm.PRIVATE_MAX_WIRE_BYTES)
        self.assertEqual(wire.split(b"\r\n\r\n",1)[1],prepare_request(self.intent,self.raw).body)
        self.assertIn(b"Authorization: Bearer fixture-secret",wire)
        self.assertEqual(self.rows("SELECT deployment_binding FROM real_private_dispatch_reviews"),[(self.review.binding,)])
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens FROM real_reconciliations"),[("settled",17,2)])
        with patch("dashboard.backend.real_model_execution._tls_context"), \
             patch("socket.socket",side_effect=AssertionError("unexpected retry")):
            self.assertEqual(self.run_call(item).reason,"attempt_already_claimed")
        projection = repr(result)+json.dumps(execution_evidence(result))+repr(self.review)
        for value in (self.review.binding,self.destination.address,self.review.leaf_der_sha256,
                      "fixture-secret","Hello!",vllm.VLLM_MODEL):
            self.assertNotIn(value,projection)

    def test_over_bound_usage_holds_scope_even_after_review_revocation(self):
        item = self.mock_ready()
        result,conn = self.mocked_exchange(item,vendor_response(o=1,output_ids=[15043]*8))
        self.assertEqual((result.reason,result.text),("usage_incident",None))
        self.assertEqual(conn.sendall.call_count,1)
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens FROM real_reconciliations"),
                         [("incident",2048,8)])
        self.assertEqual(self.reserve().reason,"usage_incident")
        self.deployments.revoke(self.intent,"chat")
        self.assertEqual(self.rows("SELECT state FROM real_reconciliations"),[("incident",)])

    def test_same_length_wrong_prompt_ids_retain_full_debit(self):
        item = self.mock_ready()
        altered = vendor_response(ids=[0]+HELLO_IDS[1:])
        result,conn = self.mocked_exchange(item,altered)
        self.assertEqual(result.reason,"usage_retained")
        self.assertEqual(conn.sendall.call_count,1)
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens FROM real_reconciliations"),[("retained",2048,7)])

    def test_revocation_after_send_settles_but_withholds_response(self):
        item = self.mock_ready()
        def receive(*_):
            self.deployments.revoke(self.intent,"chat")
            return json.dumps(vendor_response()).encode()
        result,conn = self.mocked_exchange(item,vendor_response(),change=receive)
        self.assertEqual(conn.sendall.call_count,1)
        self.assertEqual((result.reason,result.text),("response_withheld",None))
        self.assertEqual(self.rows("SELECT state FROM real_reconciliations"),[("settled",)])

    def test_pre_send_revocation_prevents_application_bytes(self):
        item = self.mock_ready()
        connection = MagicMock()
        connection.__enter__.return_value = connection
        connection.getpeercert.return_value = b"fixture-leaf"
        def connect(*_,**__):
            self.deployments.revoke(self.intent,"chat")
            return connection
        with patch("dashboard.backend.real_model_execution._tls_context"), \
             patch("dashboard.backend.real_model_execution._connect",side_effect=connect), \
             patch.object(self.executor._credentials,"_resolve_value",return_value=("resolved",b"Bearer fixture")):
            self.assertEqual(self.run_call(item).reason,"usage_retained")
        connection.sendall.assert_not_called()
        self.assertEqual(self.rows("SELECT state FROM real_reconciliations"),[("retained",)])

    def test_private_connection_failure_retains_and_never_reconnects_same_reservation(self):
        item = self.mock_ready()
        with patch("dashboard.backend.real_model_execution._tls_context"), \
             patch("dashboard.backend.real_model_execution._connect",side_effect=OSError) as connect, \
             patch.object(self.executor._credentials,"_resolve_value",return_value=("resolved",b"Bearer fixture")):
            self.assertEqual(self.run_call(item).reason,"usage_retained")
            self.assertEqual(self.run_call(item).reason,"attempt_already_claimed")
        self.assertEqual(connect.call_count,1)
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens FROM real_reconciliations"),[("retained",2048,7)])

    def tls_trial(self, wrong_pin=False):
        """Real loopback TLS fixture, disposable credentials, independently observed bytes."""
        self.deployments.upgrade()
        key, cert = self.root / "fixture.key", self.root / "fixture.pem"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","2",
                        "-subj","/CN=fixture.invalid","-addext","subjectAltName=IP:127.0.0.1",
                        "-keyout",str(key),"-out",str(cert)],capture_output=True,check=True,timeout=20)
        ca = cert.read_bytes()
        pin = hashlib.sha256(ssl.PEM_cert_to_DER_cert(ca.decode("ascii"))).hexdigest()
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert,key)
        # Prevent asynchronous TLS 1.3 session tickets from racing immediate
        # close when the reviewed leaf pin does not match.
        ctx.num_tickets = 0
        with socket.socket() as listener:
            listener.bind(("127.0.0.1",0))
            listener.listen(1)
            listener.settimeout(5)
            self.activate(f"https://127.0.0.1:{listener.getsockname()[1]}/v1",
                          "127.0.0.1",ca,"a"*64 if wrong_pin else pin)
            self.destinations.register(self.intent,self.destination,ca_pem=ca)
            self.deployments.register(self.intent,self.destination,self.review,ca_pem=ca)
            self.credentials.provision(self.intent,"chat",b"disposable-canary-key")
            item = self.reserve().reservation
            observed, errors = [], []
            canonical = prepare_request(self.intent,self.raw).body
            def serve():
                try:
                    with listener.accept()[0] as sock:
                        sock.settimeout(5)
                        with ctx.wrap_socket(sock,server_side=True) as conn:
                            wire = bytearray()
                            while b"\r\n\r\n" not in wire:
                                try:
                                    chunk = conn.recv(4096)
                                except OSError:
                                    if not wrong_pin or wire:
                                        raise
                                    chunk = b""
                                if not chunk:
                                    observed.append(bytes(wire))
                                    return
                                wire.extend(chunk)
                            while len(wire.split(b"\r\n\r\n",1)[1]) < len(canonical):
                                chunk = conn.recv(4096)
                                if not chunk:
                                    raise OSError
                                wire.extend(chunk)
                            observed.append(bytes(wire))
                            conn.sendall(response(json.dumps(vendor_response()).encode()))
                            try:
                                with conn.unwrap():
                                    pass
                            except OSError:
                                pass
                except Exception as exc:
                    errors.append(type(exc).__name__)
            worker = threading.Thread(target=serve,daemon=True)
            worker.start()
            with patch("socket.getaddrinfo",side_effect=AssertionError("unexpected DNS")):
                result = self.run_call(item)
            worker.join(6)
            self.assertFalse(worker.is_alive())
            self.assertEqual(errors,[])
            self.assertEqual(len(observed),1)
            if wrong_pin:
                self.assertEqual(observed,[b""])
                self.assertEqual(result.reason,"usage_retained")
            else:
                self.assertEqual(observed[0].split(b"\r\n\r\n",1)[1],canonical)
                self.assertIn(b"Authorization: Bearer disposable-canary-key",observed[0])
                self.assertEqual(result.reason,"response_released")
            self.assertEqual(self.rows("SELECT state FROM real_dispatch_attempts"),[("complete",)])

    @unittest.skipUnless(os.name == "posix" and shutil.which("openssl"),"POSIX private credentials and OpenSSL required")
    def test_actual_loopback_tls_matching_leaf_and_canary(self):
        self.tls_trial()

    @unittest.skipUnless(os.name == "posix" and shutil.which("openssl"),"POSIX private credentials and OpenSSL required")
    def test_actual_loopback_tls_wrong_leaf_zero_application_bytes(self):
        self.tls_trial(wrong_pin=True)
