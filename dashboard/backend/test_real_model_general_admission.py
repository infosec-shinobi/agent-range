"""Durable general DIY one-shot admission; synthetic assets and no network."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import hashlib
import json
import os
import stat
import unittest
from unittest.mock import patch

from dashboard.backend import test_real_model_egress as fixtures
from dashboard.backend import real_model_egress as eg, real_model_preflight as pf
from dashboard.backend.model_approval import ApprovalError
from dashboard.backend.real_model_authority import TrustedUsage, committed_reservation_evidence
from dashboard.backend.real_model_credentials import (
    CredentialError, RealCredentialStore, _GENERAL_SLOT_PREFIX, _GENERAL_NONCE_BYTES,
)
from dashboard.backend.real_model_protocol import prepare_request

KEY = b"disposable-general-fixture-not-real-key"


class _Fixture:
    setUp = fixtures.GeneralEgressTests.setUp
    activate = fixtures.GeneralEgressTests.activate
    review_for = fixtures.GeneralEgressTests.review_for
    register = fixtures.GeneralEgressTests.register
    rows = fixtures.GeneralEgressTests.rows
    change = fixtures.GeneralEgressTests.change

    def upgrade_review(self):
        self.store.upgrade()
        self.register()
        self.store.upgrade_admission()

    def provision(self, **overrides):
        return self.credentials.provision_general(**(dict(intent=self.intent, route_id="chat",
            secret=KEY, review_binding=self.consent.binding) | overrides))

    def reserve(self, **overrides):
        return self.authority.reserve_general(**(dict(intent=self.intent, raw=self.raw,
            authorization=self.auth, review_binding=self.consent.binding,
            tokenizer_json=fixtures.TOKENIZER, tokenizer_config=fixtures.CONFIG) | overrides))

    def assert_no_effects(self):
        for table in ("real_credential_claims", "real_peer_attempts", "real_dispatch_attempts",
                      "real_reconciliations"):
            self.assertEqual(self.rows("SELECT * FROM " + table), [])
        self.sockets.assert_not_called()
        self.dns.assert_not_called()


class AdmissionMigrationTests(_Fixture, unittest.TestCase):
    def test_explicit_upgrade_preserves_review_without_creating_effects(self):
        with self.assertRaises(ApprovalError):
            self.store.upgrade_admission()
        self.store.upgrade()
        self.register()
        before = self.rows("SELECT * FROM real_general_egress_reviews")
        self.assertEqual(self.reserve().reason, "authority_unavailable")
        with self.assertRaises(CredentialError):
            self.provision()
        self.store.upgrade_admission()
        self.store.upgrade_admission()
        self.store.upgrade()
        self.assertEqual(self.rows("SELECT schema_version FROM version"), [(12,)])
        self.assertEqual(self.rows("SELECT * FROM real_general_egress_reviews"), before)
        self.assertEqual(self.reserve().reason, "real_approval_denied")
        for table in ("real_general_egress_keys", "real_general_egress_reservation_reviews",
                      "real_reservations"):
            self.assertEqual(self.rows("SELECT * FROM " + table), [])
        self.assertEqual(list(self.secrets.iterdir()), [])
        self.assert_no_effects()

    def test_missing_v12_inventory_fails_closed(self):
        self.upgrade_review()
        self.change("DROP TABLE real_general_egress_reservation_reviews")
        with self.assertRaises(ApprovalError):
            self.store.upgrade_admission()
        self.assertEqual(self.reserve().reason, "authority_unavailable")
        with self.assertRaises(CredentialError):
            self.provision()
        self.assert_no_effects()

    def test_bad_review_and_secret_denied_before_publication(self):
        self.upgrade_review()
        for opts in ({"review_binding": "0"*64}, {"review_binding": None},
                     {"secret": b""}, {"secret": b"line\nbreak"},
                     {"secret": "not-bytes"}, {"route_id": "other"}):
            with self.subTest(opts=opts), self.assertRaises(CredentialError):
                self.provision(**opts)
        self.assertEqual(list(self.secrets.iterdir()), [])
        self.assertEqual(self.rows("SELECT * FROM real_general_egress_keys"), [])
        self.assert_no_effects()


@unittest.skipUnless(os.name == "posix", "protected file backend requires POSIX")
class GeneralAdmissionTests(_Fixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.upgrade_review()

    def test_sealed_slot_and_private_marker(self):
        self.assertIsNone(self.provision())
        slot, = self.secrets.iterdir()
        sealed = slot.read_bytes()
        prefix = len(_GENERAL_SLOT_PREFIX)
        self.assertTrue(sealed.startswith(_GENERAL_SLOT_PREFIX))
        self.assertEqual(len(sealed), prefix + _GENERAL_NONCE_BYTES + len(KEY))
        self.assertEqual(sealed[prefix + _GENERAL_NONCE_BYTES:], KEY)
        self.assertEqual(stat.S_IMODE(slot.stat().st_mode), 0o600)
        self.assertEqual(slot.stat().st_nlink, 1)
        root_digest = self.credentials._general_root_digest()
        slot_digest = hashlib.sha256(sealed).hexdigest()
        binding = eg._general_key_binding(self.consent.binding, root_digest, slot_digest)
        self.assertEqual(self.rows("SELECT * FROM real_general_egress_keys"),
                         [(self.consent.binding, binding, root_digest, slot_digest)])
        self.assertNotIn(KEY, (self.dbdir / "model-approvals.sqlite").read_bytes())
        with self.assertRaises(CredentialError):
            self.credentials.provision(self.intent, "chat", KEY)
        with self.assertRaises(CredentialError):
            self.provision()
        slot.unlink()
        with self.assertRaises(CredentialError):
            self.provision()
        self.assert_no_effects()

    def test_unsafe_root_and_exclusive_publication_denied(self):
        for root in (self.dbdir, self.root / "missing"):
            with self.subTest(root=root), self.assertRaises(CredentialError):
                RealCredentialStore(self.authority, root).provision_general(
                    self.intent, "chat", KEY, review_binding=self.consent.binding)
        self.secrets.chmod(0o755)
        try:
            with self.assertRaises(CredentialError):
                self.provision()
        finally:
            self.secrets.chmod(0o700)
        self.assertEqual(self.rows("SELECT * FROM real_general_egress_keys"), [])
        self.assert_no_effects()

    def test_publication_without_marker_is_irrecoverable(self):
        self.change("""CREATE TRIGGER fail_marker BEFORE INSERT ON real_general_egress_keys
            BEGIN SELECT RAISE(ABORT,'synthetic fixture'); END""")
        with self.assertRaises(CredentialError):
            self.provision()
        self.assertEqual(len(list(self.secrets.iterdir())), 1)
        self.assertEqual(self.rows("SELECT * FROM real_general_egress_keys"), [])
        self.change("DROP TRIGGER fail_marker")
        with self.assertRaises(CredentialError):
            self.provision()
        self.assertEqual(self.reserve().reason, "real_approval_denied")
        self.assertEqual(self.rows("SELECT * FROM real_reservations"), [])
        self.assert_no_effects()

    def test_concurrent_debit_once_and_no_unjoined_effects(self):
        self.provision()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.reserve(), range(2)))
        self.assertCountEqual([result.reason for result in results], ["reserved", "budget_denied"])
        result = next(r for r in results if r.reason == "reserved")
        reservation = result.reservation
        self.assertEqual((reservation.plan.input_tokens, reservation.plan.output_tokens,
                          reservation.plan.cost_microusd), (2048, 7, 0))
        binding, = self.rows("SELECT binding FROM real_general_egress_keys")[0]
        self.assertEqual(self.rows("SELECT * FROM real_general_egress_reservation_reviews"),
                         [(reservation.reservation_id, self.consent.binding, binding)])
        self.assertEqual(self.rows("SELECT input_tokens,output_tokens,cost_microusd FROM real_reservations"),
                         [(2048, 7, 0)])
        evidence = json.dumps(committed_reservation_evidence(result))
        for marker in (KEY.decode(), self.consent.binding, binding, self.consent.body_sha256,
                       self.auth, self.raw.decode(), reservation.reservation_id):
            self.assertNotIn(marker, evidence)
        self.assertNotEqual(self.credentials.resolve(self.intent, reservation, self.raw,
                           authorization=self.auth).reason, "resolved")
        review = self.intent.reviews[0]
        usage = TrustedUsage(reservation.reservation_id, self.intent.binding,
                             reservation.plan.request_sha256, review.meter_review_sha256,
                             review.pricing_review_sha256, 3, 1, 0)
        for receipt in (None, usage):
            self.assertEqual(self.authority.reconcile(self.intent, reservation, usage=receipt).reason,
                             "reconciliation_denied")
        self.assert_no_effects()

    def test_exact_artifacts_identity_and_raw_required(self):
        self.provision()
        for opts in ({"authorization": None}, {"authorization": "Bearer " + "0"*43},
                     {"review_binding": "0"*64}, {"raw": self.raw + b" "},
                     {"tokenizer_json": fixtures.TOKENIZER+b" "}, {"tokenizer_config": b""}):
            with self.subTest(opts=list(opts)):
                self.assertNotEqual(self.reserve(**opts).reason, "reserved")
        self.ids = [24, 42, 71]
        self.assertNotEqual(self.reserve().reason, "reserved")
        self.assertEqual(self.rows("SELECT * FROM real_reservations"), [])
        self.assert_no_effects()

    def test_expiry_revocation_and_policy_deny_debit(self):
        self.provision()
        with patch.object(eg, "_now", return_value=self.consent.expires_at):
            self.assertNotEqual(self.reserve().reason, "reserved")
        self.authority.policy(self.intent, "agent-one", "chat", False)
        self.assertNotEqual(self.reserve().reason, "reserved")
        self.authority.policy(self.intent, "agent-one", "chat", True)
        self.store.revoke(self.intent, "chat")
        self.assertNotEqual(self.reserve().reason, "reserved")
        self.assertEqual(self.rows("SELECT * FROM real_reservations"), [])
        self.assert_no_effects()

    def test_corrupt_marker_denies_admission(self):
        self.provision()
        self.change("UPDATE real_general_egress_keys SET root_digest=?", ("0"*64,))
        self.assertEqual(self.reserve().reason, "real_approval_denied")
        self.assertEqual(self.rows("SELECT * FROM real_reservations"), [])
        self.assert_no_effects()

    def test_missing_slot_is_not_read_or_treated_as_permission_to_send(self):
        self.provision()
        next(self.secrets.iterdir()).unlink()
        with patch("dashboard.backend.real_model_credentials._read",
                   side_effect=AssertionError("admission must not read secrets")):
            self.assertEqual(self.reserve().reason, "reserved")
        self.assertEqual(self.reserve().reason, "budget_denied")
        self.assert_no_effects()

    def test_route_budget_shared_with_historical_debits(self):
        self.provision()
        for n in range(3):
            self.change("INSERT INTO real_reservations VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (f"{n+1:032x}", self.intent.config.scope_id, self.intent.config.generation,
                         "chat", self.intent.binding, "agent-one", self.consent.request_sha256, 2048, 20, 0))
        self.assertEqual(self.reserve().reason, "budget_denied")
        self.assertEqual(self.rows("SELECT * FROM real_general_egress_reservation_reviews"), [])
        self.assert_no_effects()

    def test_debit_and_review_link_rollback_together(self):
        self.provision()
        self.change("""CREATE TRIGGER fail_link BEFORE INSERT ON real_general_egress_reservation_reviews
            BEGIN SELECT RAISE(ABORT,'synthetic fixture'); END""")
        self.assertNotEqual(self.reserve().reason, "reserved")
        self.assertEqual(self.rows("SELECT * FROM real_reservations"), [])
        self.assertEqual(self.rows("SELECT * FROM real_general_egress_reservation_reviews"), [])
        self.change("DROP TRIGGER fail_link")
        self.assertEqual(self.reserve().reason, "reserved")
        self.assert_no_effects()

    def test_reader_revalidates_exact_debit_review_key_and_peer(self):
        self.provision()
        reservation = self.reserve().reservation
        prepared = prepare_request(self.intent, self.raw)
        report = pf.preflight(self.intent, self.raw, tokenizer_json=fixtures.TOKENIZER,
                              tokenizer_config=fixtures.CONFIG).report
        def read(**override):
            args = dict(intent=self.intent, reservation=reservation, prepared=prepared,
                        report=report, destination=self.destination) | override
            with self.authority._store._transaction() as db:
                return eg._general_reservation_review(db, **args)
        joined = read()
        self.assertEqual(joined.review.binding, self.consent.binding)
        self.assertNotIn(self.consent.binding, repr(joined))
        for opts in ({"reservation": replace(reservation, reservation_id="0"*32)},
                     {"prepared": replace(prepared, body=prepared.body+b" ")},
                     {"destination": replace(self.destination, address="127.0.0.2")}):
            with self.subTest(opts=list(opts)), self.assertRaises(eg.EgressReviewError):
                read(**opts)
        self.change("UPDATE real_general_egress_reservation_reviews SET key_binding=?", ("0"*64,))
        with self.assertRaises(eg.EgressReviewError):
            read()
        self.assert_no_effects()

    def test_revocation_retains_full_debit_and_key_marker(self):
        self.provision()
        reservation = self.reserve().reservation
        self.store.revoke(self.intent, "chat")
        self.assertNotEqual(self.reserve().reason, "reserved")
        with self.assertRaises(CredentialError):
            self.provision()
        self.assertEqual(self.authority.reconcile(self.intent, reservation).reason, "reconciliation_denied")
        self.assertEqual(self.rows("SELECT input_tokens,output_tokens FROM real_reservations"), [(2048, 7)])
        self.assertEqual(len(self.rows("SELECT * FROM real_general_egress_keys")), 1)
        self.assert_no_effects()


if __name__ == "__main__":
    unittest.main()
