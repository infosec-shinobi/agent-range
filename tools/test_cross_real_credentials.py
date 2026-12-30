"""H04.5e1 controlled real credential scope, sealed-slot and revocation trials."""
from contextlib import closing
import os
from pathlib import Path
import secrets
import shutil
import socket
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.real_model_authority import RealApprovalStore
from dashboard.backend.real_model_credentials import CredentialError
from dashboard.backend.real_model_execution import ControlledRealModelExecutor
from tools import real_model_acceptance_fixture as f
from tools import run_real_model_acceptance as a


@unittest.skipUnless(os.name=="posix" and shutil.which("openssl"),
                     "controlled private POSIX files and OpenSSL required")
class CrossRealCredentialTests(unittest.TestCase):
    def trial(self,affected,neighbor,*,same_material=False):
        with TemporaryDirectory(prefix="agent-range-cross-credential-") as tmp:
            root=Path(tmp).resolve()
            ca,leaf,context=f.tls_fixture(root,shutil.which("openssl"))
            authority=a._Authority(root)
            dbpath=authority.dbdir/"model-approvals.sqlite"
            blocked=[]

            def deny(*_args,**_kwargs):
                blocked.append(True)
                raise f.AcceptanceError("unexpected_network")

            def rows():
                tables=("approvals","identities","policies","real_approvals","real_reservations",
                        "real_reconciliations","real_destinations","real_credential_claims",
                        "real_peer_attempts","real_dispatch_attempts","real_commercial_reviews",
                        "real_commercial_keys","real_commercial_reservation_reviews",
                        "real_general_egress_reviews","real_general_egress_keys",
                        "real_general_egress_reservation_reviews")
                with closing(sqlite3.connect(dbpath.as_uri()+"?mode=ro",uri=True)) as db:
                    db.execute("BEGIN")
                    return tuple(frozenset(db.execute("SELECT * FROM "+table).fetchall()) for table in tables)

            def files():
                return {p.name:p.read_bytes() for p in authority.keydir.iterdir()}

            def reopen():
                authority.auth=RealApprovalStore(authority.dbdir)
                authority.executor=ControlledRealModelExecutor(authority.auth,authority.keydir)

            def prepare(profile,scope,peer,key,previous=None):
                intent=f.new_intent(profile,scope,secrets.token_hex(16),peer.port)
                bearer=authority.activate(intent,previous=previous.config.generation if previous else None)
                raw=f.raw_request(profile)
                dest,review,deployment=f.owner_review(profile,intent,raw,ca,leaf)
                authority.register(profile,intent,raw,dest,review,deployment,ca)
                return intent,bearer,raw,dest,review,key

            def provision(profile,slot,binding=None):
                intent,_,_,_,review,key=slot
                fn=authority.credentials.provision_commercial if profile==f.COMMERCIAL else authority.credentials.provision_general
                fn(intent,"chat",key,review_binding=review.binding if binding is None else binding)

            def reserve(profile,slot):
                intent,bearer,raw,_,review,_=slot
                result=authority.reserve(profile,intent,raw,bearer,review)
                self.assertEqual(result.reason,"reserved")
                self.assertIsNotNone(result.reservation)
                return result.reservation

            def execute(profile,slot,item):
                intent,bearer,raw,dest,_,_=slot
                return authority.execute(profile,intent,raw,bearer,item,dest,ca)

            def denied_unchanged(operation):
                before=rows(),files()
                operation()
                self.assertTrue((rows(),files())==before,"denial modified private authority or slot")

            def refuse_provision(profile,slot,binding=None):
                with self.assertRaises(CredentialError):
                    provision(profile,slot,binding)

            def claim_snapshot(profile,slot,item,*,state,settlement,charged):
                intent=slot[0]
                snap=authority.snapshot(profile,intent)
                self.assertEqual(snap["reserved"],list(a.EXPECTED_RESERVED[profile]))
                self.assertEqual(snap["charged"],list(charged))
                self.assertEqual(snap["settlement"],settlement)
                self.assertEqual(snap["dispatch_state"],"complete")
                self.assertEqual((snap["reserved_requests"],snap["reservation_link"],snap["credential_claims"],
                                  snap["peer_claims"],snap["dispatch_claims"]),(1,1,1,1,1))
                with closing(sqlite3.connect(dbpath.as_uri()+"?mode=ro",uri=True)) as db:
                    self.assertEqual(db.execute("SELECT state FROM real_credential_claims WHERE reservation_id=?",
                                                (item.reservation_id,)).fetchall(),[(state,)])
                return snap

            with (f.native_double(),patch.object(socket.socket,"connect",side_effect=deny),
                  patch.object(socket.socket,"connect_ex",side_effect=deny),
                  patch("socket.getaddrinfo",side_effect=deny),
                  f.LoopbackPeer(affected,context) as peer,
                  f.LoopbackPeer(neighbor,context) as other_peer):
                first_key=secrets.token_hex(32).encode("ascii")
                other_key=first_key if same_material else secrets.token_hex(32).encode("ascii")
                first=prepare(affected,"credential-affected",peer,first_key)
                other=prepare(neighbor,"credential-neighbor",other_peer,other_key)
                self.assertEqual(first[0].config.routes[0].credential_ref,other[0].config.routes[0].credential_ref)

                # An immutable owner review cannot provision another scope,
                # including a same-profile/same-reference approval.
                denied_unchanged(lambda:refuse_provision(affected,first,other[4].binding))
                denied_unchanged(lambda:refuse_provision(neighbor,other,first[4].binding))
                first_path=authority.provision(affected,first[0],first[4],first_key)
                other_path=authority.provision(neighbor,other[0],other[4],other_key)
                self.assertNotEqual(first_path,other_path)
                first_bytes,other_bytes=first_path.read_bytes(),other_path.read_bytes()
                self.assertTrue(first_bytes!=other_bytes,"sealed slots did not differ")
                denied_unchanged(lambda:refuse_provision(affected,first))
                denied_unchanged(lambda:refuse_provision(neighbor,other))

                item=reserve(affected,first)
                other_item=reserve(neighbor,other)
                other_pending=authority.snapshot(neighbor,other[0])

                # Neither the standalone resolver nor a foreign bearer may
                # access this registered joined credential.
                def wrong_access():
                    self.assertIsNone(authority.credentials.resolve(first[0],item,first[2],
                                      authorization=first[1]).credential)
                    self.assertIsNone(authority.credentials.resolve(first[0],item,first[2],
                                      authorization=other[1]).credential)
                    self.assertIsNone(authority.execute(affected,first[0],first[2],other[1],item,
                                                        first[3],ca).text)
                with peer.connection_guard():
                    denied_unchanged(wrong_access)
                self.assertEqual(peer.connect_attempts,0)

                # Copy an entire valid sealed sibling slot, preserving target
                # permissions. Same-material cases exercise nonce/binding
                # rather than a mere differing-key or profile-prefix check.
                first_path.write_bytes(other_bytes)
                with peer.connection_guard():
                    result=execute(affected,first,item)
                self.assertEqual((result.reason,result.text),("credential_unavailable",None))
                self.assertEqual((peer.connect_attempts,peer.requests,peer.unexpected_network),(0,0,0))
                failed=claim_snapshot(affected,first,item,state="unavailable",settlement="retained",
                                      charged=a.EXPECTED_RESERVED[affected])
                self.assertTrue(authority.snapshot(neighbor,other[0])==other_pending)
                self.assertTrue(other_path.read_bytes()==other_bytes)
                self.assertEqual((other_peer.connect_attempts,other_peer.requests),(0,0))

                # Restoring original bytes cannot revive the consumed claim.
                first_path.write_bytes(first_bytes)
                reopen()
                with peer.connection_guard():
                    def replay():
                        self.assertIsNone(execute(affected,first,item).text)
                        self.assertIsNone(authority.reserve(affected,first[0],first[2],first[1],first[4]).reservation)
                        refuse_provision(affected,first)
                    denied_unchanged(replay)
                self.assertEqual(peer.connect_attempts,0)

                other_peer.start(other_key)
                with other_peer.connection_guard():
                    result=execute(neighbor,other,other_item)
                other_peer.finish()
                self.assertEqual(result.reason,"response_released")
                self.assertEqual((other_peer.connect_attempts,other_peer.requests,other_peer.unexpected_network),(1,1,0))
                settled=claim_snapshot(neighbor,other,other_item,state="resolved",settlement="settled",
                                       charged=a.EXPECTED_SETTLED[neighbor])

                # Fresh scoped material is not a revocation bypass. Revoke
                # review after verified TLS connect and before application send.
                with f.LoopbackPeer(affected,context) as revoked_peer:
                    fresh_key=secrets.token_hex(32).encode("ascii")
                    fresh=prepare(affected,"credential-affected",revoked_peer,fresh_key,previous=first[0])
                    fresh_path=authority.provision(affected,fresh[0],fresh[4],fresh_key)
                    fresh_bytes=fresh_path.read_bytes()
                    fresh_item=reserve(affected,fresh)
                    revoked_peer.start(fresh_key)
                    with revoked_peer.connection_guard(before_return=lambda:authority.revoke(affected,fresh[0])):
                        result=execute(affected,fresh,fresh_item)
                    revoked_peer.finish()
                    self.assertEqual((result.reason,result.text),("usage_retained",None))
                    self.assertEqual((revoked_peer.connect_attempts,revoked_peer.connections,revoked_peer.requests,
                                      revoked_peer.application_bytes,revoked_peer.unexpected_network),(1,1,0,0,0))
                    revoked=claim_snapshot(affected,fresh,fresh_item,state="resolved",settlement="retained",
                                           charged=a.EXPECTED_RESERVED[affected])
                    self.assertFalse(revoked["review_active"])
                    self.assertTrue(fresh_path.read_bytes()==fresh_bytes)
                    reopen()
                    with revoked_peer.connection_guard():
                        def revoked_replay():
                            self.assertIsNone(execute(affected,fresh,fresh_item).text)
                            self.assertIsNone(authority.reserve(affected,fresh[0],fresh[2],fresh[1],fresh[4]).reservation)
                            refuse_provision(affected,fresh)
                        denied_unchanged(revoked_replay)
                    self.assertEqual((revoked_peer.connect_attempts,revoked_peer.requests),(1,0))
                self.assertTrue(authority.snapshot(affected,first[0])==failed)
                self.assertTrue(authority.snapshot(neighbor,other[0])==settled)
                self.assertTrue(authority.snapshot(affected,fresh[0])==revoked)
                self.assertFalse(blocked)

    def test_commercial_slot_from_diy_denied(self):
        self.trial(f.COMMERCIAL,f.DIY)

    def test_diy_slot_from_commercial_denied(self):
        self.trial(f.DIY,f.COMMERCIAL)

    def test_commercial_same_material_other_scope_denied(self):
        self.trial(f.COMMERCIAL,f.COMMERCIAL,same_material=True)

    def test_diy_same_material_other_scope_denied(self):
        self.trial(f.DIY,f.DIY,same_material=True)

    def test_deleted_sealed_slot_after_claim_denies_application_send(self):
        # Claim-time validation is insufficient if a protected slot is
        # removed before the first application write. Both real profiles
        # must independently reread the exact sealed bytes before sending.
        for profile in f.PROFILES:
            with self.subTest(profile=profile), TemporaryDirectory(prefix="credential-send-") as tmp:
                root=Path(tmp).resolve()
                ca,leaf,context=f.tls_fixture(root,shutil.which("openssl"))
                authority=a._Authority(root)
                with f.native_double(),f.LoopbackPeer(profile,context) as peer:
                    intent=f.new_intent(profile,"credential-send",secrets.token_hex(16),peer.port)
                    bearer=authority.activate(intent)
                    raw=f.raw_request(profile)
                    dest,review,deployment=f.owner_review(profile,intent,raw,ca,leaf)
                    authority.register(profile,intent,raw,dest,review,deployment,ca)
                    key=secrets.token_hex(32).encode("ascii")
                    slot=authority.provision(profile,intent,review,key)
                    item=authority.reserve(profile,intent,raw,bearer,review).reservation
                    self.assertIsNotNone(item)
                    peer.start(key)
                    with peer.connection_guard(before_return=slot.unlink):
                        result=authority.execute(profile,intent,raw,bearer,item,dest,ca)
                    peer.finish()
                    self.assertEqual((result.reason,result.text),("usage_retained",None))
                    self.assertEqual((peer.connect_attempts,peer.connections,peer.requests,
                                      peer.application_bytes,peer.unexpected_network),(1,1,0,0,0))
                    snap=authority.snapshot(profile,intent)
                    self.assertEqual(snap["charged"],list(a.EXPECTED_RESERVED[profile]))
                    self.assertEqual((snap["settlement"],snap["dispatch_state"]),("retained","complete"))
                    self.assertEqual((snap["credential_claims"],snap["peer_claims"],snap["dispatch_claims"]),(1,1,1))
                    self.assertTrue(snap["review_active"])
                    authority.executor=ControlledRealModelExecutor(RealApprovalStore(authority.dbdir),authority.keydir)
                    with peer.connection_guard():
                        self.assertIsNone(authority.execute(profile,intent,raw,bearer,item,dest,ca).text)
                    self.assertTrue(authority.snapshot(profile,intent)==snap)
                    self.assertEqual((peer.connect_attempts,peer.requests),(1,0))
