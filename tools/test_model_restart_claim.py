"""H05c3b2b1 exact durable restart claims, never Docker effects."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, redirect_stderr, redirect_stdout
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
from tools import model_operation_journal as journal
from tools import model_restart_claim as claim
from tools import manage_model_restart as manage
from tools import preview_model_restart as restart
from tools import test_manage_model_restart as fixtures
from tools import test_preview_model_restart as preview_fixtures
from tools.test_manage_model_binding import _edit
from tools.test_observe_model_deployment import ScopedEngine


class RequestTests(unittest.TestCase):
    def test_invalid_requests_before_files_or_engine(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine = Mock()
            for op, desired, expected in (("../bad", 1, 6), ("0"*32, 1, 6),
                                          ("a"*32, True, 6), ("a"*32, 1, False)):
                with self.assertRaisesRegex(restart.RestartDenied, "^invalid_restart_request$"):
                    with claim._claim_entry(root/"registry", root/"desired", scope="lab-one", operation_id=op,
                                            desired_revision=desired, expected_revision=expected, engine_factory=engine):
                        self.fail("handoff")
            engine.assert_not_called()
            self.assertFalse(list(root.iterdir()))

    def test_no_public_claim_command_or_raw_argument_diagnostic(self):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as raised:
            claim.main(["--registry", "private-sentinel", "claim", "private-sentinel"])
        self.assertEqual(raised.exception.code, 2)
        self.assertNotIn("private-sentinel", out.getvalue()+err.getvalue())


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class RestartClaimTests(unittest.TestCase):
    setUp = fixtures.RestartReviewTests.setUp
    register = fixtures.RestartReviewTests.register
    plan = fixtures.RestartReviewTests.plan
    init = fixtures.RestartReviewTests.init
    review = fixtures.RestartReviewTests.review
    sql = fixtures.RestartReviewTests.sql
    ready = fixtures.RestartReviewTests.ready
    confirm = fixtures.RestartReviewTests.confirm
    confirmed = fixtures.RestartReviewTests.confirmed
    apply = fixtures.RestartReviewTests.apply
    adopt = fixtures.RestartReviewTests.adopt
    applied = fixtures.RestartReviewTests.applied
    baseline = fixtures.RestartReviewTests.baseline
    record = fixtures.RestartReviewTests.record
    reviewed = fixtures.RestartReviewTests.reviewed
    peer = preview_fixtures.RestartEligibilityTests.peer

    def prepare(self, provider="litellm", *, upgrade=True):
        j, reviewed, profile, cfg = self.reviewed(provider)
        self.record(j, confirming=True, operation_id=reviewed["operation_id"], expected=5)
        j.upgrade_recovery("lab-one")
        j.upgrade_changed_recovery("lab-one")
        if upgrade:
            j.upgrade_restart_claim("lab-one")
        return j, reviewed, profile, cfg

    @contextmanager
    def entry(self, j, reviewed, *, expected=6, desired=1, **kwargs):
        before = {p: p.read_bytes() for p in self.root.rglob("*")
                  if p.is_file() and not p.is_relative_to(j.root)}
        calls = len(self.engine.calls)
        kwargs.setdefault("engine_factory", lambda: self.engine)
        try:
            with claim._claim_entry(self.registry.path, self.selection._root, scope="lab-one",
                                   operation_id=reviewed["operation_id"], desired_revision=desired,
                                   expected_revision=expected, **kwargs) as held:
                yield held
        finally:
            self.assertEqual(before, {p: p.read_bytes() for p in before})
            self.assertTrue(all(a[0] == "info" or a[:2] in (
                ("container", "ls"), ("network", "ls"), ("container", "inspect"),
                ("network", "inspect")) for a, _ in self.engine.calls[calls:]))

    def deny(self, reason, j, reviewed, **kwargs):
        with self.assertRaisesRegex(restart.RestartDenied, "^"+reason+"$"):
            with self.entry(j, reviewed, **kwargs):
                self.fail("handoff")

    def assert_claimed(self, j):
        summary = j.history("lab-one").summary()
        self.assertEqual(summary["journal_revision"], 7)
        self.assertEqual(summary["events"][-1]["phase"], "restart_claimed_uncertain")
        self.assertIsNone(summary["applied_revision"])
        self.assertEqual(summary["last_adopted_revision"], 1)
        self.assertEqual(len(self.sql(j, "SELECT * FROM operation_restart_claims")), 1)

    def test_explicit_upgrade_preserves_history_witness_and_lease(self):
        j, reviewed, _, _ = self.prepare(upgrade=False)
        before = j.history("lab-one").events
        witnesses = self.sql(j, "SELECT * FROM operation_witnesses")
        adoptions = self.sql(j, "SELECT * FROM operation_adoptions")
        marker = j.marker.read_bytes()
        self.deny("journal_restart_claim_upgrade_required", j, reviewed,
                  engine_factory=lambda: self.fail("engine before upgrade"))
        out = StringIO()
        with redirect_stdout(out), patch.object(restart.observe, "_engine", side_effect=AssertionError("engine")):
            self.assertEqual(claim.main(["--registry", str(self.registry.path), "upgrade", "lab-one"]), 0)
        self.assertEqual(json.loads(out.getvalue()), {"status": "upgraded", "schema_version": 8, "execution": "blocked"})
        self.assertEqual(j.history("lab-one").events, before)
        self.assertEqual(j.history("lab-one").version, 8)
        self.assertEqual(self.sql(j, "SELECT * FROM operation_witnesses"), witnesses)
        self.assertEqual(self.sql(j, "SELECT * FROM operation_adoptions"), adoptions)
        self.assertEqual(j.marker.read_bytes(), marker)
        with self.assertRaisesRegex(journal.JournalDenied, "^journal_restart_claim_upgrade_denied$"):
            j.upgrade_restart_claim("lab-one")

    def test_litellm_committed_before_handoff_with_nonzero_charge(self):
        j, reviewed, profile, cfg = self.prepare()
        store = ApprovalStore(profile._authority)
        token = store.issue(cfg, "agent-one")
        store.transition(cfg, "agent-one", "draft", "active")
        store.policy(cfg, "agent-one", "chat", True)
        self.assertEqual(AuthorizedSyntheticIngress(cfg, store).invoke(
            payload(), authorization="Bearer "+token).outcome, "synthetic_response")
        progress = journal._ClaimProgress()
        with self.entry(j, reviewed, _progress=progress) as held:
            self.assertEqual(progress.state, "committed")
            self.assertEqual(progress.event, held.event)
            self.assertIs(held.engine, self.engine)
            self.assertEqual(held.registry_db.execute("PRAGMA query_only").fetchone()[0], 1)
            self.assertEqual(self.sql(j, "SELECT phase FROM operation_events ORDER BY seq")[-1], ("restart_claimed_uncertain",))
            with self.assertRaises(sqlite3.OperationalError):
                held.registry_db.execute("UPDATE deployments SET lease=NULL")
            held.revalidate()
            self.assertNotIn(str(self.root), repr(held))
        self.assert_claimed(j)
        data = json.dumps(j.history("lab-one").summary())
        for private in (*self.sql(j, "SELECT generation,lease,plan_commitment,commitment FROM operation_restart_claims")[0], token):
            self.assertNotIn(private, data)
        self.assertEqual(len(self.engine.mutations()), 1)

    def test_bifrost_handoff_expires_after_exit(self):
        j, reviewed, _, _ = self.prepare("bifrost")
        with self.entry(j, reviewed) as held:
            held.revalidate()
        self.assert_claimed(j)
        with self.assertRaisesRegex(restart.RestartDenied, "^held_restart_claim_required$"):
            held.revalidate()
        with self.assertRaises(sqlite3.ProgrammingError):
            held.registry_db.execute("SELECT 1")

    def test_legacy_confirmation_cannot_claim(self):
        j, _, _, _ = self.baseline()
        event = self.review(j, action="restart", expected=4)
        self.confirm(j, event, expected=5)
        j.upgrade_recovery("lab-one")
        j.upgrade_changed_recovery("lab-one")
        j.upgrade_restart_claim("lab-one")
        before = j.path.read_bytes()
        self.deny("restart_review_changed", j, {"operation_id": event.operation_id})
        self.assertEqual(j.path.read_bytes(), before)

    def test_unconfirmed_stale_and_foreign_requests_before_engine(self):
        j, reviewed, _, _ = self.prepare()
        engine = Mock()
        self.deny("journal_revision_conflict", j, reviewed, expected=5, engine_factory=engine)
        self.deny("operation_not_pending", j, {"operation_id": "a"*32}, engine_factory=engine)
        j.abandon("lab-one", operation_id=reviewed["operation_id"], expected_revision=6)
        new = self.record(j, expected=7)
        self.deny("operation_not_confirmed", j, new, expected=8, engine_factory=engine)
        engine.assert_not_called()

    def test_changed_desired_and_revoked_approval_do_not_claim(self):
        j, reviewed, profile, cfg = self.prepare()
        profile.revoke_config(cfg)
        before = j.path.read_bytes()
        self.deny("restart_prerequisite_denied", j, reviewed)
        self.selection.edit(_edit("lab-one", 1, "none"))
        self.deny("selection_revision_conflict", j, reviewed, desired=2,
                  engine_factory=lambda: self.fail("engine after desired edit"))
        self.assertEqual(j.path.read_bytes(), before)

    def test_state_changed_after_confirmation_is_not_refreshed(self):
        j, reviewed, _, _ = self.prepare()
        next(iter(self.engine.containers.values()))["State"]["Health"]["Status"] = "unhealthy"
        before = j.path.read_bytes()
        self.deny("restart_review_changed", j, reviewed)
        self.assertEqual(j.path.read_bytes(), before)

    def test_v8_first_apply_and_adoption_remain_compatible(self):
        j, event, _, _ = self.confirmed()
        j.upgrade_reconciliation("lab-one")
        j.upgrade_recovery("lab-one")
        j.upgrade_changed_recovery("lab-one")
        j.upgrade_restart_claim("lab-one")
        self.assertEqual(self.apply(j, event).exit_code, 0)
        self.adopt(j, event)
        reviewed = self.record(j)
        self.record(j, confirming=True, operation_id=reviewed["operation_id"], expected=5)
        self.assertEqual(self.apply(j, j.history("lab-one").events[-1], expected=6).reason,
                         "operation_effect_not_supported")
        with self.entry(j, reviewed):
            pass
        self.assert_claimed(j)

    def empty_claim(self):
        j, event, _, _ = self.confirmed()
        j.upgrade_reconciliation("lab-one")
        j.upgrade_recovery("lab-one")
        j.upgrade_changed_recovery("lab-one")
        j.upgrade_restart_claim("lab-one")
        with j._effect_entry("lab-one", self.selection._root, operation_id=event.operation_id,
                             desired_revision=1, expected_revision=2, engine_factory=lambda: self.engine):
            pass
        return j, event

    def test_v8_empty_recovery_remains_compatible(self):
        j, event = self.empty_claim()
        result = j.recover_empty("lab-one", self.selection._root, operation_id=event.operation_id,
                                 desired_revision=1, expected_revision=3, engine_factory=lambda: self.engine)
        self.assertEqual(result["status"], "owner_recovery_recorded")
        self.assertFalse(self.engine.mutations())

    def test_v8_changed_context_recovery_remains_compatible(self):
        j, event = self.empty_claim()
        self.selection.edit(_edit("lab-one", 1, "none"))
        result = j.recover_changed_empty("lab-one", self.selection._root, operation_id=event.operation_id,
            desired_revision=1, current_desired_revision=2, expected_revision=3, engine_factory=lambda: self.engine)
        self.assertEqual(result["status"], "owner_recovery_recorded")
        self.assertFalse(self.engine.mutations())

    def test_claim_blocks_replay_abandon_review_and_first_apply(self):
        j, reviewed, _, _ = self.prepare()
        with self.entry(j, reviewed):
            pass
        self.deny("effect_reconciliation_required", j, reviewed, expected=7,
                  engine_factory=lambda: self.fail("replay engine"))
        with self.assertRaisesRegex(journal.JournalDenied, "^effect_reconciliation_required$"):
            j.abandon("lab-one", operation_id=reviewed["operation_id"], expected_revision=7)
        with self.assertRaisesRegex(restart.RestartDenied, "^effect_reconciliation_required$"):
            self.record(j, expected=7)
        self.assertEqual(self.apply(j, j.history("lab-one").events[-1], expected=7).reason,
                         "effect_reconciliation_required")
        self.assert_claimed(j)

    def test_claim_excludes_peer_first_apply_on_another_daemon(self):
        j, reviewed, _, _ = self.prepare()
        engine = ScopedEngine()
        engine.identity.server_id = "peer-daemon"
        desired = self.peer(engine)
        peer = j.review("lab-two", desired._root, action="apply", desired_revision=1, expected_revision=0,
                        engine_factory=lambda: engine)
        j.confirm("lab-two", desired._root, operation_id=peer.operation_id, desired_revision=1,
                  expected_revision=1, engine_factory=lambda: engine)
        before = j.history("lab-two").events
        with self.entry(j, reviewed):
            pass
        result = j.apply("lab-two", desired._root, operation_id=peer.operation_id, desired_revision=1,
                         expected_revision=2, engine_factory=lambda: self.fail("peer engine"))
        self.assertEqual(result.reason, "effect_reconciliation_required")
        self.assertEqual(j.history("lab-two").events, before)
        self.assertFalse(engine.mutations())

    def test_existing_apply_recovery_cannot_close_restart_claim(self):
        j, reviewed, _, _ = self.prepare()
        with self.entry(j, reviewed):
            pass
        before = j.path.read_bytes()
        for fn in (j.adopt_observed, j.recover_empty, j.recover_changed_empty):
            with self.assertRaisesRegex(journal.JournalDenied, "^operation_not_claimed$"):
                fn("lab-one", self.selection._root, operation_id=reviewed["operation_id"],
                   desired_revision=1, expected_revision=7, engine_factory=lambda: self.fail("engine"),
                   **({"current_desired_revision": 1} if fn == j.recover_changed_empty else {}))
        self.assertEqual(j.path.read_bytes(), before)

    def test_append_failure_rolls_back_event_head_and_record(self):
        j, reviewed, _, _ = self.prepare()
        before = j.path.read_bytes()
        append = journal.OperationJournal._append
        def broken(db, event):
            append(db, event)
            raise RuntimeError("private sentinel")
        with patch.object(journal.OperationJournal, "_append", side_effect=broken):
            self.deny("restart_prerequisite_denied", j, reviewed)
        self.assertEqual(j.path.read_bytes(), before)
        self.assertEqual(self.sql(j, "SELECT * FROM operation_restart_claims"), [])

    def test_precommit_expiry_rolls_back(self):
        j, reviewed, _, _ = self.prepare()
        before = j.path.read_bytes()
        ticks = iter((0, 1, 2, 100))
        self.deny("inventory_stale", j, reviewed, monotonic=lambda: next(ticks))
        self.assertEqual(j.path.read_bytes(), before)

    def test_postcommit_expiry_retains_claim_without_handoff(self):
        j, reviewed, _, _ = self.prepare()
        ticks = iter((0, 1, 2, 3, 100))
        progress = journal._ClaimProgress()
        self.deny("inventory_stale", j, reviewed, monotonic=lambda: next(ticks), _progress=progress)
        self.assertEqual(progress.state, "committed")
        self.assert_claimed(j)

    def inventory_drift(self, when):
        inventory = journal.d._inventory
        calls = 0
        def changed(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == when:
                next(iter(self.engine.containers.values()))["State"]["Health"]["Status"] = "unhealthy"
            return inventory(*args, **kwargs)
        return patch.object(journal.d, "_inventory", side_effect=changed)

    def test_precommit_inventory_drift_rolls_back(self):
        j, reviewed, _, _ = self.prepare()
        before = j.path.read_bytes()
        with self.inventory_drift(3):
            self.deny("restart_inventory_changed", j, reviewed)
        self.assertEqual(j.path.read_bytes(), before)

    def test_postcommit_inventory_drift_retains_claim(self):
        j, reviewed, _, _ = self.prepare()
        with self.inventory_drift(4):
            self.deny("restart_inventory_changed", j, reviewed)
        self.assert_claimed(j)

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

    def test_lost_commit_acknowledgement_reopen_history(self):
        j, reviewed, _, _ = self.prepare()
        progress = journal._ClaimProgress()
        with self.commit_failure(j, durable=True):
            self.deny("restart_claim_commit_unknown", j, reviewed, _progress=progress)
        self.assertEqual(progress.state, "commit_unknown")
        self.assert_claimed(j)

    def test_unknown_commit_before_durability_preserves_confirmation(self):
        j, reviewed, _, _ = self.prepare()
        before = j.path.read_bytes()
        with self.commit_failure(j, durable=False):
            self.deny("restart_claim_commit_unknown", j, reviewed)
        self.assertEqual(j.path.read_bytes(), before)
        self.assertEqual(j.history("lab-one").revision, 6)

    def test_interrupt_after_append_rolls_back(self):
        j, reviewed, _, _ = self.prepare()
        before = j.path.read_bytes()
        append = journal.OperationJournal._append
        def interrupted(db, event):
            append(db, event)
            raise KeyboardInterrupt("private sentinel")
        with patch.object(journal.OperationJournal, "_append", side_effect=interrupted), self.assertRaises(KeyboardInterrupt):
            with self.entry(j, reviewed):
                self.fail("handoff")
        self.assertEqual(j.path.read_bytes(), before)

    def test_interrupt_after_handoff_retains_claim(self):
        j, reviewed, _, _ = self.prepare()
        with self.assertRaises(KeyboardInterrupt):
            with self.entry(j, reviewed):
                raise KeyboardInterrupt("private sentinel")
        self.assert_claimed(j)

    def test_claim_record_tampering_and_missing_row_are_denied(self):
        j, reviewed, _, _ = self.prepare()
        with self.entry(j, reviewed):
            pass
        old = self.sql(j, "SELECT * FROM operation_restart_claims")[0]
        for index, column, value in ((1, "adoption_seq", 1), (2, "generation", "e"*32),
                (3, "lease", "e"*32), (4, "plan_commitment", "a"*64), (5, "commitment", "a"*64)):
            self.sql(j, "UPDATE operation_restart_claims SET "+column+"=?", (value,))
            with self.assertRaises(journal.JournalDenied):
                j.history("lab-one")
            self.sql(j, "UPDATE operation_restart_claims SET "+column+"=?", (old[index],))
            self.assert_claimed(j)
        self.sql(j, "DELETE FROM operation_restart_claims")
        with self.assertRaises(journal.JournalDenied):
            j.history("lab-one")

    def test_downgraded_contract_cannot_read_restart_phase(self):
        j, reviewed, _, _ = self.prepare()
        with self.entry(j, reviewed):
            pass
        self.sql(j, "DROP TABLE operation_restart_claims")
        self.sql(j, "PRAGMA user_version=7")
        with self.assertRaises(journal.JournalDenied):
            j.history("lab-one")

    def test_concurrent_claims_have_one_durable_winner(self):
        j, reviewed, _, _ = self.prepare()
        def attempt():
            try:
                with self.entry(j, reviewed):
                    return True
            except journal.JournalDenied:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: attempt(), range(2)))
        self.assertEqual(sum(results), 1)
        self.assert_claimed(j)
        self.assertEqual(len(self.engine.mutations()), 1)
