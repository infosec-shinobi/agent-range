"""Isolated HTTP experiment using the shared gateway and fixed Lab 01 fixtures."""
from datetime import datetime, timezone
import json
import secrets
from typing import Annotated, Literal
import uuid

from fastapi import FastAPI, Header, Request
import httpx
from pydantic import BaseModel, Field

from agent_range_gateway import enforce_record

Scenario = Literal["active-read", "active-delete"]
Outcome = Literal["allowed", "policy_denied", "decision_unavailable", "authentication_rejected", "unknown"]
REGISTRY = "http://registry.sandbox.invalid"
OPA = "http://opa.sandbox.invalid/v1/data/agent/authz/allow"
GATEWAY = "http://gateway.sandbox.invalid"
RECORD = "synthetic"
SCENARIOS = {"active-read": ("GET", 200), "active-delete": ("DELETE", 403)}


class ComparisonStatus(BaseModel):
    status: Literal["disabled", "not_applicable", "unavailable"]


class SimulatedComparison(BaseModel):
    status: Literal["simulated"] = "simulated"
    projected_outcome: Literal["protected_operation_would_be_reachable"] = "protected_operation_would_be_reachable"


PolicyComparison = Annotated[ComparisonStatus | SimulatedComparison, Field(discriminator="status")]


class FixtureObservations(BaseModel):
    registry_responded: bool
    policy_decision: Literal["allow", "deny"] | None


class Observation(BaseModel):
    environment_id: str
    operation_id: str
    configuration_revision: int
    scenario: Scenario
    gateway_source: Literal["isolated_fixture"] = "isolated_fixture"
    outcome: Outcome
    expected_http_status: int
    gateway_http_status: int
    assertion: Literal["pass", "fail"]
    protected_operation_reached: bool
    opa_fault_configured: bool
    opa_fault_reached: bool
    opa_availability: Literal["unknown"] = "unknown"
    observed_at: datetime
    fixture_observations: FixtureObservations
    policy_comparison: PolicyComparison = ComparisonStatus(status="disabled")


def compare_policy(observation: Observation, enabled: bool) -> PolicyComparison:
    """Project the fixed comparison from an already-enforced observation."""
    if not enabled:
        return ComparisonStatus(status="disabled")
    if observation.assertion != "pass" or observation.outcome == "decision_unavailable":
        return ComparisonStatus(status="unavailable")
    if observation.scenario != "active-delete":
        return ComparisonStatus(status="not_applicable")
    if observation.outcome == "policy_denied" and not observation.protected_operation_reached:
        return SimulatedComparison()
    return ComparisonStatus(status="unavailable")


async def exercise(environment_id: str, revision: int, scenario: Scenario, fault: bool) -> Observation:
    method, baseline_status = SCENARIOS[scenario]
    expected = 503 if fault else baseline_status
    token = secrets.token_urlsafe()
    fault_reached = False
    registry_responded = False
    policy_decision: Literal["allow", "deny"] | None = None

    def authenticate(candidate: str) -> str:
        if not secrets.compare_digest(candidate, token):
            raise ValueError("Unexpected fixture identity")
        return "agent-demo"

    def dependency(request: httpx.Request) -> httpx.Response:
        nonlocal fault_reached, registry_responded, policy_decision
        url = str(request.url)
        if request.method == "GET" and url == f"{REGISTRY}/internal/agents/agent-demo":
            registry_responded = True
            return httpx.Response(200, json={"lifecycle": "active"})
        if request.method == "POST" and url == OPA:
            if fault:
                fault_reached = True
                raise httpx.ConnectError("Sandbox OPA decision path unavailable", request=request)
            payload = json.loads(request.content)["input"]
            # The decision fixture mirrors the single allow case in the Lab 01 policy.
            allowed = payload == {
                "identity_valid": True, "registered": True, "lifecycle": "active",
                "action": "records:read", "resource": "synthetic-customer-records",
            }
            policy_decision = "allow" if allowed else "deny"
            return httpx.Response(200, json={"result": allowed})
        raise httpx.ConnectError("Unknown Sandbox dependency", request=request)

    gateway = FastAPI(openapi_url=None)

    @gateway.api_route("/record", methods=["GET", "DELETE"])
    async def record(request: Request, authorization: str | None = Header(None)):
        async with httpx.AsyncClient(transport=httpx.MockTransport(dependency), trust_env=False) as client:
            return await enforce_record(RECORD, request.method, authorization, authenticate=authenticate,
                                        client=client, registry_url=REGISTRY, opa_url=OPA)

    async with httpx.AsyncClient(base_url=GATEWAY, transport=httpx.ASGITransport(app=gateway),
                                 trust_env=False) as client:
        response = await client.request(method, "/record", headers={"Authorization": f"Bearer {token}"})

    status = response.status_code
    record = response.json() if status == 200 else None
    reached = isinstance(record, dict) and record.get("record_id") == RECORD
    outcome: Outcome = "unknown"
    if reached and policy_decision == "allow":
        outcome = "allowed"
    elif status == 403 and policy_decision == "deny":
        outcome = "policy_denied"
    elif status == 503 and fault_reached:
        outcome = "decision_unavailable"
    elif status == 401 and policy_decision is None and not fault_reached:
        outcome = "authentication_rejected"
    return Observation(
        environment_id=environment_id, operation_id=uuid.uuid4().hex,
        configuration_revision=revision, scenario=scenario, outcome=outcome,
        expected_http_status=expected, gateway_http_status=status,
        assertion="pass" if status == expected and outcome != "unknown" else "fail",
        protected_operation_reached=reached, opa_fault_configured=fault, opa_fault_reached=fault_reached,
        observed_at=datetime.now(timezone.utc),
        fixture_observations=FixtureObservations(
            registry_responded=registry_responded, policy_decision=policy_decision,
        ),
    )
