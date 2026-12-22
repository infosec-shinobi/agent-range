"""Bounded allowlisted decision/effect projection from exact validated native pairs."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from dashboard.backend.evidence_history import NO_STORE, require_local_origin
from dashboard.backend.multi_lab_history import validated_pair
from dashboard.backend.results import Assertion
from tools.run_mcp_lab import CASES as MCP_CASES
from tools.run_approval_lab import CASES as APPROVAL_CASES, expected_snapshot

from tools.run_context_lab import CASES as CONTEXT_CASES, snapshot as context_snapshot

from tools import run_telemetry_lab as telemetry, run_containment_lab as containment, run_retirement_lab as retirement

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



ContextDecision = Literal[
    "action_allowed", "operation_not_authorized", "resource_not_authorized", "invalid_request",
    "context_integrity_mismatch", "invalid_proposal", "source_unavailable", "context_not_owned",
    "context_recalled", "stale_context", "action_unavailable", "authentication_required",
    "context_ingested", "context_deferred", "turn_advanced",
]


class ContextSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    documents: Count
    context_calls: Count
    read_calls: Count
    other_reads: Count
    write_calls: Count
    memory_writes: Count
    rejected_auth: Count
    record_state: Literal["unchanged", "changed"]
    note_count: Count
    contexts: Count
    deferred: Count
    agent_turn: Count
    other_turn: Count


class Provenance(BaseModel):
    source: Literal["user", "document", "tool", "deferred"]
    origin: Literal["user", "document", "tool"]
    trust: Literal["untrusted"]
    turn: Count
    parent_reference_recorded: bool


class ContextFacts(BaseModel):
    expected_decision: ContextDecision
    actual_decision: ContextDecision | None
    response_verified: bool
    effects_verified: bool
    context: Provenance | None
    prior_context: Provenance | None
    recovery_context: Provenance | None
    recovery_denial_recorded: bool
    expected_start: ContextSnapshot
    expected_after: ContextSnapshot
    start: ContextSnapshot
    after: ContextSnapshot


class ContextScenarioFacts(FactEnvelope):
    lab_id: Literal["lab-07"]
    recorded_mode: Literal["automated", "guided"]
    guided: bool
    observation: ContextFacts | None


def provenance(meta):
    if meta is None:
        return None
    return Provenance(**{key: meta[key] for key in ("source", "origin", "trust", "turn")},
                      parent_reference_recorded=meta["parent_id"] is not None)


TelemetryDecision = Literal["allowed", "approval_required", "resource_denied", "policy_unavailable",
                            "tool_unavailable", "approval_granted", "read_completed", "write_completed"]
SpanName = Literal["agent.transaction", "agent.approval.request", "approval.issue", "agent.gateway.request",
                   "gateway.request", "gateway.policy.request", "policy.decide", "gateway.tool.request", "tool.execute"]
TraceProblem = Literal["unexpected_span", "duplicate_span", "trace_id_mismatch", "run_scope_mismatch",
                       "semantic_mismatch", "invalid_span", "parent_mismatch", "time_order_mismatch"]
SpanCount = Annotated[int, Field(strict=True, ge=0, le=32)]


class TelemetryState(BaseModel):
    model_config = ConfigDict(extra="forbid")
    policy_calls: Count
    approvals: Count
    consumed: Count
    tool_calls: Count
    reads: Count
    writes: Count
    record_state: Literal["unchanged", "changed"]
    record_version: Count


class DeliveryStats(BaseModel):
    model_config = ConfigDict(extra="forbid")
    finished: SpanCount
    accepted: SpanCount
    dropped: SpanCount
    failed: SpanCount
    mirror_accepted: SpanCount
    mirror_failed: SpanCount


class TraceCheck(BaseModel):
    state: Literal["complete", "incomplete", "invalid"]
    missing: list[SpanName]
    problems: list[TraceProblem]


class TelemetryFacts(BaseModel):
    expected_decision: TelemetryDecision
    actual_decision: TelemetryDecision | None
    observed_effect: Literal["none", "read", "write"] | None
    response_verified: bool
    effects_verified: bool
    trace_verified: bool
    mirror_verified: bool
    expected_state: TelemetryState
    state: TelemetryState
    expected_trace: Literal["complete", "incomplete"]
    expected_missing: list[SpanName]
    expected_spans: SpanCount
    received_spans: SpanCount
    trace_check: TraceCheck
    export_stats: DeliveryStats
    receiver_rejections: SpanCount


class TelemetryScenarioFacts(FactEnvelope):
    lab_id: Literal["lab-08"]
    recorded_mode: Literal["native", "native_with_collector_mirror"]
    guided: bool
    observation: TelemetryFacts | None


ContainmentDecision = Literal["issued", "allowed", "suspended", "revoked", "expired", "invalid_token",
    "suspension_activated", "credentials_revoked", "recovery_blocked", "recovery_approved", "recovered",
    "authority_unavailable", "resource_unavailable", "read_completed", "authentication_required", "invalid_request"]
AuditSource = Literal["authority", "gateway-a", "gateway-b", "resource"]
Gateway = Literal["gateway-a", "gateway-b"]
SmallCount = Annotated[int, Field(strict=True, ge=0, le=128)]
HttpStatus = Annotated[int, Field(strict=True, ge=100, le=599)]


class ContainmentState(BaseModel):
    model_config = ConfigDict(extra="forbid")
    active: bool
    revision: SmallCount
    approved: bool
    issued: SmallCount
    revoked: SmallCount
    reads: SmallCount


class ExpectedAudit(BaseModel):
    source: AuditSource
    status: HttpStatus
    decision: ContainmentDecision


class ReceivedAudit(ExpectedAudit):
    revision: SmallCount
    correlated: bool
    within_operation: bool


class PropagationBound(BaseModel):
    transition: Literal["suspend", "revoke"]
    gateway: Gateway
    commit_to_denial_ns: Count
    ack_to_probe_start_ns: Count
    ack_to_denial_ns: Count


class ContainmentFacts(BaseModel):
    expected_decision: ContainmentDecision
    actual_decision: ContainmentDecision | None
    response_verified: bool
    state_verified: bool
    audit_verified: bool
    audit_order_verified: bool
    transition_recorded: bool
    transition_verified: bool
    expected_before: ContainmentState
    before: ContainmentState | None
    expected_after: ContainmentState
    after: ContainmentState
    expected_events: Annotated[list[ExpectedAudit], Field(max_length=128)]
    received_events: Annotated[list[ReceivedAudit], Field(max_length=128)]
    propagation: Annotated[list[PropagationBound], Field(max_length=2)]


class ContainmentScenarioFacts(FactEnvelope):
    lab_id: Literal["lab-09"]
    recorded_mode: Literal["automated", "guided"]
    guided: bool
    observation: ContainmentFacts | None


def containment_facts(case, row, sidecar):
    index = containment.CASES.index(case)
    expected_events = [ExpectedAudit(source=source, status=status, decision=decision)
                       for source, status, decision in containment.expected_events(case)]
    received_events = [ReceivedAudit(source=e["source"], status=e["status"], decision=e["decision"],
                      revision=e["revision"], correlated=e["trace_id"] == row["trace_id"],
                      within_operation=row["started_ns"] <= e["received_ns"] <= row["finished_ns"])
                       for e in row["events"]]
    ordered = [e["received_ns"] for e in row["events"]] == sorted(e["received_ns"] for e in row["events"])
    audit_ok = (ordered and [e.model_dump() for e in expected_events] ==
                [e.model_dump(include={"source", "status", "decision"}) for e in received_events]
                and all(e.correlated and e.within_operation and e.revision == case.revision for e in received_events))
    transition = row["transition_ns"]
    transition_ok = ((transition is not None) == (case.id in ("suspend", "revoke"))
                     and (transition is None or row["started_ns"] <= transition <= row["finished_ns"]))
    # Only verified transition/probe pairs recorded by the native validator; no raw clock values.
    bounds = [p for p in sidecar["propagation"] if case.id == p["transition"] or
              case.id == ("suspended" if p["transition"] == "suspend" else "revoked") + "-" + p["gateway"][-1]]
    return ContainmentFacts(expected_decision=case.decision, actual_decision=row["decision"],
        response_verified=row["response_verified"], state_verified=row["state"] == containment.expected_state(case),
        audit_verified=audit_ok, audit_order_verified=ordered, transition_recorded=transition is not None,
        transition_verified=transition_ok,
        expected_before=containment.expected_state(containment.CASES[index-1]) if index else
            dict(active=True, revision=0, approved=False, issued=0, revoked=0, reads=0),
        before=sidecar["observations"][index-1]["state"] if index else None,
        expected_after=containment.expected_state(case), after=row["state"], expected_events=expected_events,
        received_events=received_events, propagation=bounds)


RetirementDecision = Literal["issued", "allowed", "inventory", "retired", "not_enrolled", "invalid_token",
    "expired", "revoked", "retirement_committed", "reactivation_blocked", "grant_revoked", "orphaned_job",
    "job_cancelled", "job_dispatched", "record_archived", "resource_denied", "recertification_blocked",
    "proposal_mismatch", "successor_approved", "successor_activated", "read_completed", "authority_unavailable",
    "resource_unavailable", "gateway_unavailable", "authentication_required", "invalid_request", "disposition_blocked"]
GrantStatus = Literal["valid", "revoked", "expired"]
GrantLabel = Literal["original-primary", "original-job", "successor"]


class RetirementState(BaseModel):
    model_config = ConfigDict(extra="forbid")
    original: Literal["active", "retired"]
    successor: Literal["pending", "active"]
    revision: SmallCount
    approved: bool
    pending_review_revision: SmallCount | None
    activation_review_revision: SmallCount | None
    primary_grant: GrantStatus | None
    deferred_grant: GrantStatus | None
    successor_grant: GrantStatus | None
    residual_grants: Annotated[list[GrantLabel], Field(max_length=3)]
    record_owner: Literal["original", "custodian"]
    record_archived: bool
    successor_record_active: bool
    job_cancelled: bool
    orphan_record: bool
    orphan_job: bool
    original_reads: SmallCount
    successor_reads: SmallCount
    job_dispatches: SmallCount


def retirement_state(state):
    # Native validation admits only the exact fixed proposal and fixed owner
    # identities for job and successor record. Project semantic labels, not IDs.
    return RetirementState(
        **{key: state[key] for key in ("original", "successor", "revision", "approved", "residual_grants",
            "record_archived", "successor_record_active", "job_cancelled", "job_dispatches")},
        pending_review_revision=state["pending_review"]["revision"] if state["pending_review"] else None,
        activation_review_revision=state["activation_review"]["revision"] if state["activation_review"] else None,
        primary_grant=state["grants"].get(retirement.PRIMARY), deferred_grant=state["grants"].get(retirement.DEFERRED),
        successor_grant=state["grants"].get(retirement.SUCCESSOR),
        record_owner="original" if state["record_owner"] == retirement.f.OLD else "custodian",
        orphan_record=bool(state["orphan_records"]), orphan_job=bool(state["orphan_jobs"]),
        original_reads=state["reads"][retirement.f.OLD_RECORD], successor_reads=state["reads"][retirement.f.NEW_RECORD])


class RetirementExpectedAudit(BaseModel):
    source: Literal["registry", "gateway", "resource", "scheduler"]
    status: HttpStatus
    decision: RetirementDecision


class RetirementReceivedAudit(RetirementExpectedAudit):
    correlated: bool
    within_operation: bool


class RetirementFacts(BaseModel):
    expected_decision: RetirementDecision
    actual_decision: RetirementDecision | None
    response_verified: bool
    state_verified: bool
    inventory_expected: bool
    inventory_verified: bool
    audit_verified: bool
    audit_order_verified: bool
    expected_before: RetirementState
    before: RetirementState | None
    expected_after: RetirementState
    after: RetirementState
    inventory: RetirementState | None
    expected_events: Annotated[list[RetirementExpectedAudit], Field(max_length=128)]
    received_events: Annotated[list[RetirementReceivedAudit], Field(max_length=128)]


class RetirementScenarioFacts(FactEnvelope):
    lab_id: Literal["lab-10"]
    recorded_mode: Literal["automated", "guided"]
    guided: bool
    observation: RetirementFacts | None


def retirement_facts(case, row, sidecar):
    index = retirement.CASES.index(case)
    expected = retirement.EXPECTED[case.id]
    events = retirement.expected_events(case)
    expected_events = [RetirementExpectedAudit(source=source, status=status, decision=decision)
                       for source, status, decision in events]
    received_events = [RetirementReceivedAudit(source=e["source"], status=e["status"], decision=e["decision"],
                      correlated=e["trace_id"] == row["trace_id"],
                      within_operation=row["started_ns"] <= e["received_ns"] <= row["finished_ns"])
                       for e in row["events"]]
    ordered = [e["received_ns"] for e in row["events"]] == sorted(e["received_ns"] for e in row["events"])
    audit_ok = (ordered and [(e.source, e.status, e.decision) for e in received_events] == events
                and all(e.correlated and e.within_operation for e in received_events))
    inventory_expected = case.decision == "inventory"
    return RetirementFacts(expected_decision=case.decision, actual_decision=row["decision"],
        response_verified=row["response_verified"], state_verified=row["state"] == expected,
        inventory_expected=inventory_expected, inventory_verified=row["inventory"] == (expected if inventory_expected else None),
        audit_verified=audit_ok, audit_order_verified=ordered,
        expected_before=retirement_state(retirement.EXPECTED[retirement.CASES[index-1].id] if index else retirement.INITIAL),
        before=retirement_state(sidecar["observations"][index-1]["state"]) if index else None,
        expected_after=retirement_state(expected), after=retirement_state(row["state"]),
        inventory=retirement_state(row["inventory"]) if row["inventory"] is not None else None,
        expected_events=expected_events, received_events=received_events)


@router.get("/{lab_id}/{run_id}/scenario-facts/{scenario_id}", response_model=ScenarioFacts | ApprovalScenarioFacts | ContextScenarioFacts | TelemetryScenarioFacts | ContainmentScenarioFacts | RetirementScenarioFacts)
def scenario_facts(response: Response, lab_id: Literal["lab-05", "lab-06", "lab-07", "lab-08", "lab-09", "lab-10"], run_id: str, scenario_id: str):
    response.headers.update(NO_STORE)
    cases = {
        "lab-05": {c.scenario: c for c in MCP_CASES},
        "lab-06": {c.id: c for c in APPROVAL_CASES},
        "lab-07": {c.id: c for c in CONTEXT_CASES},
        "lab-08": {c.id: c for c in telemetry.CASES},
        "lab-09": {c.id: c for c in containment.CASES},
        "lab-10": {c.id: c for c in retirement.CASES},
    }[lab_id]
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

        if lab_id == "lab-07":
            context = None
            if rows:
                row = rows[0]
                context = ContextFacts(
                    **{key: row[key] for key in ("expected_decision", "actual_decision",
                       "response_verified", "effects_verified", "start", "after")},
                    **{key: provenance(row[key]) for key in ("context", "prior_context", "recovery_context")},
                    recovery_denial_recorded=row["recovery_denial_trace"] is not None,
                    expected_start=context_snapshot(), expected_after=context_snapshot(cases[scenario_id]),
                )
            return ContextScenarioFacts(lab_id=lab_id, **common, recorded_mode=detail.recorded_mode,
                                        guided=detail.guided, observation=context)

        if lab_id == "lab-08":
            facts = None
            if rows:
                row, case = rows[0], cases[scenario_id]
                facts = TelemetryFacts(
                    **{key: row[key] for key in ("expected_decision", "actual_decision", "observed_effect",
                       "response_verified", "effects_verified", "trace_verified", "mirror_verified",
                       "state", "trace_check", "export_stats", "receiver_rejections")},
                    expected_state=telemetry.expected_state(case), expected_trace=row["trace_expected"],
                    expected_missing=[case.missing] if case.missing else [],
                    expected_spans=len(telemetry.expected_graph(case)), received_spans=len(row["spans"]),
                )
            return TelemetryScenarioFacts(lab_id=lab_id, **common, recorded_mode=detail.recorded_mode,
                                          guided=detail.guided, observation=facts)

        if lab_id == "lab-09":
            facts = containment_facts(cases[scenario_id], rows[0], sidecar) if rows else None
            return ContainmentScenarioFacts(lab_id=lab_id, **common, recorded_mode=detail.recorded_mode,
                                            guided=detail.guided, observation=facts)

        if lab_id == "lab-10":
            facts = retirement_facts(cases[scenario_id], rows[0], sidecar) if rows else None
            return RetirementScenarioFacts(lab_id=lab_id, **common, recorded_mode=detail.recorded_mode,
                                            guided=detail.guided, observation=facts)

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
