"""H04.5c2 controlled one-shot budgets, concurrent claims and settlement.

No external provider, account, native tokenizer, or actual monetary effect.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from contextlib import closing
from dataclasses import replace
import os
from pathlib import Path
import secrets
import shutil
import socket
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier, Event
import unittest
from unittest.mock import patch

from dashboard.backend.real_model_authority import RealApprovalStore
from dashboard.backend.real_model_commercial import CommercialReviewError
from dashboard.backend.real_model_egress import EgressReviewError
from dashboard.backend.real_model_execution import ControlledRealModelExecutor
from tools import real_model_acceptance_fixture as f
from tools import run_real_model_acceptance as a
from tools.test_cross_synthetic_budgets import parallel


@unittest.skipUnless(os.name == "posix" and shutil.which("openssl"),
                     "controlled private POSIX files and OpenSSL required")
class CrossRealBudgetTests(unittest.TestCase):
    def trial(self, incident_profile):
        with TemporaryDirectory(prefix="agent-range-cross-budget-") as tmp:
            root = Path(tmp).resolve()
            ca, leaf, context = f.tls_fixture(root, shutil.which("openssl"))
            authority = a._Authority(root)
            dbpath = authority.dbdir / "model-approvals.sqlite"
            blocked = []

            def deny(*_args, **_kwargs):
                blocked.append(True)
                raise f.AcceptanceError("unexpected_network")

            def history():
                tables = ("real_reservations", "real_reconciliations", "real_credential_claims",
                          "real_peer_attempts", "real_dispatch_attempts", "real_destinations",
                          "real_commercial_reviews", "real_commercial_keys",
                          "real_commercial_reservation_reviews", "real_general_egress_reviews",
                          "real_general_egress_keys", "real_general_egress_reservation_reviews")
                with closing(sqlite3.connect(dbpath.as_uri()+"?mode=ro", uri=True)) as db:
                    db.execute("BEGIN")
                    return tuple(frozenset(db.execute("SELECT * FROM "+t).fetchall()) for t in tables)

            def reopen():
                authority.auth = RealApprovalStore(authority.dbdir)
                authority.executor = ControlledRealModelExecutor(authority.auth, authority.keydir)

            with (f.native_double(), patch.object(socket.socket, "connect", side_effect=deny),
                  patch.object(socket.socket, "connect_ex", side_effect=deny),
                  patch("socket.getaddrinfo", side_effect=deny),
                  f.LoopbackPeer(f.COMMERCIAL, context, overage=incident_profile==f.COMMERCIAL) as commercial,
                  f.LoopbackPeer(f.DIY, context, overage=incident_profile==f.DIY) as diy):
                slots = {}
                for profile, peer in ((f.COMMERCIAL, commercial), (f.DIY, diy)):
                    intent = f.new_intent(profile, "budget-"+profile.replace("_","-"),
                                          secrets.token_hex(16), peer.port)
                    bearer = authority.activate(intent)
                    raw = f.raw_request(profile)
                    dest, review, deployment = f.owner_review(profile, intent, raw, ca, leaf)
                    if profile == f.COMMERCIAL:
                        # Exact approved monetary ceiling, in integer microUSD.
                        # One microUSD less cannot even register a review.
                        before = history()
                        with self.assertRaises(CommercialReviewError):
                            authority.register(profile, intent, raw, dest,
                                               replace(review, cost_ceiling_microusd=5959), deployment, ca)
                        self.assertTrue(history()==before, "low cost ceiling changed authority")
                        review = replace(review, cost_ceiling_microusd=5960)
                    authority.register(profile, intent, raw, dest, review, deployment, ca)
                    key = secrets.token_hex(32).encode("ascii")
                    authority.provision(profile, intent, review, key)
                    slots[profile] = (intent, raw, bearer, dest, review, key, peer)
                    self.assertTrue(a._nothing(authority.snapshot(profile,intent)))

                def reserve(profile):
                    intent, raw, bearer, _, review, _, _ = slots[profile]
                    return authority.reserve(profile,intent,raw,bearer,review)

                # Simultaneous separate scopes and independent calls. Neither
                # profile may consume the other scope's one-shot consent.
                results = parallel([lambda p=p: reserve(p) for p in f.PROFILES for _ in range(4)])
                items = {}
                for i, profile in enumerate(f.PROFILES):
                    intent, *_, peer = slots[profile]
                    batch = results[4*i:4*i+4]
                    self.assertEqual(Counter(r.reason for r in batch), {"reserved":1,"budget_denied":3})
                    self.assertEqual(sum(r.reservation is not None for r in batch),1)
                    items[profile] = next(r.reservation for r in batch if r.reservation is not None)
                    snap = authority.snapshot(profile,intent)
                    self.assertEqual(snap["reserved"],list(a.EXPECTED_RESERVED[profile]))
                    self.assertEqual(snap["charged"],snap["reserved"])
                    self.assertEqual((snap["reserved_requests"],snap["reservation_link"],snap["dispatch_claims"]),
                                     (1,1,0))
                    self.assertEqual((peer.connect_attempts,peer.requests,peer.unexpected_network),(0,0,0))
                self.assertFalse(blocked)

                # Existing reservations survive reopening and cannot be
                # recomputed/reissued even before they are claimed.
                reopen()
                before = history()
                for profile in f.PROFILES:
                    self.assertEqual(reserve(profile).reason,"budget_denied")
                self.assertTrue(before==history(), "reopen or denial changed history")

                # Settle the incident first: the other scope must still be
                # independently executable after the first enters a hold.
                neighbor = f.DIY if incident_profile==f.COMMERCIAL else f.COMMERCIAL
                observations = {}
                for profile in (incident_profile,neighbor):
                    intent,raw,bearer,dest,review,key,peer = slots[profile]
                    item = items[profile]
                    other = neighbor if profile==incident_profile else incident_profile
                    other_before = authority.snapshot(other,slots[other][0])
                    release = Event()
                    received = Event()

                    def hold_response():
                        received.set()
                        f.require(release.wait(4))

                    peer.start(key,after_receive=hold_response)
                    barrier = Barrier(2,timeout=5)

                    def execute():
                        barrier.wait()
                        return authority.execute(profile,intent,raw,bearer,item,dest,ca)

                    # Hold the response at the independent peer until the
                    # losing claimant finishes. Verify the full pending debit
                    # and exactly one durable claim while the winner is in flight.
                    with peer.connection_guard(), ThreadPoolExecutor(max_workers=2) as pool:
                        futures = [pool.submit(execute) for _ in range(2)]
                        try:
                            self.assertTrue(received.wait(3),"no actual application request")
                            done,pending = wait(futures,timeout=2,return_when=FIRST_COMPLETED)
                            self.assertEqual((len(done),len(pending)),(1,1))
                            loser = next(iter(done)).result()
                            self.assertEqual(loser.reason,"attempt_already_claimed")
                            self.assertIsNone(loser.text)
                            snap = authority.snapshot(profile,intent)
                            self.assertEqual(snap["settlement"],"none")
                            self.assertEqual(snap["charged"],list(a.EXPECTED_RESERVED[profile]))
                            self.assertEqual((snap["credential_claims"],snap["peer_claims"],snap["dispatch_claims"]),
                                             (1,1,1))
                            self.assertEqual(snap["dispatch_state"],"sent")
                            self.assertEqual((peer.connect_attempts,peer.requests,peer.unexpected_network),(1,1,0))
                        finally:
                            release.set()
                        winner = next(iter(pending)).result(timeout=6)
                    peer.finish()
                    expected = a.EXPECTED_INCIDENT if profile==incident_profile else a.EXPECTED_SETTLED
                    self.assertEqual(winner.reason,"usage_incident" if profile==incident_profile else "response_released")
                    self.assertEqual(winner.text,None if profile==incident_profile else "Controlled response")
                    snap = authority.snapshot(profile,intent)
                    self.assertEqual(snap["reserved"],list(a.EXPECTED_RESERVED[profile]))
                    self.assertEqual(snap["charged"],list(expected[profile]))
                    self.assertEqual(snap["settlement"],"incident" if profile==incident_profile else "settled")
                    self.assertEqual(snap["dispatch_state"],"complete")
                    self.assertEqual((peer.connect_attempts,peer.requests,peer.unexpected_network),(1,1,0))
                    self.assertTrue(authority.snapshot(other,slots[other][0])==other_before)
                    observations[profile] = snap

                    reopen()
                    before = history()
                    with peer.connection_guard():
                        self.assertIsNone(authority.execute(profile,intent,raw,bearer,item,dest,ca).text)
                        self.assertIsNone(reserve(profile).reservation)
                    self.assertTrue(history()==before,"settlement replay changed authority")
                    self.assertEqual((peer.connect_attempts,peer.requests,peer.unexpected_network),(1,1,0))

                # Rotate the incident scope to the other real profile. Owner
                # approval may rotate, but incident blocks any new review/debit.
                old = slots[incident_profile][0]
                with f.LoopbackPeer(neighbor,context) as fresh_peer:
                    fresh = f.new_intent(neighbor,old.config.scope_id,secrets.token_hex(16),fresh_peer.port)
                    bearer = authority.activate(fresh,previous=old.config.generation)
                    raw = f.raw_request(neighbor)
                    dest,review,deployment = f.owner_review(neighbor,fresh,raw,ca,leaf)
                    before = history()
                    with fresh_peer.connection_guard():
                        with self.assertRaises((CommercialReviewError,EgressReviewError)):
                            authority.register(neighbor,fresh,raw,dest,review,deployment,ca)
                        self.assertIsNone(authority.reserve(neighbor,fresh,raw,bearer,review).reservation)
                    self.assertTrue(history()==before,"incident denial changed authority history")
                    self.assertEqual((fresh_peer.connect_attempts,fresh_peer.requests,fresh_peer.unexpected_network),(0,0,0))
                for profile in f.PROFILES:
                    self.assertTrue(authority.snapshot(profile,slots[profile][0])==observations[profile])
                self.assertFalse(blocked)

    def test_commercial_incident_diy_settlement(self):
        self.trial(f.COMMERCIAL)

    def test_diy_incident_commercial_settlement(self):
        self.trial(f.DIY)

    def test_claim_failure_retains_full_charge_for_both_profiles(self):
        with TemporaryDirectory(prefix="agent-range-retained-budget-") as tmp:
            root = Path(tmp).resolve()
            ca,leaf,context = f.tls_fixture(root,shutil.which("openssl"))
            authority = a._Authority(root)
            history = {}
            with f.native_double():
                for profile in f.PROFILES:
                    with f.LoopbackPeer(profile,context) as peer, peer.connection_guard():
                        intent = f.new_intent(profile,"retain-"+profile.replace("_","-"),
                                              secrets.token_hex(16),peer.port)
                        bearer = authority.activate(intent)
                        raw = f.raw_request(profile)
                        dest,review,deployment = f.owner_review(profile,intent,raw,ca,leaf)
                        authority.register(profile,intent,raw,dest,review,deployment,ca)
                        slot = authority.provision(profile,intent,review,secrets.token_hex(32).encode("ascii"))
                        item = authority.reserve(profile,intent,raw,bearer,review).reservation
                        self.assertIsNotNone(item)
                        slot.unlink()

                        def execute():
                            return authority.execute(profile,intent,raw,bearer,item,dest,ca)

                        results = parallel([execute,execute])
                        self.assertEqual(Counter(r.reason for r in results),
                                         {"credential_unavailable":1,"attempt_already_claimed":1})
                        self.assertTrue(all(r.text is None for r in results))
                        snap = authority.snapshot(profile,intent)
                        self.assertEqual(snap["reserved"],list(a.EXPECTED_RESERVED[profile]))
                        self.assertEqual(snap["charged"],snap["reserved"])
                        self.assertEqual((snap["settlement"],snap["dispatch_state"]),("retained","complete"))
                        self.assertEqual((snap["reserved_requests"],snap["credential_claims"],
                                          snap["peer_claims"],snap["dispatch_claims"]),(1,1,1,1))
                        self.assertEqual((peer.connect_attempts,peer.requests,peer.unexpected_network),(0,0,0))
                        authority.auth = RealApprovalStore(authority.dbdir)
                        authority.executor = ControlledRealModelExecutor(authority.auth,authority.keydir)
                        self.assertIsNone(execute().text)
                        self.assertIsNone(authority.reserve(profile,intent,raw,bearer,review).reservation)
                        self.assertEqual((peer.connect_attempts,peer.requests,peer.unexpected_network),(0,0,0))
                        self.assertTrue(authority.snapshot(profile,intent)==snap)
                        history[profile] = (intent,snap)
                for profile,(intent,snap) in history.items():
                    self.assertTrue(authority.snapshot(profile,intent)==snap)
