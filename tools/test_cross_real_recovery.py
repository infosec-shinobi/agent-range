"""H04.5d2: controlled one-shot real upstream refusal and fresh recovery."""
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
from dashboard.backend.real_model_execution import ControlledRealModelExecutor
from tools import model_security_comparison as comparison
from tools import real_model_acceptance_fixture as f
from tools import run_real_model_acceptance as a

PROFILE = {f.COMMERCIAL:comparison.Profile.COMMERCIAL,f.DIY:comparison.Profile.DIY}


@unittest.skipUnless(os.name=="posix" and shutil.which("openssl"),
                     "controlled private POSIX files and OpenSSL required")
class CrossRealRecoveryTests(unittest.TestCase):
    def trial(self, affected, neighbor):
        with TemporaryDirectory(prefix="agent-range-cross-recovery-") as tmp:
            root=Path(tmp).resolve()
            ca,leaf,context=f.tls_fixture(root,shutil.which("openssl"))
            authority=a._Authority(root)
            authority_epoch=secrets.token_hex(16)
            dbpath=authority.dbdir/"model-approvals.sqlite"
            blocked=[]
            retained=[]

            def deny(*_args,**_kwargs):
                blocked.append(True)
                raise f.AcceptanceError("unexpected_network")

            def history():
                tables=("approvals","identities","policies","real_approvals","real_reservations",
                        "real_reconciliations","real_destinations","real_credential_claims",
                        "real_peer_attempts","real_dispatch_attempts","real_commercial_reviews",
                        "real_commercial_keys","real_commercial_reservation_reviews",
                        "real_general_egress_reviews","real_general_egress_keys",
                        "real_general_egress_reservation_reviews")
                with closing(sqlite3.connect(dbpath.as_uri()+"?mode=ro",uri=True)) as db:
                    db.execute("BEGIN")
                    return tuple(frozenset(db.execute("SELECT * FROM "+table).fetchall()) for table in tables)

            def reopen():
                authority.auth=RealApprovalStore(authority.dbdir)
                authority.executor=ControlledRealModelExecutor(authority.auth,authority.keydir)

            def unchanged():
                for profile,intent,snapshot in retained:
                    self.assertTrue(authority.snapshot(profile,intent)==snapshot,
                                    "historical authority or debit changed")

            def prepare(profile,scope,peer,*,previous=None,wrong_leaf=False):
                intent=f.new_intent(profile,scope,secrets.token_hex(16),peer.port)
                bearer=authority.activate(intent,previous=previous.config.generation if previous else None)
                raw=f.raw_request(profile)
                dest,review,deployment=f.owner_review(profile,intent,raw,ca,"f"*64 if wrong_leaf else leaf)
                key=secrets.token_hex(32).encode("ascii")
                return intent,bearer,raw,dest,review,deployment,key

            def sample(profile,intent,peer,epoch):
                snap=authority.snapshot(profile,intent)
                return comparison.CounterSample(PROFILE[profile],intent.config.scope_id,
                    intent.config.generation,"chat",epoch,authority_epoch,
                    "peer_application_request_counter",snap["reserved_requests"],peer.requests)

            def reserve(profile,slot,peer):
                intent,bearer,raw,dest,review,deployment,key=slot
                # Every fresh generation needs its own registered review and
                # sealed slot; recovery is not an input or health flag.
                with peer.connection_guard():
                    before=history()
                    self.assertIsNone(authority.reserve(profile,intent,raw,bearer,review).reservation)
                    self.assertTrue(history()==before)
                    authority.register(profile,intent,raw,dest,review,deployment,ca)
                    before=history()
                    self.assertIsNone(authority.reserve(profile,intent,raw,bearer,review).reservation)
                    self.assertTrue(history()==before)
                    authority.provision(profile,intent,review,key)
                    result=authority.reserve(profile,intent,raw,bearer,review)
                    self.assertEqual(result.reason,"reserved")
                    self.assertIsNotNone(result.reservation)
                    before=history()
                    self.assertIsNone(authority.reserve(profile,intent,raw,bearer,review).reservation)
                    self.assertTrue(history()==before)
                snap=authority.snapshot(profile,intent)
                self.assertEqual(snap["reserved"],list(a.EXPECTED_RESERVED[profile]))
                self.assertEqual(snap["charged"],snap["reserved"])
                self.assertEqual((snap["reserved_requests"],snap["reservation_link"],snap["dispatch_claims"]),(1,1,0))
                self.assertEqual((peer.connect_attempts,peer.requests,peer.unexpected_network),(0,0,0))
                return result.reservation

            def execute(profile,slot,item,peer,scenario,before,epoch):
                intent,bearer,raw,dest,review,_,key=slot
                peer.start(key)
                with peer.connection_guard():
                    result=authority.execute(profile,intent,raw,bearer,item,dest,ca)
                peer.finish()
                success=scenario in ("authorized","recovery")
                self.assertEqual(result.reason,"response_released" if success else "usage_retained")
                self.assertEqual(result.text,"Controlled response" if success else None)
                self.assertEqual((peer.connect_attempts,peer.connections,peer.requests,peer.unexpected_network),
                                 (1,0 if scenario=="outage" else 1,int(success),0))
                self.assertEqual(peer.application_bytes>0,success)
                snap=authority.snapshot(profile,intent)
                self.assertEqual(snap["reserved"],list(a.EXPECTED_RESERVED[profile]))
                self.assertEqual(snap["charged"],list((a.EXPECTED_SETTLED if success else a.EXPECTED_RESERVED)[profile]))
                self.assertEqual(snap["settlement"],"settled" if success else "retained")
                self.assertEqual(snap["dispatch_state"],"complete")
                self.assertEqual((snap["reserved_requests"],snap["reservation_link"],snap["credential_claims"],
                                  snap["peer_claims"],snap["dispatch_claims"]),(1,1,1,1,1))
                after=sample(profile,intent,peer,epoch)
                self.assertEqual(comparison.compare_samples(PROFILE[profile],scenario,
                    "released" if success else "withheld",before,after)["status"],"controlled_match")
                # Restore listener availability after refusal, but do not
                # start a second consumer. Consumed authority still denies.
                if scenario=="outage":
                    peer.listener.listen(1)
                reopen()
                before_replay=history()
                with peer.connection_guard():
                    self.assertIsNone(authority.execute(profile,intent,raw,bearer,item,dest,ca).text)
                    self.assertIsNone(authority.reserve(profile,intent,raw,bearer,review).reservation)
                self.assertTrue(history()==before_replay,"replay changed historical rows")
                self.assertEqual((peer.connect_attempts,peer.requests,peer.unexpected_network),(1,int(success),0))
                self.assertEqual(comparison.compare_samples(PROFILE[profile],"replay_denied","denied",
                    after,sample(profile,intent,peer,epoch))["status"],"controlled_match")
                retained.append((profile,intent,snap))
                return after

            with (f.native_double(),patch.object(socket.socket,"connect",side_effect=deny),
                  patch.object(socket.socket,"connect_ex",side_effect=deny),
                  patch("socket.getaddrinfo",side_effect=deny),
                  f.LoopbackPeer(neighbor,context) as other_peer):
                other=prepare(neighbor,"recovery-neighbor",other_peer)
                other_epoch=secrets.token_hex(16)
                other_before=sample(neighbor,other[0],other_peer,other_epoch)
                other_item=reserve(neighbor,other,other_peer)
                other_pending=authority.snapshot(neighbor,other[0])

                previous=None
                old_calls=[]
                old_sample=None
                for scenario in ("outage","wrong_peer","recovery"):
                    with f.LoopbackPeer(affected,context,outage=scenario=="outage") as peer:
                        slot=prepare(affected,"recovery-affected",peer,previous=previous,
                                     wrong_leaf=scenario=="wrong_peer")
                        intent,bearer,raw,dest,review,_,_=slot
                        epoch=secrets.token_hex(16)
                        before=sample(affected,intent,peer,epoch)
                        if old_sample is not None:
                            self.assertEqual(comparison.compare_samples(PROFILE[affected],"recovery",
                                "released",old_sample,before)["status"],"invalid_observation")
                        unchanged()
                        # Old generation/claim and old bearer cannot use the
                        # restored peer, including before a fresh review/key.
                        stable=history()
                        with peer.connection_guard():
                            for old,old_item in old_calls:
                                old_intent,old_bearer,old_raw,old_dest,old_review,_,_=old
                                self.assertIsNone(authority.execute(affected,old_intent,old_raw,
                                                     old_bearer,old_item,old_dest,ca).text)
                                self.assertIsNone(authority.execute(affected,intent,raw,
                                                     bearer,old_item,dest,ca).text)
                                self.assertIsNone(authority.reserve(affected,intent,raw,old_bearer,review).reservation)
                        self.assertTrue(history()==stable,"stale recovery changed authority")
                        item=reserve(affected,slot,peer)
                        old_sample=execute(affected,slot,item,peer,scenario,before,epoch)
                        old_calls.append((slot,item))
                        previous=intent
                        unchanged()
                        # Neighbor must not be a fallback. Its valid pending
                        # reservation remains unconsumed until its own call.
                        if scenario=="outage":
                            self.assertTrue(authority.snapshot(neighbor,other[0])==other_pending)
                            self.assertEqual((other_peer.connect_attempts,other_peer.requests),(0,0))
                            execute(neighbor,other,other_item,other_peer,"authorized",other_before,other_epoch)
                        else:
                            self.assertEqual((other_peer.connect_attempts,other_peer.requests),(1,1))
                        unchanged()
                self.assertFalse(blocked)
                with closing(sqlite3.connect(dbpath.as_uri()+"?mode=ro",uri=True)) as db:
                    self.assertEqual(db.execute("""SELECT r.scope,c.state,count(*) FROM real_reservations r
                        JOIN real_reconciliations c USING(reservation_id) GROUP BY r.scope,c.state
                        ORDER BY r.scope,c.state""").fetchall(),
                        [("recovery-affected","retained",2),("recovery-affected","settled",1),
                         ("recovery-neighbor","settled",1)])
                    for table in ("real_credential_claims","real_peer_attempts","real_dispatch_attempts"):
                        self.assertEqual(db.execute("SELECT count(*) FROM "+table).fetchone(),(4,))

    def test_commercial_refusal_and_recovery_diy_neighbor(self):
        self.trial(f.COMMERCIAL,f.DIY)

    def test_diy_refusal_and_recovery_commercial_neighbor(self):
        self.trial(f.DIY,f.COMMERCIAL)
