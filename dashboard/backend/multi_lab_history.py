"""Bounded read-only discovery of legacy evidence and validated native pairs."""
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import stat
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from jsonschema import ValidationError
from pydantic import BaseModel
from yaml import YAMLError

from dashboard.backend import runs
from dashboard.backend.evidence_archive import (
    ArchiveLimit, REPORT_NAME, file_identity, recorded_time, validate_assertion_results,
)
from dashboard.backend.evidence_history import (
    EXPORT_FIELDS, NO_STORE, ExportFormat, RunOutcome, markdown_report, require_local_origin,
)
from dashboard.backend.results import MAX_BYTES, RUN_ID_PATTERN, ResultView, linked
from dashboard.backend.run_adapters import ADAPTERS, Adapter

MAX_ENTRIES = 4096
MAX_CANDIDATES = 128
MAX_SCAN_BYTES = 16_000_000
INVALID = (OSError, ValueError, ValidationError, YAMLError, KeyError, TypeError, RecursionError, OverflowError)
LabID = Literal["lab-01", "lab-05", "lab-06", "lab-07", "lab-08", "lab-09", "lab-10"]
ValidationScope = Literal["legacy_http_report", "native_report_pair"]
RecordedMode = Literal[
    "not_recorded", "scripted_reviewer", "guided_terminal_reviewer", "automated",
    "guided", "native", "native_with_collector_mirror",
]
router = APIRouter(prefix="/api/v1/evidence/multi-lab", tags=["evidence"],
                   dependencies=[Depends(require_local_origin)])


class HistoricalDetail(BaseModel):
    schema_version: Literal[1] = 1
    validation_scope: ValidationScope
    recorded_mode: RecordedMode
    guided: bool | None
    evidence: ResultView


class HistoricalSummary(BaseModel):
    lab_id: LabID
    run_id: str
    finished_at: str
    outcome: RunOutcome
    manifest_matches: bool
    passed_assertions: int
    total_assertions: int
    validation_scope: ValidationScope
    recorded_mode: RecordedMode
    guided: bool | None


class LabCounts(BaseModel):
    lab_id: LabID
    valid_reports: int = 0
    invalid_reports: int = 0
    pending_reports: int = 0


class HistoryPage(BaseModel):
    schema_version: Literal[1] = 1
    lab_ids: list[LabID]
    counts: list[LabCounts]
    runs: list[HistoricalSummary]
    matching_reports: int
    next_cursor: str | None


class Pending(Exception):
    pass


class Missing(Exception):
    pass


@dataclass
class Budget:
    entries: int = 0
    candidates: int = 0
    bytes: int = 0

    def charge(self, field: str, amount: int, limit: int):
        value = getattr(self, field) + amount
        if value > limit:
            raise ArchiveLimit
        setattr(self, field, value)


def valid_id(run_id):
    return bool(re.fullmatch(RUN_ID_PATTERN, run_id)) and run_id != "0" * 32


def check_directory(path: Path):
    if linked(path) or (path.exists() and not path.is_dir()):
        raise ValueError("Unsafe evidence directory")


def folders(directory: Path, adapter: Adapter):
    check_directory(directory)
    if adapter.requires_docker:
        paths = [directory / "evidence"]
    else:
        root = directory / adapter.lab_id
        check_directory(root)
        paths = [root / "evidence", root / "observations"]
    for path in paths:
        check_directory(path)
    return paths


def discover(paths, budget, *, entry_limit=None, candidate_limit=None):
    entry_limit = MAX_ENTRIES if entry_limit is None else entry_limit
    candidate_limit = MAX_CANDIDATES if candidate_limit is None else candidate_limit
    ids = set()
    for path in paths:
        try:
            with os.scandir(path) as entries:
                for entry in entries:
                    budget.charge("entries", 1, entry_limit)
                    match = REPORT_NAME.fullmatch(entry.name)
                    if match and valid_id(match[1]) and match[1] not in ids:
                        budget.charge("candidates", 1, candidate_limit)
                        ids.add(match[1])
        except FileNotFoundError:
            continue
    return sorted(ids)


def inspect_files(paths, run_id, adapter, budget):
    files = {}
    for folder in paths:
        path = folder / (run_id + ".json")
        if linked(path):
            raise ValueError("Linked evidence")
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        limit = MAX_BYTES if adapter.requires_docker else (
            128_000 if adapter.lab_id in ("lab-05", "lab-06", "lab-07") else 256_000)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= limit:
            raise ValueError("Unsafe evidence file")
        budget.charge("bytes", info.st_size, MAX_SCAN_BYTES)
        files[path] = file_identity(info)
    if not files:
        raise Missing
    if len(files) != len(paths):
        raise ValueError("Incomplete evidence pair")
    return files


def manager_state(manager):
    # Coordinate with start/completion without holding the execution lock during validation.
    with manager.guard:
        latest = manager.latest
        check_directory(manager.directory)
        path = manager.marker
        if linked(path):
            raise ValueError("Unsafe operation marker")
        try:
            info = path.lstat()
        except FileNotFoundError:
            return latest, None
        if not stat.S_ISREG(info.st_mode) or info.st_size > 512:
            raise ValueError("Invalid operation marker")
        try:
            with path.open("rb") as stream:
                raw = stream.read(513)
        except FileNotFoundError:
            # A completed retention operation can release its marker outside the guard.
            return latest, None
        if len(raw) > 512:
            raise ValueError("Invalid operation marker")
        marker = json.loads(raw)
        if marker == {"operation": "evidence-retention"} or (
            isinstance(marker, dict) and marker.get("operation") == "free-lab"
            and set(marker) == {"operation", "request_id", "action", "environment_id"}
        ):
            return latest, None
        if isinstance(marker, dict) and set(marker) == {"run_id", "project"}:
            run_id = marker["run_id"]
            if isinstance(run_id, str) and valid_id(run_id):
                for lab_id, adapter in ADAPTERS.items():
                    if marker["project"] == adapter.project_prefix + run_id:
                        return latest, (lab_id, run_id)
        raise ValueError("Invalid operation marker")


def accepted_current(state, adapter, run_id):
    latest, marked = state
    key = (adapter.lab_id, run_id)
    current = latest if latest and (latest.lab_id, latest.run_id) == key else None
    if current:
        if current.status == "running":
            raise Pending
        if not current.evidence_path:
            raise ValueError("Run evidence not accepted")
    elif marked == key:
        # After a restart, a retained execution marker is not proof of completion.
        raise Pending
    return current


def validate_native_times(view):
    recorded_time(view.started_at)
    recorded_time(view.finished_at)
    for row in view.scenarios:
        for value in (row.started_at, row.finished_at):
            if value is not None:
                recorded_time(value)
        if row.outcome in ("pass", "fail") and (
            row.started_at is None or row.finished_at is None or row.actual is None
        ):
            raise ValueError("Incomplete native assertion")
        if row.outcome == "pass" and row.expected != row.actual:
            raise ValueError("Mismatched native HTTP status")
        # Failure may have matching HTTP status but failed independent effect/audit checks.


def recorded_mode(adapter, observations):
    if adapter.lab_id in ("lab-01", "lab-05"):
        return "not_recorded", None
    if adapter.lab_id == "lab-06":
        mode = observations["mode"]
        return mode, mode == "guided_terminal_reviewer"
    if adapter.lab_id == "lab-07":
        mode = observations["mode"]
        return mode, mode == "guided"
    if adapter.lab_id == "lab-08":
        return observations["mode"], observations["guided"]
    guided = observations["guided"]
    return "guided" if guided else "automated", guided


def read_bounded_pair(manager, adapter, run_id, paths, budget, *, dashboard_owned=False):
    """Shared structural validation before acceptance and across read surfaces."""
    if not valid_id(run_id):
        raise Missing
    files = inspect_files(paths, run_id, adapter, budget)
    if adapter.requires_docker:
        report = adapter.read(manager.directory, run_id)
        observations = {}
    else:
        report, observations = adapter.read_native_pair(
            manager.directory, run_id, dashboard_owned=dashboard_owned)
    view = adapter.project(report)
    if adapter.requires_docker:
        validate_assertion_results(view)
    else:
        validate_native_times(view)
    cursor_key(view.finished_at, view.lab_id, view.run_id)
    for path, identity in files.items():
        if linked(path) or file_identity(path.lstat()) != identity:
            raise ValueError("Evidence changed during read")
    return report, observations, view


def require_running_owner(manager, run):
    latest, marked = manager_state(manager)
    # The cancel-request flag may legitimately change while a child exits.
    if (latest is None or latest.status != "running" or
            (latest.lab_id, latest.run_id, latest.project) != (run.lab_id, run.run_id, run.project) or
            marked != (run.lab_id, run.run_id)):
        raise ValueError("Run ownership changed")


def verify_native_completion(manager, adapter, run, code):
    """Accept native evidence only after the owned child exits, before unlock."""
    try:
        require_running_owner(manager, run)
        report, _, _ = read_bounded_pair(
            manager, adapter, run.run_id, folders(manager.directory, adapter),
            Budget(), dashboard_owned=True)
        if report["exit_code"] != code or report["project"] != run.project:
            raise ValueError("Run evidence exit or identity mismatch")
        require_running_owner(manager, run)
        return report
    except INVALID + (Missing, ArchiveLimit):
        raise ValueError("Native run evidence invalid or unconfirmed") from None


def read_detail_pair(manager, adapter, run_id, paths, state, budget):
    """Keep the validated pair together for allowlisted internal projections."""
    if not valid_id(run_id):
        raise Missing
    current = accepted_current(state, adapter, run_id)
    report, observations, view = read_bounded_pair(
        manager, adapter, run_id, paths, budget, dashboard_owned=current is not None)
    if current and (report["exit_code"] != current.exit_code or report["project"] != current.project):
        raise ValueError("Run evidence exit or identity mismatch")
    mode, guided = recorded_mode(adapter, observations)
    return HistoricalDetail(
        validation_scope="legacy_http_report" if adapter.requires_docker else "native_report_pair",
        recorded_mode=mode, guided=guided, evidence=view,
    ), observations


def read_detail(manager, adapter, run_id, paths, state, budget):
    return read_detail_pair(manager, adapter, run_id, paths, state, budget)[0]


def cursor_key(finished_at, lab_id, run_id):
    return recorded_time(finished_at).astimezone(timezone.utc), lab_id, run_id


def parse_cursor(cursor):
    at, lab_id, run_id = cursor.split("|")
    if lab_id not in ADAPTERS or not valid_id(run_id):
        raise ValueError("Invalid cursor")
    return cursor_key(at, lab_id, run_id)


def unavailable(detail="Multi-lab evidence unavailable"):
    return HTTPException(503, detail, headers=NO_STORE)


def scan_history(manager, lab_id: LabID | None = None) -> tuple[list[HistoricalDetail], list[LabCounts]]:
    """One bounded pass over validated saved evidence, never over paginated summaries."""
    budget = Budget()
    details = []
    counts = []
    selected = [(adapter, folders(manager.directory, adapter)) for key, adapter in ADAPTERS.items()
                if lab_id is None or key == lab_id]
    candidates = [(adapter, paths, discover(paths, budget)) for adapter, paths in selected]
    state = manager_state(manager)
    for adapter, paths, ids in candidates:
        count = LabCounts(lab_id=adapter.lab_id)
        counts.append(count)
        for run_id in ids:
            try:
                detail = read_detail(manager, adapter, run_id, paths, state, budget)
            except Pending:
                count.pending_reports += 1
                continue
            except INVALID + (Missing,):
                count.invalid_reports += 1
                continue
            count.valid_reports += 1
            details.append(detail)
    if manager_state(manager) != state:
        raise ValueError("Run state changed during scan")
    return details, counts


@router.get("", response_model=HistoryPage)
def history(
    response: Response,
    lab_id: LabID | None = None,
    outcome: RunOutcome | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    cursor: Annotated[str | None, Query(max_length=112)] = None,
):
    response.headers.update(NO_STORE)
    try:
        before = parse_cursor(cursor) if cursor is not None else None
    except (ValueError, OverflowError):
        raise HTTPException(400, "Invalid pagination cursor", headers=NO_STORE) from None
    try:
        details, counts = scan_history(runs.manager, lab_id)
        matching = []
        for detail in details:
            view = detail.evidence
            if outcome is None or view.outcome == outcome:
                key = cursor_key(view.finished_at, view.lab_id, view.run_id)
                matching.append((key, HistoricalSummary(
                    lab_id=view.lab_id, run_id=view.run_id, finished_at=view.finished_at,
                    outcome=view.outcome, manifest_matches=view.manifest_matches,
                    passed_assertions=sum(row.outcome == "pass" for row in view.scenarios),
                    total_assertions=len(view.scenarios), validation_scope=detail.validation_scope,
                    recorded_mode=detail.recorded_mode, guided=detail.guided,
                )))
    except ArchiveLimit:
        raise unavailable("Multi-lab evidence exceeds the scan limits") from None
    except INVALID:
        raise unavailable() from None
    matching.sort(key=lambda item: item[0], reverse=True)
    page = [item for item in matching if before is None or item[0] < before][:limit + 1]
    next_cursor = None
    if len(page) > limit:
        at, lab, ident = page[limit - 1][0]
        next_cursor = f"{at.isoformat()}|{lab}|{ident}"
    return HistoryPage(lab_ids=list(ADAPTERS), counts=counts, runs=[row for _, row in page[:limit]],
                       matching_reports=len(matching), next_cursor=next_cursor)


def validated_pair(lab_id: LabID, run_id: str, *, manager=None,
                   expected_current: runs.Run | None = None) -> tuple[HistoricalDetail, dict]:
    """Exact pair read; Autopilot may additionally pin the current manager run."""
    if manager is None:
        manager = runs.manager
    adapter = ADAPTERS[lab_id]
    try:
        paths = folders(manager.directory, adapter)
        state = manager_state(manager)
    except INVALID:
        raise unavailable() from None
    if expected_current is not None and state[0] != expected_current:
        raise HTTPException(409, "Current run changed; refresh Autopilot", headers=NO_STORE)
    try:
        result = read_detail_pair(manager, adapter, run_id, paths, state, Budget())
    except Missing:
        raise HTTPException(404, "Evidence not found", headers=NO_STORE) from None
    except Pending:
        raise HTTPException(409, "Run completion unconfirmed", headers=NO_STORE) from None
    except ArchiveLimit:
        raise unavailable("Multi-lab evidence exceeds the scan limits") from None
    except INVALID:
        raise HTTPException(422, "Evidence invalid or unavailable", headers=NO_STORE) from None
    try:
        if manager_state(manager) != state:
            raise ValueError("Run state changed during read")
    except INVALID:
        raise unavailable() from None
    return result


def validated_detail(lab_id: LabID, run_id: str) -> HistoricalDetail:
    return validated_pair(lab_id, run_id)[0]


@router.get("/{lab_id}/{run_id}", response_model=HistoricalDetail)
def detail(response: Response, lab_id: LabID, run_id: str):
    response.headers.update(NO_STORE)
    return validated_detail(lab_id, run_id)


@router.get("/{lab_id}/{run_id}/export", response_class=Response)
def export_history(lab_id: LabID, run_id: str, format: ExportFormat):
    # Revalidate the exact composite identity at download time. Never use a
    # cached list entry, raw report/sidecar, or the legacy run-ID-only reader.
    result = validated_detail(lab_id, run_id)
    view = result.evidence
    if format == "json":
        content = json.dumps({
            "schema_version": result.schema_version,
            "validation_scope": result.validation_scope,
            "recorded_mode": result.recorded_mode,
            "guided": result.guided,
            "evidence": view.model_dump(include=EXPORT_FIELDS),
        }, indent=2) + "\n"
        media_type, extension = "application/json", "json"
    else:
        guided = "Not recorded" if result.guided is None else ("Yes" if result.guided else "No")
        scope = ("Legacy HTTP report only" if result.validation_scope == "legacy_http_report"
                 else "Native report and observation pair")
        heading, body = markdown_report(view).split("\n", 1)
        content = "\n".join([
            heading, "",
            f"- Validation scope: {scope}",
            f"- Recorded mode: `{result.recorded_mode}`",
            f"- Guided: {guided}",
            "- Local structural validation only; not attested provenance or production assurance.",
            "- Native assertion failure can occur despite matching HTTP status when independent checks fail.",
            body,
        ])
        media_type, extension = "text/markdown", "md"
    return Response(content, media_type=media_type, headers={
        **NO_STORE,
        "Content-Disposition": f'attachment; filename="agent-range-{view.lab_id}-{view.run_id}.{extension}"',
        "X-Content-Type-Options": "nosniff",
    })
