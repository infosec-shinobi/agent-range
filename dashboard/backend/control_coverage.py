"""Read-only projection of saved assertions into the current control catalog."""
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel
from yaml import YAMLError

from dashboard.backend import runs
from dashboard.backend.evidence_archive import ArchiveLimit, EvidenceArchive, read_archive, recorded_time
from dashboard.backend.local_requests import ORIGINS
from dashboard.backend.labs import Control
from dashboard.backend.results import ResultContract, load_result_contract

router = APIRouter(prefix="/api/v1/controls", tags=["controls"])


class AssertionReference(BaseModel):
    run_id: str
    run_outcome: Literal["pass", "fail", "error"]
    outcome: Literal["pass", "fail", "error", "not_run"]
    expected: int
    actual: int | None
    finished_at: str | None
    recorded_at: str


class ScenarioCoverage(BaseModel):
    lab_id: Literal["lab-01"] = "lab-01"
    scenario_id: str
    title: str
    expected_http_status: int
    latest_attempt: AssertionReference | None = None
    latest_result: AssertionReference | None = None


class ControlCoverage(Control):
    coverage: Literal["untested", "incomplete", "assertions_passed", "assertion_failed"]
    scenarios: list[ScenarioCoverage]


class CoverageView(BaseModel):
    schema_version: Literal[1] = 1
    manifest_sha256: str
    catalog_schema_version: str
    catalog_sha256: str
    control_effectiveness: Literal["not_assessed"] = "not_assessed"
    matching_reports: int
    manifest_mismatch_reports: int
    invalid_reports: int
    pending_reports: int
    controls: list[ControlCoverage]


def aggregate_coverage(contract: ResultContract, archive: EvidenceArchive) -> CoverageView:
    scenarios = {
        scenario.id: ScenarioCoverage(
            scenario_id=scenario.id, title=scenario.title, expected_http_status=scenario.expected.http_status,
        )
        for scenario in contract.scenarios.values()
    }
    matching = [report for report in archive.reports if report.manifest_matches]
    # Latest finalized report wins, independently for each scenario. UUID breaks timestamp ties.
    for report in sorted(matching, key=lambda report: (recorded_time(report.finished_at), report.run_id)):
        for assertion in report.scenarios:
            scenario = scenarios[assertion.scenario]
            reference = AssertionReference(
                run_id=report.run_id, run_outcome=report.outcome, outcome=assertion.outcome,
                expected=assertion.expected, actual=assertion.actual,
                finished_at=assertion.finished_at, recorded_at=report.finished_at,
            )
            scenario.latest_attempt = reference
            if assertion.outcome in ("pass", "fail"):
                scenario.latest_result = reference

    mapped = {control_id: [] for control_id in contract.controls}
    for scenario in contract.scenarios.values():
        for control_id in scenario.controls:
            mapped[control_id].append(scenarios[scenario.id])

    controls = []
    for control_id, control in sorted(contract.controls.items()):
        tests = mapped[control_id]
        outcomes = [test.latest_attempt.outcome if test.latest_attempt else None for test in tests]
        if "fail" in outcomes:
            coverage = "assertion_failed"
        elif tests and all(outcome == "pass" for outcome in outcomes):
            coverage = "assertions_passed"
        elif any(test.latest_result for test in tests):
            coverage = "incomplete"
        else:
            coverage = "untested"
        controls.append(ControlCoverage(**control.model_dump(), coverage=coverage, scenarios=tests))

    return CoverageView(
        manifest_sha256=contract.manifest_sha256,
        catalog_schema_version=contract.catalog_schema_version,
        catalog_sha256=contract.catalog_sha256,
        matching_reports=len(matching),
        manifest_mismatch_reports=len(archive.reports) - len(matching),
        invalid_reports=archive.invalid_reports,
        pending_reports=archive.pending_reports,
        controls=controls,
    )


@router.get("", response_model=CoverageView)
def control_coverage(request: Request, response: Response):
    headers = {"Cache-Control": "no-store"}
    response.headers.update(headers)
    origin = request.headers.get("origin")
    if origin is not None and origin not in ORIGINS:
        raise HTTPException(403, "Origin rejected", headers=headers)

    try:
        contract = load_result_contract()
        return aggregate_coverage(contract, read_archive(runs.manager, contract))
    except ArchiveLimit:
        raise HTTPException(503, "Evidence archive exceeds the coverage scan limits", headers=headers) from None
    except (OSError, ValueError, TypeError, KeyError, RecursionError, YAMLError):
        raise HTTPException(503, "Control coverage unavailable", headers=headers) from None
