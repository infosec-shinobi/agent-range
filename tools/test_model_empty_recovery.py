"""H05c3a1 explicit empty-state closure; no cleanup, replay or past-effect claim."""
import json
import os
import sqlite3
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.model_management_store import OwnerSelectionStore
from dashboard.backend.model_profile import ModelProfile
from dashboard.backend.test_model_gateway_contract import GEN, config
from dashboard.backend.test_model_provider import payload
from tools import model_operation_journal as journal
from tools.model_operation_journal import JournalDenied, OperationJournal, main
from tools.manage_model_binding import review as enroll
from tools.test_manage_model_binding import _edit
from tools import test_model_owner_adoption as fixtures


class RequestTests(unittest.TestCase):
    def test_malformed_requests_before_storage_or_engine(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            j = OperationJournal(root/"registry")
            for op, desired, expected in (("../bad", 1, 3), ("a"*32, True, 3),
                                          ("a"*32, 1, False), ("0"*32, 1, 3)):
                with self.assertRaisesRegex(JournalDenied, "^invalid_journal_request$"):
                    j.recover_empty("lab-one", root/"desired", operation_id=op,
                                    desired_revision=desired, expected_revision=expected,
                                    engine_factory=lambda: self.fail("daemon queried"))
            self.assertFalse(list(root.iterdir()))


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class EmptyRecoveryTests(unittest.TestCase):
    setUp = fixtures.OwnerAdoptionTests.setUp
    register = fixtures.OwnerAdoptionTests.register
    plan = fixtures.OwnerAdoptionTests.plan
    init = fixtures.OwnerAdoptionTests.init
    review = fixtures.OwnerAdoptionTests.review
    sql = fixtures.OwnerAdoptionTests.sql
    ready = fixtures.OwnerAdoptionTests.ready
    confirm = fixtures.OwnerAdoptionTests.confirm
    confirmed = fixtures.OwnerAdoptionTests.confirmed
    apply = fixtures.OwnerAdoptionTests.apply
    entry = fixtures.OwnerAdoptionTests.entry
    preview = fixtures.OwnerAdoptionTests.preview
    adopt = fixtures.OwnerAdoptionTests.adopt
    assert_claim = fixtures.OwnerAdoptionTests.assert_claim

    def claim(self, provider="litellm", *, upgrade=True, start=False):
        j, event, profile, cfg = self.confirmed(provider=provider)
        j.upgrade_reconciliation("lab-one")
        if upgrade:
            j.upgrade_recovery("lab-one")
        if start:
            self.assertEqual(self.apply(j, event).exit_code, 0)
        else:
            with self.entry(j, event):
                pass
        return j, event, profile, cfg

    def recover(self, j, event, *, expected=3, revision=1, **kwargs):
        kwargs.setdefault("engine_factory", lambda: self.engine)
        before = {p: p.read_bytes() for p in self.root.rglob("*")
                  if p.is_file() and not p.is_relative_to(j.root)}
        calls = len(self.engine.calls)
        try:
            return j.recover_empty("lab-one", self.selection._root,
                                   operation_id=event.operation_id, desired_revision=revision,
                                   expected_revision=expected, **kwargs)
        finally:
            self.assertEqual(before, {p: p.read_bytes() for p in before})
            self.assertTrue(all(a[0] == "info" or a[:2] in (
                ("container", "ls"), ("network", "ls"), ("container", "inspect"),
                ("network", "inspect")) for a, _ in self.engine.calls[calls:]))

    def check_recovered(self, j, event, result):
        self.assertEqual(result["status"], "owner_recovery_recorded")
        self.assertEqual(result["phase"], "owner_acknowledged_no_current_deployment")
        self.assertEqual(result["past_effect"], "unknown")
        self.assertEqual(result["retry"], "new_review_required")
        self.assertEqual(result["inventory"], "empty")
        self.assertEqual(result["lease"], "unreserved")
        self.assertIsNone(result["applied_revision"])
        self.assertEqual(result["runtime_qualification"], "not_assessed")
        h = OperationJournal(self.registry.path).history("lab-one").summary()
        self.assertEqual(h["journal_revision"], 4)
        self.assertEqual(h["recovery_history"], [{
            "operation_id": event.operation_id, "gateway": result["gateway"],
            "desired_revision": 1, "journal_revision": 4,
            "disposition": "owner_acknowledged_no_current_deployment", "past_effect": "unknown"}])
        self.assertEqual(h["applied_history"], [])
        self.assertIsNone(h["last_adopted_revision"])
        for value in (*self.sql(j, "SELECT generation,observation_digest,commitment FROM operation_recoveries")[0],
                      str(self.root)):
            self.assertNotIn(value, json.dumps(h)+json.dumps(result))

    def test_v5_upgrade_preserves_claim_marker_and_witness(self):
        j, event, _, _ = self.claim(upgrade=False)
        prior = j.history("lab-one").events
        witness = self.sql(j, "SELECT * FROM operation_witnesses")
        marker = j.marker.read_bytes()
        with self.assertRaisesRegex(JournalDenied, "^journal_recovery_upgrade_required$"):
            self.recover(j, event, engine_factory=lambda: self.fail("no engine"))
        j.upgrade_recovery("lab-one")
        self.assertEqual(j.history("lab-one").version, 6)
        self.assertEqual(j.history("lab-one").events, prior)
        self.assertEqual(witness, self.sql(j, "SELECT * FROM operation_witnesses"))
        self.assertEqual(marker, j.marker.read_bytes())
        self.assert_claim(j, leased=False)
        with self.assertRaisesRegex(JournalDenied, "^journal_recovery_upgrade_denied$"):
            j.upgrade_recovery("lab-one")

    def test_explicit_empty_recovery_preserves_usage(self):
        j, event, profile, cfg = self.claim()
        store = ApprovalStore(profile._authority)
        token = store.issue(cfg, "agent-one")
        store.transition(cfg, "agent-one", "draft", "active")
        store.policy(cfg, "agent-one", "chat", True)
        self.assertEqual(AuthorizedSyntheticIngress(cfg, store).invoke(
            payload(), authorization="Bearer "+token).outcome, "synthetic_response")
        self.check_recovered(j, event, self.recover(j, event))
        self.assertFalse(self.engine.mutations())

    def test_bifrost_cli_replay_and_new_review(self):
        j, event, _, _ = self.claim("bifrost")
        args = ["--registry", str(self.registry.path), "recover-empty", "lab-one",
                event.operation_id, "--selection", str(self.selection._root),
                "--desired-revision", "1", "--expected-revision", "3"]
        out = StringIO()
        with patch.object(journal.observe, "_engine", return_value=self.engine), redirect_stdout(out):
            self.assertEqual(main(args), 0)
        self.check_recovered(j, event, json.loads(out.getvalue()))
        for rev, reason in ((3, "journal_revision_conflict"), (4, "operation_not_pending")):
            with self.assertRaisesRegex(JournalDenied, "^"+reason+"$"):
                self.recover(j, event, expected=rev, engine_factory=lambda: self.fail("no engine"))
        self.assertEqual(self.apply(j, event, expected=4).reason, "operation_not_pending")
        fresh = self.review(j, expected=4)
        self.assertNotEqual(fresh.operation_id, event.operation_id)
        confirmed = self.confirm(j, fresh, expected=5)
        self.assertEqual(self.apply(j, confirmed, expected=6).exit_code, 0)
        self.assertEqual(len(self.engine.mutations()), 1)
        self.assertEqual(len(j.history("lab-one").summary()["recovery_history"]), 1)

    def test_preview_is_not_recovery(self):
        j, event, _, _ = self.claim()
        result = self.preview(j, event)
        self.assertEqual(result["recovery_candidate"], "verified_unreserved_empty")
        self.assertEqual(self.sql(j, "SELECT * FROM operation_recoveries"), [])
        self.assert_claim(j, leased=False)

    def test_reserved_healthy_and_reserved_empty_denied(self):
        j, event, _, _ = self.claim(start=True)
        for _ in range(2):
            with self.assertRaisesRegex(JournalDenied, "^recovery_candidate_required$"):
                self.recover(j, event)
            self.engine.containers.clear()
            self.engine.networks.clear()
        self.assert_claim(j, leased=True)

    def test_manual_h04_stop_then_recover_never_asserts_no_prior_effect(self):
        j, event, _, _ = self.claim(start=True)
        with self.registry.locked() as db:
            generation = self.registry._row(db, "lab-one")["generation"]
        self.registry.stop(self.engine, "lab-one", generation)
        self.check_recovered(j, event, self.recover(j, event))

    def test_stale_desired_and_witness_deny_before_engine(self):
        j, event, _, _ = self.claim()
        witness = self.sql(j, "SELECT commitment FROM operation_witnesses")[0][0]
        self.sql(j, "UPDATE operation_witnesses SET commitment=?", ("a"*64,))
        with self.assertRaisesRegex(JournalDenied, "^operation_review_changed$"):
            self.recover(j, event, engine_factory=lambda: self.fail("no engine"))
        self.sql(j, "UPDATE operation_witnesses SET commitment=?", (witness,))
        self.selection.edit(_edit("lab-one", 1, "none"))
        with self.assertRaisesRegex(JournalDenied, "^selection_revision_conflict$"):
            self.recover(j, event, engine_factory=lambda: self.fail("no engine"))
        self.assert_claim(j, leased=False)

    def test_freshness_failure_rolls_back_both_records(self):
        j, event, _, _ = self.claim()
        ticks = iter((0, 1, 100))
        before = j.path.read_bytes()
        with self.assertRaisesRegex(JournalDenied, "^inventory_stale$"):
            self.recover(j, event, monotonic=lambda: next(ticks))
        self.assertEqual(before, j.path.read_bytes())
        self.assert_claim(j, leased=False)

    def test_second_inventory_failure_rolls_back(self):
        j, event, _, _ = self.claim()
        inventory = journal.d._inventory
        calls = 0

        def moving(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise journal.d.DeploymentError("private sentinel")
            return inventory(*args, **kwargs)

        before = j.path.read_bytes()
        with patch.object(journal.d, "_inventory", side_effect=moving):
            with self.assertRaisesRegex(JournalDenied, "^inventory_denied$"):
                self.recover(j, event)
        self.assertEqual(before, j.path.read_bytes())
        self.assert_claim(j, leased=False)

    def test_second_inventory_nonempty_rolls_back(self):
        j, event, _, _ = self.claim()
        with patch.object(journal.d, "_inventory", side_effect=[({}, {}), ({"foreign": {}}, {})]):
            with self.assertRaisesRegex(JournalDenied, "^recovery_inventory_changed$"):
                self.recover(j, event)
        self.assert_claim(j, leased=False)

    def test_lost_commit_ack_and_reopen(self):
        j, event, _, _ = self.claim()
        connect = sqlite3.connect

        class AckLost(sqlite3.Connection):
            def commit(self):
                super().commit()
                raise OSError("private sentinel")

        def failing(path, *args, **kwargs):
            if path == j.path.as_uri()+"?mode=rw":
                kwargs["factory"] = AckLost
            return connect(path, *args, **kwargs)

        with patch.object(sqlite3, "connect", side_effect=failing):
            with self.assertRaisesRegex(JournalDenied, "^recovery_commit_unknown$"):
                self.recover(j, event)
        self.assertEqual(j.history("lab-one").summary()["recovery_history"][0]["past_effect"], "unknown")
        with self.assertRaisesRegex(JournalDenied, "^operation_not_pending$"):
            self.recover(j, event, expected=4)

    def test_history_rejects_modified_or_missing_recovery_row(self):
        j, event, _, _ = self.claim()
        self.recover(j, event)
        saved = self.sql(j, "SELECT commitment FROM operation_recoveries")[0][0]
        self.sql(j, "UPDATE operation_recoveries SET commitment=?", ("a"*64,))
        with self.assertRaises(JournalDenied):
            j.history("lab-one")
        self.sql(j, "UPDATE operation_recoveries SET commitment=?", (saved,))
        self.assertEqual(j.history("lab-one").revision, 4)
        self.sql(j, "DELETE FROM operation_recoveries")
        with self.assertRaises(JournalDenied):
            j.history("lab-one")

    def test_v6_adoption_and_history_still_work(self):
        j, event, _, _ = self.claim(start=True)
        adopted = self.adopt(j, event)
        self.assertEqual(adopted["status"], "owner_adoption_recorded")
        self.assertEqual(j.history("lab-one").summary()["last_adopted_revision"], 1)
        self.assertEqual(j.history("lab-one").summary()["recovery_history"], [])

    def test_cross_scope_denied_and_neighbor_review_preserved(self):
        j, event, _, _ = self.claim()
        peer = ModelProfile.initialize(self.root/"peer", "lab-two")
        peer.stage_sealed(json.dumps(config() | {"scope_id":"lab-two"}).encode())
        peer.approve("lab-two", GEN)
        self.registry.register(self.engine, peer._root, "lab-two", GEN)
        desired = OwnerSelectionStore.initialize(self.root/"peer-desired", expected_scope="lab-two")
        desired.edit(_edit("lab-two", 0, "litellm"))
        enroll(self.registry.path, desired._root, scope="lab-two", enroll=True)
        reviewed = j.review("lab-two", desired._root, action="apply", desired_revision=1,
                            expected_revision=0, engine_factory=lambda: self.engine)
        with self.assertRaisesRegex(JournalDenied, "^operation_not_pending$"):
            j.recover_empty("lab-two", desired._root, operation_id=event.operation_id,
                            desired_revision=1, expected_revision=1,
                            engine_factory=lambda: self.fail("no engine"))
        peer_history = j.history("lab-two").summary()
        self.recover(j, event)
        self.assertEqual(j.history("lab-two").summary(), peer_history)
        self.assertEqual(peer_history["events"][0]["operation_id"], reviewed.operation_id)

    def test_revoked_approval_stays_unresolved(self):
        j, event, profile, _ = self.claim()
        profile.revoke("lab-one", GEN)
        with self.assertRaisesRegex(JournalDenied, "^reconciliation_unavailable$"):
            self.recover(j, event, engine_factory=lambda: self.fail("no engine"))
        self.assert_claim(j, leased=False)

    def test_precommit_record_failure_rolls_back_atomically(self):
        j, event, _, _ = self.claim()
        before = j.path.read_bytes()
        with patch.object(journal, "_recovery_commitment", side_effect=RuntimeError("private sentinel")):
            with self.assertRaisesRegex(JournalDenied, "^reconciliation_unavailable$"):
                self.recover(j, event)
        self.assertEqual(before, j.path.read_bytes())
        self.assertEqual(self.sql(j, "SELECT * FROM operation_recoveries"), [])
        self.assert_claim(j, leased=False)
