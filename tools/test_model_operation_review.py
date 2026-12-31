"""H05c1b2a fresh review and explicit journal migration regressions."""
from contextlib import closing, redirect_stdout
from dataclasses import replace
from io import StringIO
import json
import os
import sqlite3
import unittest
from unittest.mock import patch

from tools import model_operation_journal as journal
from tools import test_plan_model_lifecycle as fixtures
from tools.model_operation_journal import JournalDenied, OperationJournal, main


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class ReviewedOperationTests(unittest.TestCase):
    setUp = fixtures.PreviewTests.setUp
    register = fixtures.PreviewTests.register
    plan = fixtures.PreviewTests.plan

    def init(self, *, upgrade=True):
        result = OperationJournal.initialize(self.registry.path)
        if upgrade:
            result.upgrade("lab-one")
        return result

    def review(self, j, *, action="apply", revision=1, expected=0, **kwargs):
        return j.review("lab-one", self.selection._root, action=action, desired_revision=revision,
                        expected_revision=expected, engine_factory=lambda: self.engine, **kwargs)

    def sql(self, j, sql, args=()):
        with closing(sqlite3.connect(j.path)) as db, db:
            return db.execute(sql, args).fetchall()

    def test_explicit_upgrade_retains_legacy_events_and_marker(self):
        self.register()
        j = self.init(upgrade=False)
        marker = j.marker.read_bytes()
        with self.assertRaisesRegex(JournalDenied, "^journal_upgrade_required$"):
            self.review(j)
        first = j.record_draft("lab-one", action="apply", desired_revision=1, expected_revision=0)
        j.upgrade("lab-one")
        self.assertEqual(j.marker.read_bytes(), marker)
        self.assertEqual(j.history("lab-one").events, (first,))
        self.assertEqual(j.history("lab-one").version, 2)
        with self.assertRaisesRegex(JournalDenied, "^journal_upgrade_not_required$"):
            j.upgrade("lab-one")
        with self.assertRaisesRegex(JournalDenied, "^operation_pending$"):
            self.review(j, expected=1)
        j.abandon("lab-one", operation_id=first.operation_id, expected_revision=1)
        result = self.review(j, expected=2)
        self.assertNotEqual(result.operation_id, first.operation_id)
        self.assertEqual(result.phase, "reviewed_not_confirmed")

    def test_review_binds_private_witness_and_no_effects(self):
        profile, _ = self.register()
        j = self.init()
        before = {p:p.read_bytes() for p in self.root.rglob("*")
                  if p.is_file() and not p.is_relative_to(j.root)}
        calls = len(self.engine.calls)
        event = self.review(j)
        plan = self.plan()
        binding = self.sql(j, "SELECT binding FROM journal_state")[0][0]
        witness = self.sql(j, "SELECT review_seq,commitment FROM operation_witnesses")
        self.assertEqual(witness, [(event.seq, journal._commitment(binding, event.operation_id, plan))])
        self.assertEqual(j.history("lab-one").summary()["execution"], "blocked")
        self.assertIsNone(j.history("lab-one").summary()["applied_revision"])
        out = json.dumps(j.history("lab-one").summary()) + repr(event) + repr(plan)
        for private in (str(self.root), plan.seal_commitment, witness[0][1], binding,
                        plan.registration.generation, plan.registration.daemon):
            self.assertNotIn(private, out)
        self.assertEqual(before, {p:p.read_bytes() for p in before})
        self.assertTrue(all(a[0]=="info" or a[:2] in (("container","ls"),("network","ls"),
                            ("container","inspect"),("network","inspect"))
                            for a,_ in self.engine.calls[calls:]))
        self.assertFalse(self.engine.containers)
        j.abandon("lab-one", operation_id=event.operation_id, expected_revision=1)
        self.assertEqual(witness, self.sql(j, "SELECT * FROM operation_witnesses"))

    def test_restart_bifrost_and_exact_witness_changes(self):
        self.register("bifrost", start=True)
        j = self.init()
        event = self.review(j, action="restart")
        plan = self.plan("restart")
        binding = self.sql(j, "SELECT binding FROM journal_state")[0][0]
        original = journal._commitment(binding, event.operation_id, plan)
        self.assertEqual(self.sql(j, "SELECT commitment FROM operation_witnesses"), [(original,)])
        for changed in (replace(plan, seal_commitment="f"*64),
                        replace(plan, resources=((), (), ())),
                        replace(plan, selection_identity=("other",)),
                        replace(plan, canonical_record=b"other"),
                        replace(plan, registration=replace(plan.registration, lease="f"*32))):
            self.assertNotEqual(original, journal._commitment(binding, event.operation_id, changed))
        self.assertNotEqual(original, journal._commitment(binding, "f"*32, plan))
        self.assertNotEqual(original, journal._commitment("f"*32, event.operation_id, plan))
        self.assertEqual(original, journal._commitment(binding, event.operation_id,
                                                       replace(plan, captured_tick=9999)))

    def test_stale_inventory_after_append_rolls_back_both_rows(self):
        self.register()
        j = self.init()
        times = iter((0, 1, 100))
        with self.assertRaisesRegex(JournalDenied, "^inventory_stale$"):
            self.review(j, monotonic=lambda: next(times))
        self.assertEqual(j.history("lab-one").revision, 0)
        self.assertEqual(self.sql(j, "SELECT * FROM operation_witnesses"), [])

    def test_cas_pending_and_replay_abandoned_review(self):
        self.register()
        j = self.init()
        first = self.review(j)
        for expected, reason in ((0, "journal_revision_conflict"), (1, "operation_pending")):
            with self.assertRaisesRegex(JournalDenied, "^"+reason+"$"):
                self.review(j, expected=expected)
        j.abandon("lab-one", operation_id=first.operation_id, expected_revision=1)
        second = self.review(j, expected=2)
        self.assertNotEqual(first.operation_id, second.operation_id)
        with self.assertRaisesRegex(JournalDenied, "^operation_not_pending$"):
            j.abandon("lab-one", operation_id=first.operation_id, expected_revision=3)

    def test_missing_malformed_and_orphan_witness_denied(self):
        self.register()
        j = self.init()
        event = self.review(j)
        witness = self.sql(j, "SELECT commitment FROM operation_witnesses")[0][0]
        for sql, args in (("DELETE FROM operation_witnesses", ()),
                          ("INSERT INTO operation_witnesses VALUES(1,'bad')", ()),
                          ("UPDATE operation_witnesses SET commitment=?", (witness,))):
            self.sql(j, sql, args)
            if args != (witness,):
                with self.assertRaises(JournalDenied):
                    j.history("lab-one")
        self.assertEqual(j.history("lab-one").events, (event,))
        self.sql(j, "INSERT INTO operation_witnesses VALUES(2,?)", (witness,))
        with self.assertRaises(JournalDenied):
            j.history("lab-one")

    def test_unsealed_and_revision_failure_create_no_event(self):
        self.register(sealed=False)
        j = self.init()
        for revision, reason in ((0, "selection_revision_conflict"), (1, "bundle_unsealed")):
            with self.assertRaisesRegex(JournalDenied, "^"+reason+"$"):
                self.review(j, revision=revision)
        self.assertEqual(j.history("lab-one").revision, 0)

    def test_cli_review_and_upgrade_fixed_output(self):
        self.register()
        j = self.init(upgrade=False)
        args = ["--registry", str(self.registry.path)]
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(main(args+["upgrade", "lab-one"]), 0)
        self.assertEqual(json.loads(out.getvalue())["schema_version"], 2)
        with patch("tools.observe_model_deployment._engine", return_value=self.engine), redirect_stdout(StringIO()) as out:
            self.assertEqual(main(args+["review", "lab-one", "--selection", str(self.selection._root),
                                       "--action", "apply", "--desired-revision", "1",
                                       "--expected-revision", "0"]), 0)
        self.assertEqual(json.loads(out.getvalue())["phase"], "reviewed_not_confirmed")
        self.assertEqual(j.history("lab-one").revision, 1)

    def test_upgrade_corrupt_v1_denied_without_schema_change(self):
        self.register()
        j = self.init(upgrade=False)
        self.sql(j, "UPDATE journal_state SET head=1")
        with self.assertRaises(JournalDenied):
            j.upgrade("lab-one")
        self.assertEqual(self.sql(j, "PRAGMA user_version"), [(1,)])
        self.assertEqual(self.sql(j, "SELECT name FROM sqlite_schema WHERE name='operation_witnesses'"), [])

    def test_interrupted_witness_write_rolls_back_event(self):
        self.register()
        j = self.init()
        with patch.object(journal, "_commitment", side_effect=sqlite3.OperationalError("private")):
            with self.assertRaisesRegex(JournalDenied, "^operation_journal_unavailable$"):
                self.review(j)
        self.assertEqual(j.history("lab-one").revision, 0)
        self.assertEqual(self.sql(j, "SELECT * FROM operation_witnesses"), [])

    def test_concurrent_review_one_winner_and_one_witness(self):
        from concurrent.futures import ThreadPoolExecutor
        self.register()
        j = self.init()
        def attempt():
            try:
                return self.review(OperationJournal(self.registry.path))
            except JournalDenied:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: attempt(), range(2)))
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(j.history("lab-one").revision, 1)
        self.assertEqual(len(self.sql(j, "SELECT * FROM operation_witnesses")), 1)

    def test_review_capacity_reserves_abandonment(self):
        self.register()
        j = self.init()
        with patch.object(journal, "MAX_EVENTS", 2):
            e = self.review(j)
            j.abandon("lab-one", operation_id=e.operation_id, expected_revision=1)
            with self.assertRaisesRegex(JournalDenied, "^operation_history_limit$"):
                self.review(j, expected=2)
        self.assertEqual(j.history("lab-one").revision, 2)
