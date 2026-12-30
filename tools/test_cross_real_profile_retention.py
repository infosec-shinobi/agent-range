"""H04.5b2a: controlled cross-real-profile and synthetic-bridge retention.

Uses the existing disposable loopback TLS harness. No live provider, paid
account, actual tokenizer, credential input, or runtime qualification.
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

from dashboard.backend.model_approval import ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.real_model_commercial import CommercialReviewError
from dashboard.backend.real_model_egress import EgressReviewError
from dashboard.backend.test_model_gateway_contract import config, parse
from dashboard.backend.test_model_provider import payload
from tools import real_model_acceptance_fixture as f
from tools import run_real_model_acceptance as a


@unittest.skipUnless(os.name == "posix" and shutil.which("openssl"),
                     "controlled private POSIX files and OpenSSL required")
class CrossRealProfileRetentionTests(unittest.TestCase):
    def trial(self, initial, opposite):
        with TemporaryDirectory(prefix="agent-range-cross-real-") as tmp:
            root = Path(tmp).resolve()
            ca, leaf, context = f.tls_fixture(root, shutil.which("openssl"))
            authority = a._Authority(root)
            history = []
            attempts = []

            def deny(*_args, **_kwargs):
                attempts.append(True)
                raise f.AcceptanceError("unexpected_network")

            def retained():
                for profile, intent, snapshot in history:
                    self.assertTrue(authority.snapshot(profile, intent) == snapshot,
                                    "historical authority changed")

            def record(profile, previous, scenario):
                intent, obs = a._case(authority, profile, "cross-profile", previous,
                                      scenario, ca, leaf, context)
                retained()
                self.assertEqual(obs["application_requests"], 1)
                self.assertEqual(obs["reserved_requests"], 1)
                self.assertEqual(obs["settlement"], "incident" if scenario == "usage_incident" else "settled")
                history.append((profile, intent, authority.snapshot(profile, intent)))
                return intent

            with (f.native_double(), patch.object(socket.socket, "connect", side_effect=deny),
                  patch.object(socket.socket, "connect_ex", side_effect=deny),
                  patch("socket.getaddrinfo", side_effect=deny)):
                first = record(initial, None, "authorized")
                second = record(opposite, first, "fresh_recovery")
                incident = record(opposite, second, "usage_incident")

                # Explicit synthetic bridge: real usage incidents hold real
                # inference, not offline synthetic dispatch. Retain history.
                cfg = parse(config() | {"scope_id": "cross-profile",
                                        "generation": secrets.token_hex(16)})
                synthetic = ApprovalStore(authority.dbdir)
                synthetic.approve(cfg, previous=incident.config.generation)
                token = synthetic.issue(cfg, "agent-one")
                synthetic.transition(cfg, "agent-one", "draft", "active")
                synthetic.policy(cfg, "agent-one", "chat", True)
                runner = AuthorizedSyntheticIngress(cfg, synthetic)
                self.assertEqual(runner.invoke(payload(), authorization="Bearer " + token).outcome,
                                 "synthetic_response")
                self.assertEqual(runner.request_count("chat"), 1)
                retained()

                # Opposite real profile cannot bypass the scope incident by
                # crossing a synthetic generation and obtaining fresh consent.
                fresh = f.new_intent(initial, "cross-profile", secrets.token_hex(16), 8443)
                bearer = authority.activate(fresh, previous=cfg.generation)
                raw = f.raw_request(initial)
                dest, review, deployment = f.owner_review(initial, fresh, raw, ca, leaf)
                with self.assertRaises((CommercialReviewError, EgressReviewError)):
                    authority.register(initial, fresh, raw, dest, review, deployment, ca)
                self.assertIsNone(authority.reserve(initial, fresh, raw, bearer, review).reservation)
                denied = authority.snapshot(initial, fresh)
                self.assertTrue(a._nothing(denied))
                self.assertEqual((denied["reviews"], denied["destinations"], denied["key_markers"]), (0, 0, 0))
                self.assertEqual(runner.invoke(payload(), authorization="Bearer " + token).outcome,
                                 "generation_denied")
                self.assertEqual(runner.request_count("chat"), 1)
                retained()
                self.assertFalse(attempts)

            # Independent retained synthetic budget and approval history.
            with closing(sqlite3.connect((authority.dbdir / "model-approvals.sqlite").as_uri()
                                         + "?mode=ro", uri=True)) as db:
                self.assertEqual(db.execute("SELECT requests,tokens FROM usage WHERE scope=? AND generation=?",
                                           (cfg.scope_id, cfg.generation)).fetchall(), [(1, 15)])
                approvals = db.execute("SELECT generation,active FROM approvals WHERE scope=?",
                                       (cfg.scope_id,)).fetchall()
                self.assertEqual(dict(approvals), {
                    first.config.generation: 0, second.config.generation: 0,
                    incident.config.generation: 0, cfg.generation: 0,
                    fresh.config.generation: 1})

    def test_commercial_to_diy_incident_to_synthetic_to_commercial(self):
        self.trial(f.COMMERCIAL, f.DIY)

    def test_diy_to_commercial_incident_to_synthetic_to_diy(self):
        self.trial(f.DIY, f.COMMERCIAL)
