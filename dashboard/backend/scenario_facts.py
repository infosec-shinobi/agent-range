"""Bounded allowlisted decision/effect projection from exact validated native pairs."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from dashboard.backend.evidence_history import NO_STORE, require_local_origin
from dashboard.backend.multi_lab_history import validated_pair
from dashboard.backend.results import Assertion
from tools.run_mcp_lab import CASES as MCP_CASES
from tools.run_approval_lab import CASES as APPROVAL_CASES, expected_snapshot

router = APIRouter(prefix="/api/v1/evidence/multi-lab", tags=["evidence"],
                   dependencies=[Depends(require_local_origin)])

# Only fixed scalar fields are projected. No trace IDs, raw bodies, endpoint
# addresses, descriptors, capabilities, configuration or arbitrary sidecar keys.
Count = Annotated[int, Field(strict=True, ge=0, le=2**53 - 1)]
Decision = Literal[
    "discovery_allowed", "invocation_allowed", "tool_not_approved", "endpoint_not_approved",
    "invalid_arguments", "resource_not_approved", "tool_definition_mismatch", "server_identity_mismatch",
    "dependency_unavailable", "authentication_required",
]


class Counters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requests: Count
    calls: Count
    reads: Count
    inspections: Count
    rejected_auth: Count


class McpFacts(BaseModel):
    expected_decision: Decision
    actual_decision: Decision | None
    response_verified: bool
    effects_verified: bool
    expected_counters: Counters
    actual_counters: Counters
    unregistered_endpoint_counters: Counters


class FactEnvelope(BaseModel):
    schema_version: Literal[1] = 1
    run_id: str
    manifest_sha256: str
    run_finished_at: str
    run_outcome: Literal["pass", "fail", "error"]
    validation_scope: Literal["native_report_pair"] = "native_report_pair"
    assertion: Assertion


class ScenarioFacts(FactEnvelope):
    lab_id: Literal["lab-05"]
    recorded_mode: Literal["not_recorded"] = "not_recorded"
    guided: None = None
    observation: McpFacts | None


ApprovalDecision = Literal[
    "trusted_preview", "invalid_action", "approval_required", "role_not_authorized",
    "preview_digest_mismatch", "action_mismatch", "subject_mismatch", "approval_expired",
    "approval_revoked", "authentication_required", "execution_allowed", "approval_consumed",
    "stale_preview", "dependency_unavailable", "preview_created", "approval_granted", "approval_not_pending",
]


class RecordSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    attempts: Count
    mutations: Count
    rejected_auth: Count
    status: Literal["pending", "reviewed", "held"]
    version: Count


class ApprovalFacts(BaseModel):
    expected_decision: ApprovalDecision
    actual_decision: ApprovalDecision | None
    response_verified: bool
    effects_verified: bool
    reviewer_verified: bool
    preview_reference_recorded: bool
    approval_reference_recorded: bool
    reviewer_reference_recorded: bool
    expected_start: RecordSnapshot
    expected_before: RecordSnapshot
    expected_after: RecordSnapshot
    start: RecordSnapshot
    before: RecordSnapshot
    after: RecordSnapshot


class ApprovalScenarioFacts(FactEnvelope):
    lab_id: Literal["lab-06"]
    recorded_mode: Literal["scripted_reviewer", "guided_terminal_reviewer"]
    guided: bool
    observation: ApprovalFacts | None



@router.get("/{lab_id}/{run_id}/scenario-facts/{scenario_id}", response_model=ScenarioFacts | ApprovalScenarioFacts)
def scenario_facts(response: Response, lab_id: Literal["lab-05", "lab-06"], run_id: str, scenario_id: str):
    response.headers.update(NO_STORE)
    cases = {c.scenario: c for c in MCP_CASES} if lab_id == "lab-05" else {c.id: c for c in APPROVAL_CASES}
    if scenario_id not in cases:
        raise HTTPException(404, "Scenario facts not supported", headers=NO_STORE)
    detail, sidecar = validated_pair(lab_id, run_id)
    view = detail.evidence
    try:
        if not view.manifest_matches or view.manifest_sha256 is None:
            raise ValueError("Manifest mismatch")
        assertion, = [row for row in view.scenarios if row.scenario == scenario_id]
        rows = [row for row in sidecar["observations"] if row["scenario"] == scenario_id]
        if len(rows) != int(assertion.actual is not None):
            raise ValueError("Observation presence mismatch")
        common = dict(run_id=run_id, manifest_sha256=view.manifest_sha256,
                      run_finished_at=view.finished_at, run_outcome=view.outcome, assertion=assertion)
        if lab_id == "lab-05":
            observation = McpFacts(**{key: rows[0][key] for key in McpFacts.model_fields}) if rows else None
            return ScenarioFacts(lab_id=lab_id, **common, observation=observation)

        approval = None
        if rows:
            case = cases[scenario_id]
            row = rows[0]
            # Preserve only existence of reference fields, never IDs, digests or principal names.
            approval = ApprovalFacts(
                **{key: row[key] for key in ("expected_decision", "actual_decision",
                   "response_verified", "effects_verified", "reviewer_verified", "start", "before", "after")},
                preview_reference_recorded=row["preview_sha256"] is not None,
                approval_reference_recorded=row["approval_id"] is not None,
                reviewer_reference_recorded=row["reviewer"] is not None,
                expected_start=expected_snapshot(0, 0),
                expected_before=expected_snapshot(case.setup_attempts, case.setup_writes),
                expected_after=expected_snapshot(case.attempts, case.writes, case.rejected),
            )
        return ApprovalScenarioFacts(lab_id=lab_id, **common, recorded_mode=detail.recorded_mode,
                                     guided=detail.guided, observation=approval)
    except (ValueError, KeyError, TypeError, ValidationError):
        raise HTTPException(422, "Scenario facts invalid or unavailable", headers=NO_STORE) from None
