"""Durable Free Lab lifecycle on the local host."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field, model_validator
from starlette.concurrency import run_in_threadpool

from dashboard.backend import free_lab, runs
from dashboard.backend.free_lab_engine import (ENVIRONMENT, IO_ERRORS, OWNER, Engine,
                                               configuration_digest, write_configuration)
from dashboard.backend.local_requests import ORIGINS, is_local_json_action
from dashboard.backend.results import linked
from tools.validate_manifest import ROOT

router = APIRouter(prefix="/api/v1/free-lab", tags=["free-lab"])
HexId = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class Create(free_lab.PlanRequest):
    request_id: HexId
    plan_digest: Hash


class Transition(free_lab.Contract):
    request_id: HexId
    expected_revision: Annotated[int, Field(ge=1, le=2**53 - 1)]


class Environment(free_lab.Contract):
    id: HexId
    project: str
    revision: int = 1
    last_verified_state: Literal["unapplied", "running", "stopped"] = "unapplied"
    generation: HexId | None = None
    plan: free_lab.Preview

    @model_validator(mode="after")
    def verify_project(self):
        if self.project != f"eas-free-{self.id}":
            raise ValueError("Free Lab project identity mismatch")
        return self


class Observation(free_lab.Contract):
    environment: Environment
    observed_state: Literal["absent", "running", "stopped", "partial", "unknown"]
    pending_operation_id: HexId | None = None
    recovery_required: bool = False
    can_reconcile: bool = False


class Store:
    def __init__(self, data: Path):
        self.directory = data / "free-lab"
        self.path = self.directory / "state.sqlite3"

    @contextmanager
    def database(self, *, write=False):
        sqlite_files = [self.path.with_name(self.path.name + suffix)
                        for suffix in ("", "-journal", "-wal", "-shm")]
        if any(linked(path) for path in (self.directory.parent, self.directory, *sqlite_files)):
            raise ValueError("Linked lifecycle storage")
        if not write and not self.path.exists():
            yield None
            return
        if write:
            self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        uri = self.path.absolute().as_uri() + ("?mode=rwc" if write else "?mode=ro")
        with closing(sqlite3.connect(uri, uri=True, timeout=5)) as database, database:
            if write:
                database.executescript("""
                    CREATE TABLE IF NOT EXISTS installation(id TEXT PRIMARY KEY);
                    CREATE TABLE IF NOT EXISTS environments(id TEXT PRIMARY KEY, body TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS reservations(port INTEGER PRIMARY KEY, environment_id TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS operations(
                        id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, environment_id TEXT NOT NULL,
                        action TEXT NOT NULL, created_at TEXT NOT NULL,
                        phase TEXT NOT NULL, result TEXT
                    );
                """)
                database.execute("BEGIN IMMEDIATE")
            yield database

    @staticmethod
    def get(database, environment_id):
        row = None if database is None else database.execute(
            "SELECT body FROM environments WHERE id = ?", (environment_id,)).fetchone()
        if not row:
            raise free_lab.PlanningError("environment_unknown", "Free Lab environment not found.", status=404)
        record = json.loads(row[0])
        if record["environment"]["id"] != environment_id:
            raise ValueError("Free Lab environment identity mismatch")
        return record

    @staticmethod
    def save(database, record):
        database.execute("INSERT INTO environments VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET body=excluded.body",
                         (record["environment"]["id"], json.dumps(record)))

    @staticmethod
    def ports(database):
        return set() if database is None else {row[0] for row in database.execute("SELECT port FROM reservations")}

    def reserved_ports(self):
        with self.database() as database:
            return self.ports(database)

    def replay(self, request_id, fingerprint):
        with self.database() as database:
            row = None if database is None else database.execute(
                "SELECT fingerprint, phase, result FROM operations WHERE id = ?", (request_id,)).fetchone()
        if row is None:
            return None
        if row[0] != fingerprint:
            raise free_lab.PlanningError("request_conflict", "This request ID already identifies another operation.",
                                         status=409)
        if row[1] != "complete":
            raise free_lab.PlanningError("operation_pending", "Review the recorded environment before retrying.",
                                         status=409)
        return Environment.model_validate_json(row[2])

    @staticmethod
    def operation(database, request_id, fingerprint, environment_id, action, environment=None):
        database.execute("INSERT INTO operations VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (request_id, fingerprint, environment_id, action, runs.now(),
                          "complete" if environment else "pending",
                          environment.model_dump_json() if environment else None))


store = Store(ROOT / "data")


@dataclass
class OperationLease:
    retain: bool = False


@contextmanager
def operation_marker(request_id, action, environment_id):
    manager = runs.manager
    payload = {"operation": "free-lab", "request_id": request_id,
               "action": action, "environment_id": environment_id}
    with manager.guard:
        latest = manager.latest
        if linked(manager.directory):
            raise ValueError("Linked operation state")
        if latest and (latest.status == "running" or latest.recovery_required):
            raise runs.Busy
        manager._claim_marker(payload)
    lease = OperationLease()
    try:
        yield lease
    finally:
        with manager.guard:
            if not lease.retain:
                check_marker(manager.marker, payload)
                manager.marker.unlink()


def check_marker(path, expected):
    if linked(path) or not path.is_file():
        raise ValueError("Operation marker changed")
    with path.open("rb") as file:
        current = json.loads(file.read(4097))
    if current != expected:
        raise ValueError("Operation marker changed")


def create(selection: Create) -> Environment:
    normalized = selection.model_copy(update={
        "service_ids": sorted(selection.service_ids),
        "publish_endpoint_ids": sorted(selection.publish_endpoint_ids),
    })
    fingerprint = "create:" + free_lab.digest(normalized)
    replay = store.replay(selection.request_id, fingerprint)
    if replay:
        return replay
    environment_id = uuid4().hex
    with operation_marker(selection.request_id, "create", environment_id):
        replay = store.replay(selection.request_id, fingerprint)
        if replay:
            return replay
        catalog = free_lab.read_catalog()
        with store.database(write=True) as database:
            plan = free_lab.resolve_plan(catalog, selection, available=free_lab.port_available,
                                         reserved_ports=store.ports(database))
            if plan.plan_digest != selection.plan_digest:
                raise free_lab.PlanningError("preview_changed", "Refresh the preview and review the current plan.",
                                             status=409)
            database.execute("INSERT INTO installation SELECT ? WHERE NOT EXISTS (SELECT 1 FROM installation)",
                             (uuid4().hex,))
            owner = database.execute("SELECT id FROM installation").fetchone()[0]
            environment = Environment(id=environment_id, project=f"eas-free-{environment_id}", plan=plan)
            store.save(database, {"environment": environment.model_dump(mode="json"), "owner": owner})
            database.executemany("INSERT INTO reservations VALUES (?, ?)",
                                 ((binding.host_port, environment_id) for binding in plan.bindings))
            store.operation(database, selection.request_id, fingerprint, environment_id, "create", environment)
    return environment


def _checked_engine(record):
    engine = Engine()
    expected = record.get("engine")
    if expected is not None and expected != vars(engine.identity):
        raise free_lab.PlanningError("engine_changed", "Reconnect the original local Docker Engine.", status=409)
    return engine


def transition(environment_id, action, command: Transition) -> Environment:
    fingerprint = f"{action}:{environment_id}:" + free_lab.digest(command)
    replay = store.replay(command.request_id, fingerprint)
    if replay:
        return replay
    with operation_marker(command.request_id, action, environment_id) as lease:
        replay = store.replay(command.request_id, fingerprint)
        if replay:
            return replay
        with store.database() as database:
            record = store.get(database, environment_id)
        environment = Environment.model_validate(record["environment"])
        if environment.revision != command.expected_revision:
            raise free_lab.PlanningError("revision_changed", "Review the current environment revision.", status=409)
        if (action == "apply") != (environment.generation is None):
            raise free_lab.PlanningError("invalid_transition", "This operation does not match the applied plan.",
                                         status=409)
        if action == "apply" and free_lab.digest(free_lab.read_catalog()) != environment.plan.catalog_digest:
            raise free_lab.PlanningError("catalog_changed", "Review a plan from the current catalog.", status=409)

        engine = _checked_engine(record)
        labels = {OWNER: record["owner"], ENVIRONMENT: environment.id}
        observed = engine.inventory(environment.project, labels, environment.plan)
        required = {"apply": "absent", "stop": "running", "resume": "stopped"}
        if observed.state != required[action] or observed.resources != record.get("resources", {}):
            raise free_lab.PlanningError("inventory_conflict", "Review the current Docker resources and ownership.",
                                         status=409)
        if action in ("apply", "resume"):
            engine.check_publication(environment.plan)
            for binding in environment.plan.bindings:
                if not free_lab.port_available(binding.host_port):
                    raise free_lab.PlanningError("port_conflict", "An approved Free Lab port is occupied.",
                                                 subject=binding.endpoint_id, status=409)

        directory = store.directory / environment_id
        if action == "apply":
            record.update(engine=vars(engine.identity),
                          config_digest=write_configuration(directory, environment.plan, labels))
        engine.compose(environment.project, directory, "check", record["config_digest"])
        with store.database(write=True) as database:
            store.save(database, record)
            store.operation(database, command.request_id, fingerprint, environment_id, action)
        lease.retain = True
        try:
            engine.compose(environment.project, directory, action, record["config_digest"])
        except IO_ERRORS:
            record_failure(command.request_id, "recovery_required")
            raise
        try:
            arrived = engine.inventory(environment.project, labels, environment.plan)
            with store.database(write=True) as database:
                result = complete_transition(database, record, environment, action, command.request_id, arrived)
        except (IO_ERRORS + (sqlite3.Error,)):
            record_failure(command.request_id, "verification_failed")
            raise
        lease.retain = False
    return result


def record_failure(request_id, phase):
    with store.database(write=True) as database:
        database.execute("UPDATE operations SET phase = ? WHERE id = ? AND phase = 'pending'",
                         (phase, request_id))


def complete_transition(database, record, environment, action, request_id, observed):
    expected = "stopped" if action == "stop" else "running"
    if observed.state != expected or (action != "apply" and observed.resources != record["resources"]):
        raise ValueError("Free Lab transition was not confirmed")
    result = environment.model_copy(update={
        "generation": environment.generation or uuid4().hex, "revision": environment.revision + 1,
        "last_verified_state": expected,
    })
    record.update(environment=result.model_dump(mode="json"), resources=observed.resources)
    store.save(database, record)
    database.execute("UPDATE operations SET phase = 'complete', result = ? WHERE id = ?",
                     (result.model_dump_json(), request_id))
    return result


def reconcile(environment_id, command: Transition) -> Environment:
    # A separate process can retry inventory only after the original worker
    # recorded a successful Compose exit and a failed verification.
    manager = runs.manager
    with store.database(write=True) as database:
        record = store.get(database, environment_id)
        environment = Environment.model_validate(record["environment"])
        row = database.execute("SELECT action, phase FROM operations WHERE id = ? AND environment_id = ?",
                               (command.request_id, environment_id)).fetchone()
        if row is None or row[1] != "verification_failed" or environment.revision != command.expected_revision:
            raise free_lab.PlanningError("reconciliation_unavailable", "Review the recorded Free Lab operation.",
                                         status=409)
        action = row[0]
        expected_marker = {"operation": "free-lab", "request_id": command.request_id,
                           "action": action, "environment_id": environment_id}
        check_marker(manager.marker, expected_marker)
        if configuration_digest(store.directory / environment_id) != record["config_digest"]:
            raise ValueError("Free Lab configuration changed")
        engine = _checked_engine(record)
        labels = {OWNER: record["owner"], ENVIRONMENT: environment.id}
        observed = engine.inventory(environment.project, labels, environment.plan)
        check_marker(manager.marker, expected_marker)
        result = complete_transition(database, record, environment, action, command.request_id, observed)
    with manager.guard:
        check_marker(manager.marker, expected_marker)
        manager.marker.unlink()
    return result


def inspect(environment_id) -> Observation:
    with store.database() as database:
        record = store.get(database, environment_id)
        pending = database.execute(
            "SELECT id, phase FROM operations WHERE environment_id = ? AND phase != 'complete' LIMIT 1",
            (environment_id,)).fetchone()
    environment = Environment.model_validate(record["environment"])
    state = "unknown"
    if record.get("engine"):
        try:
            engine = _checked_engine(record)
            labels = {OWNER: record["owner"], ENVIRONMENT: environment.id}
            result = engine.inventory(environment.project, labels, environment.plan)
            state = result.state if result.resources == record.get("resources", {}) else "partial"
        except IO_ERRORS:
            pass
    return Observation(environment=environment, observed_state=state,
                       pending_operation_id=pending[0] if pending else None,
                       recovery_required=bool(pending and pending[1] != "pending"),
                       can_reconcile=bool(pending and pending[1] == "verification_failed"))


def call(operation, *args):
    try:
        return operation(*args)
    except free_lab.PlanningError as exc:
        raise HTTPException(exc.status, exc.detail(), headers=free_lab.NO_STORE) from None
    except runs.Busy:
        raise HTTPException(409, "Another dashboard operation holds the execution lock.",
                            headers=free_lab.NO_STORE) from None
    except (IO_ERRORS + (sqlite3.Error,)):
        raise HTTPException(503, "Free Lab operation could not be verified. Inspect the environment status.",
                            headers=free_lab.NO_STORE) from None


async def body(request, contract):
    if not is_local_json_action(request, "manage-free-lab"):
        raise HTTPException(403, "Free Lab operation rejected", headers=free_lab.NO_STORE)
    return await free_lab.read_request(request, contract)


def read_allowed(request, response):
    origin = request.headers.get("origin")
    if origin is not None and origin not in ORIGINS:
        raise HTTPException(403, "Origin rejected", headers=free_lab.NO_STORE)
    response.headers.update(free_lab.NO_STORE)


@router.post("/environments", response_model=Environment)
async def create_environment(request: Request, response: Response):
    selection = await body(request, Create)
    response.headers.update(free_lab.NO_STORE)
    return await run_in_threadpool(call, create, selection)


@router.get("/environments/{environment_id}", response_model=Observation)
def get_environment(environment_id: HexId, request: Request, response: Response):
    read_allowed(request, response)
    return call(inspect, environment_id)


@router.get("/environments", response_model=list[Environment])
def list_environments(request: Request, response: Response):
    read_allowed(request, response)

    def read():
        with store.database() as database:
            rows = [] if database is None else database.execute("SELECT body FROM environments ORDER BY id").fetchall()
        return [Environment.model_validate(json.loads(row[0])["environment"]) for row in rows]

    return call(read)


@router.post("/environments/{environment_id}/{action}", response_model=Environment)
async def change_environment(environment_id: HexId, action: Literal["apply", "stop", "resume", "reconcile"],
                             request: Request, response: Response):
    command = await body(request, Transition)
    response.headers.update(free_lab.NO_STORE)
    if action == "reconcile":
        return await run_in_threadpool(call, reconcile, environment_id, command)
    return await run_in_threadpool(call, transition, environment_id, action, command)
