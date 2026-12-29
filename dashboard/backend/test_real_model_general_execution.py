"""Joined general DIY effects, only controlled artifacts and disposable local TLS."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
import hashlib
import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import unittest
from unittest.mock import patch

from dashboard.backend import test_real_model_egress as fixtures
from dashboard.backend import real_model_egress as eg
from dashboard.backend.real_model_authority import TrustedUsage, RealApprovalStore
from dashboard.backend.real_model_execution import ControlledRealModelExecutor, execution_evidence
from dashboard.backend.real_model_protocol import MeterReport, prepare_request, parse_response
from dashboard.backend.test_real_model_general_admission import _Fixture, KEY
from dashboard.backend.test_real_model_commercial_execution import _PeerDouble, LEAF
from dashboard.backend.test_real_model_http import response
from dashboard.backend.test_real_model_vllm import vendor_response
from dashboard.backend.test_real_model_contract import envelope, parse

_SOCKET = socket.socket
_CONNECT_TARGET = "dashboard.backend.real_model_execution._connect"


class _ExecutionFixture(_Fixture):
    def setUp(self):
        super().setUp()
        self.ca = fixtures.TEST_CA
        self.set_peer(self.ca, hashlib.sha256(LEAF).hexdigest())

    def set_peer(self, ca, leaf, **consent_updates):
        self.ca = ca
        self.destination = replace(self.destination, ca_sha256=hashlib.sha256(ca).hexdigest())
        self.deployment = replace(self.deployment, destination_binding=self.destination.binding,
                                  leaf_der_sha256=leaf)
        self.consent = replace(self.consent, destination_binding=self.destination.binding,
                               deployment_binding=self.deployment.binding, **consent_updates)

    def register(self, **overrides):
        return super().register(**({"ca_pem": self.ca} | overrides))

    def ready(self):
        self.upgrade_review()
        self.provision()
        result = self.reserve()
        self.assertEqual(result.reason, "reserved")
        return result.reservation

    def run_call(self, item, *, executor=None, **overrides):
        args = dict(intent=self.intent, raw=self.raw, authorization=self.auth,
                    reservation=item, destination=self.destination, ca_pem=self.ca,
                    tokenizer_json=fixtures.TOKENIZER, tokenizer_config=fixtures.CONFIG)
        return (executor or self.executor).execute_general(**(args | overrides))

    def no_claim(self):
        for table in ("real_credential_claims", "real_peer_attempts",
                      "real_dispatch_attempts", "real_reconciliations"):
            self.assertEqual(self.rows("SELECT * FROM " + table), [])

    def assert_retained(self):
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens,cost_microusd FROM real_reconciliations"),
                         [("retained",2048,7,0)])
        self.assertEqual(self.rows("SELECT state FROM real_dispatch_attempts"),[("complete",)])

    def exchange(self, item, *, obj=None, wire=None, leaf=LEAF, on_connect=None, on_receive=None):
        obj = vendor_response(ids=list(self.ids)) if obj is None else obj
        conn = _PeerDouble(response(json.dumps(obj).encode()) if wire is None else wire,
                           leaf=leaf,on_receive=on_receive)
        def connect(peer, context, *, deadline):
            self.assertEqual((peer.address,peer.host,peer.path,peer.scheme),
                             ("127.0.0.1","127.0.0.1","/v1/chat/completions","https"))
            self.assertTrue(context.check_hostname)
            # Actual DB effects independently observed before connect.
            self.assertEqual(self.rows("SELECT state FROM real_dispatch_attempts"),[("claimed",)])
            self.assertEqual(self.rows("SELECT state FROM real_credential_claims"),[("resolved",)])
            self.assertEqual(self.rows("SELECT binding FROM real_peer_attempts"),[(self.destination.binding,)])
            if on_connect:
                on_connect()
            return conn
        with patch(_CONNECT_TARGET,side_effect=connect) as effect:
            result = self.run_call(item)
            self.assertEqual(effect.call_count,1)
        return result,conn


class GeneralExecutionDenialTests(_ExecutionFixture,unittest.TestCase):
    def test_unreserved_and_pre_v12_never_connect(self):
        self.store.upgrade()
        self.register()
        prepared = prepare_request(self.intent,self.raw)
        from dashboard.backend.real_model_authority import CommittedReservation
        from dashboard.backend.real_model_contract import TrustedInputBound, plan_reservation
        from dashboard.backend.model_gateway_contract import TrustedAgent, RoutePolicyDecision
        gen = self.intent.config.generation
        bound = TrustedInputBound(self.intent.binding,"chat",prepared.request_sha256,
                                  fixtures.vllm.GENERAL_METER_REVIEW,2048)
        plan = plan_reservation(self.intent,self.raw,active_binding=self.intent.binding,
            agent=TrustedAgent(self.intent.config.scope_id,gen,"agent-one",True),
            decision=RoutePolicyDecision(self.intent.config.scope_id,gen,"agent-one","chat",True),bound=bound).plan
        item = CommittedReservation("a"*32,plan)
        with patch(_CONNECT_TARGET,side_effect=AssertionError("unexpected connect")):
            self.assertEqual(self.run_call(item).reason,"authority_unavailable")
            self.store.upgrade_admission()
            self.assertEqual(self.run_call(item).reason,"execution_denied")
        self.no_claim()
        self.sockets.assert_not_called()
        self.dns.assert_not_called()


@unittest.skipUnless(os.name=="posix","protected bearer file backend requires POSIX")
class GeneralExecutionTests(_ExecutionFixture,unittest.TestCase):
    def test_exact_response_reconciliation_and_no_generic_release(self):
        item = self.ready()
        prepared = prepare_request(self.intent,self.raw)
        report = MeterReport(self.intent.binding,"chat",prepared.request_sha256,prepared.body_sha256,
                             fixtures.vllm.GENERAL_METER_REVIEW,2048)
        self.assertEqual(self.executor.execute(self.intent,self.raw,authorization=self.auth,meter_report=report,
                       reservation=item,destination=self.destination,ca_pem=self.ca).reason,"execution_denied")
        self.assertEqual(self.executor.execute_reviewed(self.intent,self.raw,authorization=self.auth,
                       reservation=item,destination=self.destination,ca_pem=self.ca).reason,"execution_denied")
        self.assertEqual(parse_response(self.intent,self.raw,prepared,item,
            json.dumps(vendor_response(ids=self.ids)).encode()).outcome,"response_denied")
        self.assertEqual(self.credentials.resolve(self.intent,item,self.raw,authorization=self.auth).reason,
                         "credential_denied")
        self.assertEqual(self.destinations.probe(self.intent,self.destination,item,self.raw,
            authorization=self.auth,ca_pem=self.ca).reason,"destination_denied")
        self.assertEqual(self.authority.reconcile(self.intent,item).reason,"reconciliation_denied")
        result,conn = self.exchange(item)
        self.assertEqual((result.reason,result.text),("response_released","Hello!"))
        self.assertEqual(len(conn.sent),1)
        head,body = conn.sent[0].split(b"\r\n\r\n",1)
        self.assertTrue(head.startswith(b"POST /v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1:8443\r\n"))
        self.assertIn(b"Authorization: Bearer "+KEY,head)
        self.assertEqual(body,prepared.body)
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens,cost_microusd FROM real_reconciliations"),
                         [("settled",3,2,0)])
        self.assertEqual(self.rows("SELECT state FROM real_dispatch_attempts"),[("complete",)])
        self.assertEqual(self.reserve().reason,"budget_denied")
        self.assertEqual(self.run_call(item).reason,"attempt_already_claimed")
        projection = repr(result)+json.dumps(execution_evidence(result))
        for marker in (KEY.decode(),"Hello!",self.auth,self.consent.binding,self.destination.address,
                       item.reservation_id,prepared.body_sha256):
            self.assertNotIn(marker,projection)
        self.sockets.assert_not_called()
        self.dns.assert_not_called()

    def test_exact_request_identity_review_artifacts_peer_and_link_required(self):
        item = self.ready()
        for overrides in ({"raw":self.raw+b" "},{"authorization":"Bearer "+"x"*43},
                          {"destination":replace(self.destination,address="127.0.0.2")},
                          {"ca_pem":b"wrong"},{"tokenizer_json":fixtures.TOKENIZER+b" "},
                          {"tokenizer_config":b""},{"reservation":replace(item,reservation_id="b"*32)}):
            with self.subTest(overrides=list(overrides)):
                self.assertEqual(self.run_call(item,**overrides).reason,"execution_denied")
        self.ids = [24,42,71]
        self.assertEqual(self.run_call(item).reason,"execution_denied")
        self.ids = [23,42,71]
        self.change("UPDATE real_general_egress_reservation_reviews SET key_binding=?",("f"*64,))
        self.assertEqual(self.run_call(item).reason,"execution_denied")
        self.no_claim()

    def test_concurrent_one_claim_before_one_send(self):
        item = self.ready()
        conn = _PeerDouble(response(json.dumps(vendor_response(ids=self.ids)).encode()))
        with patch(_CONNECT_TARGET,return_value=conn) as connect, ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _:self.run_call(item),range(6)))
        self.assertEqual([r.reason for r in results].count("response_released"),1)
        self.assertEqual([r.reason for r in results].count("attempt_already_claimed"),5)
        self.assertEqual(connect.call_count,1)
        self.assertEqual(len(conn.sent),1)
        for table in ("real_credential_claims","real_peer_attempts","real_dispatch_attempts","real_reconciliations"):
            self.assertEqual(self.rows("SELECT count(*) FROM "+table),[(1,)])

    def test_atomic_claim_rollback_no_connect(self):
        item = self.ready()
        self.change("""CREATE TRIGGER fail_dispatch BEFORE INSERT ON real_dispatch_attempts
            BEGIN SELECT RAISE(ABORT,'synthetic fixture'); END""")
        self.assertEqual(self.run_call(item).reason,"authority_unavailable")
        self.no_claim()
        self.change("DROP TRIGGER fail_dispatch")
        self.assertEqual(self.exchange(item)[0].reason,"response_released")

    def test_tampered_slot_consumes_claim_without_connect(self):
        item = self.ready()
        slot, = self.secrets.iterdir()
        slot.write_bytes(slot.read_bytes()+b"tamper")
        self.assertEqual(self.run_call(item).reason,"credential_unavailable")
        self.assertEqual(self.rows("SELECT state FROM real_credential_claims"),[("unavailable",)])
        self.assert_retained()
        self.assertEqual(self.run_call(item).reason,"attempt_already_claimed")
        self.sockets.assert_not_called()

    def test_copied_slot_wrong_root_consumes_claim_without_connect(self):
        item = self.ready()
        other = self.root/"different"
        other.mkdir(mode=0o700)
        slot, = self.secrets.iterdir()
        shutil.copy2(slot,other/slot.name)
        executor = ControlledRealModelExecutor(self.authority,other)
        self.assertEqual(self.run_call(item,executor=executor).reason,"credential_unavailable")
        self.assert_retained()
        self.sockets.assert_not_called()

    def test_slot_deleted_between_claim_and_send(self):
        item = self.ready()
        result,conn = self.exchange(item,on_connect=lambda:next(self.secrets.iterdir()).unlink())
        self.assertEqual(result.reason,"usage_retained")
        self.assertEqual(conn.sent,[])
        self.assert_retained()

    def test_native_id_drift_between_claim_and_send(self):
        item = self.ready()
        result,conn = self.exchange(item,on_connect=lambda:setattr(self,"ids",[24,42,71]))
        self.assertEqual(result.reason,"usage_retained")
        self.assertEqual(conn.sent,[])
        self.assert_retained()

    def test_wire_ceiling_includes_headers_and_key(self):
        prepared = prepare_request(self.intent,self.raw)
        self.consent = replace(self.consent,wire_ceiling_bytes=len(prepared.body)+1)
        item = self.ready()
        result,conn = self.exchange(item)
        self.assertEqual(result.reason,"usage_retained")
        self.assertEqual(conn.sent,[])
        self.assert_retained()

    def test_wrong_leaf_zero_application_bytes(self):
        item = self.ready()
        result,conn = self.exchange(item,leaf=b"wrong")
        self.assertEqual(result.reason,"usage_retained")
        self.assertEqual(conn.sent,[])
        self.assert_retained()

    def test_outage_consumes_claim_no_retry(self):
        item = self.ready()
        with patch(_CONNECT_TARGET,side_effect=OSError("synthetic outage")) as connect:
            self.assertEqual(self.run_call(item).reason,"usage_retained")
            self.assertEqual(self.run_call(item).reason,"attempt_already_claimed")
        self.assertEqual(connect.call_count,1)
        self.assert_retained()
        self.assertEqual(self.reserve().reason,"budget_denied")

    def test_same_count_different_prompt_ids_retains(self):
        item = self.ready()
        result,conn = self.exchange(item,obj=vendor_response(ids=[24,42,71]))
        self.assertEqual((result.reason,result.text),("usage_retained",None))
        self.assertEqual(len(conn.sent),1)
        self.assert_retained()

    def test_inconsistent_usage_retains(self):
        item = self.ready()
        result,conn = self.exchange(item,obj=vendor_response(i=2,ids=self.ids))
        self.assertEqual((result.reason,result.text),("usage_retained",None))
        self.assertEqual(len(conn.sent),1)
        self.assert_retained()

    def test_unknown_native_fields_retain(self):
        item = self.ready()
        obj = vendor_response(ids=self.ids)
        obj["choices"][0]["message"]["tool_calls"] = [{"id":"fixture"}]
        result,conn = self.exchange(item,obj=obj)
        self.assertEqual((result.reason,result.text),("usage_retained",None))
        self.assertEqual(len(conn.sent),1)
        self.assert_retained()

    def test_http_redirect_retains_no_fallback(self):
        item = self.ready()
        result,conn = self.exchange(item,wire=response(b"{}",status=b"HTTP/1.1 302 Found",
                                    extra=b"Location: https://example.invalid\r\n"))
        self.assertEqual((result.reason,result.text),("usage_retained",None))
        self.assertEqual(len(conn.sent),1)
        self.assert_retained()
        self.dns.assert_not_called()

    def test_native_valid_over_bound_records_incident(self):
        item = self.ready()
        result,conn = self.exchange(item,obj=vendor_response(ids=self.ids,output_ids=[10]*8))
        self.assertEqual((result.reason,result.text),("usage_incident",None))
        self.assertEqual(len(conn.sent),1)
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens,cost_microusd FROM real_reconciliations"),
                         [("incident",2048,8,0)])
        self.assertEqual(self.reserve().reason,"usage_incident")
        rotated = self.rotated_intent()
        self.activate(rotated,previous=self.intent.config.generation)
        destination,deployment,consent = self.review_for(rotated,consent="b"*64)
        with self.assertRaises(eg.EgressReviewError):
            self.register(intent=rotated,destination=destination,deployment=deployment,consent=consent)

    def test_current_policy_revoked_before_claim(self):
        item = self.ready()
        self.authority.policy(self.intent,"agent-one","chat",False)
        self.assertEqual(self.run_call(item).reason,"execution_denied")
        self.no_claim()

    def test_review_revoked_before_send_retains(self):
        item = self.ready()
        result,conn = self.exchange(item,on_connect=lambda:self.store.revoke(self.intent,"chat"))
        self.assertEqual((result.reason,result.text),("usage_retained",None))
        self.assertEqual(conn.sent,[])
        self.assert_retained()

    def test_review_revoked_after_send_settles_withholds(self):
        item = self.ready()
        result,conn = self.exchange(item,on_receive=lambda:self.store.revoke(self.intent,"chat"))
        self.assertEqual((result.reason,result.text),("response_withheld",None))
        self.assertEqual(len(conn.sent),1)
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens FROM real_reconciliations"),
                         [("settled",3,2)])
        self.assertEqual(self.rows("SELECT active FROM real_general_egress_reviews"),[(0,)])

    def test_consent_expired_after_send_settles_withholds(self):
        item = self.ready()
        with patch.object(eg,"_now",return_value=self.consent.reviewed_at) as clock:
            result,conn = self.exchange(item,on_receive=lambda:setattr(clock,"return_value",self.consent.expires_at))
        self.assertEqual((result.reason,result.text),("response_withheld",None))
        self.assertEqual(len(conn.sent),1)
        self.assertEqual(self.rows("SELECT state FROM real_reconciliations"),[("settled",)])

    def test_approval_revoked_after_send_settles_withholds(self):
        item = self.ready()
        result,conn = self.exchange(item,on_receive=lambda:self.authority.revoke(self.intent))
        self.assertEqual((result.reason,result.text),("response_withheld",None))
        self.assertEqual(len(conn.sent),1)
        self.assertEqual(self.rows("SELECT state FROM real_reconciliations"),[("settled",)])

    def rotated_intent(self):
        data = envelope(upstream="self_hosted")
        route = data["config"]["routes"][0]
        source = self.intent.config.routes[0]
        route.update(model=source.model,endpoint=source.endpoint,credential_ref=source.credential_ref)
        route["limits"].update(max_input_tokens=2048,max_output_tokens=20,max_total_tokens=6204)
        data["reviews"][0].update(authentication="bearer",meter_review_sha256=fixtures.vllm.GENERAL_METER_REVIEW,
                                   pricing_review_sha256=fixtures.vllm.GENERAL_PRICING_REVIEW)
        data["config"]["generation"] = "b"*32
        return parse(data)

    def test_approval_rotation_after_send_settles_withholds(self):
        item = self.ready()
        rotated = self.rotated_intent()
        result,conn = self.exchange(item,on_receive=lambda:self.activate(rotated,previous=self.intent.config.generation))
        self.assertEqual((result.reason,result.text),("response_withheld",None))
        self.assertEqual(len(conn.sent),1)
        self.assertEqual(self.rows("SELECT generation,input_tokens,output_tokens FROM real_reservations"),
                         [(self.intent.config.generation,2048,7)])
        self.assertEqual(self.rows("SELECT state FROM real_reconciliations"),[("settled",)])

    def test_policy_revoked_after_claim_before_send(self):
        item = self.ready()
        result,conn = self.exchange(item,on_connect=lambda:self.authority.policy(
            self.intent,"agent-one","chat",False))
        self.assertEqual((result.reason,result.text),("usage_retained",None))
        self.assertEqual(conn.sent,[])
        self.assert_retained()

    def test_policy_revoked_after_send_settles_withholds(self):
        item = self.ready()
        result,conn = self.exchange(item,on_receive=lambda:self.authority.policy(
            self.intent,"agent-one","chat",False))
        self.assertEqual((result.reason,result.text),("response_withheld",None))
        self.assertEqual(len(conn.sent),1)
        self.assertEqual(self.rows("SELECT state FROM real_reconciliations"),[("settled",)])

    def crash_trial(self, after_send):
        item = self.ready()
        script = """
import json, os, sys
from pathlib import Path
from unittest.mock import Mock, patch
from dashboard.backend import real_model_preflight as pf, real_model_vllm as vllm
from dashboard.backend.real_model_authority import RealApprovalStore, CommittedReservation
from dashboard.backend.real_model_contract import ReservationPlan
from dashboard.backend.real_model_execution import ControlledRealModelExecutor
from dashboard.backend.test_real_model_egress import intent, ARTIFACTS, TOKENIZER, CONFIG, TEST_CA
from dashboard.backend.test_real_model_destination import review_for
d = json.load(sys.stdin)
selected = intent()
raw = bytes.fromhex(d['raw'])
item = CommittedReservation(d['id'],ReservationPlan(**d['plan']))
executor = ControlledRealModelExecutor(RealApprovalStore(Path(d['db'])),Path(d['secrets']))
tokenizer = Mock(truncation=None,padding=None)
tokenizer.get_vocab_size.return_value = vllm.VOCAB_SIZE
tokenizer.encode.side_effect = lambda text, *, add_special_tokens: Mock(
    ids=list(vllm.PRIVATE_CANARY_IDS) if text=='Hello' else d['ids'])
loader = Mock()
loader.from_str.return_value = tokenizer
env = Mock()
env.return_value.from_string.return_value.render.side_effect = (
    lambda *, messages, add_generation_prompt, **kw: messages[0]['content'])
class FixtureConnection:
    def __enter__(self): return self
    def __exit__(self,*_): pass
    def getpeercert(self,*,binary_form): return b'fixture-leaf'
    def settimeout(self,_): pass
    def sendall(self,_):
        # Independent synthetic send count only, not the actual wire/key.
        with open(d['effect'],'xb') as file:
            file.write(b'sent')
            file.flush()
            os.fsync(file.fileno())
        os._exit(19)
def connect(*args,**kwargs):
    if d['after_send']: return FixtureConnection()
    os._exit(19)
with patch.object(pf,'_runtime',return_value=(loader,object(),env)), patch.object(vllm,'MODEL_ARTIFACTS',ARTIFACTS), patch('dashboard.backend.real_model_execution._connect',side_effect=connect), patch('socket.socket',side_effect=AssertionError('unexpected network')):
    executor.execute_general(selected,raw,authorization=d['auth'],reservation=item,
        destination=review_for(selected,'127.0.0.1',TEST_CA),ca_pem=TEST_CA,
        tokenizer_json=TOKENIZER,tokenizer_config=CONFIG)
"""
        effect = self.root/"effect"
        data = dict(id=item.reservation_id,plan=asdict(item.plan),db=str(self.dbdir),
                    secrets=str(self.secrets),raw=self.raw.hex(),auth=self.auth,
                    ids=self.ids,after_send=after_send,effect=str(effect))
        completed = subprocess.run([sys.executable,"-c",script],input=json.dumps(data),
                                   text=True,capture_output=True,timeout=20)
        self.assertEqual(completed.returncode,19,completed.stderr)
        self.assertEqual(effect.exists(),after_send)
        if after_send:
            self.assertEqual(effect.read_bytes(),b"sent")
        self.assertEqual(self.rows("SELECT state FROM real_dispatch_attempts"),[("claimed",)])
        self.assertEqual(self.rows("SELECT * FROM real_reconciliations"),[])
        self.assertEqual(self.rows("SELECT input_tokens,output_tokens,cost_microusd FROM real_reservations"),
                         [(2048,7,0)])
        reopened = ControlledRealModelExecutor(RealApprovalStore(self.dbdir),self.secrets)
        self.assertEqual(self.run_call(item,executor=reopened).reason,"attempt_already_claimed")
        self.assertEqual(self.reserve().reason,"budget_denied")
        self.sockets.assert_not_called()

    def test_process_exit_after_claim_before_connect(self):
        self.crash_trial(False)

    def test_process_exit_after_simulated_send_before_commit(self):
        self.crash_trial(True)

    def test_historical_review_field_tampering_cannot_settle(self):
        item = self.ready()
        result,conn = self.exchange(item,on_receive=lambda:self.change(
            "UPDATE real_general_egress_reviews SET wire_ceiling_bytes=16383"))
        self.assertEqual((result.reason,result.text),("authority_unavailable",None))
        self.assertEqual(len(conn.sent),1)
        self.assertEqual(self.rows("SELECT state FROM real_dispatch_attempts"),[("sent",)])
        self.assertEqual(self.rows("SELECT * FROM real_reconciliations"),[])
        self.assertEqual(self.run_call(item).reason,"attempt_already_claimed")

    def test_no_standalone_receipt_and_completed_claim_not_reusable(self):
        item = self.ready()
        review = self.intent.reviews[0]
        usage = TrustedUsage(item.reservation_id,self.intent.binding,item.plan.request_sha256,
                             review.meter_review_sha256,review.pricing_review_sha256,3,2,0)
        self.assertEqual(self.authority.reconcile(self.intent,item,usage=usage).reason,"reconciliation_denied")
        self.assertEqual(self.authority._reconcile(self.intent,item,usage=usage,claim="a"*64).reason,
                         "reconciliation_denied")
        with patch("dashboard.backend.real_model_execution.secrets.token_hex",return_value="a"*64):
            self.assertEqual(self.exchange(item)[0].reason,"response_released")
        self.assertEqual(self.authority._reconcile(self.intent,item,usage=usage,claim="a"*64).reason,
                         "reconciliation_denied")
        self.assertEqual(self.rows("SELECT state FROM real_reconciliations"),[("settled",)])


@unittest.skipUnless(os.name=="posix" and shutil.which("openssl"),"POSIX bearer and OpenSSL required")
class GeneralLoopbackTLSTests(_ExecutionFixture,unittest.TestCase):
    def setUp(self):
        self.listener = _SOCKET()
        self.addCleanup(self.listener.close)
        self.listener.bind(("127.0.0.1",0))
        self.listener.listen(1)
        self.listener.settimeout(5)
        self.port = self.listener.getsockname()[1]
        original_intent = fixtures.intent
        with patch.object(fixtures,"intent",side_effect=lambda:original_intent(
                f"https://127.0.0.1:{self.port}/v1")):
            super().setUp()

    def trial(self,wrong_pin=False,wrong_san=False):
        cert,key = self.root/"fixture.pem",self.root/"fixture.key"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","2",
            "-subj","/CN=fixture","-addext",
            "subjectAltName=IP:127.0.0.2" if wrong_san else "subjectAltName=IP:127.0.0.1",
            "-keyout",str(key),"-out",str(cert)],capture_output=True,check=True,timeout=20)
        ca = cert.read_bytes()
        leaf = hashlib.sha256(ssl.PEM_cert_to_DER_cert(ca.decode("ascii"))).hexdigest()
        self.set_peer(ca,"a"*64 if wrong_pin else leaf)
        item = self.ready()
        canonical = prepare_request(self.intent,self.raw).body
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert,key)
        ctx.num_tickets = 0
        observed,errors = [],[]
        def serve():
            try:
                client,_ = self.listener.accept()
                with client,ctx.wrap_socket(client,server_side=True) as conn:
                    conn.settimeout(5)
                    wire = bytearray()
                    try:
                        while b"\r\n\r\n" not in wire:
                            chunk = conn.recv(4096)
                            if not chunk:
                                observed.append(bytes(wire))
                                return
                            wire.extend(chunk)
                    except (ssl.SSLEOFError,ConnectionResetError):
                        observed.append(bytes(wire))
                        return
                    while len(wire.split(b"\r\n\r\n",1)[1]) < len(canonical):
                        chunk = conn.recv(4096)
                        if not chunk:
                            raise OSError("fixture incomplete")
                        wire.extend(chunk)
                    observed.append(bytes(wire))
                    conn.sendall(response(json.dumps(vendor_response(ids=self.ids)).encode()))
                    try:
                        with conn.unwrap():
                            pass
                    except OSError:
                        pass
            except ssl.SSLError as exc:
                if wrong_san:
                    observed.append(b"")
                else:
                    errors.append(type(exc).__name__)
            except Exception as exc:
                errors.append(type(exc).__name__)
        # Restore only the real socket in this isolated literal loopback
        # exercise. No endpoint substitution and DNS remains blocked.
        with patch("socket.socket",_SOCKET):
            worker = threading.Thread(target=serve,daemon=True)
            worker.start()
            result = self.run_call(item)
            worker.join(7)
        self.assertFalse(worker.is_alive())
        self.assertEqual(errors,[])
        self.assertEqual(len(observed),1)
        self.dns.assert_not_called()
        if wrong_pin or wrong_san:
            self.assertEqual(observed,[b""])
            self.assertEqual(result.reason,"usage_retained")
            self.assert_retained()
        else:
            self.assertEqual((result.reason,result.text),("response_released","Hello!"))
            self.assertEqual(observed[0].split(b"\r\n\r\n",1)[1],canonical)
            self.assertIn(b"Authorization: Bearer "+KEY,observed[0])
            self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens FROM real_reconciliations"),
                             [("settled",3,2)])

    def test_actual_same_socket_tls_success(self):
        self.trial()

    def test_actual_tls_wrong_leaf_no_application_bytes(self):
        self.trial(wrong_pin=True)

    def test_actual_tls_wrong_ip_san_no_application_bytes(self):
        self.trial(wrong_san=True)


if __name__=="__main__":
    unittest.main()
