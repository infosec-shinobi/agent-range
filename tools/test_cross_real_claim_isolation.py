"""H04.5b2b: stale active identities and unspent claims across real profiles.

Controlled local TLS and independent read-only authority observations only.
No actual vendor, account, native tokenizer or live credentials.
"""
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

from dashboard.backend.model_approval import ApprovalError
from dashboard.backend.real_model_commercial import CommercialReviewError
from dashboard.backend.real_model_egress import EgressReviewError
from dashboard.backend.real_model_execution import ControlledRealModelExecutor
from dashboard.backend.real_model_authority import RealApprovalStore
from tools import real_model_acceptance_fixture as f
from tools import run_real_model_acceptance as a


@unittest.skipUnless(os.name == "posix" and shutil.which("openssl"),
                     "controlled private POSIX files and OpenSSL required")
class CrossRealClaimIsolationTests(unittest.TestCase):
    def trial(self, initial, opposite):
        with TemporaryDirectory(prefix="agent-range-cross-claim-") as tmp:
            root = Path(tmp).resolve()
            ca, leaf, context = f.tls_fixture(root, shutil.which("openssl"))
            authority = a._Authority(root)
            blocked = []

            def deny(*_args, **_kwargs):
                blocked.append(True)
                raise f.AcceptanceError("unexpected_network")

            def history():
                # Exact private rows, never exported or printed. Independent
                # transaction so the observed snapshots cannot be fabricated
                # by the admission or execution path under test.
                tables = ("approvals", "identities", "policies", "real_approvals",
                          "real_reservations", "real_reconciliations", "real_destinations",
                          "real_credential_claims", "real_peer_attempts", "real_dispatch_attempts",
                          "real_commercial_reviews", "real_commercial_keys",
                          "real_commercial_reservation_reviews", "real_general_egress_reviews",
                          "real_general_egress_keys", "real_general_egress_reservation_reviews")
                with closing(sqlite3.connect((authority.dbdir/"model-approvals.sqlite").as_uri()
                                             +"?mode=ro", uri=True)) as db:
                    db.execute("BEGIN")
                    return tuple(frozenset(db.execute("SELECT * FROM "+table).fetchall())
                                 for table in tables)

            def denied_unchanged(operation):
                before = history()
                operation()
                self.assertTrue(history() == before, "denial changed authority history")

            with (f.native_double(), patch.object(socket.socket,"connect",side_effect=deny),
                  patch.object(socket.socket,"connect_ex",side_effect=deny),
                  patch("socket.getaddrinfo",side_effect=deny),
                  f.LoopbackPeer(initial,context) as old_peer,
                  f.LoopbackPeer(opposite,context) as new_peer):
                scope = "cross-claim"
                old = f.new_intent(initial,scope,secrets.token_hex(16),old_peer.port)
                old_bearer = authority.activate(old)
                old_raw = f.raw_request(initial)
                old_dest,old_review,old_deployment = f.owner_review(initial,old,old_raw,ca,leaf)
                authority.register(initial,old,old_raw,old_dest,old_review,old_deployment,ca)
                authority.provision(initial,old,old_review,secrets.token_hex(32).encode("ascii"))
                reservation = authority.reserve(initial,old,old_raw,old_bearer,old_review)
                self.assertEqual(reservation.reason,"reserved")
                old_item = reservation.reservation
                self.assertIsNotNone(old_item)
                old_snapshot = authority.snapshot(initial,old)
                self.assertEqual(old_snapshot["reserved_requests"],1)
                self.assertEqual(old_snapshot["dispatch_claims"],0)

                new = f.new_intent(opposite,scope,secrets.token_hex(16),new_peer.port)
                new_bearer = authority.activate(new,previous=old.config.generation)
                raw = f.raw_request(opposite)
                dest,review,deployment = f.owner_review(opposite,new,raw,ca,leaf)

                # Old identity is deliberately still active, but its approval
                # generation is inactive. Do not rely on retirement as oracle.
                with closing(sqlite3.connect((authority.dbdir/"model-approvals.sqlite").as_uri()
                                             +"?mode=ro",uri=True)) as db:
                    self.assertEqual(db.execute("""SELECT a.active,i.lifecycle FROM approvals a
                        JOIN identities i USING(scope,generation) WHERE a.scope=? AND a.generation=?""",
                        (scope,old.config.generation)).fetchall(),[(0,"active")])

                def old_registration():
                    with self.assertRaises(ApprovalError):
                        authority.register(initial,old,old_raw,old_dest,old_review,old_deployment,ca)

                def mixed_registration():
                    with self.assertRaises((CommercialReviewError,EgressReviewError)):
                        authority.register(opposite,new,raw,old_dest,review,deployment,ca)
                    with self.assertRaises((CommercialReviewError,EgressReviewError)):
                        authority.register(opposite,new,raw,dest,old_review,old_deployment,ca)

                denied_unchanged(old_registration)
                denied_unchanged(mixed_registration)
                self.assertTrue(a._nothing(authority.snapshot(opposite,new)))
                authority.register(opposite,new,raw,dest,review,deployment,ca)
                key = secrets.token_hex(32).encode("ascii")
                authority.provision(opposite,new,review,key)

                def stale_admissions():
                    self.assertIsNone(authority.reserve(initial,old,old_raw,old_bearer,old_review).reservation)
                    self.assertIsNone(authority.reserve(opposite,new,raw,old_bearer,review).reservation)
                    self.assertIsNone(authority.reserve(initial,old,old_raw,new_bearer,old_review).reservation)

                denied_unchanged(stale_admissions)
                new_result = authority.reserve(opposite,new,raw,new_bearer,review)
                self.assertEqual(new_result.reason,"reserved")
                new_item = new_result.reservation
                self.assertIsNotNone(new_item)

                def stale_execution():
                    for profile,intent,request,bearer,item,peer_dest in (
                        (initial,old,old_raw,old_bearer,old_item,old_dest),
                        (initial,old,old_raw,new_bearer,old_item,old_dest),
                        (opposite,new,raw,old_bearer,new_item,dest),
                        (opposite,new,raw,new_bearer,old_item,dest),
                        (initial,old,old_raw,old_bearer,new_item,old_dest),
                        (opposite,new,raw,new_bearer,new_item,old_dest),
                    ):
                        self.assertIsNone(authority.execute(profile,intent,request,bearer,item,peer_dest,ca).text)

                # Observe peer-attempt count as well as socket tripwire. A
                # hidden attempt cannot be mistaken for a denied dispatch.
                with old_peer.connection_guard():
                    denied_unchanged(stale_execution)
                self.assertEqual((old_peer.connect_attempts,old_peer.requests,old_peer.unexpected_network),(0,0,0))
                with new_peer.connection_guard():
                    denied_unchanged(stale_execution)
                self.assertEqual((new_peer.connect_attempts,new_peer.requests,new_peer.unexpected_network),(0,0,0))
                self.assertTrue(authority.snapshot(initial,old)==old_snapshot)

                # Reopening the executor cannot revive the stale reservation.
                authority.executor = ControlledRealModelExecutor(RealApprovalStore(authority.dbdir),authority.keydir)
                with new_peer.connection_guard():
                    denied_unchanged(stale_execution)
                self.assertEqual(new_peer.connect_attempts,0)
                new_peer.start(key)
                with new_peer.connection_guard():
                    result = authority.execute(opposite,new,raw,new_bearer,new_item,dest,ca)
                new_peer.finish()
                self.assertEqual(result.reason,"response_released")
                self.assertEqual((new_peer.connect_attempts,new_peer.requests,new_peer.unexpected_network),(1,1,0))
                settled = authority.snapshot(opposite,new)
                self.assertEqual(settled["charged"],list(a.EXPECTED_SETTLED[opposite]))
                self.assertEqual(settled["settlement"],"settled")
                self.assertTrue(authority.snapshot(initial,old)==old_snapshot)
                def settled_replay():
                    self.assertIsNone(authority.execute(opposite,new,raw,new_bearer,new_item,dest,ca).text)

                with new_peer.connection_guard():
                    denied_unchanged(stale_execution)
                    denied_unchanged(settled_replay)
                self.assertEqual((new_peer.connect_attempts,new_peer.requests,new_peer.unexpected_network),(1,1,0))
                self.assertFalse(blocked)

    def test_stale_commercial_to_diy(self):
        self.trial(f.COMMERCIAL,f.DIY)

    def test_stale_diy_to_commercial(self):
        self.trial(f.DIY,f.COMMERCIAL)
