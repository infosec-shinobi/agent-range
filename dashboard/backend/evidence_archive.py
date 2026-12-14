"""Bounded discovery of validated local run reports."""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import os
import re

from jsonschema import ValidationError

from dashboard.backend.results import (
    MAX_BYTES, RUN_ID_PATTERN, ResultContract, ResultView, linked, load_report, project_report,
)
from dashboard.backend.runs import Manager

MAX_DIRECTORY_ENTRIES = 4096
MAX_REPORTS = 512
MAX_ARCHIVE_BYTES = 16_000_000
REPORT_NAME = re.compile(f"({RUN_ID_PATTERN})[.]json")
EVIDENCE_TIME = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:[.][0-9]+)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])",
    re.IGNORECASE,
)


class ArchiveLimit(Exception):
    pass


@dataclass
class EvidenceArchive:
    reports: list[ResultView]
    invalid_reports: int = 0
    pending_reports: int = 0


def candidate_ids(directory: Path) -> list[str]:
    parent = directory / "evidence"
    if linked(directory) or linked(parent):
        raise ValueError("Linked evidence directory rejected")
    run_ids = []
    try:
        with os.scandir(parent) as entries:
            for count, entry in enumerate(entries, start=1):
                if count > MAX_DIRECTORY_ENTRIES:
                    raise ArchiveLimit
                if match := REPORT_NAME.fullmatch(entry.name):
                    run_ids.append(match[1])
                    if len(run_ids) > MAX_REPORTS:
                        raise ArchiveLimit
    except FileNotFoundError:
        return []
    return run_ids


def recorded_time(value: str) -> datetime:
    # jsonschema's date-time checker is optional in the pinned dashboard environment.
    if not EVIDENCE_TIME.fullmatch(value):
        raise ValueError("Invalid evidence timestamp")
    return datetime.fromisoformat(value.upper().replace("Z", "+00:00"))


def validate_assertion_results(view: ResultView) -> None:
    recorded_time(view.started_at)
    recorded_time(view.finished_at)
    for assertion in view.scenarios:
        for timestamp in (assertion.started_at, assertion.finished_at):
            if timestamp is not None:
                recorded_time(timestamp)
        if assertion.outcome not in ("pass", "fail"):
            continue
        if assertion.started_at is None or assertion.finished_at is None or assertion.actual is None:
            raise ValueError("Incomplete HTTP assertion")
        if (assertion.actual == assertion.expected) != (assertion.outcome == "pass"):
            raise ValueError("Mismatched assertion outcome")


def read_archive(manager: Manager, contract: ResultContract) -> EvidenceArchive:
    directory = manager.directory
    run_ids = candidate_ids(directory)
    # Files may appear before the manager has accepted the runner's exit status.
    latest = manager.snapshot().latest
    archive = EvidenceArchive(reports=[])
    total_bytes = 0
    for run_id in run_ids:
        current = latest if latest and latest.run_id == run_id else None
        if current and current.status == "running":
            archive.pending_reports += 1
            continue
        if current and current.evidence_path is None:
            archive.invalid_reports += 1
            continue
        try:
            path = directory / "evidence" / (run_id + ".json")
            size = path.lstat().st_size
            if size > MAX_BYTES:
                raise ValueError("Oversized evidence")
            total_bytes += size
            if total_bytes > MAX_ARCHIVE_BYTES:
                raise ArchiveLimit
            report = load_report(directory, run_id)
            if current and report["exit_code"] != current.exit_code:
                raise ValueError("Evidence exit code mismatch")
            view = project_report(report, contract)
            validate_assertion_results(view)
            archive.reports.append(view)
        except (OSError, ValueError, ValidationError, KeyError, TypeError, RecursionError):
            archive.invalid_reports += 1
    return archive
