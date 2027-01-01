"""H05c2c2 controlled owner adoption, not proof an apply created resources."""
import json
import os
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from tools import model_operation_journal as journal
from tools.model_operation_journal import JournalDenied, OperationJournal, main
from tools.test_manage_model_binding import _edit
from tools import test_model_claim_reconciliation as fixtures
from dashboard.backend.model_approval import ApprovalStore, AuthorizedSyntheticIngress
from dashboard.backend.test_model_provider import payload


class RequestTests(unittest.TestCase):
    def test_invalid_requests_do_not_open_storage_or_engine(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            j = OperationJournal(root/"registry")
            for op, desired, expected in (("../bad", 1, 3), ("a"*32, True, 3),
                                          ("a"*32, 1, False), ("0"*32, 1, 3)):
                with self.assertRaisesRegex(JournalDenied, "^invalid_journal_request$"):
                    j.adopt_observed("lab-one", root/"desired", operation_id=op,
                                     desired_revision=desired, expected_revision=expected,
                                     engine_factory=lambda: self.fail("daemon queried"))
            self.assertFalse(list(root.iterdir()))


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class OwnerAdoptionTests(unittest.TestCase):
    setUp = fixtures.ClaimReconciliationTests.setUp
    register = fixtures.ClaimReconciliationTests.register
    plan = fixtures.ClaimReconciliationTests.plan
    init = fixtures.ClaimReconciliationTests.init
    review = fixtures.ClaimReconciliationTests.review
    sql = fixtures.ClaimReconciliationTests.sql
    ready = fixtures.ClaimReconciliationTests.ready
    confirm = fixtures.ClaimReconciliationTests.confirm
    confirmed = fixtures.ClaimReconciliationTests.confirmed
    apply = fixtures.ClaimReconciliationTests.apply
    entry = fixtures.ClaimReconciliationTests.entry
    preview = fixtures.ClaimReconciliationTests.preview
    assert_claim = fixtures.ClaimReconciliationTests.assert_claim

    def adopt(self, j, event, *, expected=3, revision=1, **kwargs):
        kwargs.setdefault("engine_factory", lambda: self.engine)
        before = {p: p.read_bytes() for p in self.root.rglob("*")
                  if p.is_file() and not p.is_relative_to(j.root)}
        calls = len(self.engine.calls)
        try:
            return j.adopt_observed("lab-one", self.selection._root,
                                    operation_id=event.operation_id, desired_revision=revision,
                                    expected_revision=expected, **kwargs)
        finally:
            self.assertEqual(before, {p: p.read_bytes() for p in before})
            self.assertTrue(all(a[0] == "info" or a[:2] in (
                ("container", "ls"), ("network", "ls"), ("container", "inspect"),
                ("network", "inspect")) for a, _ in self.engine.calls[calls:]))

    def applied(self, provider="litellm", *, upgrade=True):
        j, event, profile, cfg = self.confirmed(provider=provider)
        if upgrade:
            j.upgrade_reconciliation("lab-one")
        self.assertEqual(self.apply(j, event).exit_code, 0)
        return j, event, profile, cfg

    def check_adopted(self, j, event, result):
        self.assertEqual(result["phase"], "owner_adopted_observation")
        self.assertEqual(result["status"], "owner_adoption_recorded")
        self.assertEqual(result["lease_attribution"], "not_recorded")
        self.assertEqual(result["recorded_applied_revision"], 1)
        self.assertEqual(result["applied_state_source"], "owner_adopted_observation")
        self.assertIsNone(result["applied_revision"])
        self.assertEqual(result["runtime_qualification"], "not_assessed")
        h = OperationJournal(self.registry.path).history("lab-one").summary()
        self.assertEqual(h["journal_revision"], 4)
        self.assertIsNone(h["applied_revision"])
        self.assertEqual(h["last_adopted_revision"], 1)
        self.assertEqual(h["applied_history"], [{
            "operation_id": event.operation_id, "gateway": result["gateway"],
            "desired_revision": 1, "journal_revision": 4,
            "source": "owner_adopted_observation", "lease_attribution": "not_recorded"}])
        secret = self.sql(j, "SELECT generation,lease,observation_digest,commitment FROM operation_adoptions")[0]
        for value in (*secret, str(self.root)):
            self.assertNotIn(value, json.dumps(h)+json.dumps(result))

    def test_explicit_upgrade_preserves_existing_claim_and_witness(self):
        j, event, _, _ = self.applied(upgrade=False)
        prior = j.history("lab-one").events
        witnesses = self.sql(j, "SELECT * FROM operation_witnesses")
        marker = j.marker.read_bytes()
        with self.assertRaisesRegex(JournalDenied, "^journal_reconciliation_upgrade_required$"):
            self.adopt(j, event, engine_factory=lambda: self.fail("no engine"))
        j.upgrade_reconciliation("lab-one")
        self.assertEqual(j.history("lab-one").events, prior)
        self.assertEqual(j.history("lab-one").version, 5)
        self.assertEqual(witnesses, self.sql(j, "SELECT * FROM operation_witnesses"))
        self.assertEqual(marker, j.marker.read_bytes())
        self.assert_claim(j, leased=True)
        with self.assertRaisesRegex(JournalDenied, "^journal_reconciliation_upgrade_denied$"):
            j.upgrade_reconciliation("lab-one")

    def test_litellm_history_preserves_authority_and_nonzero_charge(self):
        j, event, profile, cfg = self.applied()
        store = ApprovalStore(profile._authority)
        token = store.issue(cfg, "agent-one")
        store.transition(cfg, "agent-one", "draft", "active")
        store.policy(cfg, "agent-one", "chat", True)
        self.assertEqual(AuthorizedSyntheticIngress(cfg, store).invoke(
            payload(), authorization="Bearer "+token).outcome, "synthetic_response")
        result = self.adopt(j, event)
        self.check_adopted(j, event, result)
        self.assertNotIn(token, json.dumps(result))

    def test_bifrost_cli_and_replay_denial(self):
        j, event, _, _ = self.applied("bifrost")
        out = StringIO()
        args = ["--registry", str(self.registry.path), "adopt-observed", "lab-one",
                event.operation_id, "--selection", str(self.selection._root),
                "--desired-revision", "1", "--expected-revision", "3"]
        with patch.object(journal.observe, "_engine", return_value=self.engine), redirect_stdout(out):
            self.assertEqual(main(args), 0)
        self.check_adopted(j, event, json.loads(out.getvalue()))
        for revision, reason in ((3, "journal_revision_conflict"), (4, "operation_not_pending")):
            with self.assertRaisesRegex(JournalDenied, "^"+reason+"$"):
                self.adopt(j, event, expected=revision, engine_factory=lambda: self.fail("no engine"))
        self.assertEqual(len(self.engine.mutations()), 1)

    def test_out_of_band_start_is_adoption_only(self):
        j, event, _, _ = self.confirmed()
        j.upgrade_reconciliation("lab-one")
        with self.entry(j, event):
            pass
        with self.registry.locked() as db:
            generation = self.registry._row(db, "lab-one")["generation"]
        self.registry.start(self.engine, "lab-one", generation)
        self.check_adopted(j, event, self.adopt(j, event))

    def test_empty_uncertain_claim_remains_blocked(self):
        j, event, _, _ = self.confirmed()
        j.upgrade_reconciliation("lab-one")
        with self.entry(j, event):
            pass
        before = j.path.read_bytes()
        with self.assertRaisesRegex(JournalDenied, "^adoption_candidate_required$"):
            self.adopt(j, event)
        self.assertEqual(j.path.read_bytes(), before)
        self.assert_claim(j, leased=False)

    def test_nonhealthy_partial_and_missing_manifest_denied(self):
        j, event, _, _ = self.applied()
        state = next(iter(self.engine.containers.values()))["State"]
        state["Health"]["Status"] = "unhealthy"
        with self.assertRaisesRegex(JournalDenied, "^adoption_candidate_required$"):
            self.adopt(j, event)
        state["Health"]["Status"] = "healthy"
        self.engine.manifest_path.unlink()
        with self.assertRaisesRegex(JournalDenied, "^adoption_candidate_required$"):
            self.adopt(j, event)
        self.engine._run("container", "rm", next(iter(self.engine.containers)))
        with self.assertRaisesRegex(JournalDenied, "^adoption_candidate_required$"):
            self.adopt(j, event)
        self.assert_claim(j, leased=True)

    def test_expired_after_terminal_append_rolls_back_both_rows(self):
        j, event, _, _ = self.applied()
        ticks = iter((0, 1, 100))
        before = j.path.read_bytes()
        with self.assertRaisesRegex(JournalDenied, "^inventory_stale$"):
            self.adopt(j, event, monotonic=lambda: next(ticks))
        self.assertEqual(j.path.read_bytes(), before)
        self.assertEqual(self.sql(j, "SELECT * FROM operation_adoptions"), [])
        self.assert_claim(j, leased=True)

    def test_failure_after_append_atomic_rollback(self):
        j, event, _, _ = self.applied()
        before = j.path.read_bytes()
        with patch.object(journal, "_adoption_commitment", side_effect=RuntimeError("private sentinel")):
            with self.assertRaisesRegex(JournalDenied, "^reconciliation_unavailable$"):
                self.adopt(j, event)
        self.assertEqual(j.path.read_bytes(), before)
        self.assert_claim(j, leased=True)

    def test_desired_changed_and_foreign_operation_denial(self):
        j, event, _, _ = self.applied()
        with self.assertRaisesRegex(JournalDenied, "^operation_not_pending$"):
            j.adopt_observed("lab-one", self.selection._root, operation_id="a"*32,
                             desired_revision=1, expected_revision=3,
                             engine_factory=lambda: self.fail("no engine"))
        self.selection.edit(_edit("lab-one", 1, "none"))
        with self.assertRaisesRegex(JournalDenied, "^selection_revision_conflict$"):
            self.adopt(j, event, engine_factory=lambda: self.fail("no engine"))
        self.assert_claim(j, leased=True)

    def test_history_rejects_modified_or_missing_adoption_record(self):
        j, event, _, _ = self.applied()
        self.adopt(j, event)
        old = self.sql(j, "SELECT commitment FROM operation_adoptions")[0][0]
        self.sql(j, "UPDATE operation_adoptions SET commitment=?", ("a"*64,))
        with self.assertRaises(JournalDenied):
            j.history("lab-one")
        self.sql(j, "UPDATE operation_adoptions SET commitment=?", (old,))
        self.assertEqual(j.history("lab-one").revision, 4)
        self.sql(j, "DELETE FROM operation_adoptions")
        with self.assertRaises(JournalDenied):
            j.history("lab-one")

    def test_later_observed_drift_does_not_change_historical_baseline(self):
        j, event, _, _ = self.applied()
        self.adopt(j, event)
        self.engine.containers.clear()
        self.selection.edit(_edit("lab-one", 1, "none"))
        h = j.history("lab-one").summary()
        self.assertEqual(h["last_adopted_revision"], 1)
        self.assertIsNone(h["applied_revision"])
        self.assertEqual(h["runtime_qualification"], "not_assessed")

    def test_drift_between_independent_inventories_rolls_back(self):
        j, event, _, _ = self.applied()
        inventory = journal.d._inventory
        calls = 0

        def moving(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                next(iter(self.engine.containers.values()))["State"]["Health"]["Status"] = "unhealthy"
            return inventory(*args, **kwargs)

        before = j.path.read_bytes()
        with patch.object(journal.d, "_inventory", side_effect=moving):
            with self.assertRaisesRegex(JournalDenied, "^adoption_inventory_changed$"):
                self.adopt(j, event)
        self.assertEqual(j.path.read_bytes(), before)
        self.assert_claim(j, leased=True)

    def test_lost_commit_acknowledgement_reopen_history(self):
        j, event, _, _ = self.applied()
        connect = sqlite3.connect

        class AckLost(sqlite3.Connection):
            def commit(self):
                super().commit()
                raise OSError("private sentinel")

        def connect_with_failure(path, *args, **kwargs):
            if path == j.path.as_uri()+"?mode=rw":
                kwargs["factory"] = AckLost
            return connect(path, *args, **kwargs)

        with patch.object(sqlite3, "connect", side_effect=connect_with_failure):
            with self.assertRaisesRegex(JournalDenied, "^adoption_commit_unknown$"):
                self.adopt(j, event)
        h = j.history("lab-one").summary()
        self.assertEqual(h["journal_revision"], 4)
        self.assertEqual(h["last_adopted_revision"], 1)
        with self.assertRaisesRegex(JournalDenied, "^operation_not_pending$"):
            self.adopt(j, event, expected=4)

    def test_after_adoption_new_review_is_possible_but_restart_effect_blocked(self):
        j, event, _, _ = self.applied()
        self.adopt(j, event)
        restart = self.review(j, action="restart", expected=4)
        confirmed = self.confirm(j, restart, expected=5)
        result = self.apply(j, confirmed, expected=6)
        self.assertEqual(result.reason, "operation_effect_not_supported")
        self.assertEqual(j.history("lab-one").summary()["last_adopted_revision"], 1)
        self.assertEqual(len(self.engine.mutations()), 1)

    def test_preview_v5_still_read_only(self):
        j, event, _, _ = self.applied()
        self.assertEqual(self.preview(j, event)["candidate"], "matching_ready_observation")
        self.assertEqual(self.sql(j, "SELECT * FROM operation_adoptions"), [])
        self.assert_claim(j, leased=True)

    def test_history_reopens_in_independent_process_after_schema_upgrades(self):
        j, event, _, _ = self.applied("bifrost")
        self.adopt(j, event)
        prior = j.history("lab-one").summary()
        records = self.sql(j, "SELECT * FROM operation_adoptions")
        witnesses = self.sql(j, "SELECT * FROM operation_witnesses")
        j.upgrade_recovery("lab-one")
        j.upgrade_changed_recovery("lab-one")
        result = subprocess.run(
            [sys.executable, "-m", "tools.model_operation_journal", "--registry",
             str(self.registry.path), "history", "lab-one"],
            capture_output=True, text=True, timeout=15, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        reopened = json.loads(result.stdout)
        self.assertEqual(reopened["schema_version"], 7)
        for field in ("applied_history", "last_adopted_revision", "events", "journal_revision"):
            self.assertEqual(reopened[field], prior[field])
        self.assertIsNone(reopened["applied_revision"])
        self.assertEqual(reopened["runtime_qualification"], "not_assessed")
        self.assertEqual(self.sql(j, "SELECT * FROM operation_adoptions"), records)
        self.assertEqual(self.sql(j, "SELECT * FROM operation_witnesses"), witnesses)
        for private in (*records[0][1:], str(self.root)):
            self.assertNotIn(private, result.stdout + result.stderr)

    def test_concurrent_adoption_retains_exactly_one_terminal_record(self):
        j, event, _, _ = self.applied()
        entered, release = Event(), Event()
        inventory = journal.d._inventory

        def held_inventory(*args, **kwargs):
            entered.set()
            if not release.wait(5):
                raise AssertionError("adoption was not released")
            return inventory(*args, **kwargs)

        with patch.object(journal.d, "_inventory", side_effect=held_inventory):
            with ThreadPoolExecutor(max_workers=1) as pool:
                first = pool.submit(self.adopt, j, event)
                try:
                    self.assertTrue(entered.wait(5))
                    with self.assertRaisesRegex(JournalDenied, "^reconciliation_unavailable$"):
                        self.adopt(OperationJournal(self.registry.path), event,
                                   engine_factory=lambda: self.fail("contender queried daemon"))
                finally:
                    release.set()
                self.check_adopted(j, event, first.result(timeout=5))
        self.assertEqual(len(self.sql(j, "SELECT * FROM operation_adoptions")), 1)
        self.assertEqual(len(self.engine.mutations()), 1)

    def test_healthy_container_replacement_between_captures_denied(self):
        j, event, _, _ = self.applied()
        inventory = journal.d._inventory
        calls = 0

        def moving(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                old = next(iter(self.engine.containers))
                replacement = self.engine.containers.pop(old)
                replacement["Id"] = "e"*64
                self.engine.containers[replacement["Id"]] = replacement
                for network in self.engine.networks.values():
                    members = network["Containers"]
                    if old in members:
                        members[replacement["Id"]] = members.pop(old)
            return inventory(*args, **kwargs)

        before = j.path.read_bytes()
        with patch.object(journal.d, "_inventory", side_effect=moving):
            with self.assertRaisesRegex(JournalDenied, "^adoption_inventory_changed$"):
                self.adopt(j, event)
        self.assertEqual(calls, 2)
        self.assertEqual(j.path.read_bytes(), before)
        self.assertEqual(self.sql(j, "SELECT * FROM operation_adoptions"), [])
        self.assert_claim(j, leased=True)
        self.assertEqual(self.preview(j, event)["candidate"], "matching_ready_observation")

    def test_commit_failure_before_durability_requires_history_inspection(self):
        j, event, _, _ = self.applied()
        connect = sqlite3.connect

        class CommitFailed(sqlite3.Connection):
            def commit(self):
                raise OSError("private sentinel")

        def failing_connect(path, *args, **kwargs):
            if path == j.path.as_uri()+"?mode=rw":
                kwargs["factory"] = CommitFailed
            return connect(path, *args, **kwargs)

        before = j.path.read_bytes()
        with patch.object(sqlite3, "connect", side_effect=failing_connect):
            with self.assertRaisesRegex(JournalDenied, "^adoption_commit_unknown$"):
                self.adopt(j, event)
        self.assertEqual(j.path.read_bytes(), before)
        self.assertEqual(self.sql(j, "SELECT * FROM operation_adoptions"), [])
        self.assert_claim(j, leased=True)

    def test_cli_interrupt_before_commit_rolls_back_terminal_record(self):
        j, event, _, _ = self.applied()
        inventory = journal.d._inventory
        calls = 0

        def interrupted(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise KeyboardInterrupt("private sentinel")
            return inventory(*args, **kwargs)

        before = j.path.read_bytes()
        out = StringIO()
        with patch.object(journal.observe, "_engine", return_value=self.engine), \
                patch.object(journal.d, "_inventory", side_effect=interrupted), redirect_stdout(out):
            self.assertEqual(main(["--registry", str(self.registry.path), "adopt-observed", "lab-one",
                                   event.operation_id, "--selection", str(self.selection._root),
                                   "--desired-revision", "1", "--expected-revision", "3"]), 130)
        self.assertEqual(json.loads(out.getvalue()), {
            "status": "denied", "reason": "operation_interrupted", "execution": "blocked"})
        self.assertEqual(j.path.read_bytes(), before)
        self.assertEqual(self.sql(j, "SELECT * FROM operation_adoptions"), [])
        self.assert_claim(j, leased=True)

    def test_cli_interrupt_after_commit_retains_terminal_record(self):
        j, event, _, _ = self.applied()
        connect = sqlite3.connect

        class InterruptedCommit(sqlite3.Connection):
            def commit(self):
                super().commit()
                raise KeyboardInterrupt("private sentinel")

        def interrupted_connect(path, *args, **kwargs):
            if path == j.path.as_uri()+"?mode=rw":
                kwargs["factory"] = InterruptedCommit
            return connect(path, *args, **kwargs)

        out = StringIO()
        with patch.object(journal.observe, "_engine", return_value=self.engine), \
                patch.object(sqlite3, "connect", side_effect=interrupted_connect), redirect_stdout(out):
            self.assertEqual(main(["--registry", str(self.registry.path), "adopt-observed", "lab-one",
                                   event.operation_id, "--selection", str(self.selection._root),
                                   "--desired-revision", "1", "--expected-revision", "3"]), 130)
        self.assertEqual(json.loads(out.getvalue()), {
            "status": "denied", "reason": "operation_interrupted", "execution": "blocked"})
        reopened = OperationJournal(self.registry.path).history("lab-one").summary()
        self.assertEqual(reopened["journal_revision"], 4)
        self.assertEqual(reopened["last_adopted_revision"], 1)
        self.assertEqual(len(reopened["applied_history"]), 1)
        self.assertEqual(len(self.sql(j, "SELECT * FROM operation_adoptions")), 1)
        with self.assertRaisesRegex(JournalDenied, "^operation_not_pending$"):
            self.adopt(j, event, expected=4, engine_factory=lambda: self.fail("replay queried daemon"))
