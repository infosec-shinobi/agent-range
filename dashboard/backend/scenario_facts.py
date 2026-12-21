"""Bounded allowlisted decision/effect projection from exact validated native pairs."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from dashboard.backend.evidence_history import NO_STORE, require_local_origin
from dashboard.backend.multi_lab_history import validated_pair
from dashboard.backend.results import Assertion
from tools.run_mcp_lab import CASES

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


class ScenarioFacts(BaseModel):
    schema_version: Literal[1] = 1
    lab_id: Literal["lab-05"]
    run_id: str
    manifest_sha256: str
    run_finished_at: str
    run_outcome: Literal["pass", "fail", "error"]
    validation_scope: Literal["native_report_pair"] = "native_report_pair"
    recorded_mode: Literal["not_recorded"] = "not_recorded"
    guided: None = None
    assertion: Assertion
    observation: McpFacts | None


@router.get("/{lab_id}/{run_id}/scenario-facts/{scenario_id}", response_model=ScenarioFacts)
def scenario_facts(response: Response, lab_id: Literal["lab-05"], run_id: str, scenario_id: str):
    response.headers.update(NO_STORE)
    if scenario_id not in {case.scenario for case in CASES}:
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
        observation = None
        if rows:
            row = rows[0]
            observation = McpFacts(**{key: row[key] for key in McpFacts.model_fields})
        return ScenarioFacts(lab_id=lab_id, run_id=run_id, manifest_sha256=view.manifest_sha256,
                             run_finished_at=view.finished_at, run_outcome=view.outcome,
                             assertion=assertion, observation=observation)
    except (ValueError, KeyError, TypeError, ValidationError):
        raise HTTPException(422, "Scenario facts invalid or unavailable", headers=NO_STORE) from None
