"""H05c2a internal effect-entry claim: no Docker mutation or replay."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.model_management_store import OwnerSelectionStore
from dashboard.backend.model_profile import ModelProfile
from dashboard.backend.test_model_gateway_contract import GEN, config
from tools import manage_model_deployment as d
from tools import model_operation_journal as journal
from tools import test_model_operation_confirmation as fixtures
from tools.model_operation_journal import JournalDenied, OperationJournal, main
from tools.manage_model_binding import review as enroll
from tools.test_manage_model_binding import _edit


class RequestTests(unittest.TestCase):
    def test_invalid_requests_no_storage_or_daemon(self):
        with TemporaryDirectory() as tmp:
            j = OperationJournal(Path(tmp)/"registry")
            with self.assertRaisesRegex(JournalDenied, "^invalid_journal_request$"):
                with j._effect_entry("lab-one", Path(tmp)/"selection", operation_id="../bad",
                                     desired_revision=1, expected_revision=2,
                                     engine_factory=lambda: self.fail("daemon queried")):
                    self.fail("entry")
            self.assertFalse(j.root.exists())


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class EffectEntryTests(unittest.TestCase):
    setUp = fixtures.ConfirmationTests.setUp
    register = fixtures.ConfirmationTests.register
    plan = fixtures.ConfirmationTests.plan
    init = fixtures.ConfirmationTests.init
    review = fixtures.ConfirmationTests.review
    sql = fixtures.ConfirmationTests.sql
    ready = fixtures.ConfirmationTests.ready
    confirm = fixtures.ConfirmationTests.confirm

    def confirmed(self, *, provider="litellm", start=False, upgrade=True):
        j, review, profile, cfg = self.ready(provider=provider, start=start)
        event = self.confirm(j, review)
        if upgrade:
            j.upgrade_effect_entry("lab-one")
        return j, event, profile, cfg

    def entry(self, j, event, *, expected=2, revision=1, **kwargs):
        return j._effect_entry("lab-one", self.selection._root, operation_id=event.operation_id,
                               desired_revision=revision, expected_revision=expected,
                               engine_factory=lambda: self.engine, **kwargs)

    def deny(self, reason, j, event, **kwargs):
        with self.assertRaisesRegex(JournalDenied, "^"+reason+"$"):
            with self.entry(j, event, **kwargs):
                self.fail("entry must not be handed off")

    def test_explicit_upgrade_preserves_history_and_marker(self):
        j, event, _, _ = self.confirmed(upgrade=False)
        prior = j.history("lab-one").events
        marker = j.marker.read_bytes()
        witness = self.sql(j, "SELECT * FROM operation_witnesses")
        with patch.object(self.engine, "_run", side_effect=AssertionError("daemon queried")):
            self.deny("journal_effect_upgrade_required", j, event)
            j.upgrade_effect_entry("lab-one")
            with self.assertRaisesRegex(JournalDenied, "^journal_effect_upgrade_denied$"):
                j.upgrade_effect_entry("lab-one")
        self.assertEqual(j.history("lab-one").events, prior)
        self.assertEqual(j.history("lab-one").version, 4)
        self.assertEqual(j.marker.read_bytes(), marker)
        self.assertEqual(self.sql(j, "SELECT * FROM operation_witnesses"), witness)

    def test_committed_claim_before_handoff_and_existing_locks(self):
        j, event, profile, _ = self.confirmed(provider="bifrost")
        before = {p:p.read_bytes() for p in self.root.rglob("*")
                  if p.is_file() and not p.is_relative_to(j.root)}
        calls = len(self.engine.calls)
        with self.entry(j, event) as entry:
            self.assertEqual(entry.event.phase, "effect_claimed_uncertain")
            self.assertIs(entry.engine, self.engine)
            self.assertEqual(entry.registry_db.execute("PRAGMA query_only").fetchone()[0], 1)
            self.assertTrue(entry.registry_db.in_transaction)
            self.assertEqual(self.sql(j, "SELECT phase FROM operation_events ORDER BY seq")[-1],
                             ("effect_claimed_uncertain",))
            with self.assertRaises(JournalDenied):
                j.history("lab-one")
            with self.assertRaises(d.DeploymentError):
                with self.registry.locked():
                    self.fail("registry must remain locked")
            with closing(sqlite3.connect(profile._authority/"model-approvals.sqlite", timeout=.01)) as db:
                with self.assertRaises(sqlite3.OperationalError):
                    db.execute("BEGIN IMMEDIATE")
            self.assertNotIn(str(self.root), repr(entry))
        with self.assertRaises(sqlite3.ProgrammingError):
            entry.registry_db.execute("SELECT 1")
        self.assertEqual(before, {p:p.read_bytes() for p in before})
        self.assertFalse(self.engine.containers)
        self.assertTrue(all(a[0]=="info" or a[:2] in (("container","ls"),("network","ls"),
                            ("container","inspect"),("network","inspect"))
                            for a,_ in self.engine.calls[calls:]))
        self.assertEqual(j.history("lab-one").summary()["execution"], "blocked")
        self.assertIsNone(j.history("lab-one").summary()["applied_revision"])

    def test_interruption_retains_claim_and_denies_retry_abandon(self):
        j, event, _, _ = self.confirmed()
        with self.assertRaises(KeyboardInterrupt):
            with self.entry(j, event):
                raise KeyboardInterrupt()
        reopened = OperationJournal(self.registry.path)
        self.assertEqual(reopened.history("lab-one").revision, 3)
        with patch.object(self.engine, "_run", side_effect=AssertionError("daemon queried")):
            self.deny("journal_revision_conflict", reopened, event)
            self.deny("effect_reconciliation_required", reopened, event, expected=3)
            with self.assertRaisesRegex(JournalDenied, "^effect_reconciliation_required$"):
                reopened.abandon("lab-one", operation_id=event.operation_id, expected_revision=3)

    def test_cross_scope_uncertainty_blocks_other_claim(self):
        j, event, _, _ = self.confirmed()
        peer = ModelProfile.initialize(self.root/"peer", "lab-two")
        peer.stage_sealed(json.dumps(config() | {"scope_id":"lab-two"}).encode())
        peer.approve("lab-two", GEN)
        self.registry.register(self.engine, peer._root, "lab-two", GEN)
        desired = OwnerSelectionStore.initialize(self.root/"peer-desired", expected_scope="lab-two")
        desired.edit(_edit("lab-two", 0, "litellm"))
        enroll(self.registry.path, desired._root, scope="lab-two", enroll=True)
        reviewed = j.review("lab-two", desired._root, action="apply", desired_revision=1,
                            expected_revision=0, engine_factory=lambda: self.engine)
        second = j.confirm("lab-two", desired._root, operation_id=reviewed.operation_id,
                           desired_revision=1, expected_revision=1, engine_factory=lambda: self.engine)
        with self.entry(j, event):
            pass
        with self.assertRaisesRegex(JournalDenied, "^effect_reconciliation_required$"):
            with j._effect_entry("lab-two", desired._root, operation_id=second.operation_id,
                                 desired_revision=1, expected_revision=2,
                                 engine_factory=lambda: self.fail("daemon queried")):
                self.fail("entry")
        self.assertEqual(j.history("lab-two").revision, 2)

    def test_restart_denied_until_later_orchestration(self):
        j, event, _, _ = self.confirmed(start=True)
        with patch.object(self.engine, "_run", side_effect=AssertionError("daemon queried")):
            self.deny("operation_effect_not_supported", j, event)
        self.assertEqual(j.history("lab-one").revision, 2)

    def test_unconfirmed_and_stale_requests_denied(self):
        j, reviewed, _, _ = self.ready()
        j.upgrade_effect_entry("lab-one")
        with patch.object(self.engine, "_run", side_effect=AssertionError("daemon queried")):
            self.deny("operation_not_confirmed", j, reviewed, expected=1)
        event = self.confirm(j, reviewed)
        with patch.object(self.engine, "_run", side_effect=AssertionError("daemon queried")):
            self.deny("selection_revision_conflict", j, event, revision=0)
            self.deny("journal_revision_conflict", j, event, expected=1)

    def test_shape_valid_witness_tampering_denies(self):
        j, event, _, _ = self.confirmed()
        self.sql(j, "UPDATE operation_witnesses SET commitment=?", ("f"*64,))
        self.deny("operation_review_changed", j, event)
        self.assertEqual(j.history("lab-one").revision, 2)

    def test_revoked_approval_and_desired_change_deny(self):
        j, event, profile, cfg = self.confirmed()
        profile.revoke_config(cfg)
        self.deny("plan_prerequisite_denied", j, event)
        self.selection.edit(_edit("lab-one", 1, "none"))
        self.deny("selection_revision_conflict", j, event)
        self.assertEqual(j.history("lab-one").revision, 2)

    def test_precommit_expiry_rolls_back_and_postcommit_expiry_retains(self):
        j, event, _, _ = self.confirmed()
        ticks = iter((0, 1, 100))
        self.deny("inventory_stale", j, event, monotonic=lambda: next(ticks))
        self.assertEqual(j.history("lab-one").revision, 2)
        ticks = iter((0, 1, 2, 100))
        self.deny("inventory_stale", j, event, monotonic=lambda: next(ticks))
        self.assertEqual(j.history("lab-one").events[-1].phase, "effect_claimed_uncertain")

    def test_interrupted_append_rolls_back(self):
        j, event, _, _ = self.confirmed()
        append = j._append
        def interrupted(db, record):
            append(db, record)
            raise sqlite3.OperationalError("private")
        with patch.object(j, "_append", side_effect=interrupted):
            self.deny("operation_journal_unavailable", j, event)
        self.assertEqual(j.history("lab-one").revision, 2)

    def test_one_concurrent_claim(self):
        j, event, _, _ = self.confirmed()
        def attempt():
            try:
                with self.entry(OperationJournal(self.registry.path), event):
                    return True
            except JournalDenied:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(lambda _:attempt(), range(2))), 1)
        self.assertEqual(j.history("lab-one").revision, 3)

    def test_abandon_between_precheck_and_preview(self):
        j, event, _, _ = self.confirmed()
        original = journal._reviewed_preview
        @contextmanager
        def raced(*args, **kwargs):
            j.abandon("lab-one", operation_id=event.operation_id, expected_revision=2)
            with original(*args, **kwargs) as result:
                yield result
        with patch.object(journal, "_reviewed_preview", side_effect=raced):
            self.deny("journal_revision_conflict", j, event)
        self.assertEqual(j.history("lab-one").events[-1].phase, "abandoned")

    def test_capacity_reserves_reconciliation_slot(self):
        j, event, _, _ = self.confirmed()
        with patch.object(journal, "MAX_EVENTS", 3):
            self.deny("operation_history_limit", j, event)
            j.abandon("lab-one", operation_id=event.operation_id, expected_revision=2)
        self.assertEqual(j.history("lab-one").revision, 3)

    def test_invalid_claim_history_and_downgrade(self):
        j, event, _, _ = self.confirmed()
        with self.entry(j, event):
            pass
        self.sql(j, "UPDATE operation_events SET phase='abandoned' WHERE seq=2")
        with self.assertRaises(JournalDenied):
            j.history("lab-one")
        self.sql(j, "UPDATE operation_events SET phase='confirmed_not_executed' WHERE seq=2")
        self.sql(j, "PRAGMA user_version=3")
        with self.assertRaises(JournalDenied):
            j.history("lab-one")

    def test_cli_upgrade_only_no_claim_command(self):
        j, _, _, _ = self.confirmed(upgrade=False)
        args = ["--registry", str(self.registry.path)]
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(main(args+["upgrade-effect-entry", "lab-one"]), 0)
        self.assertEqual(json.loads(out.getvalue()), {"status":"upgraded","schema_version":4,"execution":"blocked"})
        with patch("sys.stderr", new=StringIO()), self.assertRaises(SystemExit):
            main(args+["claim", "lab-one"])
        self.assertEqual(j.history("lab-one").revision, 2)
