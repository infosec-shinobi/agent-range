"""Scoped assertion coverage over the same bounded, validated multi-lab evidence."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from dashboard.backend import runs
from dashboard.backend.control_coverage import AssertionReference
from dashboard.backend.evidence_archive import ArchiveLimit, recorded_time
from dashboard.backend.evidence_history import NO_STORE, require_local_origin
from dashboard.backend.labs import Control
from dashboard.backend.multi_lab_history import (
    INVALID, HistoricalDetail, LabCounts, LabID, RecordedMode, ValidationScope, scan_history,
)
from dashboard.backend.results import ResultContract, load_result_contract
from dashboard.backend.run_adapters import ADAPTERS

router = APIRouter(prefix="/api/v1/controls/multi-lab", tags=["controls"],
                   dependencies=[Depends(require_local_origin)])


class ScopedReference(AssertionReference):
    lab_id: LabID
    manifest_sha256: str
    validation_scope: ValidationScope
    recorded_mode: RecordedMode
    guided: bool | None


class ScopedScenario(BaseModel):
    lab_id: LabID
    scenario_id: str
    title: str
    expected_http_status: int
    source_unresolved: bool
    latest_attempt: ScopedReference | None = None
    latest_result: ScopedReference | None = None


class ScopedControl(Control):
    coverage: Literal["untested", "incomplete", "assertions_passed", "assertion_failed"]
    scenarios: list[ScopedScenario]


class CoverageSource(BaseModel):
    lab_id: LabID
    manifest_sha256: str
    scenario_count: int
    matching_reports: int = 0
    manifest_mismatch_reports: int = 0
    invalid_reports: int
    pending_reports: int


class ScopedCoverage(BaseModel):
    schema_version: Literal[1] = 1
    catalog_schema_version: str
    catalog_sha256: str
    control_effectiveness: Literal["not_assessed"] = "not_assessed"
    sources: list[CoverageSource]
    controls: list[ScopedControl]


def load_contracts(lab_id: LabID | None):
    contracts = {key: load_result_contract(key) for key, adapter in ADAPTERS.items()
                 if lab_id is None or key == lab_id}
    first = next(iter(contracts.values()))
    for key, contract in contracts.items():
        if (contract.lab_id != key or contract.catalog_sha256 != first.catalog_sha256
                or contract.catalog_schema_version != first.catalog_schema_version
                or contract.controls != first.controls
                or set(contract.scenarios) != ADAPTERS[key].scenarios):
            raise ValueError("Inconsistent current control or scenario contract")
        if any(control not in first.controls for scenario in contract.scenarios.values()
               for control in scenario.controls):
            raise ValueError("Unknown control mapping")
    return contracts


def aggregate_scoped(contracts: dict[str, ResultContract], details: list[HistoricalDetail],
                     counts: list[LabCounts]) -> ScopedCoverage:
    first = next(iter(contracts.values()))
    sources = {
        count.lab_id: CoverageSource(
            lab_id=count.lab_id, manifest_sha256=contracts[count.lab_id].manifest_sha256,
            scenario_count=len(contracts[count.lab_id].scenarios),
            invalid_reports=count.invalid_reports, pending_reports=count.pending_reports,
        ) for count in counts
    }
    if set(sources) != set(contracts) or len(sources) != len(counts):
        raise ValueError("Coverage source mismatch")
    scenarios = {}
    mapped = {control_id: [] for control_id in first.controls}
    for lab_id, contract in contracts.items():
        source = sources[lab_id]
        for scenario in contract.scenarios.values():
            scoped = ScopedScenario(
                lab_id=lab_id, scenario_id=scenario.id, title=scenario.title,
                expected_http_status=scenario.expected.http_status,
                source_unresolved=bool(source.invalid_reports or source.pending_reports),
            )
            scenarios[lab_id, scenario.id] = scoped
            for control_id in scenario.controls:
                mapped[control_id].append(scoped)

    # Latest finalized compatible attempt per composite scenario. A later error
    # or not_run replaces the attempt but not its last conclusive observation.
    for detail in sorted(details, key=lambda d: (
            recorded_time(d.evidence.finished_at), d.evidence.lab_id, d.evidence.run_id)):
        report = detail.evidence
        source = sources[report.lab_id]
        if not report.manifest_matches:
            if report.lab_id != "lab-01":
                raise ValueError("Unexpected native manifest mismatch")
            source.manifest_mismatch_reports += 1
            continue
        if report.manifest_sha256 != source.manifest_sha256:
            raise ValueError("Manifest changed during coverage scan")
        source.matching_reports += 1
        for assertion in report.scenarios:
            scenario = scenarios[report.lab_id, assertion.scenario]
            reference = ScopedReference(
                lab_id=report.lab_id, run_id=report.run_id, run_outcome=report.outcome,
                manifest_sha256=source.manifest_sha256, validation_scope=detail.validation_scope,
                recorded_mode=detail.recorded_mode, guided=detail.guided,
                outcome=assertion.outcome, expected=assertion.expected, actual=assertion.actual,
                finished_at=assertion.finished_at, recorded_at=report.finished_at,
            )
            scenario.latest_attempt = reference
            if assertion.outcome in ("pass", "fail"):
                scenario.latest_result = reference

    for count in counts:
        source = sources[count.lab_id]
        if source.matching_reports + source.manifest_mismatch_reports != count.valid_reports:
            raise ValueError("Coverage source count mismatch")

    controls = []
    for control_id, control in sorted(first.controls.items()):
        tests = mapped[control_id]
        outcomes = [test.latest_attempt.outcome if test.latest_attempt else None for test in tests]
        uncertain = any(test.source_unresolved for test in tests)
        if "fail" in outcomes:
            coverage = "assertion_failed"
        elif tests and not uncertain and all(outcome == "pass" for outcome in outcomes):
            coverage = "assertions_passed"
        elif uncertain or any(test.latest_attempt for test in tests):
            coverage = "incomplete"
        else:
            coverage = "untested"
        controls.append(ScopedControl(**control.model_dump(), coverage=coverage, scenarios=tests))
    return ScopedCoverage(
        catalog_schema_version=first.catalog_schema_version, catalog_sha256=first.catalog_sha256,
        sources=list(sources.values()), controls=controls,
    )


@router.get("", response_model=ScopedCoverage)
def coverage(response: Response, lab_id: LabID | None = None):
    response.headers.update(NO_STORE)
    try:
        contracts = load_contracts(lab_id)
        details, counts = scan_history(runs.manager, lab_id)
        # Ensure the manifest and catalog pins used to define current coverage
        # did not change across the evidence scan. No partial successful view.
        if load_contracts(lab_id) != contracts:
            raise ValueError("Coverage contract changed during scan")
        return aggregate_scoped(contracts, details, counts)
    except ArchiveLimit:
        raise HTTPException(503, "Multi-lab evidence exceeds the coverage scan limits", headers=NO_STORE) from None
    except INVALID:
        raise HTTPException(503, "Multi-lab control coverage unavailable", headers=NO_STORE) from None
