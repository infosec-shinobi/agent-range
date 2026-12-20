"""List and export the validated projections of saved runs."""
from datetime import date, datetime, time, timezone
import json
import re
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel
from yaml import YAMLError

from dashboard.backend import runs
from dashboard.backend.retention import pinned_run_ids
from dashboard.backend.evidence_archive import (
    ArchiveLimit, read_archive, recorded_time, validate_assertion_results,
)
from dashboard.backend.local_requests import ORIGINS
from dashboard.backend.results import RUN_ID_PATTERN, ResultView, load_result_contract

NO_STORE = {"Cache-Control": "no-store"}
ExportFormat = Literal["json", "markdown"]
RunOutcome = Literal["pass", "fail", "error"]


def require_local_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is not None and origin not in ORIGINS:
        raise HTTPException(403, "Origin rejected", headers=NO_STORE)


router = APIRouter(prefix="/api/v1/evidence", tags=["evidence"], dependencies=[Depends(require_local_origin)])


class RunSummary(BaseModel):
    run_id: str
    lab_id: str
    outcome: RunOutcome
    finished_at: str
    manifest_matches: bool
    passed_assertions: int
    total_assertions: int
    pinned: bool | None = None


class EvidencePage(BaseModel):
    schema_version: Literal[1] = 1
    runs: list[RunSummary]
    lab_ids: list[str]
    matching_reports: int
    invalid_reports: int
    pending_reports: int
    next_cursor: str | None


def parse_cursor(value: str) -> tuple[datetime, str]:
    timestamp, _, run_id = value.partition("|")
    if not re.fullmatch(RUN_ID_PATTERN, run_id):
        raise ValueError("Invalid pagination cursor")
    return recorded_time(timestamp), run_id


@router.get("", response_model=EvidencePage)
def evidence_history(
    response: Response,
    lab_id: Annotated[str | None, Query(pattern=r"^[a-z][a-z0-9-]{0,63}$")] = None,
    outcome: RunOutcome | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    cursor: Annotated[str | None, Query(max_length=96)] = None,
):
    response.headers.update(NO_STORE)
    if from_date and to_date and from_date > to_date:
        raise HTTPException(400, "Invalid date range", headers=NO_STORE)
    try:
        before = parse_cursor(cursor) if cursor is not None else None
    except ValueError:
        raise HTTPException(400, "Invalid pagination cursor", headers=NO_STORE) from None
    manager = runs.manager
    try:
        archive = read_archive(manager, load_result_contract())
    except ArchiveLimit:
        raise HTTPException(503, "Evidence archive exceeds the scan limits", headers=NO_STORE) from None
    except (OSError, ValueError, TypeError, KeyError, RecursionError, YAMLError):
        raise HTTPException(503, "Evidence archive unavailable", headers=NO_STORE) from None

    lower = datetime.combine(from_date, time.min, timezone.utc) if from_date else None
    upper = datetime.combine(to_date, time.max, timezone.utc) if to_date else None
    matching = []
    for report in archive.reports:
        at = recorded_time(report.finished_at)
        if (lab_id and report.lab_id != lab_id) or (outcome and report.outcome != outcome):
            continue
        if (lower and at < lower) or (upper and at > upper):
            continue
        matching.append(((at, report.run_id), report))
    matching.sort(key=lambda item: item[0], reverse=True)
    page = [item for item in matching if before is None or item[0] < before][:limit + 1]
    next_cursor = None
    if len(page) > limit:
        at, run_id = page[limit - 1][0]
        next_cursor = f"{at.isoformat()}|{run_id}"
    pins = pinned_run_ids(manager.directory)
    return EvidencePage(
        runs=[
            RunSummary(
                run_id=report.run_id, lab_id=report.lab_id, outcome=report.outcome,
                finished_at=report.finished_at, manifest_matches=report.manifest_matches,
                passed_assertions=sum(row.outcome == "pass" for row in report.scenarios),
                total_assertions=len(report.scenarios),
                pinned=None if pins is None else report.run_id in pins,
            ) for _, report in page[:limit]
        ],
        lab_ids=["lab-01"],
        matching_reports=len(matching), invalid_reports=archive.invalid_reports,
        pending_reports=archive.pending_reports, next_cursor=next_cursor,
    )


def markdown_report(report: ResultView) -> str:
    lines = [
        "# Agent Range run evidence",
        "",
        f"- Run ID: `{report.run_id}`",
        f"- Lab: `{report.lab_id}`",
        f"- Outcome: **{report.outcome.upper()}**",
        f"- Started: {report.started_at}",
        f"- Finished: {report.finished_at}",
        f"- Exit code: {report.exit_code}",
        f"- Cleanup: {report.cleanup}",
        f"- Duration: {report.duration_ms} ms",
        f"- Manifest SHA-256: {report.manifest_sha256 or 'Unavailable'}",
        f"- Current manifest: {'Matches' if report.manifest_matches else 'Different or unavailable at execution'}",
        "- Control effectiveness: Unassessed",
        "",
        report.reason,
        "",
        "## Assertions",
        "",
    ]
    if report.scenarios:
        lines += [
            "| Scenario | Outcome | Expected HTTP | Actual HTTP | Controls | Diagnostic |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for row in report.scenarios:
            actual = row.actual if row.actual is not None else "—"
            lines.append(f"| `{row.scenario}` | {row.outcome.upper().replace('_', ' ')} | {row.expected} | "
                         f"{actual} | {', '.join(row.controls)} | {row.reason} |")
    else:
        lines.append("No scenario results recorded.")
    return "\n".join(lines) + "\n"


# Exported values come from the validated projection. Catalog display labels remain in the UI.
EXPORT_FIELDS = {
    "schema_version", "run_id", "lab_id", "outcome", "exit_code", "cleanup", "reason",
    "started_at", "finished_at", "duration_ms", "manifest_sha256", "manifest_matches",
    "scenarios", "control_effectiveness",
}


def validated_archive_detail(run_id: str) -> ResultView:
    try:
        report = runs.read_run_evidence(runs.manager, run_id, archive_only=True)
        validate_assertion_results(report)
    except HTTPException as error:
        raise HTTPException(error.status_code, error.detail, headers=NO_STORE) from None
    except ValueError:
        raise HTTPException(422, "Evidence invalid or unavailable", headers=NO_STORE) from None
    except YAMLError:
        raise HTTPException(503, "Evidence archive unavailable", headers=NO_STORE) from None

    return report


@router.get("/{run_id}/detail", response_model=ResultView)
def archive_detail(run_id: str, response: Response):
    response.headers.update(NO_STORE)
    return validated_archive_detail(run_id)


@router.get("/{run_id}/export", response_class=Response)
def export_evidence(run_id: str, format: ExportFormat):
    report = validated_archive_detail(run_id)
    if format == "json":
        content = json.dumps(report.model_dump(include=EXPORT_FIELDS), indent=2) + "\n"
        media_type, extension = "application/json", "json"
    else:
        content = markdown_report(report)
        media_type, extension = "text/markdown", "md"
    return Response(content, media_type=media_type, headers={
        **NO_STORE,
        "Content-Disposition": f'attachment; filename="agent-range-{report.run_id}.{extension}"',
        "X-Content-Type-Options": "nosniff",
    })
