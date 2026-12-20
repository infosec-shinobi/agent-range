"""Bounded discovery of validated local run reports."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
import hashlib
from pathlib import Path
import os
import re
from typing import TYPE_CHECKING

from jsonschema import ValidationError

from dashboard.backend.results import (
    MAX_BYTES, RUN_ID_PATTERN, ResultContract, ResultView, linked, read_report, project_report,
)
if TYPE_CHECKING:
    from dashboard.backend.runs import Manager, Run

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


def file_identity(info: os.stat_result) -> tuple[int, ...]:
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_nlink


@dataclass(frozen=True)
class ReportSource:
    identity: tuple[int, ...]
    digest: str
    size: int
    link_count: int


@dataclass
class EvidenceArchive:
    reports: list[ResultView]
    invalid_reports: int = 0
    pending_reports: int = 0
    sources: dict[str, ReportSource] = field(default_factory=dict)


def candidate_ids(directory: Path, *, retention: bool = False) -> list[str]:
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
                    if not retention and len(run_ids) > MAX_REPORTS:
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
    run_ids = candidate_ids(manager.directory)
    # Files may appear before the manager has accepted the runner's exit status.
    return inspect_archive(manager.directory, contract, run_ids, manager.snapshot().latest)


def inspect_archive(directory: Path, contract: ResultContract, run_ids: list[str],
                    latest: Run | None, *, fingerprints: bool = False) -> EvidenceArchive:
    archive = EvidenceArchive(reports=[])
    total_bytes = 0
    for run_id in run_ids:
        current = latest if latest and latest.lab_id == contract.lab_id and latest.run_id == run_id else None
        if current and current.status == "running":
            archive.pending_reports += 1
            continue
        if current and current.evidence_path is None:
            archive.invalid_reports += 1
            continue
        try:
            path = directory / "evidence" / (run_id + ".json")
            stat = path.lstat()
            if stat.st_size > MAX_BYTES:
                raise ValueError("Oversized evidence")
            total_bytes += stat.st_size
            if total_bytes > MAX_ARCHIVE_BYTES:
                raise ArchiveLimit
            report, raw = read_report(directory, run_id)
            if current and report["exit_code"] != current.exit_code:
                raise ValueError("Evidence exit code mismatch")
            view = project_report(report, contract)
            validate_assertion_results(view)
            if fingerprints:
                identity = file_identity(stat)
                if file_identity(path.lstat()) != identity:
                    raise ValueError("Evidence changed during scan")
                archive.sources[run_id] = ReportSource(identity, hashlib.sha256(raw).hexdigest(),
                                                       len(raw), stat.st_nlink)
            archive.reports.append(view)
        except (OSError, ValueError, ValidationError, KeyError, TypeError, RecursionError):
            archive.invalid_reports += 1
    return archive
