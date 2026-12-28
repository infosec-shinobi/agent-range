"""Joined commercial canary effects: disposable local key, never vendor traffic."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict, replace
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from dashboard.backend import real_model_cohere as cohere
from dashboard.backend.model_approval import ApprovalError, ApprovalStore
from dashboard.backend.model_profile import ProfileError
from dashboard.backend.real_model_authority import RealApprovalStore, TrustedUsage
from dashboard.backend.real_model_commercial import CommercialAccountStore, commercial_review_evidence
from dashboard.backend.real_model_credentials import RealCredentialStore, CredentialError
from dashboard.backend.real_model_deployment import PrivateDeploymentStore
from dashboard.backend.real_model_destination import RealDestinationStore, DestinationError, _connect as real_connect
from dashboard.backend.real_model_execution import ControlledRealModelExecutor, execution_evidence
from dashboard.backend.real_model_protocol import prepare_request
from dashboard.backend.test_real_model_cohere import config as planning_config, response as native_response
from dashboard.backend import test_real_model_commercial as commercial_tests
from dashboard.backend.test_real_model_commercial import TEST_CA, account_config
from dashboard.backend.test_real_model_contract import parse, payload
from dashboard.backend.test_real_model_http import response, _ScriptedSocket

KEY = b"disposable-fixture-not-a-provider-key"
LEAF = b"fixture-leaf"


class _Fixture:
    activate = commercial_tests.CommercialAccountTests.activate
    review_for = commercial_tests.CommercialAccountTests.review_for
    rows = commercial_tests.CommercialAccountTests.rows
    plan = commercial_tests.CommercialAccountTests.plan

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.dbdir, self.secrets = self.root/"authority", self.root/"secrets"
        self.dbdir.mkdir(mode=0o700)
        self.secrets.mkdir(mode=0o700)
        ApprovalStore.initialize(self.dbdir)
        self.authority = RealApprovalStore(self.dbdir)
        self.authority.upgrade()
        self.authority.upgrade_reservations()
        self.authority.upgrade_reconciliation()
        self.credentials = RealCredentialStore(self.authority,self.secrets)
        self.credentials.upgrade()
        self.destinations = RealDestinationStore(self.authority)
        self.destinations.upgrade()
        self.executor = ControlledRealModelExecutor(self.authority,self.secrets)
        self.executor.upgrade()
        PrivateDeploymentStore(self.authority).upgrade()
        self.accounts = CommercialAccountStore(self.authority)
        self.accounts.upgrade()
        self.raw = payload(prompt="Hello",max_output_tokens=512)
        self.ca = TEST_CA
        self.intent = parse(account_config())
        self.auth = self.activate(self.intent)
        self.destination,self.review = self.review_for(self.intent)
        self.review = replace(self.review,leaf_der_sha256=hashlib.sha256(LEAF).hexdigest())
        dns = patch("socket.getaddrinfo",side_effect=AssertionError("unexpected DNS"))
        dns.start()
        self.addCleanup(dns.stop)

    def review_and_upgrade(self):
        self.accounts.register(self.intent,self.destination,self.raw,self.review,ca_pem=self.ca)
        self.accounts.upgrade_execution()

    def provision(self, **changes):
        args = dict(intent=self.intent,route_id="chat",secret=KEY,review_binding=self.review.binding)
        self.credentials.provision_commercial(**(args|changes))

    def reserve(self, *, executor=None, **changes):
        args = dict(intent=self.intent,raw=self.raw,authorization=self.auth)
        return (executor or self.executor).reserve_reviewed(**(args|changes))

    def ready(self):
        self.review_and_upgrade()
        self.provision()
        result = self.reserve()
        self.assertEqual(result.reason,"reserved")
        return result.reservation

    def run_call(self, item, *, executor=None, **changes):
        args = dict(intent=self.intent,raw=self.raw,authorization=self.auth,
                    reservation=item,destination=self.destination,ca_pem=self.ca)
        return (executor or self.executor).execute_reviewed(**(args|changes))

    def no_claim(self):
        for table in ("real_dispatch_attempts","real_peer_attempts","real_credential_claims","real_reconciliations"):
            self.assertEqual(self.rows(f"SELECT COUNT(*) FROM {table}"),[(0,)])

    def assert_retained(self):
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens,cost_microusd FROM real_reconciliations"),
                         [("retained",128000,512,5960)])
        self.assertEqual(self.rows("SELECT state FROM real_dispatch_attempts"),[("complete",)])


class _PeerDouble(_ScriptedSocket):
    def __init__(self, wire, leaf=LEAF, on_receive=None):
        super().__init__([wire])
        self.leaf = leaf
        self.on_receive = on_receive

    def __enter__(self):
        return self

    def __exit__(self,*_):
        pass

    def getpeercert(self, *, binary_form):
        if binary_form is not True:
            raise AssertionError("expected actual leaf DER")
        return self.leaf

    def recv(self,limit):
        if self.on_receive:
            callback,self.on_receive = self.on_receive,None
            callback()
        return super().recv(limit)


class CommercialV10MigrationTests(_Fixture,unittest.TestCase):
    def setUp(self):
        super().setUp()
        blocker=patch("socket.socket",side_effect=AssertionError("unexpected network"))
        blocker.start()
        self.addCleanup(blocker.stop)

    def test_explicit_v10_and_no_key_no_debit(self):
        self.accounts.register(self.intent,self.destination,self.raw,self.review,ca_pem=self.ca)
        self.assertEqual(self.rows("SELECT schema_version FROM version"),[(9,)])
        self.assertEqual(self.reserve().reason,"real_approval_denied")
        with self.assertRaises(CredentialError):
            self.provision()
        self.accounts.upgrade_execution()
        self.accounts.upgrade_execution()
        self.accounts.upgrade()
        self.assertEqual(self.rows("SELECT schema_version FROM version"),[(10,)])
        self.assertEqual(self.reserve().reason,"real_approval_denied")
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_commercial_keys"),[(0,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_commercial_reservation_reviews"),[(0,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_reservations"),[(0,)])
        self.no_claim()

    def test_public_list_profile_stays_denied_and_unsupported_platform_fails_closed(self):
        self.review_and_upgrade()
        planning = planning_config()
        planning["config"]["scope_id"] = "lab-planning"
        other = parse(planning)
        auth = self.activate(other)
        self.assertEqual(self.reserve(intent=other,authorization=auth).reason,"real_approval_denied")
        with self.assertRaises(CredentialError):
            self.provision(intent=other)
        # On all systems exercise the unsupported protected-file backend path.
        with patch("dashboard.backend.real_model_credentials._platform",side_effect=ProfileError("private_posix_required")):
            with self.assertRaisesRegex(CredentialError,"^credential_unavailable$"):
                self.provision()
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_commercial_keys"),[(0,)])
        self.assertEqual(self.reserve().reason,"real_approval_denied")
        self.no_claim()


@unittest.skipUnless(os.name=="posix","POSIX private credential backend required")
class CommercialJoinedTests(_Fixture,unittest.TestCase):
    def setUp(self):
        super().setUp()
        blocker=patch("socket.socket",side_effect=AssertionError("unexpected network"))
        blocker.start()
        self.addCleanup(blocker.stop)

    def exchange(self,item,*,obj=None,wire=None,leaf=LEAF,on_connect=None,on_receive=None,**changes):
        wire = wire if wire is not None else response(json.dumps(native_response() if obj is None else obj).encode())
        connection = _PeerDouble(wire,leaf,on_receive)
        def connect(peer,context,*,deadline):
            self.assertEqual((peer.address,peer.host,peer.port,peer.path,peer.scheme),
                             ("8.8.8.8","api.cohere.ai",443,"/v2/chat","https"))
            self.assertTrue(context.check_hostname)
            self.assertEqual(context.verify_mode,ssl.CERT_REQUIRED)
            if on_connect:
                on_connect()
            return connection
        with patch("dashboard.backend.real_model_execution._connect",side_effect=connect) as call:
            result=self.run_call(item,**changes)
        self.assertEqual(call.call_count,1)
        return result,connection

    def test_owner_provision_exact_review_and_no_overwrite(self):
        self.review_and_upgrade()
        with self.assertRaises(CredentialError):
            self.provision(review_binding="9"*64)
        with self.assertRaises(CredentialError):
            self.credentials.provision(self.intent,"chat",KEY)
        self.provision()
        row=self.rows("SELECT review_binding,binding,root_digest,slot_digest FROM real_commercial_keys")
        self.assertEqual(row[0][0],self.review.binding)
        self.assertNotIn(KEY,(self.dbdir/"model-approvals.sqlite").read_bytes())
        slot=next(self.secrets.glob("*.key"))
        self.assertEqual(slot.stat().st_mode & 0o777,0o600)
        original=slot.read_bytes()
        self.assertTrue(original.endswith(KEY))
        with self.assertRaises(CredentialError):
            self.provision(secret=b"different-key")
        self.assertEqual(slot.read_bytes(),original)
        slot.unlink()
        with self.assertRaises(CredentialError):
            self.provision()
        self.no_claim()

    def test_atomic_key_marker_failure_leaves_unusable_orphan(self):
        self.review_and_upgrade()
        with closing(sqlite3.connect(self.dbdir/"model-approvals.sqlite")) as db, db:
            db.execute("""CREATE TRIGGER fixture_key_failure BEFORE INSERT ON real_commercial_keys
                          BEGIN SELECT RAISE(ABORT,'fixture'); END""")
        with self.assertRaises(CredentialError):
            self.provision()
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_commercial_keys"),[(0,)])
        self.assertEqual(len(list(self.secrets.glob("*.key"))),1)
        with closing(sqlite3.connect(self.dbdir/"model-approvals.sqlite")) as db, db:
            db.execute("DROP TRIGGER fixture_key_failure")
        with self.assertRaises(CredentialError):
            self.provision()
        self.assertEqual(self.reserve().reason,"real_approval_denied")
        self.no_claim()

    def test_atomic_one_shot_budget_and_joined_reservation_link(self):
        self.review_and_upgrade()
        self.provision()
        with ThreadPoolExecutor(max_workers=4) as pool:
            outcomes=list(pool.map(lambda _:self.reserve(),range(8)))
        successes=[r for r in outcomes if r.reason=="reserved"]
        self.assertEqual(len(successes),1)
        self.assertTrue({r.reason for r in outcomes}<={"reserved","budget_denied","authority_unavailable"})
        item=successes[0].reservation
        key=self.rows("SELECT binding FROM real_commercial_keys")[0][0]
        self.assertEqual(self.rows("SELECT reservation_id,review_binding,key_binding FROM real_commercial_reservation_reviews"),
                         [(item.reservation_id,self.review.binding,key)])
        self.assertEqual(self.rows("SELECT input_tokens,output_tokens,cost_microusd FROM real_reservations"),
                         [(128000,512,5960)])
        self.assertEqual(self.reserve().reason,"budget_denied")
        self.no_claim()

    def test_exact_native_exchange_settles_and_never_retries(self):
        item=self.ready()
        self.assertEqual(self.credentials.resolve(self.intent,item,self.raw,authorization=self.auth).reason,"credential_denied")
        self.assertEqual(self.destinations.probe(self.intent,self.destination,item,self.raw,
            authorization=self.auth,ca_pem=self.ca).reason,"destination_denied")
        fake=TrustedUsage(item.reservation_id,self.intent.binding,item.plan.request_sha256,
            cohere.ACCOUNT_METER_REVIEW,self.intent.reviews[0].pricing_review_sha256,1,1,110)
        self.assertEqual(self.authority.reconcile(self.intent,item,usage=fake).reason,"reconciliation_denied")
        result,conn=self.exchange(item)
        self.assertEqual((result.reason,result.text),("response_released","Hello!"))
        self.assertEqual(len(conn.sent),1)
        headers,body=conn.sent[0].split(b"\r\n\r\n",1)
        self.assertTrue(headers.startswith(b"POST /v2/chat HTTP/1.1\r\nHost: api.cohere.ai\r\n"))
        self.assertIn(b"Authorization: Bearer "+KEY,headers)
        self.assertEqual(body,prepare_request(self.intent,self.raw).body)
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens,cost_microusd FROM real_reconciliations"),
                         [("settled",71,3,120)])
        self.assertEqual(self.rows("SELECT state FROM real_dispatch_attempts"),[("complete",)])
        evidence = commercial_review_evidence(self.accounts.observe(self.intent,"chat"))
        self.assertEqual((evidence["budget_state"],evidence["dispatch_state"]),("not_assessed","not_assessed"))
        self.assertEqual(self.reserve().reason,"budget_denied")
        self.assertEqual(self.run_call(item).reason,"attempt_already_claimed")
        projection=repr(result)+json.dumps(execution_evidence(result))
        for private in (KEY.decode(),"Hello!",self.review.binding,self.destination.address,item.reservation_id):
            self.assertNotIn(private,projection)

    def test_concurrent_execute_only_one_wire_and_one_claim(self):
        item=self.ready()
        connection=_PeerDouble(response(json.dumps(native_response()).encode()))
        with patch("dashboard.backend.real_model_execution._connect",return_value=connection) as connect, \
             ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(lambda _:self.run_call(item),range(6)))
        self.assertEqual(sum(r.reason=="response_released" for r in results),1)
        self.assertEqual(connect.call_count,1)
        self.assertEqual(len(connection.sent),1)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_dispatch_attempts"),[(1,)])

    def test_wrong_identity_body_destination_and_link_no_claim(self):
        item=self.ready()
        for changes in ({"raw":self.raw+b" "},{"authorization":"Bearer "+"x"*43},
                        {"destination":replace(self.destination,address="1.1.1.1")}):
            self.assertEqual(self.run_call(item,**changes).reason,"execution_denied")
        with closing(sqlite3.connect(self.dbdir/"model-approvals.sqlite")) as db, db:
            db.execute("UPDATE real_commercial_reservation_reviews SET key_binding=?",("9"*64,))
        self.assertEqual(self.run_call(item).reason,"execution_denied")
        self.no_claim()

    def test_sealed_slot_tampering_retains_without_connection(self):
        item=self.ready()
        slot=next(self.secrets.glob("*.key"))
        slot.write_bytes(slot.read_bytes()+b"tamper")
        self.assertEqual(self.run_call(item).reason,"credential_unavailable")
        self.assert_retained()
        self.assertEqual(self.run_call(item).reason,"attempt_already_claimed")

    def test_copied_slot_in_wrong_root_retains_without_connection(self):
        item=self.ready()
        other=self.root/"other-secrets"
        other.mkdir(mode=0o700)
        slot=next(self.secrets.glob("*.key"))
        shutil.copy2(slot,other/slot.name)
        executor=ControlledRealModelExecutor(self.authority,other)
        self.assertEqual(self.run_call(item,executor=executor).reason,"credential_unavailable")
        self.assert_retained()

    def test_wrong_leaf_and_outage_retain_entire_debit(self):
        item=self.ready()
        result,conn=self.exchange(item,leaf=b"wrong-leaf")
        self.assertEqual(result.reason,"usage_retained")
        self.assertEqual(conn.sent,[])
        self.assert_retained()
        self.assertEqual(self.run_call(item).reason,"attempt_already_claimed")

    def test_connection_outage_no_retry(self):
        item=self.ready()
        with patch("dashboard.backend.real_model_execution._connect",side_effect=OSError("fixture outage")) as connect:
            self.assertEqual(self.run_call(item).reason,"usage_retained")
            self.assertEqual(connect.call_count,1)
        self.assert_retained()
        self.assertEqual(self.reserve().reason,"budget_denied")
        self.assertEqual(self.run_call(item).reason,"attempt_already_claimed")

    def test_unknown_billing_retains_and_never_releases(self):
        item=self.ready()
        obj=native_response()
        obj["usage"]["tokens"]["cache_write_tokens"]=3
        result,conn=self.exchange(item,obj=obj)
        self.assertEqual((result.reason,result.text),("usage_retained",None))
        self.assertEqual(len(conn.sent),1)
        self.assert_retained()

    def test_oversized_native_wire_retains(self):
        item=self.ready()
        result,conn=self.exchange(item,wire=response(b"x"*(cohere.MAX_WIRE_BYTES+1)))
        self.assertEqual((result.reason,result.text),("usage_retained",None))
        self.assertEqual(len(conn.sent),1)
        self.assert_retained()

    def test_usage_over_bound_creates_incident_and_holds_scope(self):
        item=self.ready()
        obj=native_response()
        obj["usage"]["tokens"]["output_tokens"]=513
        result,conn=self.exchange(item,obj=obj)
        self.assertEqual((result.reason,result.text),("usage_incident",None))
        self.assertEqual(len(conn.sent),1)
        self.assertEqual(self.rows("SELECT state,input_tokens,output_tokens FROM real_reconciliations"),
                         [("incident",128000,513)])
        rotated=parse(account_config(generation="b"*32))
        self.activate(rotated,previous=self.intent.config.generation)
        destination,review=self.review_for(rotated,consent="7"*64)
        with self.assertRaises(ValueError):
            self.accounts.register(rotated,destination,self.raw,review,ca_pem=self.ca)

    def test_revocation_before_send_zero_application_bytes(self):
        item=self.ready()
        result,conn=self.exchange(item,on_connect=lambda:self.accounts.revoke(self.intent,"chat"))
        self.assertEqual((result.reason,result.text),("usage_retained",None))
        self.assertEqual(conn.sent,[])
        self.assert_retained()

    def test_revocation_after_send_settles_but_withholds(self):
        item=self.ready()
        result,conn=self.exchange(item,on_receive=lambda:self.accounts.revoke(self.intent,"chat"))
        self.assertEqual((result.reason,result.text),("response_withheld",None))
        self.assertEqual(len(conn.sent),1)
        self.assertEqual(self.rows("SELECT state,cost_microusd FROM real_reconciliations"),[("settled",120)])
        self.assertEqual(self.rows("SELECT active FROM real_commercial_reviews"),[(0,)])

    def test_rotation_after_send_settles_old_review_withholds(self):
        item=self.ready()
        rotated=parse(account_config(generation="b"*32))
        new_auth=[]
        def rotate():
            new_auth.append(self.activate(rotated,previous=self.intent.config.generation))
        result,conn=self.exchange(item,on_receive=rotate)
        self.assertEqual((result.reason,result.text),("response_withheld",None))
        self.assertEqual(len(conn.sent),1)
        self.assertEqual(self.rows("SELECT state,cost_microusd FROM real_reconciliations"),[("settled",120)])
        dest,review=self.review_for(rotated,consent="7"*64)
        self.accounts.register(rotated,dest,self.raw,review,ca_pem=self.ca)
        self.assertEqual(self.reserve(intent=rotated,authorization=new_auth[0]).reason,"real_approval_denied")

    def test_expiry_after_send_settles_but_withholds(self):
        item=self.ready()
        from dashboard.backend import real_model_commercial as module
        # Revoke freshness only once the server response is read.
        with patch.object(module,"_now",return_value=self.review.reviewed_at) as clock:
            result,conn=self.exchange(item,on_receive=lambda:setattr(clock,"return_value",self.review.expires_at))
        self.assertEqual((result.reason,result.text),("response_withheld",None))
        self.assertEqual(len(conn.sent),1)
        self.assertEqual(self.rows("SELECT state FROM real_reconciliations"),[("settled",)])

    def crash_trial(self,after_send):
        item=self.ready()
        script="""
import json, os, sys
from pathlib import Path
from unittest.mock import patch
from dashboard.backend.real_model_authority import RealApprovalStore, CommittedReservation
from dashboard.backend.real_model_contract import ReservationPlan
from dashboard.backend.real_model_execution import ControlledRealModelExecutor
from dashboard.backend.test_real_model_commercial import account_config, TEST_CA
from dashboard.backend.test_real_model_contract import parse, payload
from dashboard.backend.test_real_model_destination import review_for
data=json.load(sys.stdin)
intent=parse(account_config())
item=CommittedReservation(data['id'],ReservationPlan(**data['plan']))
executor=ControlledRealModelExecutor(RealApprovalStore(Path(data['db'])),Path(data['secrets']))
class FixtureConnection:
    def __enter__(self): return self
    def __exit__(self,*_): pass
    def getpeercert(self,*,binary_form): return b'fixture-leaf'
    def settimeout(self,_): pass
    def sendall(self,_):
        # Independently record the simulated send, never the wire/key bytes.
        with open(data['effect'],'xb') as f:
            f.write(b'sent')
            f.flush()
            os.fsync(f.fileno())
        os._exit(17)
def connect(*a,**k):
    if data['after_send']:
        return FixtureConnection()
    os._exit(17)
with patch('dashboard.backend.real_model_execution._connect',side_effect=connect), patch('socket.socket',side_effect=AssertionError('unexpected network')):
    executor.execute_reviewed(intent,payload(prompt='Hello',max_output_tokens=512),authorization=data['auth'],reservation=item,destination=review_for(intent,'8.8.8.8',TEST_CA),ca_pem=TEST_CA)
sys.exit(1)
"""
        effect=self.root/"simulated-send-effect"
        child=subprocess.run([sys.executable,"-c",script],input=json.dumps(dict(id=item.reservation_id,
            plan=asdict(item.plan),db=str(self.dbdir),secrets=str(self.secrets),auth=self.auth,
            after_send=after_send,effect=str(effect))),
            text=True,capture_output=True,timeout=20)
        self.assertEqual(child.returncode,17,child.stderr)
        self.assertEqual(effect.read_bytes() if effect.exists() else b"",b"sent" if after_send else b"")
        # A crash after an observable send but before the SQLite state update
        # is indistinguishable from pre-send uncertainty; no retry is permitted.
        self.assertEqual(self.rows("SELECT state FROM real_dispatch_attempts"),[("claimed",)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_reconciliations"),[(0,)])
        self.assertEqual(self.rows("SELECT cost_microusd FROM real_reservations"),[(5960,)])
        reopened=ControlledRealModelExecutor(RealApprovalStore(self.dbdir),self.secrets)
        self.assertEqual(self.run_call(item,executor=reopened).reason,"attempt_already_claimed")
        self.assertEqual(self.reserve(executor=reopened).reason,"budget_denied")
        self.assertEqual(self.authority.reconcile(self.intent,item).reason,"reconciliation_denied")

    def test_process_exit_after_claim_preserves_consumed_attempt(self):
        self.crash_trial(False)

    def test_process_exit_after_simulated_send_rolls_back_state_but_never_retries(self):
        self.crash_trial(True)

    def test_redirect_is_not_followed_and_debit_retained(self):
        item=self.ready()
        result,conn=self.exchange(item,wire=response(b'{}',extra=b"Location: https://unreviewed.invalid/chat\r\n",
                                                     status=b"HTTP/1.1 302 Found"))
        self.assertEqual((result.reason,result.text),("usage_retained",None))
        self.assertEqual(len(conn.sent),1)
        self.assert_retained()

    def test_expired_review_before_reservation_no_debit(self):
        self.review_and_upgrade()
        self.provision()
        with patch("dashboard.backend.real_model_commercial._now",return_value=self.review.expires_at):
            self.assertEqual(self.reserve().reason,"metering_denied")
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_reservations"),[(0,)])
        self.no_claim()


@unittest.skipUnless(os.name=="posix" and shutil.which("openssl"),"POSIX private credentials and OpenSSL required")
class CommercialLoopbackTLSTests(_Fixture,unittest.TestCase):
    def trial(self,wrong_pin,wrong_san=False):
        cert,key=self.root/"fixture.pem",self.root/"fixture.key"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","2",
            "-subj","/CN=api.cohere.ai","-addext",
            "subjectAltName=DNS:fixture.invalid" if wrong_san else "subjectAltName=DNS:api.cohere.ai",
            "-keyout",str(key),"-out",str(cert)],capture_output=True,check=True,timeout=20)
        self.ca=cert.read_bytes()
        leaf=hashlib.sha256(ssl.PEM_cert_to_DER_cert(self.ca.decode("ascii"))).hexdigest()
        self.destination,self.review=self.review_for(self.intent)
        self.review=replace(self.review,leaf_der_sha256="a"*64 if wrong_pin else leaf)
        item=self.ready()
        canonical=prepare_request(self.intent,self.raw).body
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert,key)
        ctx.num_tickets=0
        observed,errors=[],[]
        with socket.socket() as listener:
            listener.bind(("127.0.0.1",0))
            listener.listen(1)
            listener.settimeout(5)
            port=listener.getsockname()[1]
            def serve():
                try:
                    client,_=listener.accept()
                    with client,ctx.wrap_socket(client,server_side=True) as conn:
                        conn.settimeout(5)
                        wire=bytearray()
                        try:
                            while b"\r\n\r\n" not in wire:
                                chunk=conn.recv(4096)
                                if not chunk:
                                    observed.append(bytes(wire))
                                    return
                                wire.extend(chunk)
                        except (ssl.SSLEOFError,ConnectionResetError):
                            observed.append(bytes(wire))
                            return
                        while len(wire.split(b"\r\n\r\n",1)[1])<len(canonical):
                            chunk=conn.recv(4096)
                            if not chunk:
                                raise OSError("fixture incomplete")
                            wire.extend(chunk)
                        observed.append(bytes(wire))
                        conn.sendall(response(json.dumps(native_response()).encode()))
                        try:
                            with conn.unwrap():
                                pass
                        except OSError:
                            pass
                except ssl.SSLError as exc:
                    # Wrong SAN makes the TLS handshake fail before application
                    # processing; the peer can observe the fatal TLS alert.
                    if wrong_san:
                        observed.append(b"")
                    else:
                        errors.append(type(exc).__name__)
                except Exception as exc:
                    errors.append(type(exc).__name__)
            worker=threading.Thread(target=serve,daemon=True)
            worker.start()
            # Test-only transport substitution: operation's reviewed public
            # address/host/path is asserted, then actual TLS with same SNI and
            # CA context goes solely to the isolated loopback listener.
            def connect(peer,context,*,deadline):
                self.assertEqual((peer.address,peer.host,peer.port,peer.path),
                                 ("8.8.8.8","api.cohere.ai",443,"/v2/chat"))
                return real_connect(replace(peer,address="127.0.0.1",port=port),context,deadline=deadline)
            with patch("dashboard.backend.real_model_execution._connect",side_effect=connect):
                result=self.run_call(item)
            worker.join(6)
            self.assertFalse(worker.is_alive())
            self.assertEqual(errors,[])
            self.assertEqual(len(observed),1)
            if wrong_pin or wrong_san:
                self.assertEqual(observed,[b""])
                self.assertEqual(result.reason,"usage_retained")
                self.assert_retained()
            else:
                self.assertEqual(result.reason,"response_released")
                self.assertEqual(observed[0].split(b"\r\n\r\n",1)[1],canonical)
                self.assertIn(b"Authorization: Bearer "+KEY,observed[0])
                self.assertIn(b"POST /v2/chat HTTP/1.1\r\nHost: api.cohere.ai\r\n",observed[0])
                self.assertEqual(self.rows("SELECT state,cost_microusd FROM real_reconciliations"),[("settled",120)])

    def test_real_local_tls_matching_leaf_native_body(self):
        self.trial(False)

    def test_real_local_tls_wrong_leaf_zero_application_bytes(self):
        self.trial(True)

    def test_real_local_tls_wrong_san_zero_application_bytes(self):
        self.trial(False,wrong_san=True)
