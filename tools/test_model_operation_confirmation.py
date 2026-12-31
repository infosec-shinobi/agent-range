"""H05c1b2b owner confirmation never executes or changes authority."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.model_management_store import OwnerSelectionStore
from dashboard.backend.model_profile import ModelProfile
from dashboard.backend.test_model_gateway_contract import GEN, config
from tools import manage_model_deployment as d
from tools import model_operation_journal as journal
from tools import test_model_operation_review as fixtures
from tools.model_operation_journal import JournalDenied, OperationJournal, main
from tools.test_manage_model_binding import _edit


class RequestTests(unittest.TestCase):
    def test_invalid_requests_do_not_access_storage_or_daemon(self):
        with TemporaryDirectory() as tmp:
            j = OperationJournal(Path(tmp)/"registry")
            for operation_id, desired, revision in (("../escape", 1, 1), ("a"*32, True, 1),
                                                    ("a"*32, 1, False), ("a"*32, 1, -1)):
                with self.assertRaisesRegex(JournalDenied, "^invalid_journal_request$"):
                    j.confirm("lab-one", Path(tmp)/"selection", operation_id=operation_id,
                              desired_revision=desired, expected_revision=revision,
                              engine_factory=lambda: self.fail("unexpected daemon"))
            self.assertFalse(j.root.exists())


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class ConfirmationTests(unittest.TestCase):
    setUp = fixtures.ReviewedOperationTests.setUp
    register = fixtures.ReviewedOperationTests.register
    plan = fixtures.ReviewedOperationTests.plan
    init = fixtures.ReviewedOperationTests.init
    review = fixtures.ReviewedOperationTests.review
    sql = fixtures.ReviewedOperationTests.sql

    def ready(self, *, provider="litellm", start=False):
        profile, cfg = self.register(provider, start=start)
        j = self.init()
        reviewed = self.review(j, action="restart" if start else "apply")
        j.upgrade_confirmation("lab-one")
        return j, reviewed, profile, cfg

    def confirm(self, j, event, *, expected=1, revision=1, **kwargs):
        return j.confirm("lab-one", self.selection._root, operation_id=event.operation_id,
                         desired_revision=revision, expected_revision=expected,
                         engine_factory=lambda: self.engine, **kwargs)

    def test_explicit_upgrade_and_retained_private_review(self):
        self.register()
        j = self.init()
        event = self.review(j)
        marker = j.marker.read_bytes()
        witness = self.sql(j, "SELECT * FROM operation_witnesses")
        with patch.object(self.engine, "_run", side_effect=AssertionError("daemon queried")):
            with self.assertRaisesRegex(JournalDenied, "^journal_confirmation_upgrade_required$"):
                self.confirm(j, event)
            j.upgrade_confirmation("lab-one")
            with self.assertRaisesRegex(JournalDenied, "^journal_confirmation_upgrade_denied$"):
                j.upgrade_confirmation("lab-one")
        self.assertEqual(j.history("lab-one").version, 3)
        self.assertEqual(j.history("lab-one").events, (event,))
        self.assertEqual(marker, j.marker.read_bytes())
        self.assertEqual(witness, self.sql(j, "SELECT * FROM operation_witnesses"))

    def test_confirm_apply_retained_and_non_effecting(self):
        j, reviewed, _, _ = self.ready()
        before = {p:p.read_bytes() for p in self.root.rglob("*")
                  if p.is_file() and not p.is_relative_to(j.root)}
        calls = len(self.engine.calls)
        witness = self.sql(j, "SELECT * FROM operation_witnesses")
        with patch("socket.socket", side_effect=AssertionError("network forbidden")), \
                patch("subprocess.Popen", side_effect=AssertionError("process forbidden")):
            event = self.confirm(j, reviewed)
        self.assertEqual(event.phase, "confirmed_not_executed")
        self.assertEqual(event.operation_id, reviewed.operation_id)
        history = OperationJournal(self.registry.path).history("lab-one")
        self.assertEqual(history.events, (reviewed, event))
        self.assertEqual(history.summary()["execution"], "blocked")
        self.assertIsNone(history.summary()["applied_revision"])
        self.assertEqual(before, {p:p.read_bytes() for p in before})
        self.assertEqual(witness, self.sql(j, "SELECT * FROM operation_witnesses"))
        self.assertFalse(self.engine.containers)
        self.assertTrue(all(a[0]=="info" or a[:2] in (("container","ls"),("network","ls"),
                            ("container","inspect"),("network","inspect"))
                            for a,_ in self.engine.calls[calls:]))
        out = json.dumps(history.summary())+repr(event)
        for private in (str(self.root), witness[0][1], reviewed.authority_binding, GEN):
            self.assertNotIn(private, out)
        end = j.abandon("lab-one", operation_id=event.operation_id, expected_revision=2)
        self.assertEqual(end.phase, "abandoned")
        self.assertEqual(j.history("lab-one").revision, 3)

    def test_bifrost_restart_requires_exact_resources(self):
        j, event, _, _ = self.ready(provider="bifrost", start=True)
        resource = next(iter(self.engine.containers.values()))
        original = resource["State"]["Health"]["Status"]
        resource["State"]["Health"]["Status"] = "unhealthy"
        with self.assertRaisesRegex(JournalDenied, "^operation_review_changed$"):
            self.confirm(j, event)
        resource["State"]["Health"]["Status"] = original
        self.assertEqual(self.confirm(j, event).phase, "confirmed_not_executed")
        self.assertEqual(len(self.engine.containers), len(d.SERVICES))

    def test_revision_and_replay_denial_before_daemon(self):
        j, event, _, _ = self.ready()
        with patch.object(self.engine, "_run", side_effect=AssertionError("daemon queried")):
            for expected, revision, reason in ((0, 1, "journal_revision_conflict"),
                                               (1, 0, "selection_revision_conflict")):
                with self.assertRaisesRegex(JournalDenied, "^"+reason+"$"):
                    self.confirm(j, event, expected=expected, revision=revision)
        self.confirm(j, event)
        with patch.object(self.engine, "_run", side_effect=AssertionError("daemon queried")):
            with self.assertRaisesRegex(JournalDenied, "^operation_not_reviewed$"):
                self.confirm(j, event, expected=2)
            j.abandon("lab-one", operation_id=event.operation_id, expected_revision=2)
            with self.assertRaisesRegex(JournalDenied, "^operation_not_pending$"):
                self.confirm(j, event, expected=3)

    def test_unreviewed_draft_not_confirmable(self):
        self.register()
        j = self.init()
        j.upgrade_confirmation("lab-one")
        event = j.record_draft("lab-one", action="apply", desired_revision=1, expected_revision=0)
        with patch.object(self.engine, "_run", side_effect=AssertionError("daemon queried")):
            with self.assertRaisesRegex(JournalDenied, "^operation_not_reviewed$"):
                self.confirm(j, event)
        self.assertEqual(j.history("lab-one").revision, 1)

    def test_scope_and_operation_id_are_not_portable(self):
        j, event, _, _ = self.ready()
        peer = ModelProfile.initialize(self.root/"peer", "lab-two")
        peer.stage_sealed(json.dumps(config() | {"scope_id":"lab-two"}).encode())
        peer.approve("lab-two", GEN)
        self.registry.register(self.engine, peer._root, "lab-two", GEN)
        with patch.object(self.engine, "_run", side_effect=AssertionError("daemon queried")):
            with self.assertRaisesRegex(JournalDenied, "^operation_not_pending$"):
                j.confirm("lab-two", self.selection._root, operation_id=event.operation_id,
                          desired_revision=1, expected_revision=0, engine_factory=lambda: self.engine)
        self.assertEqual(j.history("lab-one").revision, 1)
        self.assertEqual(j.history("lab-two").revision, 0)

    def test_shape_valid_witness_and_gateway_tampering_denied(self):
        j, event, _, _ = self.ready()
        witness = self.sql(j, "SELECT commitment FROM operation_witnesses")[0][0]
        self.sql(j, "UPDATE operation_witnesses SET commitment=?", ("f"*64,))
        with self.assertRaisesRegex(JournalDenied, "^operation_review_changed$"):
            self.confirm(j, event)
        self.sql(j, "UPDATE operation_witnesses SET commitment=?", (witness,))
        self.sql(j, "UPDATE operation_events SET gateway='bifrost'")
        with self.assertRaisesRegex(JournalDenied, "^operation_review_changed$"):
            self.confirm(j, event)
        self.assertEqual(j.history("lab-one").revision, 1)

    def test_desired_revision_advance_and_revoked_approval_denied(self):
        j, event, profile, cfg = self.ready()
        profile.revoke_config(cfg)
        with self.assertRaisesRegex(JournalDenied, "^plan_prerequisite_denied$"):
            self.confirm(j, event)
        self.selection.edit(_edit("lab-one", 1, "none"))
        with self.assertRaisesRegex(JournalDenied, "^selection_revision_conflict$"):
            self.confirm(j, event)
        self.assertEqual(j.history("lab-one").revision, 1)

    def test_identical_selection_db_replacement_after_review_denied(self):
        j, event, _, _ = self.ready()
        replacement = self.root/"replacement"
        shutil.copy2(self.selection._path, replacement)
        replacement.replace(self.selection._path)
        with self.assertRaisesRegex(JournalDenied, "^operation_review_changed$"):
            self.confirm(j, event)
        self.assertEqual(j.history("lab-one").revision, 1)

    def test_stale_or_nonfinite_inventory_at_commit_rolls_back(self):
        j, event, _, _ = self.ready()
        for end in (100, -1, float("nan")):
            ticks = iter((0, 1, end))
            with self.assertRaisesRegex(JournalDenied, "^inventory_stale$"):
                self.confirm(j, event, monotonic=lambda: next(ticks))
            self.assertEqual(j.history("lab-one").revision, 1)

    def test_interrupted_append_rolls_back(self):
        j, event, _, _ = self.ready()
        append = j._append
        def interrupted(db, record):
            append(db, record)
            raise sqlite3.OperationalError("PRIVATE")
        with patch.object(j, "_append", side_effect=interrupted):
            with self.assertRaisesRegex(JournalDenied, "^operation_journal_unavailable$"):
                self.confirm(j, event)
        self.assertEqual(j.history("lab-one").revision, 1)
        self.assertEqual(self.confirm(j, event).phase, "confirmed_not_executed")

    def test_concurrent_confirmation_exactly_one_winner(self):
        j, event, _, _ = self.ready()
        def attempt():
            try:
                return self.confirm(OperationJournal(self.registry.path), event)
            except JournalDenied:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _:attempt(), range(2)))
        self.assertEqual(sum(x is not None for x in results), 1)
        self.assertEqual(j.history("lab-one").revision, 2)

    def test_abandon_between_precheck_and_fresh_preview_denies(self):
        j, event, _, _ = self.ready()
        original = journal._reviewed_preview
        @contextmanager
        def raced(*args, **kwargs):
            j.abandon("lab-one", operation_id=event.operation_id, expected_revision=1)
            with original(*args, **kwargs) as result:
                yield result
        with patch.object(journal, "_reviewed_preview", side_effect=raced):
            with self.assertRaisesRegex(JournalDenied, "^journal_revision_conflict$"):
                self.confirm(j, event)
        self.assertEqual(j.history("lab-one").events[-1].phase, "abandoned")

    def test_confirmation_preserves_capacity_for_abandonment(self):
        j, event, _, _ = self.ready()
        with patch.object(journal, "MAX_EVENTS", 2):
            with self.assertRaisesRegex(JournalDenied, "^operation_history_limit$"):
                self.confirm(j, event)
            j.abandon("lab-one", operation_id=event.operation_id, expected_revision=1)
        self.assertEqual(j.history("lab-one").revision, 2)

    def test_corrupt_confirmation_event_and_downgrade_denied(self):
        j, event, _, _ = self.ready()
        self.confirm(j, event)
        self.sql(j, "UPDATE operation_events SET desired_revision=2 WHERE seq=2")
        with self.assertRaises(JournalDenied):
            j.history("lab-one")
        self.sql(j, "UPDATE operation_events SET desired_revision=1 WHERE seq=2")
        self.sql(j, "PRAGMA user_version=2")
        with self.assertRaises(JournalDenied):
            j.history("lab-one")

    def test_cli_confirmation_fixed_output(self):
        self.register()
        j = self.init()
        event = self.review(j)
        args = ["--registry", str(self.registry.path)]
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(main(args+["upgrade-confirmation", "lab-one"]), 0)
        self.assertEqual(json.loads(out.getvalue())["schema_version"], 3)
        with patch("tools.observe_model_deployment._engine", return_value=self.engine), redirect_stdout(StringIO()) as out:
            self.assertEqual(main(args+["confirm", "lab-one", event.operation_id,
                                       "--selection", str(self.selection._root), "--desired-revision", "1",
                                       "--expected-revision", "1"]), 0)
        self.assertEqual(json.loads(out.getvalue())["phase"], "confirmed_not_executed")
        self.assertEqual(json.loads(out.getvalue())["execution"], "blocked")
        self.assertEqual(j.history("lab-one").revision, 2)

    def test_v3_new_review_and_confirmation_without_migrating_again(self):
        self.register()
        j = self.init()
        j.upgrade_confirmation("lab-one")
        event = self.review(j)
        self.assertEqual(self.confirm(j, event).phase, "confirmed_not_executed")

    def test_tampered_role_bundle_after_review_denied(self):
        j, event, profile, _ = self.ready()
        replacement = profile._new_gateway_key()
        bundle = profile._path("lab-one", GEN)
        for role in ("gateway", "ingress"):
            (bundle/role/"gateway.key").write_bytes(replacement)
        profile.load("lab-one", GEN)
        with self.assertRaisesRegex(JournalDenied, "^plan_prerequisite_denied$"):
            self.confirm(j, event)
        self.assertEqual(j.history("lab-one").revision, 1)

    def test_witness_changed_between_precheck_and_preview_denied(self):
        j, event, _, _ = self.ready()
        original = journal._reviewed_preview
        @contextmanager
        def raced(*args, **kwargs):
            self.sql(j, "UPDATE operation_witnesses SET commitment=?", ("f"*64,))
            with original(*args, **kwargs) as result:
                yield result
        with patch.object(journal, "_reviewed_preview", side_effect=raced):
            with self.assertRaisesRegex(JournalDenied, "^operation_review_changed$"):
                self.confirm(j, event)
        self.assertEqual(j.history("lab-one").revision, 1)
