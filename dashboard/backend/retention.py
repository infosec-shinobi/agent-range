"""Preview and apply retention inside the dashboard's validated evidence archive."""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import sqlite3
from typing import Annotated, Literal
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from jsonschema import ValidationError
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from yaml import YAMLError

from dashboard.backend import runs
from dashboard.backend.evidence_archive import (
    ArchiveLimit, ReportSource, candidate_ids, file_identity, inspect_archive, recorded_time,
    validate_assertion_results,
)
from dashboard.backend.local_requests import is_local_json_action
from dashboard.backend.results import RUN_ID_PATTERN, linked, load_result_contract, read_report
from dashboard.backend.settings import NO_STORE, SettingsSnapshot, SettingsStore, require_local_read, storage_error

router = APIRouter(prefix="/api/v1/retention", tags=["retention"])
Trigger = Literal["manual", "automatic"]
PlanErrors = (OSError, sqlite3.Error, ValueError, KeyError, TypeError, RecursionError, YAMLError, ValidationError)
ScanErrors = (ArchiveLimit, *PlanErrors)


class PreviewRequired(Exception):
    pass


ConfirmationErrors = (runs.Busy, PreviewRequired, *ScanErrors)


class ConfirmPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    preview_token: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class SetPin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pinned: StrictBool


class PlannedRun(BaseModel):
    run_id: str
    finished_at: str
    outcome: Literal["pass", "fail", "error"]
    size_bytes: int
    reasons: list[Literal["over_count", "past_age"]]
    protections: list[Literal["pinned", "failed_or_errored", "latest_dashboard_run", "cleanup_unconfirmed", "linked"]]


class Preview(BaseModel):
    settings_revision: int
    automatic_active: bool
    blocked: bool
    saved_reports: int
    saved_bytes: int
    invalid_reports: int
    pending_reports: int
    pinned_run_ids: list[str]
    candidates: list[PlannedRun]
    protected: list[PlannedRun]
    preview_token: str | None


class CleanupResult(BaseModel):
    operation_id: str
    removed_run_ids: list[str]
    failed_run_ids: list[str]
    audit_incomplete: bool = False


class PinView(BaseModel):
    run_id: str
    pinned: bool


@dataclass
class Plan:
    preview: Preview
    sources: dict[str, ReportSource]
    directory_identity: tuple[int, int] | None


def metadata(connection) -> tuple[int | None, set[str]]:
    if connection is None or connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'retention_state'"
    ).fetchone() is None:
        return None, set()
    active = connection.execute("SELECT revision FROM retention_state WHERE id = 1").fetchone()
    pins = {row[0] for row in connection.execute("SELECT run_id FROM evidence_pins")}
    return active[0] if active else None, pins


def pinned_run_ids(directory: Path) -> set[str] | None:
    store = SettingsStore(directory)
    try:
        with store.database() as connection:
            store.snapshot(connection)
            _, pins = metadata(connection)
            return pins
    except (OSError, sqlite3.Error, ValueError):
        return None


def initialize_metadata(store: SettingsStore, connection) -> None:
    store.snapshot(connection, initialize=True)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS retention_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            revision INTEGER NOT NULL
        )
    """)
    connection.execute("CREATE TABLE IF NOT EXISTS evidence_pins (run_id TEXT PRIMARY KEY)")


def directory_identity(directory: Path) -> tuple[int, int] | None:
    parent = directory / "evidence"
    if linked(directory) or linked(parent):
        raise ValueError("Linked evidence directory")
    try:
        info = parent.stat()
    except FileNotFoundError:
        return None
    return info.st_dev, info.st_ino


def build_plan(directory: Path, snapshot: SettingsSnapshot, active_revision: int | None,
               pins: set[str], latest: runs.Run | None, *, blocked: bool = False) -> Plan:
    owned_directory = directory_identity(directory)
    contract = load_result_contract()
    archive = inspect_archive(directory, contract, candidate_ids(directory, retention=True), latest, fingerprints=True)
    if directory_identity(directory) != owned_directory:
        raise ValueError("Evidence directory changed during scan")
    # F08 owns only the legacy Lab 01 archive and its bare-ID pins.
    policy = snapshot.evidence_retention
    now = datetime.now(timezone.utc)
    reports = sorted(archive.reports, key=lambda row: (recorded_time(row.finished_at), row.run_id), reverse=True)
    candidates = []
    protected = []
    for index, report in enumerate(reports):
        source = archive.sources[report.run_id]
        reasons = []
        if policy.max_saved_runs is not None and index >= policy.max_saved_runs:
            reasons.append("over_count")
        if policy.max_age_days is not None and (now - recorded_time(report.finished_at)).days >= policy.max_age_days:
            reasons.append("past_age")
        if not reasons:
            continue
        protections = []
        if policy.preserve_failed_runs and report.outcome in ("fail", "error"):
            protections.append("failed_or_errored")
        if policy.preserve_pinned_runs and report.run_id in pins:
            protections.append("pinned")
        if latest and latest.lab_id == report.lab_id and report.run_id == latest.run_id:
            protections.append("latest_dashboard_run")
        if report.cleanup == "error":
            protections.append("cleanup_unconfirmed")
        if source.link_count != 1:
            protections.append("linked")
        entry = PlannedRun(run_id=report.run_id, finished_at=report.finished_at, outcome=report.outcome,
                           size_bytes=source.size, reasons=reasons, protections=protections)
        (protected if protections else candidates).append(entry)
    preview = Preview(
        settings_revision=snapshot.revision, automatic_active=policy.enabled and active_revision == snapshot.revision,
        blocked=blocked, saved_reports=len(reports), saved_bytes=sum(source.size for source in archive.sources.values()),
        invalid_reports=archive.invalid_reports, pending_reports=archive.pending_reports,
        pinned_run_ids=sorted(pins.intersection(archive.sources)), candidates=list(reversed(candidates)),
        protected=list(reversed(protected)), preview_token=None,
    )
    if not blocked:
        payload = json.dumps({
            "policy": snapshot.model_dump(),
            "directory": owned_directory,
            "pins": sorted(pins),
            "sources": {run_id: (source.identity, source.digest) for run_id, source in archive.sources.items()},
            "candidates": [entry.model_dump() for entry in preview.candidates],
        }, sort_keys=True).encode()
        preview.preview_token = hashlib.sha256(payload).hexdigest()
    return Plan(preview, archive.sources, owned_directory)


def current_plan(store, connection, latest, *, blocked=False):
    revision, pins = metadata(connection)
    return build_plan(store.directory, store.snapshot(connection), revision, pins, latest, blocked=blocked)


def audit(directory: Path, operation_id: str, trigger: Trigger, status: str,
          run_id: str | None = None, reason: str | None = None):
    path = directory / "retention-audit.jsonl"
    if linked(directory) or linked(path) or (path.exists() and not path.is_file()):
        raise ValueError("Invalid retention audit storage")
    record = {"recorded_at": datetime.now(timezone.utc).isoformat(), "operation_id": operation_id,
              "trigger": trigger, "status": status, "run_id": run_id, "reason": reason}
    flags = os.O_APPEND | os.O_CREAT | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags, 0o600), "ab") as file:
        if os.fstat(file.fileno()).st_nlink != 1:
            raise ValueError("Linked retention audit storage")
        file.write((json.dumps(record) + "\n").encode())
        file.flush()
        os.fsync(file.fileno())


def remove_report(directory: Path, run_id: str, source: ReportSource, owned: tuple[int, int] | None):
    if owned is None or directory_identity(directory) != owned:
        raise ValueError("Evidence directory changed")
    _, raw = read_report(directory, run_id)
    if hashlib.sha256(raw).hexdigest() != source.digest:
        raise ValueError("Evidence contents changed")
    parent = directory / "evidence"
    name = run_id + ".json"
    if os.unlink in os.supports_dir_fd and hasattr(os, "O_DIRECTORY"):
        fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0))
        try:
            stat = os.fstat(fd)
            file = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if (stat.st_dev, stat.st_ino) != owned or file_identity(file) != source.identity:
                raise ValueError("Evidence path changed")
            os.unlink(name, dir_fd=fd)
        finally:
            os.close(fd)
    else:
        path = parent / name
        if directory_identity(directory) != owned or linked(path) or file_identity(path.lstat()) != source.identity:
            raise ValueError("Evidence path changed")
        path.unlink()


def apply_plan(store: SettingsStore, connection, plan: Plan, trigger: Trigger) -> CleanupResult:
    operation = CleanupResult(operation_id=uuid.uuid4().hex, removed_run_ids=[], failed_run_ids=[])
    for entry in plan.preview.candidates:
        run_id = entry.run_id
        try:
            audit(store.directory, operation.operation_id, trigger, "started", run_id)
        except (OSError, ValueError):
            operation.audit_incomplete = True
            operation.failed_run_ids.append(run_id)
            break
        try:
            remove_report(store.directory, run_id, plan.sources[run_id], plan.directory_identity)
        except PlanErrors:
            operation.failed_run_ids.append(run_id)
            status, reason = "error", "report_changed_or_unavailable"
        else:
            operation.removed_run_ids.append(run_id)
            status, reason = "removed", None
        try:
            audit(store.directory, operation.operation_id, trigger, status, run_id, reason)
        except (OSError, ValueError):
            operation.audit_incomplete = True
            break
        if status == "removed" and run_id in plan.preview.pinned_run_ids:
            connection.execute("DELETE FROM evidence_pins WHERE run_id = ?", (run_id,))
    return operation


def after_completed_run(directory: Path, completed: runs.Run) -> None:
    # This legacy policy must never run in response to native completion,
    # even if a native report has the same run ID as a Lab 01 report.
    if completed.lab_id != "lab-01":
        return
    # The runner still holds the cross-process marker while this hook runs.
    store = SettingsStore(directory)
    attempted = False
    try:
        with store.database() as connection:
            snapshot = store.snapshot(connection)
            if not snapshot.evidence_retention.enabled:
                return
            revision, _ = metadata(connection)
            if revision != snapshot.revision:
                return
        attempted = True
        with store.database(write=True) as connection:
            plan = current_plan(store, connection, completed)
            if plan.preview.automatic_active:
                if completed.run_id not in plan.sources:
                    raise ValueError("Finalized dashboard evidence unavailable")
                result = apply_plan(store, connection, plan, "automatic")
                if result.audit_incomplete:
                    logging.warning("Automatic evidence retention audit incomplete")
    except ScanErrors:
        if attempted:
            try:
                audit(directory, uuid.uuid4().hex, "automatic", "error", reason="retention_unavailable")
            except (OSError, ValueError):
                pass
        logging.warning("Automatic evidence retention unavailable")


def require_action(action: str):
    def authorize(request: Request):
        if not is_local_json_action(request, action):
            raise HTTPException(403, "Retention request rejected", headers=NO_STORE)
    return authorize


def retention_error(error: Exception) -> HTTPException:
    if isinstance(error, ArchiveLimit):
        return HTTPException(503, "Evidence retention scan exceeds the archive limits", headers=NO_STORE)
    if isinstance(error, runs.Busy):
        return HTTPException(409, "Run active or recovery required", headers=NO_STORE)
    if isinstance(error, PreviewRequired):
        return HTTPException(409, "Retention preview changed. Request a new preview.", headers=NO_STORE)
    if isinstance(error, sqlite3.Error):
        return storage_error(error)
    return HTTPException(503, "Evidence retention unavailable", headers=NO_STORE)


@router.get("/preview", response_model=Preview, dependencies=[Depends(require_local_read)])
def preview_retention(response: Response):
    response.headers.update(NO_STORE)
    manager = runs.manager
    store = SettingsStore(manager.directory)
    try:
        status = manager.snapshot()
        with store.database() as connection:
            blocked = status.blocked or bool(status.latest and (status.latest.status == "running" or status.latest.recovery_required))
            return current_plan(store, connection, status.latest, blocked=blocked).preview
    except ScanErrors as error:
        raise retention_error(error) from None


@router.put("/pins/{run_id}", response_model=PinView, dependencies=[Depends(require_action("pin-evidence"))])
def set_pin(run_id: str, body: SetPin, response: Response):
    response.headers.update(NO_STORE)
    if not re.fullmatch(RUN_ID_PATTERN, run_id):
        raise HTTPException(404, "Evidence not found", headers=NO_STORE)
    manager = runs.manager
    store = SettingsStore(manager.directory)
    try:
        with store.database(write=True) as connection:
            if body.pinned:
                validate_assertion_results(runs.read_run_evidence(manager, run_id, archive_only=True))
            initialize_metadata(store, connection)
            if body.pinned:
                connection.execute("INSERT OR IGNORE INTO evidence_pins (run_id) VALUES (?)", (run_id,))
            else:
                connection.execute("DELETE FROM evidence_pins WHERE run_id = ?", (run_id,))
    except HTTPException as error:
        raise HTTPException(error.status_code, error.detail, headers=NO_STORE) from None
    except PlanErrors as error:
        raise retention_error(error) from None
    return PinView(run_id=run_id, pinned=body.pinned)


def confirm_operation(body: ConfirmPreview, *, activate: bool):
    manager = runs.manager
    store = SettingsStore(manager.directory)
    try:
        with manager.retention_guard() as latest, store.database(write=True) as connection:
            plan = current_plan(store, connection, latest)
            if plan.preview.preview_token != body.preview_token:
                raise PreviewRequired
            if activate:
                snapshot = store.snapshot(connection)
                if not snapshot.evidence_retention.enabled:
                    raise HTTPException(409, "Enable automatic retention in settings before activation", headers=NO_STORE)
                initialize_metadata(store, connection)
                connection.execute("""
                    INSERT INTO retention_state (id, revision) VALUES (1, ?)
                    ON CONFLICT (id) DO UPDATE SET revision = excluded.revision
                """, (snapshot.revision,))
                return plan.preview.model_copy(update={"automatic_active": True})
            return apply_plan(store, connection, plan, "manual")
    except ConfirmationErrors as error:
        raise retention_error(error) from None


@router.post("/activate", response_model=Preview, dependencies=[Depends(require_action("activate-retention"))])
def activate_retention(body: ConfirmPreview, response: Response):
    response.headers.update(NO_STORE)
    return confirm_operation(body, activate=True)


@router.post("/cleanup", response_model=CleanupResult, dependencies=[Depends(require_action("cleanup-evidence"))])
def cleanup_retention(body: ConfirmPreview, response: Response):
    response.headers.update(NO_STORE)
    return confirm_operation(body, activate=False)
