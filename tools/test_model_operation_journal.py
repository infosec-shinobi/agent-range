"""H05c1b1 protected operation journal and retained phase audit."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout, closing
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.bifrost_model_profile import BifrostModelProfile
from dashboard.backend.model_profile import ModelProfile
from dashboard.backend.test_model_gateway_contract import GEN, config
from tools import manage_model_deployment as d
from tools import model_operation_journal as journal
from tools.model_operation_journal import JournalDenied, OperationJournal, main
from tools.test_observe_model_deployment import ScopedEngine


class RequestTests(unittest.TestCase):
    def test_invalid_requests_before_storage(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/"registry"
            j = OperationJournal(root)
            for action, desired, expected in (("rollback", 1, 0), ("exec", 1, 0),
                    ("apply", True, 0), ("apply", -1, 0), ("apply", 2**53, 0),
                    ("apply", 1, True), ("apply", 1, -1), ("apply", 1, 4097)):
                with self.assertRaisesRegex(JournalDenied, "^invalid_journal_request$"):
                    j.record_draft("lab-one", action=action, desired_revision=desired,
                                   expected_revision=expected)
            with self.assertRaisesRegex(JournalDenied, "^invalid_journal_request$"):
                j.abandon("lab-one", operation_id="../escape", expected_revision=0)
            self.assertFalse(root.exists())

    def test_unsupported_platform_no_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/"registry"
            j = OperationJournal(root)
            with patch("tools.manage_model_deployment.os.name", "nt"):
                with self.assertRaisesRegex(JournalDenied, "^operation_journal_unavailable$"):
                    OperationJournal.initialize(root)
                with self.assertRaises(JournalDenied):
                    j.history("lab-one")
            self.assertFalse(root.exists())


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class JournalTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.registry = d.Registry(self.root/"registry")
        self.registry.initialize()
        self.engine = ScopedEngine()
        self.profile = self.register("lab-one")

    def register(self, scope, provider="litellm"):
        cls = ModelProfile if provider == "litellm" else BifrostModelProfile
        profile = cls.initialize(self.root/scope, scope)
        profile.stage_sealed(json.dumps(config(provider) | {"scope_id":scope}).encode())
        profile.approve(scope, GEN)
        self.registry.register(self.engine, profile._root, scope, GEN, provider=provider)
        return profile

    def init(self):
        return OperationJournal.initialize(self.registry.path)

    def draft(self, j, scope="lab-one", revision=0, action="apply"):
        return j.record_draft(scope, action=action, desired_revision=1, expected_revision=revision)

    def sql(self, j, statement, params=()):
        with closing(sqlite3.connect(j.path)) as db, db:
            db.execute(statement, params)

    def test_explicit_initialization_read_only_reopen(self):
        j = OperationJournal(self.registry.path)
        with self.assertRaises(JournalDenied):
            j.history("lab-one")
        self.assertFalse(j.root.exists())
        with patch("socket.socket", side_effect=AssertionError("network")), \
                patch("subprocess.Popen", side_effect=AssertionError("process")):
            j = self.init()
            self.assertEqual(j.history("lab-one").summary(), {
                "schema_version":1, "state_kind":"model_operation_journal", "journal_revision":0,
                "events":[], "applied_revision":None, "execution":"blocked",
                "runtime_qualification":"not_assessed"})
            before = {p:p.read_bytes() for p in j.root.iterdir()}
            with self.assertRaises(JournalDenied):
                self.init()
            self.assertEqual(before, {p:p.read_bytes() for p in j.root.iterdir()})
            self.assertEqual(OperationJournal(self.registry.path).history("lab-one").revision, 0)

    def test_draft_abandon_new_id_reopen_and_no_h04_effect(self):
        j = self.init()
        files = [p for p in self.root.rglob("*") if p.is_file() and not p.is_relative_to(j.root)]
        before = {p:p.read_bytes() for p in files}
        calls = list(self.engine.calls)
        with patch("socket.socket", side_effect=AssertionError("network")), \
                patch("subprocess.Popen", side_effect=AssertionError("process")):
            first = self.draft(j)
            self.assertEqual(first.phase, "draft_not_reviewed")
            self.assertEqual(first.summary()["execution"], "blocked")
            reopened = OperationJournal(self.registry.path)
            stopped = reopened.abandon("lab-one", operation_id=first.operation_id, expected_revision=1)
            self.assertEqual(stopped.phase, "abandoned")
            second = self.draft(reopened, revision=2, action="restart")
            self.assertNotEqual(first.operation_id, second.operation_id)
        h = j.history("lab-one")
        self.assertEqual(h.events, (first, stopped, second))
        self.assertEqual(h.revision, 3)
        self.assertEqual(before, {p:p.read_bytes() for p in files})
        self.assertEqual(calls, self.engine.calls)
        self.assertIsNone(h.summary()["applied_revision"])
        output = json.dumps(h.summary())+repr(first)+repr(h)
        for secret in ("lab-one", str(self.root), GEN, first.authority_binding,
                       (self.profile._path("lab-one",GEN)/"gateway/gateway.key").read_text()):
            self.assertNotIn(secret, output)

    def test_scoped_history_cas_and_foreign_operation(self):
        self.register("lab-two", "bifrost")
        j = self.init()
        first = self.draft(j)
        second = self.draft(j, "lab-two")
        self.assertEqual(second.summary()["gateway"], "bifrost")
        self.assertEqual(j.history("lab-two").revision, 1)
        self.assertNotIn(first.operation_id, json.dumps(j.history("lab-two").summary()))
        with self.assertRaisesRegex(JournalDenied, "^operation_not_pending$"):
            j.abandon("lab-two", operation_id=first.operation_id, expected_revision=1)
        with self.assertRaises(JournalDenied):
            j.history("unregistered")
        j.abandon("lab-one", operation_id=first.operation_id, expected_revision=1)
        self.assertEqual(j.history("lab-two").events, (second,))

    def test_expected_revision_pending_and_replay_denial(self):
        j = self.init()
        event = self.draft(j)
        for revision, reason in ((0,"journal_revision_conflict"),(1,"operation_pending")):
            with self.assertRaisesRegex(JournalDenied, "^"+reason+"$"):
                self.draft(j, revision=revision)
        j.abandon("lab-one", operation_id=event.operation_id, expected_revision=1)
        for revision, reason in ((1,"journal_revision_conflict"),(2,"operation_not_pending")):
            with self.assertRaisesRegex(JournalDenied, "^"+reason+"$"):
                j.abandon("lab-one", operation_id=event.operation_id, expected_revision=revision)
        self.assertEqual(j.history("lab-one").revision, 2)

    def test_concurrent_two_drafts_and_abandon_one_winner(self):
        j = self.init()
        def attempt():
            try:
                return self.draft(OperationJournal(self.registry.path))
            except JournalDenied:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _:attempt(), range(2)))
        self.assertEqual(sum(x is not None for x in results), 1)
        pending = j.history("lab-one").events[0]
        def abandon():
            try:
                return OperationJournal(self.registry.path).abandon(
                    "lab-one", operation_id=pending.operation_id, expected_revision=1)
            except JournalDenied:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _:abandon(), range(2)))
        self.assertEqual(sum(x is not None for x in results), 1)
        self.assertEqual(j.history("lab-one").revision, 2)

    def test_registry_busy_and_journal_sqlite_busy(self):
        j = self.init()
        with self.registry.locked():
            with self.assertRaises(JournalDenied):
                self.draft(j)
        with closing(sqlite3.connect(j.path)) as db:
            db.execute("BEGIN IMMEDIATE")
            with self.assertRaises(JournalDenied):
                self.draft(j)
            db.rollback()
        self.assertEqual(j.history("lab-one").revision, 0)

    def test_replaced_registry_db_and_lock_deny(self):
        j = self.init()
        for path in (self.registry.db, self.registry.path/"lock"):
            replacement = self.root/"replacement"
            shutil.copy2(path, replacement)
            original = path.with_name(path.name+".original")
            path.rename(original)
            replacement.rename(path)
            with self.assertRaises(JournalDenied):
                j.history("lab-one")
            path.unlink()
            original.rename(path)
            self.assertEqual(j.history("lab-one").revision, 0)

    def test_replaced_journal_db_and_copied_root_deny(self):
        j = self.init()
        replacement = self.root/"replacement"
        shutil.copy2(j.path, replacement)
        original = j.path.with_name("old.sqlite")
        j.path.rename(original)
        replacement.rename(j.path)
        with self.assertRaises(JournalDenied):
            j.history("lab-one")
        j.path.unlink()
        original.rename(j.path)
        copied = self.root/"copied"
        shutil.copytree(self.registry.path, copied)
        with self.assertRaises(JournalDenied):
            OperationJournal(copied).history("lab-one")
        self.assertEqual(j.history("lab-one").revision, 0)

    def test_unsafe_mode_hardlink_and_wal_denial(self):
        j = self.init()
        j.marker.chmod(0o644)
        with self.assertRaises(JournalDenied):
            j.history("lab-one")
        j.marker.chmod(0o600)
        link = self.root/"linked"
        os.link(j.path, link)
        with self.assertRaises(JournalDenied):
            j.history("lab-one")
        link.unlink()
        wal = j.path.with_name(j.path.name+"-wal")
        wal.touch(mode=0o600)
        with self.assertRaises(JournalDenied):
            j.history("lab-one")
        wal.unlink()
        self.assertEqual(j.history("lab-one").revision, 0)

    def test_partial_initialization_never_adopted(self):
        original = journal._write
        with patch("tools.model_operation_journal._write", wraps=original) as write:
            def interrupt(path, raw):
                if path.name == "journal.json":
                    raise OSError("interrupted")
                original(path, raw)
            write.side_effect = interrupt
            with self.assertRaises(JournalDenied):
                self.init()
        j = OperationJournal(self.registry.path)
        self.assertTrue(j.path.exists())
        with self.assertRaises(JournalDenied):
            j.history("lab-one")
        with self.assertRaises(JournalDenied):
            self.init()

    def test_schema_and_event_corruption_denied(self):
        j = self.init()
        self.draft(j)
        self.sql(j, "CREATE TABLE unexpected(x)")
        with self.assertRaises(JournalDenied):
            j.history("lab-one")
        self.sql(j, "DROP TABLE unexpected")
        self.assertEqual(j.history("lab-one").revision, 1)
        self.sql(j, "UPDATE operation_events SET phase='confirmed'")
        with self.assertRaises(JournalDenied):
            j.history("lab-one")

    def test_missing_event_and_conflicting_abandonment_denial(self):
        j = self.init()
        e = self.draft(j)
        j.abandon("lab-one", operation_id=e.operation_id, expected_revision=1)
        self.sql(j, "UPDATE operation_events SET desired_revision=2 WHERE seq=2")
        with self.assertRaises(JournalDenied):
            j.history("lab-one")
        self.sql(j, "UPDATE operation_events SET desired_revision=1 WHERE seq=2")
        self.sql(j, "DELETE FROM operation_events WHERE seq=1")
        with self.assertRaises(JournalDenied):
            j.history("lab-one")

    def test_history_cap_preserves_room_for_abandon(self):
        self.register("lab-two")
        j = self.init()
        with patch("tools.model_operation_journal.MAX_EVENTS", 3):
            e = self.draft(j)
            with self.assertRaisesRegex(JournalDenied, "^operation_history_limit$"):
                self.draft(j, "lab-two")
            j.abandon("lab-one", operation_id=e.operation_id, expected_revision=1)
            with self.assertRaisesRegex(JournalDenied, "^operation_history_limit$"):
                self.draft(j, revision=2)
            self.assertEqual(j.history("lab-one").revision, 2)

    def test_operation_id_collision_retains_history(self):
        j = self.init()
        e = self.draft(j)
        j.abandon("lab-one", operation_id=e.operation_id, expected_revision=1)
        with patch("tools.model_operation_journal.secrets.token_hex", return_value=e.operation_id):
            with self.assertRaises(JournalDenied):
                self.draft(j, revision=2)
        self.assertEqual(j.history("lab-one").revision, 2)

    def test_same_scope_authority_substitution_deny(self):
        j = self.init()
        self.draft(j)
        with self.registry.locked() as db, db:
            db.execute("UPDATE deployments SET binding=? WHERE scope='lab-one'", ("f"*32,))
        with self.assertRaises(JournalDenied):
            j.history("lab-one")

    def test_cli_init_history_and_abandon_only(self):
        args = ["--registry", str(self.registry.path)]
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(main(args+["init"]), 0)
        self.assertEqual(json.loads(out.getvalue()), {"status":"initialized","execution":"blocked"})
        j = OperationJournal(self.registry.path)
        e = self.draft(j)
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(main(args+["history","lab-one"]), 0)
        self.assertEqual(json.loads(out.getvalue()), j.history("lab-one").summary())
        self.assertNotIn(str(self.root), out.getvalue())
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(main(args+["abandon","lab-one",e.operation_id,"--expected-revision","1"]), 0)
        self.assertEqual(json.loads(out.getvalue())["phase"], "abandoned")

    def test_overlapping_registry_root_denied_before_init(self):
        with self.registry.locked() as db, db:
            db.execute("UPDATE deployments SET root=? WHERE scope='lab-one'", (str(self.root),))
        with self.assertRaises(JournalDenied):
            self.init()
        self.assertFalse(OperationJournal(self.registry.path).root.exists())

    def test_linked_journal_directory_refused(self):
        j = self.init()
        original = self.registry.path/"previous-journal"
        j.root.rename(original)
        j.root.symlink_to(original, target_is_directory=True)
        with self.assertRaises(JournalDenied):
            j.history("lab-one")

    def test_failed_append_transaction_retains_prior_history(self):
        j = self.init()
        e = self.draft(j)
        original = j._append
        def interrupted(db, event):
            original(db, event)
            raise sqlite3.OperationalError("interruption")
        with patch.object(j, "_append", side_effect=interrupted):
            with self.assertRaises(JournalDenied):
                j.abandon("lab-one", operation_id=e.operation_id, expected_revision=1)
        self.assertEqual(j.history("lab-one").events, (e,))
        self.assertEqual(j.abandon("lab-one", operation_id=e.operation_id,
                                   expected_revision=1).phase, "abandoned")
