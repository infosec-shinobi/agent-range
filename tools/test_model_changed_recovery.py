"""H05c3a2 historical claim closure, never authorization or deployment."""
import json
import os
import sqlite3
import unittest
from contextlib import closing, redirect_stdout
from io import StringIO
from unittest.mock import patch

from dashboard.backend.model_approval import ApprovalStore, ApprovalError, AuthorizedSyntheticIngress
from dashboard.backend.bifrost_model_http import BifrostApprovalStore
from dashboard.backend.test_model_provider import payload
from tools import model_operation_journal as journal
from tools.model_operation_journal import JournalDenied, main
from tools.test_manage_model_binding import _edit
from tools import test_model_empty_recovery as fixtures


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class ChangedRecoveryTests(unittest.TestCase):
    setUp = fixtures.EmptyRecoveryTests.setUp
    register = fixtures.EmptyRecoveryTests.register
    plan = fixtures.EmptyRecoveryTests.plan
    init = fixtures.EmptyRecoveryTests.init
    review = fixtures.EmptyRecoveryTests.review
    sql = fixtures.EmptyRecoveryTests.sql
    ready = fixtures.EmptyRecoveryTests.ready
    confirm = fixtures.EmptyRecoveryTests.confirm
    confirmed = fixtures.EmptyRecoveryTests.confirmed
    apply = fixtures.EmptyRecoveryTests.apply
    adopt = fixtures.EmptyRecoveryTests.adopt
    entry = fixtures.EmptyRecoveryTests.entry
    claim = fixtures.EmptyRecoveryTests.claim
    assert_claim = fixtures.EmptyRecoveryTests.assert_claim

    def recover(self, j, event, *, current=2, old=1, expected=3, **kwargs):
        kwargs.setdefault("engine_factory", lambda: self.engine)
        before = {p: p.read_bytes() for p in self.root.rglob("*")
                  if p.is_file() and not p.is_relative_to(j.root)}
        calls = len(self.engine.calls)
        try:
            return j.recover_changed_empty("lab-one", self.selection._root,
                operation_id=event.operation_id, desired_revision=old,
                current_desired_revision=current, expected_revision=expected, **kwargs)
        finally:
            self.assertEqual(before, {p: p.read_bytes() for p in before})
            self.assertTrue(all(a[0] == "info" or a[:2] in (
                ("container", "ls"), ("network", "ls"), ("container", "inspect"),
                ("network", "inspect")) for a, _ in self.engine.calls[calls:]))

    def check(self, j, r, current, state):
        self.assertEqual(r["phase"], "owner_acknowledged_changed_context_empty")
        self.assertEqual(r["past_effect"], "unknown")
        self.assertEqual(r["retry"], "new_review_required")
        self.assertIsNone(r["applied_revision"])
        self.assertEqual(r["runtime_qualification"], "not_assessed")
        h = j.history("lab-one").summary()
        self.assertEqual(h["schema_version"], 7)
        self.assertEqual(h["recovery_history"][-1]["current_desired_revision"], current)
        self.assertEqual(h["recovery_history"][-1]["approval_state"], state)
        self.assertEqual(h["recovery_history"][-1]["desired_revision"], 1)
        self.assertEqual(h["applied_history"], [])
        self.assertFalse(self.engine.mutations())

    def test_offline_edit_and_explicit_upgrade(self):
        j, event, _, _ = self.claim()
        self.selection.edit(_edit("lab-one", 1, "none"))
        prior = j.history("lab-one").events
        with self.assertRaisesRegex(JournalDenied, "^journal_changed_recovery_upgrade_required$"):
            self.recover(j, event, engine_factory=lambda: self.fail("no engine"))
        j.upgrade_changed_recovery("lab-one")
        self.assertEqual(prior, j.history("lab-one").events)
        self.check(j, self.recover(j, event), 2, "active")
        self.assertEqual(self.selection.read().desired.gateway, "none")
        with self.assertRaisesRegex(JournalDenied, "^operation_not_pending$"):
            self.recover(j, event, expected=4)

    def test_revocation_retains_budget_and_does_not_reauthorize(self):
        j, event, profile, cfg = self.claim()
        store = ApprovalStore(profile._authority)
        token = store.issue(cfg, "agent-one")
        store.transition(cfg, "agent-one", "draft", "active")
        store.policy(cfg, "agent-one", "chat", True)
        self.assertEqual(AuthorizedSyntheticIngress(cfg, store).invoke(
            payload(), authorization="Bearer "+token).outcome, "synthetic_response")
        store.revoke(cfg)
        j.upgrade_changed_recovery("lab-one")
        self.check(j, self.recover(j, event, current=1), 1, "revoked")
        with self.assertRaises(ApprovalError):
            store.issue(cfg, "agent-one")
        self.assertNotEqual(AuthorizedSyntheticIngress(cfg, store).invoke(
            payload(), authorization="Bearer "+token).outcome, "synthetic_response")

    def test_bifrost_other_gateway_and_revocation_cli(self):
        j, event, profile, cfg = self.claim("bifrost")
        BifrostApprovalStore(profile._authority).revoke(cfg)
        self.selection.edit(_edit("lab-one", 1, "litellm"))
        j.upgrade_changed_recovery("lab-one")
        out = StringIO()
        with patch.object(journal.observe, "_engine", return_value=self.engine), redirect_stdout(out):
            self.assertEqual(main(["--registry", str(self.registry.path), "recover-changed-empty",
                "lab-one", event.operation_id, "--selection", str(self.selection._root),
                "--desired-revision", "1", "--current-desired-revision", "2",
                "--expected-revision", "3"]), 0)
        self.check(j, json.loads(out.getvalue()), 2, "revoked")

    def test_unchanged_and_stale_current_and_wrong_original(self):
        j, event, _, _ = self.claim()
        j.upgrade_changed_recovery("lab-one")
        for current, old, reason in ((1, 1, "recovery_context_unchanged"),
                                      (2, 1, "selection_revision_conflict"),
                                      (1, 0, "selection_revision_conflict"),
                                      (True, 1, "invalid_journal_request")):
            with self.assertRaisesRegex(JournalDenied, "^"+reason+"$"):
                self.recover(j, event, current=current, old=old,
                             engine_factory=lambda: self.fail("no engine"))
        self.assert_claim(j, leased=False)

    def test_retained_lease_denied_before_engine(self):
        j, event, _, _ = self.claim(start=True)
        self.selection.edit(_edit("lab-one", 1, "none"))
        j.upgrade_changed_recovery("lab-one")
        with self.assertRaisesRegex(JournalDenied, "^recovery_candidate_required$"):
            self.recover(j, event, engine_factory=lambda: self.fail("no engine"))
        self.assert_claim(j, leased=True)

    def test_witness_mismatch_and_missing_historical_authority_deny(self):
        j, event, profile, cfg = self.claim()
        self.selection.edit(_edit("lab-one", 1, "none"))
        j.upgrade_changed_recovery("lab-one")
        original = self.sql(j, "SELECT commitment FROM operation_witnesses")[0][0]
        self.sql(j, "UPDATE operation_witnesses SET commitment=?", ("a"*64,))
        with self.assertRaisesRegex(JournalDenied, "^operation_review_changed$"):
            self.recover(j, event, engine_factory=lambda: self.fail("no engine"))
        self.sql(j, "UPDATE operation_witnesses SET commitment=?", (original,))
        marker = profile._path("lab-one", cfg.generation)/"complete"
        raw = marker.read_bytes()
        marker.write_bytes(b"invalid")
        with self.assertRaises(JournalDenied):
            self.recover(j, event, engine_factory=lambda: self.fail("no engine"))
        marker.write_bytes(raw)
        with closing(sqlite3.connect(profile._authority/"model-approvals.sqlite")) as db, db:
            db.execute("DELETE FROM approvals")
        with self.assertRaises(JournalDenied):
            self.recover(j, event, engine_factory=lambda: self.fail("no engine"))
        self.assert_claim(j, leased=False)

    def test_second_inventory_expiry_and_lost_ack(self):
        j, event, _, _ = self.claim()
        self.selection.edit(_edit("lab-one", 1, "none"))
        j.upgrade_changed_recovery("lab-one")
        before = j.path.read_bytes()
        with patch.object(journal.d, "_inventory", side_effect=[({}, {}), ({"foreign": {}}, {})]):
            with self.assertRaisesRegex(JournalDenied, "^recovery_inventory_changed$"):
                self.recover(j, event)
        ticks = iter((0, 1, 100))
        with self.assertRaisesRegex(JournalDenied, "^inventory_stale$"):
            self.recover(j, event, monotonic=lambda: next(ticks))
        self.assertEqual(before, j.path.read_bytes())
        self.assert_claim(j, leased=False)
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

    def test_retained_record_tampering_denied(self):
        j, event, _, _ = self.claim()
        self.selection.edit(_edit("lab-one", 1, "none"))
        j.upgrade_changed_recovery("lab-one")
        self.recover(j, event)
        self.sql(j, "UPDATE operation_changed_recoveries SET current_desired_revision=3")
        with self.assertRaises(JournalDenied):
            j.history("lab-one")

    def test_v6_history_survives_upgrade(self):
        j, event, _, _ = self.claim()
        fixtures.EmptyRecoveryTests.recover(self, j, event)
        before = j.history("lab-one").summary()["recovery_history"]
        j.upgrade_changed_recovery("lab-one")
        self.assertEqual(before, j.history("lab-one").summary()["recovery_history"])
        fresh = self.review(j, expected=4)
        confirmed = self.confirm(j, fresh, expected=5)
        self.assertEqual(self.apply(j, confirmed, expected=6).exit_code, 0)
        self.assertEqual(self.adopt(j, fresh, expected=7)["status"], "owner_adoption_recorded")
        self.assertEqual(before, j.history("lab-one").summary()["recovery_history"])
