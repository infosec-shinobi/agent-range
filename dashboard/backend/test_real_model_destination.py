"""Policy fixtures and real local TCP/TLS handshakes; no application bytes."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
import hashlib
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import ssl
import subprocess
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalError, ApprovalStore
from dashboard.backend.real_model_authority import RealApprovalStore
from dashboard.backend.real_model_contract import TrustedInputBound
from dashboard.backend.real_model_credentials import RealCredentialStore
from dashboard.backend.real_model_destination import (
    DestinationError, DestinationReview, PeerResult, RealDestinationStore, _peer, _tls_context, peer_evidence,
)
from dashboard.backend.test_real_model_contract import envelope, parse, payload


def intent_for(endpoint,upstream="self_hosted",scope="lab-one"):
    raw=envelope(upstream=upstream)
    raw["config"]["scope_id"]=scope
    raw["config"]["routes"][0]["endpoint"]=endpoint
    return parse(raw)


def review_for(intent,address,ca=None):
    return DestinationReview(intent.binding,"chat",address,hashlib.sha256(ca).hexdigest() if ca else None)


class DestinationTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory=Path(tmp.name).resolve()
        ApprovalStore.initialize(self.directory)
        self.authority=RealApprovalStore(self.directory)
        self.authority.upgrade()
        self.authority.upgrade_reservations()
        self.authority.upgrade_reconciliation()
        self.credentials=RealCredentialStore(self.authority,self.directory/"unused")
        self.credentials.upgrade()
        self.store=RealDestinationStore(self.authority)
        self.raw=payload()

    def rows(self,query="SELECT * FROM real_peer_attempts"):
        with closing(sqlite3.connect(self.directory/"model-approvals.sqlite")) as db:
            return db.execute(query).fetchall()

    def activate(self,intent):
        self.authority.approve(intent)
        token=self.authority.issue(intent,"agent-one")
        self.authority.transition(intent,"agent-one","draft","active")
        self.authority.policy(intent,"agent-one","chat",True)
        auth="Bearer "+token
        bound=TrustedInputBound(intent.binding,"chat",hashlib.sha256(self.raw).hexdigest(),"1"*64,11)
        reserved=self.authority.reserve(intent,self.raw,authorization=auth,bound=bound)
        self.assertEqual(reserved.reason,"reserved")
        return auth,reserved.reservation

    def test_address_policy_commercial_denies_nonpublic_and_special(self):
        value=intent_for("https://model.example.invalid/v1","commercial")
        for address in ("127.0.0.1","10.0.0.1","192.168.1.1","169.254.169.254","100.100.100.200",
                        "168.63.129.16","0.0.0.0","224.0.0.1","192.0.2.1","::1","::ffff:8.8.8.8",
                        "fe80::1","fd00:ec2::254","fd20:ce::254","2002:0808:0808::1","ff02::1"):
            with self.subTest(address=address),self.assertRaisesRegex(DestinationError,"^destination_denied$"):
                _peer(value,review_for(value,address,b"ca"))
        self.assertEqual(_peer(value,review_for(value,"8.8.8.8",b"ca")).host,"model.example.invalid")

    def test_diy_only_exact_literal_private_and_loopback(self):
        for address in ("10.0.0.1","192.168.1.1","fd12::1"):
            host=f"[{address}]" if ":" in address else address
            value=intent_for(f"https://{host}:8443/v1")
            peer=_peer(value,review_for(value,address,b"ca"))
            self.assertEqual((peer.port,peer.path),(8443,"/v1/chat/completions"))
            with self.assertRaises(DestinationError):
                _peer(value,review_for(value,"8.8.8.8",b"ca"))
        value=intent_for("https://model.example.invalid/v1")
        with self.assertRaises(DestinationError):
            _peer(value,review_for(value,"10.0.0.1",b"ca"))
        value=intent_for("https://[fd00:ec2::254]/v1")
        with self.assertRaises(DestinationError):
            _peer(value,review_for(value,"fd00:ec2::254",b"ca"))

    def test_plaintext_bearer_and_ambiguous_host_denied(self):
        raw=envelope(upstream="self_hosted")
        raw["config"]["routes"][0].update(endpoint="http://127.0.0.1:8080/v1",credential_ref="secret:local")
        raw["reviews"][0]["authentication"]="bearer"
        value=parse(raw)
        with self.assertRaises(DestinationError):
            _peer(value,review_for(value,"127.0.0.1"))
        for host in ("127.1","0177.0.0.1","2130706433","0x7f000001"):
            value=intent_for(f"https://{host}/v1")
            with self.assertRaises(DestinationError):
                _peer(value,review_for(value,"8.8.8.8",b"ca"))

    def test_explicit_upgrade_preserves_reservation_and_registered_destination(self):
        value=intent_for("http://127.0.0.1:8080/v1")
        review=review_for(value,"127.0.0.1")
        auth,item=self.activate(value)
        before=self.rows("SELECT * FROM real_reservations")
        self.assertEqual(self.store.probe(value,review,item,self.raw,authorization=auth).reason,"authority_unavailable")
        self.store.upgrade()
        self.store.upgrade()
        self.credentials.upgrade()
        self.store.register(value,review)
        self.store.register(value,review)
        self.assertEqual(self.rows("SELECT schema_version FROM version"),[(6,)])
        self.assertEqual(self.rows("SELECT * FROM real_reservations"),before)
        self.assertEqual(self.rows(),[])
        self.assertEqual(self.rows("SELECT binding FROM real_destinations"),[(review.binding,)])

    def test_unregistered_forged_wrong_policy_and_revoked_deny_before_socket(self):
        self.store.upgrade()
        value=intent_for("http://127.0.0.1:8080/v1")
        review=review_for(value,"127.0.0.1")
        auth,item=self.activate(value)
        with patch("socket.socket",side_effect=AssertionError("unexpected socket")):
            self.assertEqual(self.store.probe(value,review,item,self.raw,authorization=auth).reason,"destination_denied")
            self.store.register(value,review)
            self.assertEqual(self.store.probe(value,review,replace(item,reservation_id="f"*32),self.raw,
                                             authorization=auth).reason,"destination_denied")
            self.assertEqual(self.store.probe(value,review,item,payload(prompt="changed"),authorization=auth).reason,
                             "destination_denied")
            self.assertEqual(self.store.probe(value,review,item,self.raw,authorization="Bearer "+"x"*43).reason,
                             "identity_or_scope_denied")
            self.authority.policy(value,"agent-one","chat",False)
            self.assertEqual(self.store.probe(value,review,item,self.raw,authorization=auth).reason,"route_denied")
            self.authority.revoke(value)
            self.assertEqual(self.store.probe(value,review,item,self.raw,authorization=auth).reason,"destination_denied")
        self.assertEqual(self.rows(),[])

    def test_real_loopback_peer_no_payload_no_dns_or_proxy_and_one_attempt(self):
        self.store.upgrade()
        with socket.socket() as listener:
            listener.bind(("127.0.0.1",0))
            listener.listen(1)
            listener.settimeout(5)
            port=listener.getsockname()[1]
            value=intent_for(f"http://127.0.0.1:{port}/v1")
            review=review_for(value,"127.0.0.1")
            auth,item=self.activate(value)
            self.store.register(value,review)
            received=[]
            def serve():
                with listener.accept()[0] as conn:
                    conn.settimeout(5)
                    received.append(conn.recv(1024))
            t=threading.Thread(target=serve,daemon=True)
            t.start()
            with patch("socket.getaddrinfo",side_effect=AssertionError("DNS forbidden")),patch.dict(os.environ,
                    {"HTTP_PROXY":"http://invalid.local","HTTPS_PROXY":"http://invalid.local","ALL_PROXY":"http://invalid.local"}):
                result=self.store.probe(value,review,item,self.raw,authorization=auth)
            t.join(6)
            self.assertEqual(result.reason,"loopback_connected")
            self.assertEqual(received,[b""])
            self.assertEqual(self.rows(),[(item.reservation_id,review.binding)])
            reopened=RealDestinationStore(RealApprovalStore(self.directory))
            self.assertEqual(reopened.probe(value,review,item,self.raw,authorization=auth).reason,"peer_already_attempted")
            self.assertEqual(self.credentials.resolve(value,item,self.raw,authorization=auth).reason,"credential_denied")
            self.assertEqual(peer_evidence(result)["dispatch_state"],"not_executed")

    def test_failed_connection_consumes_attempt_and_preexisting_claim_denies(self):
        self.store.upgrade()
        value=intent_for("http://127.0.0.1:8080/v1")
        review=review_for(value,"127.0.0.1")
        auth,item=self.activate(value)
        self.store.register(value,review)
        with patch("dashboard.backend.real_model_destination._connect",side_effect=OSError("private-sentinel")) as conn:
            self.assertEqual(self.store.probe(value,review,item,self.raw,authorization=auth).reason,"peer_unavailable")
            self.assertEqual(self.store.probe(value,review,item,self.raw,authorization=auth).reason,"peer_already_attempted")
            self.assertEqual(conn.call_count,1)
        bound=TrustedInputBound(value.binding,"chat",hashlib.sha256(self.raw).hexdigest(),"1"*64,11)
        second=self.authority.reserve(value,self.raw,authorization=auth,bound=bound).reservation
        self.assertEqual(self.credentials.resolve(value,second,self.raw,authorization=auth).reason,"credential_not_required")
        self.assertEqual(self.store.probe(value,review,second,self.raw,authorization=auth).reason,"destination_denied")

    def test_concurrent_probe_only_one_connection_after_committed_claim(self):
        self.store.upgrade()
        value=intent_for("http://127.0.0.1:8080/v1")
        review=review_for(value,"127.0.0.1")
        auth,item=self.activate(value)
        self.store.register(value,review)
        def try_probe(_):
            return RealDestinationStore(RealApprovalStore(self.directory)).probe(
                value,review,item,self.raw,authorization=auth).reason
        with patch("dashboard.backend.real_model_destination._connect",side_effect=OSError("fixture")) as conn:
            with ThreadPoolExecutor(max_workers=8) as pool:
                outcomes=list(pool.map(try_probe,range(12)))
        self.assertEqual(outcomes.count("peer_unavailable"),1)
        self.assertTrue(set(outcomes)<={"peer_unavailable","peer_already_attempted","authority_unavailable"})
        self.assertEqual(conn.call_count,1)
        self.assertEqual(self.rows(),[(item.reservation_id,review.binding)])

    def test_uncertain_reservation_and_incident_cannot_probe(self):
        from dashboard.backend.real_model_authority import TrustedUsage
        self.store.upgrade()
        value=intent_for("http://127.0.0.1:8080/v1")
        review=review_for(value,"127.0.0.1")
        auth,item=self.activate(value)
        self.store.register(value,review)
        bound=TrustedInputBound(value.binding,"chat",hashlib.sha256(self.raw).hexdigest(),"1"*64,11)
        second=self.authority.reserve(value,self.raw,authorization=auth,bound=bound).reservation
        self.authority.reconcile(value,item)
        with patch("socket.socket",side_effect=AssertionError("unexpected socket")):
            self.assertEqual(self.store.probe(value,review,item,self.raw,authorization=auth).reason,"destination_denied")
            usage=TrustedUsage(item.reservation_id,value.binding,item.plan.request_sha256,"1"*64,"2"*64,12,1,0)
            self.assertEqual(self.authority.reconcile(value,item,usage=usage).reason,"usage_incident")
            self.assertEqual(self.store.probe(value,review,second,self.raw,authorization=auth).reason,"usage_incident")
        self.assertEqual(self.rows(),[])

    @unittest.skipUnless(shutil.which("openssl"),"OpenSSL needed for disposable TLS fixtures")
    def test_real_tls_success_wrong_name_wrong_trust_and_exact_review(self):
        self.store.upgrade()
        def cert(name,san):
            key=self.directory/(name+".key")
            crt=self.directory/(name+".pem")
            subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","2",
                            "-subj","/CN=fixture.invalid","-addext",f"subjectAltName={san}",
                            "-keyout",str(key),"-out",str(crt)],check=True,capture_output=True,timeout=20)
            return key,crt
        key,good=cert("good","IP:127.0.0.1")
        wrongkey,wrong=cert("wrong","DNS:fixture.invalid")
        for i,(server_key,server_cert,trust,expected) in enumerate(((key,good,good,"peer_verified"),
                (wrongkey,wrong,wrong,"peer_unavailable"),(key,good,wrong,"peer_unavailable"))):
            with self.subTest(expected=expected,i=i),socket.socket() as listener:
                listener.bind(("127.0.0.1",0))
                listener.listen(1)
                listener.settimeout(5)
                endpoint=f"https://127.0.0.1:{listener.getsockname()[1]}/v1"
                value=intent_for(endpoint,scope=f"lab-{i}")
                ca=trust.read_bytes()
                review=review_for(value,"127.0.0.1",ca)
                auth,item=self.activate(value)
                self.store.register(value,review,ca_pem=ca)
                with self.assertRaises(DestinationError):
                    self.store.register(value,replace(review,ca_sha256=hashlib.sha256(wrong.read_bytes() if trust==good else good.read_bytes()).hexdigest()),
                                        ca_pem=wrong.read_bytes() if trust==good else good.read_bytes())
                context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                context.load_cert_chain(server_cert,server_key)
                received=[]
                def serve():
                    try:
                        with listener.accept()[0] as conn:
                            conn.settimeout(5)
                            with context.wrap_socket(conn,server_side=True) as secure:
                                received.append(secure.recv(1024))
                    except (OSError,ssl.SSLError):
                        # A probe closes immediately; TLS 1.3 session tickets
                        # may race the close, producing reset rather than EOF.
                        pass
                thread=threading.Thread(target=serve,daemon=True)
                thread.start()
                with patch("socket.getaddrinfo",side_effect=AssertionError("DNS forbidden")):
                    result=self.store.probe(value,review,item,self.raw,authorization=auth,ca_pem=ca)
                thread.join(6)
                self.assertEqual(result.reason,expected)
                self.assertTrue(all(data==b"" for data in received))
                self.assertFalse(thread.is_alive())

    def test_schema_downgrade_and_safe_projection(self):
        self.store.upgrade()
        value=intent_for("http://127.0.0.1:8080/v1")
        review=review_for(value,"127.0.0.1")
        auth,item=self.activate(value)
        self.store.register(value,review)
        with closing(sqlite3.connect(self.directory/"model-approvals.sqlite")) as db,db:
            db.execute("UPDATE version SET schema_version=5")
        self.assertEqual(self.store.probe(value,review,item,self.raw,authorization=auth).reason,"authority_unavailable")
        with self.assertRaises(ApprovalError):
            self.store.upgrade()
        self.assertEqual(peer_evidence(PeerResult("private-sentinel"))["outcome"],"destination_denied")


if __name__=="__main__":
    unittest.main()
