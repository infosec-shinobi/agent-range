"""H05c3b2a durable exact restart review/confirmation, no Docker effects."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from dashboard.backend.model_approval import ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.test_model_provider import payload
from tools import manage_model_restart as manage
from tools import model_operation_journal as journal
from tools import preview_model_restart as restart
from tools import test_preview_model_restart as fixtures
from tools.test_manage_model_binding import _edit


class RequestTests(unittest.TestCase):
    def test_invalid_requests_before_files_or_engine(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine = Mock()
            for desired, expected in ((True, 4), (1, False), (-1, 4), (1, 4097), (2**53, 4)):
                with self.assertRaisesRegex(restart.RestartDenied, "^invalid_restart_request$"):
                    manage.review(root/"registry", root/"desired", scope="lab-one", desired_revision=desired,
                                  expected_revision=expected, engine_factory=engine)
            for operation_id in ("../bad", "0"*32, None, True):
                with self.assertRaisesRegex(restart.RestartDenied, "^invalid_restart_request$"):
                    manage.confirm(root/"registry", root/"desired", scope="lab-one", desired_revision=1,
                                   expected_revision=5, operation_id=operation_id, engine_factory=engine)
            engine.assert_not_called()
            self.assertFalse(list(root.iterdir()))

    def test_cli_syntax_redaction(self):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as raised:
            manage.main(["--registry", "private-sentinel", "review", "private-sentinel"])
        self.assertEqual(raised.exception.code, 2)
        self.assertNotIn("private-sentinel", out.getvalue()+err.getvalue())


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class RestartReviewTests(unittest.TestCase):
    setUp = fixtures.RestartEligibilityTests.setUp
    register = fixtures.RestartEligibilityTests.register
    plan = fixtures.RestartEligibilityTests.plan
    init = fixtures.RestartEligibilityTests.init
    review = fixtures.RestartEligibilityTests.review
    sql = fixtures.RestartEligibilityTests.sql
    ready = fixtures.RestartEligibilityTests.ready
    confirm = fixtures.RestartEligibilityTests.confirm
    confirmed = fixtures.RestartEligibilityTests.confirmed
    apply = fixtures.RestartEligibilityTests.apply
    adopt = fixtures.RestartEligibilityTests.adopt
    applied = fixtures.RestartEligibilityTests.applied
    baseline = fixtures.RestartEligibilityTests.baseline

    def record(self, j, *, confirming=False, operation_id=None, expected=4, desired=1,
               unchanged=True, **kwargs):
        before = {p: p.read_bytes() for p in self.root.rglob("*")
                  if p.is_file() and not p.is_relative_to(j.root)}
        calls = len(self.engine.calls)
        kwargs.setdefault("engine_factory", lambda: self.engine)
        try:
            fn = manage.confirm if confirming else manage.review
            return fn(self.registry.path, self.selection._root, scope="lab-one", desired_revision=desired,
                      expected_revision=expected, **({"operation_id": operation_id} if confirming else {}), **kwargs)
        finally:
            if unchanged:
                self.assertEqual(before, {p: p.read_bytes() for p in before})
            self.assertTrue(all(a[0] == "info" or a[:2] in (
                ("container", "ls"), ("network", "ls"), ("container", "inspect"),
                ("network", "inspect")) for a, _ in self.engine.calls[calls:]))

    def deny(self, reason, j, **kwargs):
        with self.assertRaisesRegex(restart.RestartDenied, "^"+reason+"$"):
            self.record(j, **kwargs)

    def reviewed(self, provider="litellm"):
        j, _, profile, cfg = self.baseline(provider)
        result = self.record(j)
        return j, result, profile, cfg

    def test_litellm_review_confirmation_preserve_nonzero_usage(self):
        j, _, profile, cfg = self.baseline()
        store = ApprovalStore(profile._authority)
        token = store.issue(cfg, "agent-one")
        store.transition(cfg, "agent-one", "draft", "active")
        store.policy(cfg, "agent-one", "chat", True)
        self.assertEqual(AuthorizedSyntheticIngress(cfg, store).invoke(
            payload(), authorization="Bearer "+token).outcome, "synthetic_response")
        reviewed = self.record(j)
        self.assertEqual((reviewed["action"], reviewed["phase"], reviewed["journal_revision"]),
                         ("restart", "reviewed_not_confirmed", 5))
        self.assertEqual(reviewed["review_kind"], "exact_adopted_restart")
        confirmed = self.record(j, confirming=True, operation_id=reviewed["operation_id"], expected=5)
        self.assertEqual((confirmed["phase"], confirmed["journal_revision"]), ("confirmed_not_executed", 6))
        self.assertIsNone(confirmed["applied_revision"])
        self.assertEqual(confirmed["execution"], "blocked")
        self.assertEqual(confirmed["runtime_qualification"], "not_assessed")
        self.assertEqual(j.history("lab-one").summary()["last_adopted_revision"], 1)
        secrets = self.sql(j, "SELECT generation,lease,observation_digest,commitment FROM operation_adoptions")[0]
        for private in (*secrets, str(self.root), token):
            self.assertNotIn(private, json.dumps(reviewed)+json.dumps(confirmed))
        self.assertEqual(len(self.sql(j, "SELECT * FROM operation_witnesses")), 2)
        self.assertEqual(len(self.engine.mutations()), 1)

    def test_bifrost_cli(self):
        j, _, _, _ = self.baseline("bifrost")
        args = ["--selection", str(self.selection._root), "--desired-revision", "1"]
        out = StringIO()
        with patch.object(restart.observe, "_engine", return_value=self.engine), redirect_stdout(out):
            self.assertEqual(manage.main(["--registry", str(self.registry.path), "review", "lab-one",
                                          *args, "--expected-revision", "4"]), 0)
        reviewed = json.loads(out.getvalue())
        out = StringIO()
        with patch.object(restart.observe, "_engine", return_value=self.engine), redirect_stdout(out):
            self.assertEqual(manage.main(["--registry", str(self.registry.path), "confirm", "lab-one",
                reviewed["operation_id"], *args, "--expected-revision", "5"]), 0)
        self.assertEqual(json.loads(out.getvalue())["phase"], "confirmed_not_executed")
        self.assertEqual(j.history("lab-one").revision, 6)

    def test_legacy_restart_review_cannot_be_promoted(self):
        j, _, _, _ = self.baseline()
        event = self.review(j, action="restart", expected=4)
        before = j.path.read_bytes()
        self.deny("restart_review_changed", j, confirming=True, operation_id=event.operation_id, expected=5)
        self.assertEqual(j.path.read_bytes(), before)

    def test_generic_confirmation_cannot_confirm_stronger_review(self):
        j, reviewed, _, _ = self.reviewed()
        before = j.path.read_bytes()
        with self.assertRaisesRegex(journal.JournalDenied, "^operation_review_changed$"):
            j.confirm("lab-one", self.selection._root, operation_id=reviewed["operation_id"],
                      desired_revision=1, expected_revision=5, engine_factory=lambda: self.engine)
        self.assertEqual(j.path.read_bytes(), before)
        self.assertEqual(self.record(j, confirming=True, operation_id=reviewed["operation_id"], expected=5)["phase"],
                         "confirmed_not_executed")

    def test_state_drift_after_review_denies_confirmation(self):
        j, reviewed, _, _ = self.reviewed()
        next(iter(self.engine.containers.values()))["State"]["Health"]["Status"] = "unhealthy"
        before = j.path.read_bytes()
        self.deny("restart_review_changed", j, confirming=True, operation_id=reviewed["operation_id"], expected=5)
        self.assertEqual(j.path.read_bytes(), before)

    def test_stale_foreign_and_replayed_requests_before_engine(self):
        j, reviewed, _, _ = self.reviewed()
        engine = Mock(side_effect=AssertionError("daemon queried"))
        self.deny("journal_revision_conflict", j, expected=4, engine_factory=engine)
        self.deny("operation_pending", j, expected=5, engine_factory=engine)
        self.deny("operation_not_pending", j, confirming=True, operation_id="a"*32, expected=5, engine_factory=engine)
        self.record(j, confirming=True, operation_id=reviewed["operation_id"], expected=5)
        self.deny("operation_not_reviewed", j, confirming=True, operation_id=reviewed["operation_id"],
                  expected=6, engine_factory=engine)
        engine.assert_not_called()

    def test_abandon_and_fresh_review_do_not_reuse_operation(self):
        j, reviewed, _, _ = self.reviewed()
        j.abandon("lab-one", operation_id=reviewed["operation_id"], expected_revision=5)
        fresh = self.record(j, expected=6)
        self.assertNotEqual(fresh["operation_id"], reviewed["operation_id"])
        self.assertEqual(self.record(j, confirming=True, operation_id=fresh["operation_id"], expected=7)["journal_revision"], 8)
        self.assertEqual(len(self.engine.mutations()), 1)

    def test_revoked_approval_and_changed_desired_stay_blocked(self):
        j, reviewed, profile, cfg = self.reviewed()
        profile.revoke_config(cfg)
        before = j.path.read_bytes()
        self.deny("restart_prerequisite_denied", j, confirming=True, operation_id=reviewed["operation_id"], expected=5)
        self.selection.edit(_edit("lab-one", 1, "none"))
        self.deny("selection_revision_conflict", j, confirming=True, operation_id=reviewed["operation_id"],
                  desired=2, expected=5, engine_factory=lambda: self.fail("no engine"))
        self.assertEqual(j.path.read_bytes(), before)

    def test_v5_v6_v7_without_migration_or_history_loss(self):
        j, _, _, _ = self.baseline()
        adoption = self.sql(j, "SELECT * FROM operation_adoptions")
        for version in (5, 6, 7):
            expected = j.history("lab-one").revision
            reviewed = self.record(j, expected=expected)
            self.record(j, confirming=True, operation_id=reviewed["operation_id"], expected=expected+1)
            j.abandon("lab-one", operation_id=reviewed["operation_id"], expected_revision=expected+2)
            self.assertEqual(j.history("lab-one").version, version)
            self.assertEqual(self.sql(j, "SELECT * FROM operation_adoptions"), adoption)
            if version == 5:
                j.upgrade_recovery("lab-one")
            elif version == 6:
                j.upgrade_changed_recovery("lab-one")

    def test_concurrent_reviews_and_confirmations_have_one_winner(self):
        j, _, _, _ = self.baseline()
        def attempt(**kwargs):
            try:
                return self.record(j, **kwargs)
            except restart.RestartDenied:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: attempt(), range(2)))
        winners = [r for r in results if r is not None]
        self.assertEqual(len(winners), 1)
        with ThreadPoolExecutor(max_workers=2) as pool:
            confirmed = list(pool.map(lambda _: attempt(confirming=True, operation_id=winners[0]["operation_id"], expected=5), range(2)))
        self.assertEqual(sum(r is not None for r in confirmed), 1)
        self.assertEqual(j.history("lab-one").revision, 6)
        self.assertEqual(len(self.sql(j, "SELECT * FROM operation_witnesses")), 2)

    def test_third_capture_drift_rolls_back_event_and_witness(self):
        j, _, _, _ = self.baseline()
        inventory = journal.d._inventory
        calls = 0
        def changed(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 3:
                next(iter(self.engine.containers.values()))["State"]["Health"]["Status"] = "unhealthy"
            return inventory(*args, **kwargs)
        before = j.path.read_bytes()
        with patch.object(journal.d, "_inventory", side_effect=changed):
            self.deny("restart_inventory_changed", j)
        self.assertEqual(j.path.read_bytes(), before)
        self.assertEqual(len(self.sql(j, "SELECT * FROM operation_witnesses")), 1)

    def test_expiry_after_append_rolls_back_both_rows(self):
        j, _, _, _ = self.baseline()
        before = j.path.read_bytes()
        ticks = iter((0, 1, 2, 100))
        self.deny("inventory_stale", j, monotonic=lambda: next(ticks))
        self.assertEqual(j.path.read_bytes(), before)

    def test_witness_failure_rolls_back_appended_review(self):
        j, _, _, _ = self.baseline()
        before = j.path.read_bytes()
        with patch.object(manage, "_restart_commitment", side_effect=RuntimeError("private sentinel")):
            self.deny("restart_prerequisite_denied", j)
        self.assertEqual(j.path.read_bytes(), before)

    def commit_failure(self, j, *, durable):
        connect = sqlite3.connect
        class FailedCommit(sqlite3.Connection):
            def commit(self):
                if durable:
                    super().commit()
                raise OSError("private sentinel")
        def hooked(path, *args, **kwargs):
            if path == j.path.as_uri()+"?mode=rw":
                kwargs["factory"] = FailedCommit
            return connect(path, *args, **kwargs)
        return patch.object(sqlite3, "connect", side_effect=hooked)

    def test_review_lost_commit_acknowledgement_reopen_history(self):
        j, _, _, _ = self.baseline()
        with self.commit_failure(j, durable=True):
            self.deny("restart_review_commit_unknown", j)
        self.assertEqual(j.history("lab-one").revision, 5)
        self.assertEqual(j.history("lab-one").events[-1].phase, "reviewed_not_confirmed")

    def test_confirmation_lost_acknowledgement_reopen_history(self):
        j, reviewed, _, _ = self.reviewed()
        with self.commit_failure(j, durable=True):
            self.deny("restart_confirmation_commit_unknown", j, confirming=True,
                      operation_id=reviewed["operation_id"], expected=5)
        self.assertEqual(j.history("lab-one").revision, 6)
        self.assertEqual(j.history("lab-one").events[-1].phase, "confirmed_not_executed")

    def test_commit_failure_before_durability_keeps_review_pending(self):
        j, reviewed, _, _ = self.reviewed()
        before = j.path.read_bytes()
        with self.commit_failure(j, durable=False):
            self.deny("restart_confirmation_commit_unknown", j, confirming=True,
                      operation_id=reviewed["operation_id"], expected=5)
        self.assertEqual(j.path.read_bytes(), before)
        self.assertEqual(j.history("lab-one").revision, 5)

    def test_cli_interruption_before_commit_rolls_back(self):
        j, _, _, _ = self.baseline()
        inventory = journal.d._inventory
        calls = 0
        def interrupted(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 3:
                raise KeyboardInterrupt("private sentinel")
            return inventory(*args, **kwargs)
        before = j.path.read_bytes()
        out = StringIO()
        with patch.object(restart.observe, "_engine", return_value=self.engine), \
                patch.object(journal.d, "_inventory", side_effect=interrupted), redirect_stdout(out):
            self.assertEqual(manage.main(["--registry", str(self.registry.path), "review", "lab-one",
                "--selection", str(self.selection._root), "--desired-revision", "1", "--expected-revision", "4"]), 130)
        self.assertEqual(json.loads(out.getvalue()), {
            "status": "denied", "reason": "operation_interrupted", "execution": "blocked"})
        self.assertEqual(j.path.read_bytes(), before)

    def test_cli_interruption_after_confirmation_commit_retains_event(self):
        j, reviewed, _, _ = self.reviewed()
        connect = sqlite3.connect
        class InterruptedCommit(sqlite3.Connection):
            def commit(self):
                super().commit()
                raise KeyboardInterrupt("private sentinel")
        def hooked(path, *args, **kwargs):
            if path == j.path.as_uri()+"?mode=rw":
                kwargs["factory"] = InterruptedCommit
            return connect(path, *args, **kwargs)
        out = StringIO()
        with patch.object(restart.observe, "_engine", return_value=self.engine), \
                patch.object(sqlite3, "connect", side_effect=hooked), redirect_stdout(out):
            self.assertEqual(manage.main(["--registry", str(self.registry.path), "confirm", "lab-one",
                reviewed["operation_id"], "--selection", str(self.selection._root),
                "--desired-revision", "1", "--expected-revision", "5"]), 130)
        self.assertEqual(json.loads(out.getvalue())["reason"], "operation_interrupted")
        self.assertEqual(j.history("lab-one").revision, 6)

    def test_capacity_and_id_collision_leave_history_unchanged(self):
        j, adopted, _, _ = self.baseline()
        before = j.path.read_bytes()
        with patch.object(journal, "MAX_EVENTS", 5):
            self.deny("operation_history_limit", j)
        with patch.object(manage.secrets, "token_hex", return_value=adopted.operation_id):
            self.deny("restart_operation_id_unavailable", j)
        self.assertEqual(j.path.read_bytes(), before)

    def test_held_callback_cannot_be_reused_after_exit(self):
        self.baseline()
        with restart._reviewed_restart(self.registry.path, self.selection._root, scope="lab-one",
                desired_revision=1, expected_revision=4, engine_factory=lambda: self.engine) as held:
            held.revalidate()
        with self.assertRaisesRegex(restart.RestartDenied, "^held_restart_required$"):
            held.revalidate()

    def test_confirmation_does_not_enable_restart_effect(self):
        j, reviewed, _, _ = self.reviewed()
        self.record(j, confirming=True, operation_id=reviewed["operation_id"], expected=5)
        event = j.history("lab-one").events[-1]
        self.assertEqual(self.apply(j, event, expected=6).reason, "operation_effect_not_supported")
        self.assertEqual(len(self.engine.mutations()), 1)

    def test_pending_witness_change_during_capture_is_detected(self):
        j, reviewed, _, _ = self.reviewed()
        inventory = journal.d._inventory
        calls = 0
        def changed(*args, **kwargs):
            nonlocal calls
            calls += 1
            result = inventory(*args, **kwargs)
            if calls == 1:
                self.sql(j, "UPDATE operation_witnesses SET commitment=? WHERE review_seq=5", ("a"*64,))
            return result
        with patch.object(journal.d, "_inventory", side_effect=changed):
            self.deny("restart_history_changed", j, confirming=True, operation_id=reviewed["operation_id"], expected=5)
        self.assertEqual(j.history("lab-one").revision, 5)

    def test_unresolved_claim_cannot_be_reviewed_or_implicitly_adopted(self):
        j, _, _, _ = self.applied()
        engine = Mock()
        before = j.path.read_bytes()
        self.deny("effect_reconciliation_required", j, expected=3, engine_factory=engine)
        engine.assert_not_called()
        self.assertEqual(j.path.read_bytes(), before)

    def test_no_adopted_baseline_does_not_upgrade_legacy_journal(self):
        self.register(start=True)
        j = self.init()
        engine = Mock()
        before = j.path.read_bytes()
        self.deny("restart_history_required", j, expected=0, engine_factory=engine)
        engine.assert_not_called()
        self.assertEqual(j.history("lab-one").version, 2)
        self.assertEqual(j.path.read_bytes(), before)
