"""Controlled local secret fixtures; no network or real credential."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
import hashlib
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalError, ApprovalStore
from dashboard.backend.model_profile import ProfileError
from dashboard.backend.real_model_authority import RealApprovalStore, TrustedUsage
from dashboard.backend.real_model_contract import TrustedInputBound
from dashboard.backend.real_model_credentials import (
    CredentialError, CredentialResult, RealCredentialStore, ResolvedCredential, credential_evidence,
)
from dashboard.backend.test_real_model_contract import envelope, parse, payload

SECRET=b"fixture-private-key-sentinel"


class RealCredentialTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.authority_dir=self.root/"authority"
        self.authority_dir.mkdir(mode=0o700)
        self.secret_dir=self.root/"private-credentials"
        self.secret_dir.mkdir(mode=0o700)
        self.path=self.authority_dir/"model-approvals.sqlite"
        ApprovalStore.initialize(self.authority_dir)
        self.authority=RealApprovalStore(self.authority_dir)
        self.authority.upgrade()
        self.authority.upgrade_reservations()
        self.authority.upgrade_reconciliation()
        self.store=RealCredentialStore(self.authority,self.secret_dir)
        self.intent=parse(envelope())
        self.raw=payload()
        for target in ("socket.socket","socket.getaddrinfo"):
            p=patch(target,side_effect=AssertionError("unexpected network"))
            p.start()
            self.addCleanup(p.stop)

    def rows(self,query="SELECT * FROM real_credential_claims"):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute(query).fetchall()

    def activate(self,intent=None,previous=None,agent_id="agent-one"):
        intent=self.intent if intent is None else intent
        self.authority.approve(intent,previous=previous)
        return self.identity(intent,agent_id)

    def identity(self,intent,agent_id):
        token=self.authority.issue(intent,agent_id)
        self.authority.transition(intent,agent_id,"draft","active")
        for route in intent.config.routes:
            if agent_id in route.agent_ids:
                self.authority.policy(intent,agent_id,route.route_id,True)
        return "Bearer "+token

    def reserve(self,auth,intent=None,raw=None,route="chat"):
        intent=self.intent if intent is None else intent
        raw=self.raw if raw is None else raw
        bound=TrustedInputBound(intent.binding,route,hashlib.sha256(raw).hexdigest(),"1"*64,11)
        result=self.authority.reserve(intent,raw,authorization=auth,bound=bound)
        self.assertEqual(result.reason,"reserved")
        return result.reservation

    def resolve(self,auth,item,**kwargs):
        args=dict(intent=self.intent,reservation=item,raw=self.raw,authorization=auth)
        return self.store.resolve(**(args|kwargs))

    def test_explicit_upgrade_preserves_v4_and_no_automatic_creation(self):
        auth=self.activate()
        item=self.reserve(auth)
        before=self.rows("SELECT * FROM real_reservations")
        self.assertEqual(self.resolve(auth,item).reason,"authority_unavailable")
        self.assertEqual(self.rows("SELECT schema_version FROM version"),[(4,)])
        self.store.upgrade()
        self.store.upgrade()
        self.authority.upgrade_reconciliation()
        self.assertEqual(self.rows("SELECT schema_version FROM version"),[(5,)])
        self.assertEqual(self.rows("SELECT * FROM real_reservations"),before)
        self.assertEqual(self.rows(),[])
        self.assertEqual(list(self.secret_dir.iterdir()),[])

    def test_explicit_unauthenticated_diy_no_files_or_ambient_keys(self):
        self.store.upgrade()
        raw=envelope(upstream="self_hosted")
        raw["config"]["routes"][0]["endpoint"]="http://127.0.0.1:11434/v1"
        self.intent=parse(raw)
        auth=self.activate()
        item=self.reserve(auth)
        with patch.dict(os.environ,{"OPENAI_API_KEY":"ambient-private-sentinel"}), \
             patch("dashboard.backend.real_model_credentials._read",side_effect=AssertionError("read forbidden")):
            result=self.resolve(auth,item)
        self.assertEqual(result.reason,"credential_not_required")
        self.assertIsNone(result.credential.authorization_value)
        self.assertEqual(self.rows(),[(item.reservation_id,"none")])
        self.assertEqual(self.resolve(auth,item).reason,"credential_already_claimed")
        self.assertEqual(credential_evidence(result)["credential_state"],"not_required")
        with self.assertRaisesRegex(CredentialError,"^credential_denied$"):
            self.store.provision(self.intent,"chat",SECRET)

    def test_plaintext_bearer_diy_denied_without_lookup(self):
        self.store.upgrade()
        raw=envelope(upstream="self_hosted")
        raw["config"]["routes"][0].update(endpoint="http://127.0.0.1:11434/v1",credential_ref="secret:local")
        raw["reviews"][0]["authentication"]="bearer"
        self.intent=parse(raw)
        auth=self.activate()
        item=self.reserve(auth)
        with self.assertRaisesRegex(CredentialError,"^credential_denied$"):
            self.store.provision(self.intent,"chat",SECRET)
        with patch("dashboard.backend.real_model_credentials._read",side_effect=AssertionError("read forbidden")):
            self.assertEqual(self.resolve(auth,item).reason,"credential_denied")
        self.assertEqual(self.rows(),[])

    def test_identity_policy_exact_reservation_and_request_before_lookup(self):
        self.store.upgrade()
        raw=envelope()
        raw["config"]["routes"][0]["agent_ids"].append("agent-two")
        self.intent=parse(raw)
        auth=self.activate()
        other=self.identity(self.intent,"agent-two")
        item=self.reserve(auth)
        with patch("dashboard.backend.real_model_credentials._read",side_effect=AssertionError("read forbidden")):
            self.assertEqual(self.resolve(other,item).reason,"identity_or_scope_denied")
            self.assertEqual(self.resolve(auth,item,raw=payload(prompt="tampered")).reason,"credential_denied")
            self.assertEqual(self.resolve(auth,replace(item,reservation_id="f"*32)).reason,"credential_denied")
            self.assertEqual(self.resolve(auth,replace(item,plan=replace(item.plan,input_tokens=1))).reason,
                             "credential_denied")
            self.authority.policy(self.intent,"agent-one","chat",False)
            self.assertEqual(self.resolve(auth,item).reason,"route_denied")
            self.authority.policy(self.intent,"agent-one","chat",True)
            self.authority.transition(self.intent,"agent-one","active","suspended")
            self.assertEqual(self.resolve(auth,item).reason,"identity_or_scope_denied")
            self.authority.transition(self.intent,"agent-one","suspended","active")
            with patch("dashboard.backend.model_approval.time.time",return_value=10**12):
                self.assertEqual(self.resolve(auth,item).reason,"identity_or_scope_denied")
            self.authority.revoke(self.intent)
            self.assertEqual(self.resolve(auth,item).reason,"credential_denied")
        self.assertEqual(self.rows(),[])

    def test_reconciliation_and_scope_incident_deny_pending_claim(self):
        self.store.upgrade()
        auth=self.activate()
        first=self.reserve(auth)
        second=self.reserve(auth)
        self.authority.reconcile(self.intent,first)
        with patch("dashboard.backend.real_model_credentials._read",side_effect=AssertionError("read forbidden")):
            self.assertEqual(self.resolve(auth,first).reason,"credential_denied")
            usage=TrustedUsage(first.reservation_id,self.intent.binding,first.plan.request_sha256,
                "1"*64,"2"*64,12,1,0)
            self.assertEqual(self.authority.reconcile(self.intent,first,usage=usage).reason,"usage_incident")
            self.assertEqual(self.resolve(auth,second).reason,"usage_incident")
        self.assertEqual(self.rows(),[])
        self.assertEqual(self.authority.reserve(self.intent,self.raw,authorization=auth,
            bound=TrustedInputBound(self.intent.binding,"chat",hashlib.sha256(self.raw).hexdigest(),"1"*64,11)).reason,
            "usage_incident")

    def test_unsupported_private_storage_fails_closed_and_consumes_claim(self):
        self.store.upgrade()
        auth=self.activate()
        item=self.reserve(auth)
        with patch("dashboard.backend.real_model_credentials._platform",
                   side_effect=ProfileError("private_posix_required")), \
             patch.dict(os.environ,{"OPENAI_API_KEY":"ambient-private-sentinel"}):
            with self.assertRaisesRegex(CredentialError,"^credential_unavailable$"):
                self.store.provision(self.intent,"chat",SECRET)
            self.assertEqual(self.resolve(auth,item).reason,"credential_unavailable")
        self.assertEqual(self.rows(),[(item.reservation_id,"unavailable")])
        self.assertEqual(self.resolve(auth,item).reason,"credential_already_claimed")

    @unittest.skipUnless(os.name=="posix","private file backend requires POSIX")
    def test_provision_exact_file_claim_once_and_sanitized_evidence(self):
        self.store.upgrade()
        auth=self.activate()
        self.store.provision(self.intent,"chat",SECRET)
        paths=list(self.secret_dir.iterdir())
        self.assertEqual(len(paths),1)
        self.assertEqual(paths[0].read_bytes(),SECRET)
        self.assertEqual(paths[0].stat().st_mode&0o077,0)
        self.assertNotIn("model-test",paths[0].name)
        with self.assertRaisesRegex(CredentialError,"^credential_unavailable$"):
            self.store.provision(self.intent,"chat",b"different-key")
        self.assertEqual(paths[0].read_bytes(),SECRET)
        item=self.reserve(auth)
        result=self.resolve(auth,item)
        self.assertEqual(result.reason,"credential_resolved")
        self.assertEqual(result.credential.authorization_value,b"Bearer "+SECRET)
        evidence=credential_evidence(result)
        self.assertEqual(evidence,{"schema_version":1,"event":"real_credential_resolution",
            "outcome":"credential_resolved","credential_state":"resolved","dispatch_state":"not_executed",
            "qualification":"not_assessed"})
        for marker in (SECRET.decode(),auth.split()[1],item.reservation_id,"secret:model-test",
                       "model.example.invalid",self.intent.binding,str(paths[0])):
            self.assertNotIn(marker,repr(result)+repr(evidence))
        for marker in (SECRET,auth.split()[1].encode(),str(paths[0]).encode()):
            self.assertNotIn(marker,self.path.read_bytes())
        self.store=RealCredentialStore(RealApprovalStore(self.authority_dir),self.secret_dir)
        self.assertEqual(self.resolve(auth,item).reason,"credential_already_claimed")
        self.assertEqual(self.rows(),[(item.reservation_id,"resolved")])

    @unittest.skipUnless(os.name=="posix","private file backend requires POSIX")
    def test_same_reference_never_crosses_scope_route_or_generation(self):
        self.store.upgrade()
        raw=envelope()
        raw["config"]["routes"].append(raw["config"]["routes"][0]|{"route_id":"other"})
        raw["reviews"].append(raw["reviews"][0]|{"route_id":"other"})
        self.intent=parse(raw)
        auth=self.activate()
        self.store.provision(self.intent,"chat",SECRET)
        other_raw=payload(route_id="other")
        other=self.reserve(auth,raw=other_raw,route="other")
        self.assertEqual(self.resolve(auth,other,raw=other_raw).reason,"credential_unavailable")
        raw["config"]["scope_id"]="lab-two"
        foreign=parse(raw)
        foreign_auth=self.activate(foreign)
        item=self.reserve(foreign_auth,foreign)
        self.assertEqual(self.resolve(foreign_auth,item,intent=foreign).reason,"credential_unavailable")
        raw["config"].update(scope_id="lab-one",generation="b"*32)
        newer=parse(raw)
        new_auth=self.activate(newer,previous=self.intent.config.generation)
        new_item=self.reserve(new_auth,newer)
        self.assertEqual(self.resolve(new_auth,new_item,intent=newer).reason,"credential_unavailable")

    @unittest.skipUnless(os.name=="posix","private file backend requires POSIX")
    def test_concurrent_claim_only_one_returns_material(self):
        self.store.upgrade()
        auth=self.activate()
        self.store.provision(self.intent,"chat",SECRET)
        item=self.reserve(auth)
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes=list(pool.map(lambda _:RealCredentialStore(RealApprovalStore(self.authority_dir),
                self.secret_dir).resolve(self.intent,item,self.raw,authorization=auth),range(12)))
        self.assertEqual(sum(r.reason=="credential_resolved" for r in outcomes),1)
        self.assertTrue({r.reason for r in outcomes}<={"credential_resolved","credential_already_claimed","authority_unavailable"})
        self.assertEqual(self.rows(),[(item.reservation_id,"resolved")])

    @unittest.skipUnless(os.name=="posix","private file backend requires POSIX")
    def test_link_permissions_and_invalid_contents_deny(self):
        self.store.upgrade()
        auth=self.activate()
        self.store.provision(self.intent,"chat",SECRET)
        path=next(self.secret_dir.iterdir())
        for damage in ("permissions","hardlink","symlink"):
            with self.subTest(damage=damage):
                item=self.reserve(auth)
                alien=self.root/"other"
                if damage=="permissions":
                    path.chmod(0o644)
                elif damage=="hardlink":
                    os.link(path,alien)
                else:
                    path.rename(alien)
                    path.symlink_to(alien)
                try:
                    self.assertEqual(self.resolve(auth,item).reason,"credential_unavailable")
                finally:
                    if damage=="permissions":
                        path.chmod(0o600)
                    elif damage=="hardlink":
                        alien.unlink()
                    else:
                        path.unlink()
                        alien.rename(path)

    @unittest.skipUnless(os.name=="posix","private file backend requires POSIX")
    def test_invalid_material_no_raw_errors_and_root_separation(self):
        self.store.upgrade()
        auth=self.activate()
        for bad in (b"",b"secret\r\nHeader: value",b"a"*4097,b"has space",b"\xff"):
            with self.assertRaisesRegex(CredentialError,"^credential_denied$"):
                self.store.provision(self.intent,"chat",bad)
        self.assertEqual(list(self.secret_dir.iterdir()),[])
        with self.assertRaisesRegex(CredentialError,"^credential_unavailable$"):
            RealCredentialStore(self.authority,self.authority_dir).provision(self.intent,"chat",SECRET)
        with self.assertRaisesRegex(CredentialError,"^credential_unavailable$"):
            RealCredentialStore(self.authority,self.secret_dir/".."/"authority").provision(self.intent,"chat",SECRET)
        self.store.provision(self.intent,"chat",SECRET)
        path=next(self.secret_dir.iterdir())
        path.write_bytes(b"private-sentinel\n")
        self.assertEqual(self.resolve(auth,self.reserve(auth)).reason,"credential_unavailable")

    @unittest.skipUnless(os.name=="posix","private file backend requires POSIX")
    def test_missing_slot_no_ambient_fallback_and_new_reservation_required(self):
        self.store.upgrade()
        auth=self.activate()
        item=self.reserve(auth)
        with patch.dict(os.environ,{"OPENAI_API_KEY":"ambient-private-sentinel",
                                    "MODEL_TEST":"ambient-private-sentinel"}):
            self.assertEqual(self.resolve(auth,item).reason,"credential_unavailable")
        self.store.provision(self.intent,"chat",SECRET)
        self.assertEqual(self.resolve(auth,item).reason,"credential_already_claimed")
        self.assertEqual(self.resolve(auth,self.reserve(auth)).reason,"credential_resolved")

    @unittest.skipUnless(os.name=="posix","private file backend requires POSIX")
    def test_failed_atomic_publish_cannot_resolve_partial_and_linked_root_denies(self):
        self.store.upgrade()
        auth=self.activate()
        with patch("dashboard.backend.real_model_credentials.os.link",side_effect=OSError("private-sentinel")):
            with self.assertRaisesRegex(CredentialError,"^credential_unavailable$"):
                self.store.provision(self.intent,"chat",SECRET)
        self.assertEqual(list(self.secret_dir.iterdir()),[])
        linked=self.root/"linked"
        linked.symlink_to(self.secret_dir,target_is_directory=True)
        with self.assertRaisesRegex(CredentialError,"^credential_unavailable$"):
            RealCredentialStore(self.authority,linked).provision(self.intent,"chat",SECRET)
        self.assertEqual(self.resolve(auth,self.reserve(auth)).reason,"credential_unavailable")

    def test_claim_insert_failure_never_returns_material_and_downgrade_denies(self):
        self.store.upgrade()
        raw=envelope(upstream="self_hosted")
        self.intent=parse(raw)
        auth=self.activate()
        item=self.reserve(auth)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("""CREATE TRIGGER abort_claim BEFORE INSERT ON real_credential_claims
                BEGIN SELECT RAISE(ABORT,'private-sentinel'); END""")
        result=self.resolve(auth,item)
        self.assertEqual(result.reason,"authority_unavailable")
        self.assertIsNone(result.credential)
        self.assertEqual(self.rows(),[])
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("UPDATE version SET schema_version=4")
        self.assertEqual(self.resolve(auth,item).reason,"authority_unavailable")
        self.assertEqual(credential_evidence(CredentialResult("credential_resolved"))["outcome"],"credential_denied")
        self.assertEqual(credential_evidence(CredentialResult("credential_resolved",
            ResolvedCredential(item,b"bad")))["outcome"],"credential_denied")


if __name__=="__main__":
    unittest.main()
