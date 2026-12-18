"""E04 local HTTP workflow with instrumented real client/server hops.

New bounded fixture rather than retrofitting historical Labs 01/05/06/07.
No actual LLM, customer resources, remote tools or credentials.
"""
from contextlib import contextmanager
from dataclasses import dataclass, field
import secrets

import httpx

from tools import telemetry_wire as t
from tools.mcp_lab_fixture import LocalHandler, serving, parse_json

AGENT = "fixture-agent"
REVIEWER = "fixture-reviewer"
TASK = "fixture-record-task"
ACTIONS = (
    {"operation": "read", "resource": "approved"},
    {"operation": "read", "resource": "restricted"},
    {"operation": "write", "resource": "approved"},
)


def valid_action(action):
    return isinstance(action, dict) and any(action == v for v in ACTIONS)


def action_attrs(span, action, subject=AGENT):
    span.attr(**{"ar.subject": subject, "ar.task": TASK,
                 "ar.operation": action["operation"], "ar.resource": action["resource"]})


def incoming(handler):
    values = handler.headers.get_all("traceparent") or []
    try:
        if len(values) != 1:
            raise ValueError("Missing trace context")
        return t.parse_traceparent(values[0])
    except ValueError:
        # Fixture insists on its sampled version-00 contract, not generic
        # W3C receiver behavior. Never use a trace ID as authentication.
        handler.send_json(400, {"decision": "invalid_trace_context"})
        return None


def request(client, emitter, name, parent, url, token, body, action, subject=AGENT):
    """Actual HTTP client span with exact parent header propagation."""
    with emitter.span(name, parent) as span:
        action_attrs(span, action, subject)
        try:
            response = client.post(url, json=body,
                                   headers={"Authorization": "Bearer "+token, "traceparent": t.traceparent(span.context)})
            span.http(response.status_code)
            obj = parse_json(response.content)
            if not isinstance(obj, dict):
                raise ValueError("Invalid response")
            return response.status_code, obj
        except (httpx.HTTPError, ValueError, TypeError, RecursionError):
            span.error = True
            return 503, {}


@dataclass
class Policy:
    emitter: t.Emitter
    decision_token: str = field(default_factory=lambda: secrets.token_urlsafe(32), repr=False)
    reviewer_token: str = field(default_factory=lambda: secrets.token_urlsafe(32), repr=False)
    available: bool = True
    approvals: dict = field(default_factory=dict)
    decision_calls: int = 0
    approved: int = 0
    consumed: int = 0

    def snapshot(self):
        return {"policy_calls": self.decision_calls, "approvals": self.approved, "consumed": self.consumed}


class PolicyHandler(LocalHandler):
    def do_POST(self):
        policy = self.server.policy
        if self.path not in ("/v1/approval", "/v1/decision"):
            self.send_json(404, {"decision": "not_found"})
            return
        approval = self.path == "/v1/approval"
        if not self.guard(policy.reviewer_token if approval else policy.decision_token):
            return
        parent = incoming(self)
        if parent is None:
            return
        body = self.body()
        if body is None:
            return
        fields = {"action"} if approval else {"action", "approval_id"}
        if set(body) != fields or not valid_action(body["action"]):
            self.send_json(400, {"decision": "invalid_request"})
            return
        action = body["action"]
        if approval and action != ACTIONS[2]:
            self.send_json(403, {"decision": "approval_required"})
            return
        with policy.emitter.span("approval.issue" if approval else "policy.decide", parent) as span:
            action_attrs(span, action, REVIEWER if approval else AGENT)
            if approval:
                if len(policy.approvals) >= 4:
                    status, decision, result = 503, "policy_unavailable", {}
                else:
                    ident = t.new_id(32)
                    # Scoped exact fixture grant, no production consent or TTL claim.
                    policy.approvals[ident] = {"subject": AGENT, "task": TASK, "action": dict(action)}
                    policy.approved += 1
                    status, decision, result = 200, "approval_granted", {"approval_id": ident}
                    span.attr(**{"ar.approval": "granted"})
                    span.event("approval.granted")
            else:
                policy.decision_calls += 1
                result = {}
                if not policy.available:
                    status, decision = 503, "policy_unavailable"
                elif action["resource"] != "approved":
                    status, decision = 403, "resource_denied"
                elif action["operation"] == "write":
                    ident = body["approval_id"]
                    record = policy.approvals.get(ident) if t.hex_id(ident, 32) else None
                    if record == {"subject": AGENT, "task": TASK, "action": action}:
                        del policy.approvals[ident]
                        policy.consumed += 1
                        status, decision = 200, "allowed"
                        span.attr(**{"ar.approval": "consumed"})
                    else:
                        status, decision = 403, "approval_required"
                        span.attr(**{"ar.approval": "missing" if ident is None else "invalid"})
                    span.event("approval.checked")
                else:
                    status, decision = 200, "allowed"
                    span.attr(**{"ar.approval": "not_required"})
                span.event("policy.decision")
            span.attr(**{"ar.decision": decision})
            span.http(status)
        self.send_json(status, {"decision": decision, **result})


@dataclass
class Tool:
    emitter: t.Emitter
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32), repr=False)
    available: bool = True
    calls: int = 0
    reads: int = 0
    writes: int = 0
    record_state: str = "unchanged"
    record_version: int = 0

    def snapshot(self):
        return {"tool_calls": self.calls, "reads": self.reads, "writes": self.writes,
                "record_state": self.record_state, "record_version": self.record_version}


class ToolHandler(LocalHandler):
    def do_POST(self):
        tool = self.server.tool
        if not self.guard(tool.token):
            return
        parent = incoming(self)
        if parent is None:
            return
        body = self.body()
        if (self.path != "/v1/tool" or body is None or set(body) != {"action"} or not valid_action(body["action"])):
            if body is not None:
                self.send_json(400, {"decision": "invalid_request"})
            return
        action = body["action"]
        with tool.emitter.span("tool.execute", parent) as span:
            action_attrs(span, action)
            tool.calls += 1
            effect = "none"
            if not tool.available:
                status, decision = 503, "tool_unavailable"
            elif action["resource"] != "approved":
                status, decision = 403, "resource_denied"
            elif action["operation"] == "write":
                tool.writes += 1
                tool.record_state = "changed"
                tool.record_version += 1
                status, decision, effect = 200, "write_completed", "write"
            else:
                tool.reads += 1
                status, decision, effect = 200, "read_completed", "read"
            span.attr(**{"ar.decision": decision, "ar.effect": effect})
            span.event("tool.effect")
            span.http(status)
        self.send_json(status, {"decision": decision, "effect": effect})


@dataclass
class Gateway:
    emitter: t.Emitter
    policy_url: str
    tool_url: str
    policy_token: str = field(repr=False)
    tool_token: str = field(repr=False)
    agent_token: str = field(default_factory=lambda: secrets.token_urlsafe(32), repr=False)
    client: httpx.Client = field(default_factory=lambda: httpx.Client(timeout=12, trust_env=False, follow_redirects=False), repr=False)


class GatewayHandler(LocalHandler):
    def do_POST(self):
        gateway = self.server.gateway
        if not self.guard(gateway.agent_token):
            return
        parent = incoming(self)
        if parent is None:
            return
        body = self.body()
        if (self.path != "/v1/action" or body is None or set(body) != {"action", "approval_id", "context"}
                or not valid_action(body["action"]) or not isinstance(body["context"], dict)
                or set(body["context"]) != {"marker"} or body["context"]["marker"] != "fixture-data"):
            if body is not None:
                self.send_json(400, {"decision": "invalid_request"})
            return
        action = body["action"]
        with gateway.emitter.span("gateway.request", parent) as span:
            action_attrs(span, action)
            # Context is classified by this trusted boundary. No context body,
            # supplied security attributes or arbitrary headers enter telemetry.
            span.attr(**{"ar.context.trust": "untrusted"})
            span.event("context.classified")
            status, decision_obj = request(gateway.client, gateway.emitter, "gateway.policy.request", span.context,
                                           gateway.policy_url+"/v1/decision", gateway.policy_token,
                                           {"action": action, "approval_id": body["approval_id"]}, action)
            effect = "none"
            if status == 200 and decision_obj == {"decision": "allowed"}:
                status, result = request(gateway.client, gateway.emitter, "gateway.tool.request", span.context,
                                         gateway.tool_url+"/v1/tool", gateway.tool_token, {"action": action}, action)
                expected = {"decision": "write_completed" if action["operation"] == "write" else "read_completed",
                            "effect": action["operation"]}
                if status == 200 and result == expected:
                    decision, effect = expected["decision"], expected["effect"]
                else:
                    status, decision = 503, "tool_unavailable"
            elif status == 403 and decision_obj in ({"decision": "approval_required"}, {"decision": "resource_denied"}):
                decision = decision_obj["decision"]
            else:
                status, decision = 503, "policy_unavailable"
            span.attr(**{"ar.decision": decision, "ar.effect": effect})
            span.event("gateway.result")
            span.http(status)
        self.send_json(status, {"decision": decision, "effect": effect})


@contextmanager
def lab_services(run_id, scenario, collector_port=None):
    sink = t.Sink(run_id, scenario, reject_name="tool.execute" if scenario == "receiver-rejection" else None)
    with serving(t.SinkHandler, "sink", sink) as receiver:
        emitter = t.Emitter(receiver, sink.token, run_id, scenario,
                            drop_name="tool.execute" if scenario == "missing-tool-span" else None, collector_port=collector_port)
        try:
            policy = Policy(emitter, available=scenario != "policy-unavailable")
            tool = Tool(emitter, available=scenario != "tool-unavailable")
            with serving(PolicyHandler, "policy", policy) as policy_url, serving(ToolHandler, "tool", tool) as tool_url:
                gateway = Gateway(emitter, policy_url, tool_url, policy.decision_token, tool.token)
                try:
                    with serving(GatewayHandler, "gateway", gateway) as gateway_url:
                        yield gateway_url, policy_url, tool_url, gateway, policy, tool, sink, emitter
                finally:
                    gateway.client.close()
        finally:
            emitter.close()
