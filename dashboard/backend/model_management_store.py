"""H05a2: host-only POSIX owner store for desired model selection.

This is not a dashboard API, runtime registry, approval store or deployment
authority. Root and expected scope must come from the trusted local caller.
No Windows ACL claim, automatic provisioning/reset, or H04 mutation.
"""
from contextlib import closing, contextmanager
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time

from dashboard.backend.model_approval import ApprovalError, _file
from dashboard.backend.model_management_contract import (
    DesiredSelection, SelectionError, offline_selection, parse_edit, selection_summary,
)
from dashboard.backend.model_profile import ProfileError, _directory, _mkdir, _read, _walk, _write

# Bound the amount of audit history revalidated on every operation. No pruning
# or rollover: exhaustion is an explicit management limitation.
MAX_EDITS = 4096
MAX_DB_BYTES = 8 * 1024 * 1024
_BINDING = re.compile(r"[0-9a-f]{32}", re.ASCII)
_META_SQL = """CREATE TABLE owner_state (
    id INTEGER PRIMARY KEY CHECK(id=1),
    scope TEXT NOT NULL, binding TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK(revision>=0))"""
_AUDIT_SQL = """CREATE TABLE selection_audit (
    revision INTEGER PRIMARY KEY CHECK(revision>=0),
    gateway TEXT NOT NULL, upstream TEXT,
    opt_in INTEGER NOT NULL CHECK(opt_in IN (0,1)),
    recorded_ns INTEGER NOT NULL CHECK(recorded_ns>0))"""


class ManagementStoreError(ValueError):
    """Fixed diagnostic; never reflects paths, scope or raw database content."""


@dataclass(frozen=True, repr=False)
class SelectionSnapshot:
    revision: int
    desired: DesiredSelection
    recorded_ns: int

    def summary(self):
        # No root binding, owner identifiers or private audit timestamps.
        return selection_summary(self.desired) | {"revision": self.revision}


def _deny():
    raise ManagementStoreError("selection_storage_unavailable")


def _owner():
    if os.name != "posix":
        raise ManagementStoreError("private_posix_required")
    if os.getuid() != os.geteuid():
        raise ManagementStoreError("owner_identity_denied")
    return os.getuid()


def _marker(root, scope, binding):
    info = root.lstat()
    return json.dumps({
        "schema_version": 1, "scope": scope, "binding": binding,
        "owner_uid": _owner(), "device": info.st_dev, "inode": info.st_ino,
    }, sort_keys=True, separators=(",", ":")).encode("ascii")


class OwnerSelectionStore:
    """One explicitly provisioned private root for one independently known scope.

    OS ownership is the host authorization boundary; a browser/agent cannot
    supply the root or expected scope. The owner can rewrite their own files;
    this store is not a signed audit ledger or a defense against that owner.
    """

    def __init__(self, root: Path, *, expected_scope: str):
        self._default = offline_selection(expected_scope)
        self._root = Path(root).absolute()
        self._path = self._root / "desired.sqlite"
        self._marker_path = self._root / "owner.json"

    @classmethod
    def initialize(cls, root: Path, *, expected_scope: str):
        _owner()
        store = cls(root, expected_scope=expected_scope)
        try:
            _walk(store._root.parent)
            _mkdir(store._root)  # exclusive; never adopt/repair existing state
            binding = secrets.token_hex(16)
            _write(store._path, b"")
            with closing(sqlite3.connect(store._path, timeout=0.5)) as db, db:
                db.execute("PRAGMA synchronous=FULL")
                db.execute("BEGIN IMMEDIATE")
                db.execute(_META_SQL)
                db.execute(_AUDIT_SQL)
                db.execute("PRAGMA user_version=1")
                db.execute("INSERT INTO owner_state VALUES(1,?,?,0)", (expected_scope, binding))
                db.execute("INSERT INTO selection_audit VALUES(0,'none',NULL,0,?)", (time.time_ns(),))
            # Existence of the marker is the completion boundary. A partial
            # initialization remains unavailable, never auto-initialized.
            _write(store._marker_path, _marker(store._root, expected_scope, binding))
            store.read()
        except (OSError, sqlite3.Error, ApprovalError, ProfileError):
            _deny()
        return store

    def _check_paths(self):
        _owner()
        _directory(self._root)
        _file(self._path)
        for suffix in ("-journal", "-wal", "-shm"):
            _file(self._path.with_name(self._path.name + suffix), missing=True)
        # This store uses the rollback journal only. External WAL state is not
        # adopted; an interrupted rollback journal is handled by SQLite.
        for suffix in ("-wal", "-shm"):
            if self._path.with_name(self._path.name + suffix).exists():
                _deny()
        if self._path.stat().st_size > MAX_DB_BYTES:
            _deny()
        raw = _read(self._marker_path, 512)
        try:
            value = json.loads(raw)
            binding = value["binding"]
            if (type(binding) is not str or not _BINDING.fullmatch(binding)
                    or raw != _marker(self._root, self._default.scope_id, binding)):
                _deny()
        except (KeyError, TypeError, ValueError, RecursionError):
            _deny()
        return binding

    @contextmanager
    def _transaction(self, *, write=False):
        try:
            binding = self._check_paths()
            mode = "rw" if write else "ro"
            with closing(sqlite3.connect(self._path.as_uri() + "?mode=" + mode,
                                         uri=True, timeout=0.5)) as db, db:
                db.execute("PRAGMA trusted_schema=OFF")
                if db.execute("PRAGMA journal_mode").fetchone() != ("delete",):
                    _deny()
                if write:
                    db.execute("PRAGMA synchronous=FULL")
                    db.execute("BEGIN IMMEDIATE")
                else:
                    db.execute("PRAGMA query_only=ON")
                    db.execute("BEGIN")
                # No unexpected schema objects or triggers; fail closed on
                # unsupported versions rather than migrating automatically.
                schema = db.execute("SELECT type,name,sql FROM sqlite_schema "
                                    "ORDER BY name").fetchall()
                if (db.execute("PRAGMA user_version").fetchone() != (1,)
                        or schema != [("table", "owner_state", _META_SQL),
                                      ("table", "selection_audit", _AUDIT_SQL)]):
                    _deny()
                yield db, self._history(db, binding)
        except (OSError, sqlite3.Error, ApprovalError, ProfileError, SelectionError):
            _deny()

    def _history(self, db, binding):
        rows = db.execute("SELECT id,scope,binding,revision FROM owner_state LIMIT 2").fetchall()
        if (len(rows) != 1 or rows[0][:3] != (1, self._default.scope_id, binding)
                or type(rows[0][3]) is not int or not 0 <= rows[0][3] <= MAX_EDITS):
            _deny()
        revision = rows[0][3]
        audit = db.execute("SELECT revision,gateway,upstream,opt_in,recorded_ns FROM selection_audit "
                           "ORDER BY revision LIMIT ?", (MAX_EDITS + 2,)).fetchall()
        if len(audit) != revision + 1:
            _deny()
        history = []
        for index, (number, gateway, upstream, consent, stamp) in enumerate(audit):
            if (type(number) is not int or number != index or type(consent) is not int
                    or consent not in (0, 1) or type(stamp) is not int or stamp <= 0):
                _deny()
            desired = DesiredSelection(self._default.scope_id, gateway, upstream, bool(consent))
            if (index == 0 and desired != self._default
                    or index > 0 and desired == history[-1].desired):
                _deny()
            history.append(SelectionSnapshot(number, desired, stamp))
        return tuple(history)

    def read(self):
        """Read an initialized scope; never creates/repairs storage."""
        with self._transaction() as (_, history):
            return history[-1]

    def history(self):
        """Private owner audit, ordered by revision (wall clock is informational)."""
        with self._transaction() as (_, history):
            return history

    def edit(self, document: bytes):
        """Authorize against provisioned scope then CAS; no deployment effect."""
        _owner()
        edit = parse_edit(document, expected_scope=self._default.scope_id)
        with self._transaction(write=True) as (db, history):
            current = history[-1]
            if current.revision != edit.expected_revision:
                raise ManagementStoreError("revision_conflict")
            if current.desired == edit.desired:
                return current  # matching no-op, no revision or audit increment
            if current.revision >= MAX_EDITS:
                raise ManagementStoreError("selection_history_limit")
            updated = SelectionSnapshot(current.revision + 1, edit.desired, time.time_ns())
            db.execute("INSERT INTO selection_audit VALUES(?,?,?,?,?)", (
                updated.revision, updated.desired.gateway, updated.desired.upstream,
                int(updated.desired.opt_in), updated.recorded_ns))
            if db.execute("UPDATE owner_state SET revision=? WHERE id=1 AND revision=?",
                          (updated.revision, current.revision)).rowcount != 1:
                _deny()
            return updated
