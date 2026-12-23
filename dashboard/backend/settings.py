"""Versioned local application settings."""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from dashboard.backend.local_requests import ORIGINS, is_local_json_action
from dashboard.backend.results import linked
from tools.validate_manifest import ROOT

MAX_SAFE_INTEGER = (2**53) - 1
Revision = Annotated[int, Field(strict=True, ge=0, le=MAX_SAFE_INTEGER)]
Limit = Annotated[int, Field(strict=True, ge=1, le=MAX_SAFE_INTEGER)]
NO_STORE = {"Cache-Control": "no-store"}
# Only a settings PUT may wait briefly for another SQLite transaction.
# Retention, pinning and read paths remain fail-fast; do not retry a write.
SETTINGS_UPDATE_BUSY_SECONDS = 1.0
router = APIRouter(prefix="/api/v1/settings", tags=["settings"])


class RetentionPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    enabled: StrictBool
    max_saved_runs: Limit | None
    max_age_days: Limit | None
    preserve_failed_runs: StrictBool
    preserve_pinned_runs: StrictBool


class SettingsSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1]
    revision: Revision
    evidence_retention: RetentionPolicy


class UpdateSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: Revision
    evidence_retention: RetentionPolicy


DEFAULTS = SettingsSnapshot(
    schema_version=1,
    revision=0,
    evidence_retention=RetentionPolicy(
        enabled=False, max_saved_runs=500, max_age_days=None,
        preserve_failed_runs=True, preserve_pinned_runs=True,
    ),
)


class SettingsConflict(Exception):
    def __init__(self, current: SettingsSnapshot):
        self.current = current


class SettingsStore:
    def __init__(self, directory: Path):
        self.directory = directory.absolute()
        self.path = self.directory / "settings.sqlite3"

    def _check_paths(self):
        files = [self.directory, self.path]
        files.extend(self.path.with_name(self.path.name + suffix)
                     for suffix in ("-journal", "-wal", "-shm"))
        if any(linked(path) for path in files):
            raise ValueError("Linked settings storage")
        if (self.directory.exists() and not self.directory.is_dir()) or (
            self.path.exists() and not self.path.is_file()
        ):
            raise ValueError("Invalid settings storage")

    def _connect(self, mode: str, *, busy_timeout: float = 0):
        return sqlite3.connect(f"{self.path.as_uri()}?mode={mode}", uri=True, timeout=busy_timeout)

    @staticmethod
    def _read(connection: sqlite3.Connection) -> tuple[SettingsSnapshot, bool]:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version == 0 and connection.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone() is None:
            return DEFAULTS, False
        if version != 1:
            raise ValueError("Unsupported settings version")
        rows = connection.execute("SELECT id, snapshot FROM application_settings LIMIT 2").fetchall()
        if len(rows) != 1 or rows[0][0] != 1:
            raise ValueError("Settings snapshot missing or ambiguous")
        return SettingsSnapshot.model_validate_json(rows[0][1]), True

    @contextmanager
    def database(self, *, write: bool = False, busy_timeout: float = 0):
        self._check_paths()
        if not write and not self.path.exists():
            yield None
            return
        if write:
            self.directory.mkdir(parents=True, exist_ok=True)
        with closing(self._connect("rwc" if write else "ro", busy_timeout=busy_timeout)) as connection, connection:
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection

    @staticmethod
    def save_snapshot(connection, snapshot, initialized):
        if not initialized:
            connection.execute("""
                CREATE TABLE application_settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    snapshot TEXT NOT NULL
                )
            """)
            connection.execute("PRAGMA user_version = 1")
        connection.execute("""
            INSERT INTO application_settings (id, snapshot) VALUES (1, ?)
            ON CONFLICT (id) DO UPDATE SET snapshot = excluded.snapshot
        """, (snapshot.model_dump_json(),))

    def snapshot(self, connection, *, initialize: bool = False) -> SettingsSnapshot:
        if connection is None:
            return DEFAULTS
        current, initialized = self._read(connection)
        if initialize and not initialized:
            self.save_snapshot(connection, current, initialized)
        return current

    def read(self) -> SettingsSnapshot:
        with self.database() as connection:
            return self.snapshot(connection)

    def update(self, request: UpdateSettings) -> SettingsSnapshot:
        with self.database(write=True, busy_timeout=SETTINGS_UPDATE_BUSY_SECONDS) as connection:
            current, initialized = self._read(connection)
            if current.revision != request.expected_revision:
                raise SettingsConflict(current)
            if current.evidence_retention == request.evidence_retention:
                return current
            next_snapshot = SettingsSnapshot(
                schema_version=1,
                revision=current.revision + 1,
                evidence_retention=request.evidence_retention,
            )
            self.save_snapshot(connection, next_snapshot, initialized)
        return next_snapshot


store = SettingsStore(ROOT / "data")


def require_local_read(request: Request):
    origin = request.headers.get("origin")
    if origin is not None and origin not in ORIGINS:
        raise HTTPException(403, "Origin rejected", headers=NO_STORE)


def require_local_update(request: Request):
    if not is_local_json_action(request, "configure-settings"):
        raise HTTPException(403, "Settings update rejected", headers=NO_STORE)


def storage_error(error: Exception) -> HTTPException:
    code = getattr(error, "sqlite_errorcode", 0) or 0
    if isinstance(error, sqlite3.OperationalError) and (
        (code & 0xff) in (5, 6) or str(error) in {"database is locked", "database table is locked"}
    ):
        return HTTPException(409, "Application settings are busy", headers=NO_STORE)
    return HTTPException(503, "Application settings unavailable", headers=NO_STORE)


@router.get("", response_model=SettingsSnapshot, dependencies=[Depends(require_local_read)])
def get_settings(response: Response):
    response.headers.update(NO_STORE)
    try:
        return store.read()
    except (OSError, sqlite3.Error, ValueError) as error:
        raise storage_error(error) from None


@router.put("", response_model=SettingsSnapshot, dependencies=[Depends(require_local_update)])
def update_settings(body: UpdateSettings, response: Response):
    response.headers.update(NO_STORE)
    try:
        return store.update(body)
    except SettingsConflict as error:
        raise HTTPException(409, detail={
            "reason": "Application settings revision changed",
            "settings": error.current.model_dump(),
        }, headers=NO_STORE) from None
    except (OSError, sqlite3.Error, ValueError) as error:
        raise storage_error(error) from None
