"""Controlled local real-protocol effects, no vendor network or real key."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
import json
import os
import shutil
import ssl
import subprocess
from pathlib import Path
import socket
import sqlite3
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalStore, ApprovalError
from dashboard.backend.real_model_authority import RealApprovalStore, TrustedUsage
from dashboard.backend.real_model_credentials import RealCredentialStore
from dashboard.backend.real_model_destination import RealDestinationStore
from dashboard.backend.real_model_execution import ControlledRealModelExecutor, execution_evidence
from dashboard.backend.real_model_protocol import prepare_request, MeterReport, bind_meter
from dashboard.backend.test_real_model_contract import envelope, parse, payload
from dashboard.backend.test_real_model_destination import intent_for, review_for
from dashboard.backend.test_real_model_http import response


class ControlledExecutionTests(unittest.TestCase):
    def setUp(self):
        temporary=TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name).resolve()
        self.dbdir=self.root/"authority"
        self.dbdir.mkdir(mode=0o700)
        self.secret_dir=self.root/"secrets"
        self.secret_dir.mkdir(mode=0o700)
        ApprovalStore.initialize(self.dbdir)
        self.authority=RealApprovalStore(self.dbdir)
        self.authority.upgrade()
        self.authority.upgrade_reservations()
        self.authority.upgrade_reconciliation()
        self.credentials=RealCredentialStore(self.authority,self.secret_dir)
        self.credentials.upgrade()
        self.destinations=RealDestinationStore(self.authority)
        self.destinations.upgrade()
        self.executor=ControlledRealModelExecutor(self.authority,self.secret_dir)
        self.raw=payload()

    def rows(self,query):
        with closing(sqlite3.connect(self.dbdir/"model-approvals.sqlite")) as db:
            return db.execute(query).fetchall()

    def setup_intent(self,endpoint="http://127.0.0.1:8080/v1",upstream="self_hosted",address="127.0.0.1",ca=None,bearer=False):
        if bearer:
            config=envelope(upstream=upstream)
            config["config"]["routes"][0].update(endpoint=endpoint,credential_ref="secret:fixture")
            config["reviews"][0]["authentication"]="bearer"
            self.intent=parse(config)
        else:
            self.intent=intent_for(endpoint,upstream)
        self.destination=review_for(self.intent,address,ca)
        self.authority.approve(self.intent)
        self.auth="Bearer "+self.authority.issue(self.intent,"agent-one")
        self.authority.transition(self.intent,"agent-one","draft","active")
        self.authority.policy(self.intent,"agent-one","chat",True)
        self.destinations.register(self.intent,self.destination,ca_pem=ca)
        self.prepared=prepare_request(self.intent,self.raw)
        p=self.prepared
        self.report=MeterReport(p.approval_binding,p.route_id,p.request_sha256,p.body_sha256,"1"*64,11)
        self.bound=bind_meter(self.intent,self.raw,p,self.report)
        self.item=self.reserve()
        self.ca=ca

    def reserve(self):
        result=self.authority.reserve(self.intent,self.raw,authorization=self.auth,bound=self.bound)
        self.assertEqual(result.reason,"reserved")
        return result.reservation

    def run_call(self,**kwargs):
        args=dict(intent=self.intent,raw=self.raw,authorization=self.auth,meter_report=self.report,
                  reservation=self.item,destination=self.destination,ca_pem=self.ca)
        return self.executor.execute(**(args|kwargs))

    def candidate(self,i=5,o=2):
        return json.dumps({"id":"private-provider-id","object":"chat.completion","created":1,
            "model":self.intent.config.routes[0].model,"choices":[{"index":0,"finish_reason":"stop",
            "message":{"role":"assistant","content":"private-output"}}],
            "usage":{"prompt_tokens":i,"completion_tokens":o,"total_tokens":i+o}}).encode()

    def check_claims(self,state,settlement):
        self.assertEqual(self.rows("SELECT state FROM real_dispatch_attempts"),[(state,)])
        self.assertEqual(self.rows("SELECT state FROM real_credential_claims"),[("none",)])
        self.assertEqual(self.rows("SELECT binding FROM real_peer_attempts"),[(self.destination.binding,)])
        self.assertEqual(self.rows("SELECT state FROM real_reconciliations"),[(settlement,)] if settlement else [])

    def test_explicit_migration_and_no_network_before_upgrade(self):
        self.setup_intent()
        before=self.rows("SELECT * FROM real_reservations")
        with patch("socket.socket",side_effect=AssertionError("unexpected network")):
            self.assertEqual(self.run_call().reason,"authority_unavailable")
        self.executor.upgrade()
        self.executor.upgrade()
        self.destinations.upgrade()
        self.assertEqual(self.rows("SELECT schema_version FROM version"),[(7,)])
        self.assertEqual(self.rows("SELECT * FROM real_reservations"),before)
        self.assertEqual(self.rows("SELECT * FROM real_dispatch_attempts"),[])

    def test_wrong_binding_identity_policy_and_meter_no_claim(self):
        self.executor.upgrade()
        self.setup_intent()
        with patch("socket.socket",side_effect=AssertionError("unexpected network")):
            for changes in ({"authorization":"Bearer invalid"},
                            {"meter_report":replace(self.report,body_sha256="0"*64)},
                            {"meter_report":replace(self.report,input_tokens_upper_bound=10)},
                            {"raw":self.raw+b" "},
                            {"reservation":replace(self.item,reservation_id="0"*32)},
                            {"destination":replace(self.destination,address="127.0.0.2")}):
                self.assertEqual(self.run_call(**changes).reason,"execution_denied")
            self.authority.policy(self.intent,"agent-one","chat",False)
            self.assertEqual(self.run_call().reason,"execution_denied")
        self.assertEqual(self.rows("SELECT * FROM real_dispatch_attempts"),[])

    def test_external_commercial_denied_before_claim(self):
        self.executor.upgrade()
        with patch("dashboard.backend.real_model_destination._tls_context",return_value=None):
            self.setup_intent("https://model.example.invalid/v1","commercial","8.8.8.8",b"unused")
        with patch("socket.socket",side_effect=AssertionError("unexpected network")), \
             patch.object(self.executor._credentials,"_resolve_value",side_effect=AssertionError("unexpected secret")):
            self.assertEqual(self.run_call().reason,"execution_denied")
        self.assertEqual(self.rows("SELECT * FROM real_dispatch_attempts"),[])

    def test_legacy_probe_or_credential_claim_cannot_upgrade_to_dispatch(self):
        self.executor.upgrade()
        self.setup_intent()
        with patch("dashboard.backend.real_model_destination._connect",side_effect=OSError("fixture")):
            self.assertEqual(self.destinations.probe(self.intent,self.destination,self.item,self.raw,
                authorization=self.auth).reason,"peer_unavailable")
        with patch("socket.socket",side_effect=AssertionError("unexpected network")):
            self.assertEqual(self.run_call().reason,"attempt_already_claimed")
            self.item=self.reserve()
            self.assertEqual(self.credentials.resolve(self.intent,self.item,self.raw,
                authorization=self.auth).reason,"credential_not_required")
            self.assertEqual(self.run_call().reason,"attempt_already_claimed")
        self.assertEqual(self.rows("SELECT * FROM real_dispatch_attempts"),[])

    def test_failed_connection_retains_and_duplicate_never_retries(self):
        self.executor.upgrade()
        self.setup_intent()
        with patch("dashboard.backend.real_model_execution._connect",side_effect=OSError("private-sentinel")) as conn:
            self.assertEqual(self.run_call().reason,"usage_retained")
            self.assertEqual(self.run_call().reason,"attempt_already_claimed")
        self.assertEqual(conn.call_count,1)
        self.check_claims("complete","retained")
        self.assertEqual(self.rows("SELECT input_tokens,output_tokens,cost_microusd FROM real_reconciliations"),
                         [(11,7,0)])

    def test_concurrent_claims_single_connection_and_durable_retention(self):
        self.executor.upgrade()
        self.setup_intent()
        with patch("dashboard.backend.real_model_execution._connect",side_effect=OSError("fixture")) as conn:
            with ThreadPoolExecutor(max_workers=8) as pool:
                outcomes=list(pool.map(lambda _:self.run_call().reason,range(12)))
        self.assertEqual(conn.call_count,1)
        self.assertEqual(outcomes.count("usage_retained"),1)
        self.assertTrue(set(outcomes)<={"usage_retained","attempt_already_claimed","authority_unavailable"})
        self.check_claims("complete","retained")

    def test_process_interruption_leaves_claim_and_full_reserved_debit(self):
        self.executor.upgrade()
        self.setup_intent()
        with patch("dashboard.backend.real_model_execution._connect",side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.run_call()
        self.check_claims("claimed",None)
        # A fresh executor cannot retry and direct reconciliation cannot reduce
        # the debit while the ephemeral joined claim is missing.
        self.executor=ControlledRealModelExecutor(RealApprovalStore(self.dbdir),self.secret_dir)
        usage=TrustedUsage(self.item.reservation_id,self.intent.binding,self.item.plan.request_sha256,
                           "1"*64,"2"*64,1,1,0)
        self.assertEqual(self.authority.reconcile(self.intent,self.item,usage=usage).reason,"reconciliation_denied")
        with patch("socket.socket",side_effect=AssertionError("unexpected network")):
            self.assertEqual(self.run_call().reason,"attempt_already_claimed")

    def test_revocation_after_connect_prevents_write(self):
        self.executor.upgrade()
        self.setup_intent()
        from unittest.mock import MagicMock
        connection=MagicMock()
        connection.__enter__.return_value=connection
        def connect(*args,**kwargs):
            self.authority.transition(self.intent,"agent-one","active","suspended")
            return connection
        with patch("dashboard.backend.real_model_execution._connect",side_effect=connect):
            self.assertEqual(self.run_call().reason,"usage_retained")
        connection.sendall.assert_not_called()
        self.check_claims("complete","retained")

    def local_call(self,kind,tls=False):
        self.executor.upgrade()
        with socket.socket() as listener:
            listener.bind(("127.0.0.1",0))
            listener.listen(1)
            listener.settimeout(5)
            context=None
            ca=None
            if tls:
                key=self.root/"fixture.key"
                cert=self.root/"fixture.pem"
                subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","2",
                    "-subj","/CN=fixture.invalid","-addext","subjectAltName=IP:127.0.0.1",
                    "-keyout",str(key),"-out",str(cert)],check=True,capture_output=True,timeout=20)
                ca=cert.read_bytes()
                context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                context.load_cert_chain(cert,key)
            scheme="https" if tls else "http"
            self.setup_intent(f"{scheme}://127.0.0.1:{listener.getsockname()[1]}/v1",ca=ca,bearer=tls)
            if tls and kind!="missing":
                self.credentials.provision(self.intent,"chat",b"disposable-execution-key")
            if kind=="missing":
                with patch("socket.socket",side_effect=AssertionError("unexpected network")):
                    return self.run_call()

            received=[]
            errors=[]
            def serve():
                try:
                    with listener.accept()[0] as raw_conn:
                        raw_conn.settimeout(5)
                        conn=context.wrap_socket(raw_conn,server_side=True) if tls else raw_conn
                        with conn:
                            data=bytearray()
                            while b"\r\n\r\n" not in data:
                                chunk=conn.recv(4096)
                                if not chunk: raise OSError("fixture")
                                data.extend(chunk)
                            header,body=bytes(data).split(b"\r\n\r\n",1)
                            while len(body)<len(self.prepared.body):
                                chunk=conn.recv(4096)
                                if not chunk: raise OSError("fixture")
                                body+=chunk
                            received.append((header,body))
                            if kind=="revoke":
                                self.authority.revoke(self.intent)
                            if kind=="over":
                                wire=response(self.candidate(12,2))
                            elif kind=="malformed":
                                wire=response(b'{"invalid":true}')
                            else:
                                wire=response(self.candidate())
                            conn.sendall(wire)
                            if tls:
                                try:
                                    with conn.unwrap():
                                        pass
                                except OSError:
                                    pass
                except Exception as exc:
                    errors.append(type(exc).__name__)
            thread=threading.Thread(target=serve,daemon=True)
            thread.start()
            with patch("socket.getaddrinfo",side_effect=AssertionError("DNS forbidden")):
                result=self.run_call()
            thread.join(6)
            self.assertFalse(thread.is_alive())
            self.assertEqual(errors,[])
            self.assertEqual(len(received),1)
            self.assertEqual(received[0][1],self.prepared.body)
            if tls:
                self.assertIn(b"Authorization: Bearer disposable-execution-key",received[0][0])
            else:
                self.assertNotIn(b"Authorization:",received[0][0])
            return result

    def test_actual_local_effect_settles_before_private_text_release(self):
        result=self.local_call("success")
        self.assertEqual((result.reason,result.text),("response_released","private-output"))
        self.check_claims("complete","settled")
        self.assertEqual(self.rows("SELECT input_tokens,output_tokens,cost_microusd FROM real_reconciliations"),[(5,2,0)])
        public=repr(result)+json.dumps(execution_evidence(result))
        self.assertNotIn("private-output",public)
        self.assertNotIn("private-provider-id",public)
        self.assertNotIn(self.prepared.body_sha256,public)
        self.assertEqual(self.authority.reconcile(self.intent,self.item).reason,"reconciliation_denied")

    def test_actual_overbound_effect_holds_scope_without_text(self):
        result=self.local_call("over")
        self.assertEqual((result.reason,result.text),("usage_incident",None))
        self.check_claims("complete","incident")
        self.assertEqual(self.authority.reserve(self.intent,self.raw,authorization=self.auth,
                                              bound=self.bound).reason,"usage_incident")

    def test_actual_malformed_response_retains(self):
        result=self.local_call("malformed")
        self.assertEqual((result.reason,result.text),("usage_retained",None))
        self.check_claims("complete","retained")

    def test_revoked_during_response_settles_but_withholds_text(self):
        result=self.local_call("revoke")
        self.assertEqual((result.reason,result.text),("response_withheld",None))
        self.check_claims("complete","settled")


    @unittest.skipUnless(os.name=="posix" and shutil.which("openssl"),"POSIX scoped credential and OpenSSL required")
    def test_actual_tls_joined_credential_and_settlement(self):
        result=self.local_call("success",tls=True)
        self.assertEqual((result.reason,result.text),("response_released","private-output"))
        self.assertEqual(self.rows("SELECT state FROM real_credential_claims"),[("resolved",)])
        self.assertEqual(self.rows("SELECT state FROM real_dispatch_attempts"),[("complete",)])
        self.assertEqual(self.rows("SELECT state FROM real_reconciliations"),[("settled",)])
        self.assertNotIn("disposable-execution-key",repr(result)+json.dumps(execution_evidence(result)))

    @unittest.skipUnless(shutil.which("openssl"),"OpenSSL needed for disposable TLS fixture")
    def test_missing_credential_claim_is_retained_without_connection(self):
        result=self.local_call("missing",tls=True)
        self.assertEqual((result.reason,result.text),("credential_unavailable",None))
        self.assertEqual(self.rows("SELECT state FROM real_credential_claims"),[("unavailable",)])
        self.assertEqual(self.rows("SELECT state FROM real_dispatch_attempts"),[("complete",)])
        self.assertEqual(self.rows("SELECT state FROM real_reconciliations"),[("retained",)])

    def test_cross_scope_token_and_v7_downgrade_fail_closed(self):
        self.executor.upgrade()
        self.setup_intent()
        other=intent_for("http://127.0.0.1:8080/v1",scope="lab-two")
        self.authority.approve(other)
        foreign="Bearer "+self.authority.issue(other,"agent-one")
        self.authority.transition(other,"agent-one","draft","active")
        self.authority.policy(other,"agent-one","chat",True)
        with patch("socket.socket",side_effect=AssertionError("unexpected network")):
            self.assertEqual(self.run_call(authorization=foreign).reason,"execution_denied")
            with closing(sqlite3.connect(self.dbdir/"model-approvals.sqlite")) as db,db:
                db.execute("UPDATE version SET schema_version=6")
            self.assertEqual(self.run_call().reason,"authority_unavailable")
        self.assertEqual(self.rows("SELECT * FROM real_dispatch_attempts"),[])

    def test_settlement_unavailable_withholds_and_keeps_full_reservation(self):
        from dashboard.backend.real_model_authority import ReconciliationResult
        with patch.object(self.authority,"_reconcile",return_value=ReconciliationResult("authority_unavailable")):
            result=self.local_call("success")
        self.assertEqual((result.reason,result.text),("authority_unavailable",None))
        self.check_claims("sent",None)
        self.assertEqual(self.rows("SELECT input_tokens,output_tokens FROM real_reservations"),[(11,7)])
        with patch("socket.socket",side_effect=AssertionError("unexpected network")):
            self.assertEqual(self.run_call().reason,"attempt_already_claimed")
