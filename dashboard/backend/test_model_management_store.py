"""H05a2 owner authorization and durable CAS, with actual SQLite effects."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import patch

from dashboard.backend.model_management_contract import SelectionError
from dashboard.backend.model_management_store import (
    ManagementStoreError, OwnerSelectionStore, MAX_EDITS,
)


def edit(scope="alpha", revision=0, gateway="litellm"):
    return json.dumps({
        "schema_version": 1, "scope_id": scope, "expected_revision": revision,
        "gateway": gateway, "upstream": None if gateway == "none" else "synthetic",
        "opt_in": gateway != "none",
    }).encode()


class PlatformBoundaryTests(unittest.TestCase):
    def test_unsupported_platform_fails_without_creating_store(self):
        with TemporaryDirectory() as directory:
            root = Path(directory) / "intent"
            store = OwnerSelectionStore(root, expected_scope="alpha")
            with patch("dashboard.backend.model_management_store.os.name", "nt"):
                for operation in (store.read, store.history, lambda: store.edit(edit()),
                                  lambda: OwnerSelectionStore.initialize(root, expected_scope="alpha")):
                    with self.assertRaisesRegex(ManagementStoreError, "^private_posix_required$"):
                        operation()
            self.assertFalse(root.exists())


@unittest.skipUnless(os.name == "posix", "private POSIX owner storage; Windows ACL unqualified")
class OwnerSelectionStoreTests(unittest.TestCase):
    def setUp(self):
        self.parent = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.parent / "intent"
        self.store = OwnerSelectionStore.initialize(self.root, expected_scope="alpha")
        self.db = self.root / "desired.sqlite"
        self.marker = self.root / "owner.json"

    def assert_unavailable(self, store=None):
        store = store or self.store
        for operation in (store.read, store.history, lambda: store.edit(edit())):
            with self.assertRaisesRegex(ManagementStoreError, "^selection_storage_unavailable$"):
                operation()

    def test_default_is_read_only_and_private(self):
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        snap = self.store.read()
        self.assertEqual(snap.summary(), {
            "schema_version": 1, "gateway": "none", "upstream": None, "opt_in": False,
            "state_kind": "desired_only", "runtime_qualification": "not_assessed", "revision": 0,
        })
        self.assertEqual(self.store.history(), (snap,))
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})
        for path in (self.root, *self.root.iterdir()):
            self.assertEqual(path.stat().st_mode & 0o077, 0)
        self.assertNotIn("alpha", repr(snap))

    def test_cas_no_op_switch_disable_reopen_and_audit(self):
        first = self.store.edit(edit())
        self.assertEqual(first.revision, 1)
        reopened = OwnerSelectionStore(self.root, expected_scope="alpha")
        self.assertEqual(reopened.read(), first)
        before = self.db.read_bytes()
        self.assertEqual(reopened.edit(edit(revision=1)), first)
        self.assertEqual(self.db.read_bytes(), before)
        with self.assertRaisesRegex(ManagementStoreError, "^revision_conflict$"):
            reopened.edit(edit())  # stale even if desired value matches
        second = reopened.edit(edit(revision=1, gateway="bifrost"))
        third = reopened.edit(edit(revision=2, gateway="none"))
        self.assertEqual((second.revision, third.revision), (2, 3))
        self.assertEqual([s.desired.gateway for s in self.store.history()],
                         ["none", "litellm", "bifrost", "none"])
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT revision FROM owner_state").fetchall(), [(3,)])
            self.assertEqual(db.execute("SELECT revision,gateway FROM selection_audit "
                                        "ORDER BY revision").fetchall(),
                             [(0, "none"), (1, "litellm"), (2, "bifrost"), (3, "none")])

    def test_explicit_scope_and_neighbor_isolation(self):
        other_root = self.parent / "neighbor"
        other = OwnerSelectionStore.initialize(other_root, expected_scope="beta")
        initial = other.read()
        with self.assertRaisesRegex(SelectionError, "^scope_conflict$"):
            self.store.edit(edit(scope="beta"))
        foreign = OwnerSelectionStore(other_root, expected_scope="alpha")
        self.assert_unavailable(foreign)
        self.store.edit(edit())
        self.assertEqual(other.read(), initial)
        self.assertEqual(len(other.history()), 1)
        self.assertEqual(other.edit(edit(scope="beta", gateway="bifrost")).revision, 1)
        self.assertEqual(self.store.read().desired.gateway, "litellm")

    def test_missing_and_existing_roots_never_reinitialized(self):
        missing = self.parent / "missing"
        self.assert_unavailable(OwnerSelectionStore(missing, expected_scope="alpha"))
        self.assertFalse(missing.exists())
        self.store.edit(edit())
        with self.assertRaises(ManagementStoreError):
            OwnerSelectionStore.initialize(self.root, expected_scope="alpha")
        self.assertEqual(self.store.read().revision, 1)
        self.db.unlink()
        self.assert_unavailable()
        self.assertFalse(self.db.exists())
        with self.assertRaises(ManagementStoreError):
            OwnerSelectionStore.initialize(self.root, expected_scope="alpha")
        self.assertFalse(self.db.exists())

    def test_copied_root_and_foreign_database_denied(self):
        copy = self.parent / "copy"
        shutil.copytree(self.root, copy)
        self.assert_unavailable(OwnerSelectionStore(copy, expected_scope="alpha"))
        other = self.parent / "other"
        OwnerSelectionStore.initialize(other, expected_scope="alpha")
        self.db.unlink()
        shutil.copy2(other / "desired.sqlite", self.db)
        self.assert_unavailable()

    def test_links_permissions_and_sidecars_denied(self):
        self.root.chmod(0o755)
        self.assert_unavailable()
        self.root.chmod(0o700)
        self.db.chmod(0o644)
        self.assert_unavailable()
        self.db.chmod(0o600)
        linked = self.parent / "linked"
        os.link(self.db, linked)
        self.assert_unavailable()
        linked.unlink()
        sidecar = self.db.with_name("desired.sqlite-journal")
        sidecar.symlink_to(self.marker)
        self.assert_unavailable()
        sidecar.unlink()
        alias = self.parent / "alias"
        alias.symlink_to(self.root, target_is_directory=True)
        self.assert_unavailable(OwnerSelectionStore(alias, expected_scope="alpha"))
        self.assertEqual(self.store.read().revision, 0)

    def test_corrupt_history_and_unknown_schema_fail_closed(self):
        self.store.edit(edit())
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE selection_audit SET gateway='unreviewed' WHERE revision=0")
        self.assert_unavailable()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE selection_audit SET gateway='none' WHERE revision=0")
            db.execute("CREATE TRIGGER unexpected AFTER INSERT ON selection_audit BEGIN SELECT 1; END")
        self.assert_unavailable()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("DROP TRIGGER unexpected")
            db.execute("DELETE FROM selection_audit WHERE revision=1")
        self.assert_unavailable()

    def test_locked_writer_and_concurrent_cas(self):
        with closing(sqlite3.connect(self.db)) as blocker:
            blocker.execute("BEGIN IMMEDIATE")
            with self.assertRaisesRegex(ManagementStoreError, "^selection_storage_unavailable$"):
                self.store.edit(edit())
            blocker.rollback()
        barrier = Barrier(2)

        def race(gateway):
            owner = OwnerSelectionStore(self.root, expected_scope="alpha")
            barrier.wait(timeout=5)
            try:
                return owner.edit(edit(gateway=gateway)).revision
            except ManagementStoreError as error:
                return str(error)

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(race, ("litellm", "bifrost")))
        self.assertCountEqual(outcomes, [1, "revision_conflict"])
        self.assertEqual(len(self.store.history()), 2)
        self.assertEqual(self.store.read().revision, 1)

    def test_interrupted_transaction_retains_previous_revision(self):
        self.store.edit(edit())
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO selection_audit VALUES(2,'bifrost','synthetic',1,1)")
            db.execute("UPDATE owner_state SET revision=2")
            # On close without commit SQLite rolls back both changes.
        self.assertEqual(self.store.read().revision, 1)
        self.assertEqual(len(self.store.history()), 2)
        self.assertEqual(self.store.edit(edit(revision=1, gateway="bifrost")).revision, 2)

    def test_history_exhaustion_never_prunes(self):
        # Exercise cap using real transactions at a smaller limit.
        with patch("dashboard.backend.model_management_store.MAX_EDITS", 1):
            self.store.edit(edit())
            with self.assertRaisesRegex(ManagementStoreError, "^selection_history_limit$"):
                self.store.edit(edit(revision=1, gateway="bifrost"))
            self.assertEqual(len(self.store.history()), 2)
        self.assertGreater(MAX_EDITS, 1)

    def test_no_runtime_or_network_effects(self):
        with patch("socket.socket", side_effect=AssertionError("network forbidden")), \
                patch("subprocess.Popen", side_effect=AssertionError("process forbidden")):
            self.store.edit(edit())
            self.store.edit(edit(revision=1, gateway="none"))
        self.assertEqual({p.name for p in self.root.iterdir()}, {"owner.json", "desired.sqlite"})
        self.assertEqual(self.store.read().revision, 2)


if __name__ == "__main__":
    unittest.main()
