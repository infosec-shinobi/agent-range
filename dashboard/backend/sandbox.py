"""Host-owned Sandbox configuration and revision acknowledgments."""
import asyncio
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
from threading import Lock
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from dashboard.backend.local_requests import ORIGINS, is_local_json_action
from dashboard.backend.results import linked
from dashboard.backend.sandbox_gateway import Observation, Scenario, compare_policy, exercise
from tools.validate_manifest import ROOT

ENVIRONMENT_ID = "lab-01-sandbox"
MAX_REVISION = (2**53) - 1
Revision = Annotated[int, Field(strict=True, ge=0, le=MAX_REVISION)]
Switch = Literal["on", "off"]
NO_STORE = {"Cache-Control": "no-store"}
router = APIRouter(prefix="/api/v1/sandbox", tags=["sandbox"])


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    opa_dependency_fault: Switch
    policy_comparison: Switch


DEFAULTS = Settings(opa_dependency_fault="off", policy_comparison="off")


class ResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: Revision


class UpdateRequest(ResetRequest):
    settings: Settings


class ExperimentRequest(ResetRequest):
    scenario: Scenario


class Configuration(BaseModel):
    model_config = ConfigDict(frozen=True)
    environment_id: Literal["lab-01-sandbox"] = ENVIRONMENT_ID
    configuration_status: Literal["verified", "recovery_required"] = "verified"
    runtime_status: Literal["fixture_ready", "unavailable"] = "fixture_ready"
    revision: Revision | None
    settings: Settings | None


class ConfigurationConflict(Exception):
    def __init__(self, configuration: Configuration):
        self.configuration = configuration


class ConfigurationStore:
    def __init__(self, data: Path):
        self.directory = data / "sandbox"
        self.path = self.directory / "configuration.sqlite3"
        self.bootstrap = Lock()
        self.cache_guard = Lock()
        self.last_verified: Configuration | None = None

    def _connect(self, mode: str):
        return sqlite3.connect(f"{self.path.as_uri()}?mode={mode}", uri=True, timeout=0)

    def _ensure_storage(self):
        with self.bootstrap:
            storage_paths = [self.directory.parent, self.directory, self.path]
            storage_paths.extend(self.path.with_name(self.path.name + suffix)
                                 for suffix in ("-journal", "-wal", "-shm"))
            if any(linked(path) for path in storage_paths):
                raise ValueError("Linked Sandbox storage")
            self.directory.parent.mkdir(parents=True, exist_ok=True)
            try:
                self.directory.mkdir(mode=0o700)
            except FileExistsError:
                if not self.path.is_file():
                    raise ValueError("Sandbox configuration missing") from None
                return

            # Only the process that created this namespace initializes a database.
            with closing(self._connect("rwc")) as connection, connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute("""
                    CREATE TABLE configuration (
                        environment_id TEXT PRIMARY KEY,
                        schema_version INTEGER NOT NULL,
                        revision INTEGER NOT NULL,
                        opa_dependency_fault TEXT NOT NULL,
                        policy_comparison TEXT NOT NULL
                    )
                """)
                connection.execute("INSERT INTO configuration VALUES (?, 1, 0, ?, ?)",
                                   (ENVIRONMENT_ID, DEFAULTS.opa_dependency_fault,
                                    DEFAULTS.policy_comparison))

    def _read(self, connection) -> Configuration:
        rows = connection.execute("""
            SELECT environment_id, schema_version, revision, opa_dependency_fault, policy_comparison
            FROM configuration LIMIT 2
        """).fetchall()
        if len(rows) != 1 or rows[0][:2] != (ENVIRONMENT_ID, 1):
            raise ValueError("Sandbox ownership or version mismatch")
        _, _, revision, fault, comparison = rows[0]
        return Configuration(revision=revision, settings=Settings(
            opa_dependency_fault=fault, policy_comparison=comparison,
        ))

    def _remember(self, snapshot: Configuration):
        with self.cache_guard:
            if self.last_verified is None or snapshot.revision >= self.last_verified.revision:
                self.last_verified = snapshot

    def recovery(self) -> Configuration:
        with self.cache_guard:
            last = self.last_verified or Configuration(revision=None, settings=None)
            return last.model_copy(update={"configuration_status": "recovery_required", "runtime_status": "unavailable"})

    def configuration(self) -> Configuration:
        self._ensure_storage()
        with closing(self._connect("rw")) as connection, connection:
            snapshot = self._read(connection)
        self._remember(snapshot)
        return snapshot

    @contextmanager
    def locked_revision(self, expected_revision: int):
        self._ensure_storage()
        with closing(self._connect("rw")) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            current = self._read(connection)
            self._remember(current)
            if current.revision != expected_revision:
                raise ConfigurationConflict(current)
            yield connection, current

    def apply(self, expected_revision: int, settings: Settings) -> Configuration:
        with self.locked_revision(expected_revision) as (connection, current):
            if current.settings == settings:
                return current
            revision = expected_revision + 1
            connection.execute("""
                UPDATE configuration
                SET revision = ?, opa_dependency_fault = ?, policy_comparison = ?
                WHERE environment_id = ?
            """, (revision, settings.opa_dependency_fault, settings.policy_comparison, ENVIRONMENT_ID))
            snapshot = self._read(connection)
            if snapshot.revision != revision or snapshot.settings != settings:
                raise ValueError("Sandbox configuration verification failed")
        self._remember(snapshot)
        return snapshot


store = ConfigurationStore(ROOT / "data")


def _storage_error(error: Exception) -> HTTPException:
    code = getattr(error, "sqlite_errorcode", 0) or 0
    # Python 3.10 exposes the fixed SQLite lock diagnostics without error codes.
    if isinstance(error, sqlite3.OperationalError) and (
        (code & 0xff) in (5, 6)  # SQLITE_BUSY, SQLITE_LOCKED
        or str(error) in {"database is locked", "database table is locked"}
    ):
        return HTTPException(409, detail="Sandbox configuration busy", headers=NO_STORE)
    return HTTPException(
        503,
        detail={"reason": "Sandbox configuration needs recovery",
                "configuration": store.recovery().model_dump()},
        headers=NO_STORE,
    )


@router.get("/config", response_model=Configuration)
def get_configuration(request: Request, response: Response):
    origin = request.headers.get("origin")
    if origin is not None and origin not in ORIGINS:
        raise HTTPException(403, "Origin rejected", headers=NO_STORE)
    response.headers.update(NO_STORE)
    try:
        return store.configuration()
    except (OSError, sqlite3.Error, ValueError) as error:
        raise _storage_error(error) from None


def _require_local_action(request: Request):
    action = "configure-sandbox" if request.method == "PUT" else "reset-sandbox"
    if not is_local_json_action(request, action):
        raise HTTPException(403, "Sandbox configuration request rejected", headers=NO_STORE)


def _conflict_error(error: ConfigurationConflict) -> HTTPException:
    return HTTPException(
        409,
        detail={"reason": "Sandbox configuration revision changed",
                "configuration": error.configuration.model_dump()},
        headers=NO_STORE,
    )


def _apply(response: Response, revision: int, settings: Settings):
    response.headers.update(NO_STORE)
    try:
        return store.apply(revision, settings)
    except ConfigurationConflict as error:
        raise _conflict_error(error) from None
    except (OSError, sqlite3.Error, ValueError) as error:
        raise _storage_error(error) from None


@router.put("/config", response_model=Configuration, dependencies=[Depends(_require_local_action)])
def update_configuration(body: UpdateRequest, response: Response):
    return _apply(response, body.expected_revision, body.settings)


@router.post("/config/reset", response_model=Configuration, dependencies=[Depends(_require_local_action)])
def reset_configuration(body: ResetRequest, response: Response):
    return _apply(response, body.expected_revision, DEFAULTS)


def _require_experiment_action(request: Request):
    if not is_local_json_action(request, "run-sandbox"):
        raise HTTPException(403, "Sandbox experiment request rejected", headers=NO_STORE)


@router.post("/experiments", response_model=Observation, dependencies=[Depends(_require_experiment_action)])
async def run_experiment(body: ExperimentRequest, response: Response):
    response.headers.update(NO_STORE)
    try:
        with store.locked_revision(body.expected_revision) as (_, current):
            observed = await asyncio.wait_for(
                exercise(current.environment_id, body.expected_revision, body.scenario,
                         fault=current.settings.opa_dependency_fault == "on"),
                timeout=3,
            )
            comparison = compare_policy(observed, enabled=current.settings.policy_comparison == "on")
            return observed.model_copy(update={"policy_comparison": comparison})
    except ConfigurationConflict as error:
        raise _conflict_error(error) from None
    except asyncio.TimeoutError:
        raise HTTPException(503, "Sandbox experiment did not complete", headers=NO_STORE) from None
    except (OSError, sqlite3.Error, ValueError) as error:
        raise _storage_error(error) from None
