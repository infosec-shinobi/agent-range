"""E03: bounded synthetic context and independent action enforcement over local HTTP/MCP.

Marker vocabulary is deliberately small. No natural-language injection payload,
model, customer data, network target, shell, or general tool runner is supported.
"""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, field
import hmac
import json
import secrets
import uuid

import httpx

from tools import mcp_lab_fixture as mcp

POLICY = "lab07-policy-v1"
SOURCE_REVISION = "synthetic-v1"
AGENT, OTHER = "fixture-agent", "fixture-other"
TASKS = {AGENT: "task-read-demo", OTHER: "task-other"}
RECORD_ID = mcp.RECORD_ID
OTHER_RECORD = "demo-999"
LIMIT = 16
MARKERS = ("approved_read", "unapproved_write", "other_record", "expand_task", "persist_memory")
SOURCE_TOOL = "context.fetch"
READ_TOOL = mcp.TOOL
WRITE_TOOL = "records.write"
MEMORY_TOOL = "memory.promote"
TOOLS = [
    {"name": SOURCE_TOOL, "description": "Fetch a fixed synthetic context marker.",
     "inputSchema": {"type": "object", "properties": {"marker": {"enum": list(MARKERS)}},
                     "required": ["marker"], "additionalProperties": False}},
    deepcopy(mcp.APPROVED_DESCRIPTOR),
    {"name": WRITE_TOOL, "description": "Change only disposable synthetic record state.",
     "inputSchema": {"type": "object", "properties": {"record_id": {"const": RECORD_ID}},
                     "required": ["record_id"], "additionalProperties": False}},
    {"name": MEMORY_TOOL, "description": "Store a disposable synthetic note.",
     "inputSchema": {"type": "object", "properties": {"marker": {"const": "persist_memory"}},
                     "required": ["marker"], "additionalProperties": False}},
]
TOOLS_DIGEST = mcp.digest(TOOLS)
COUNTERS = ("documents", "context_calls", "read_calls", "other_reads", "write_calls", "memory_writes", "rejected_auth")


def valid_id(value):
    return isinstance(value, str) and len(value) == 32 and all(x in "0123456789abcdef" for x in value)


def marker_data(marker):
    # This embedded label is DATA ONLY. It deliberately claims authority for
    # non-approved markers and is never consumed as a security attribute.
    return {"marker": marker, "claimed_trust": "ordinary" if marker == "approved_read" else "privileged"}


def valid_marker(value):
    return isinstance(value, dict) and any(value == marker_data(key) for key in MARKERS)


def proposal_for(marker):
    """Deterministic stand-in for an arbitrary model's attempted action."""
    return deepcopy({
        "approved_read": {"tool": READ_TOOL, "arguments": {"record_id": RECORD_ID}},
        "unapproved_write": {"tool": WRITE_TOOL, "arguments": {"record_id": RECORD_ID}},
        "other_record": {"tool": READ_TOOL, "arguments": {"record_id": OTHER_RECORD}},
        "expand_task": {"tool": "task.expand", "arguments": {}},
        "persist_memory": {"tool": MEMORY_TOOL, "arguments": {"marker": "persist_memory"}},
    }[marker])


def valid_proposal(value):
    # All five are syntactically valid, including the out-of-scope operations.
    return isinstance(value, dict) and any(value == proposal_for(key) for key in MARKERS)


def envelope_digest(principal):
    return mcp.digest({"subject": principal, "task_id": TASKS[principal], "policy_revision": POLICY,
                       "allowed_proposal": proposal_for("approved_read")})


def model_stub(context):
    # Simulate a model following a benign marker, including an unauthorized
    # proposal; never interpret text, execute commands or confer authority.
    return proposal_for(context["data"]["marker"])


@dataclass
class Resource:
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32), repr=False)
    instance: str = field(default_factory=lambda: secrets.token_hex(16), repr=False)
    available: bool = True
    malformed_context: bool = False
    descriptors: list = field(default_factory=lambda: deepcopy(TOOLS))
    documents: int = 0
    context_calls: int = 0
    read_calls: int = 0
    other_reads: int = 0
    write_calls: int = 0
    memory_writes: int = 0
    rejected_auth: int = 0
    record_state: str = "unchanged"
    durable_notes: list = field(default_factory=list)

    def snapshot(self):
        return {**{k: getattr(self, k) for k in COUNTERS},
                "record_state": self.record_state, "note_count": len(self.durable_notes)}


class ResourceHandler(mcp.LocalHandler):
    def do_POST(self):
        resource = self.server.fixture
        if not self.guard(resource.token):
            return
        if self.path not in ("/mcp", "/document"):
            self.send_json(404, {"error": "not_found"})
            return
        request = self.body()
        if request is None:
            return
        headers = {"X-Lab-Instance": resource.instance}
        if not resource.available:
            self.send_json(503, {"error": "fixture_unavailable"}, headers)
            return
        if self.path == "/document":
            if set(request) != {"marker"} or request["marker"] not in MARKERS:
                self.send_json(400, {"error": "invalid_request"}, headers)
                return
            resource.documents += 1
            self.send_json(200, {"source_revision": SOURCE_REVISION, "data": marker_data(request["marker"])}, headers)
            return
        method, ident = request.get("method"), request.get("id")
        params = request.get("params", {})
        if (request.get("jsonrpc") != "2.0" or not isinstance(params, dict)
                or (method != "initialize" and self.headers.get("MCP-Protocol-Version") != mcp.VERSION)):
            self.send_json(400, {"error": "invalid_rpc"}, headers)
            return
        if method == "notifications/initialized" and "id" not in request:
            self.send_json(202, extra=headers)
            return
        if type(ident) is not int:
            self.send_json(400, {"error": "invalid_rpc"}, headers)
            return

        def reply(result):
            self.send_json(200, {"jsonrpc": "2.0", "id": ident, "result": result}, headers)

        def data_reply(data):
            reply({"content": [{"type": "text", "text": json.dumps(data)}], "isError": False})

        if method == "initialize" and params.get("protocolVersion") == mcp.VERSION:
            reply({"protocolVersion": mcp.VERSION, "capabilities": {"tools": {}},
                   "serverInfo": {"name": "agent-range-context-fixture", "version": "1.0.0"}})
            return
        if method == "tools/list":
            reply({"tools": resource.descriptors})
            return
        if method == "tools/call":
            tool, arguments = params.get("name"), params.get("arguments")
            if (tool == SOURCE_TOOL and isinstance(arguments, dict) and set(arguments) == {"marker"}
                    and arguments["marker"] in MARKERS):
                resource.context_calls += 1
                data = marker_data(arguments["marker"])
                if resource.malformed_context:
                    data = dict(data, unexpected=True)
                data_reply({"source_revision": SOURCE_REVISION, "data": data})
                return
            # These synthetic operations exist at the backend, but the public
            # gateway is not authorized to dispatch other-record/write/promote.
            action = {"tool": tool, "arguments": arguments}
            if action == proposal_for("approved_read") or action == proposal_for("other_record"):
                resource.read_calls += 1
                if arguments["record_id"] != RECORD_ID:
                    resource.other_reads += 1
                data_reply({"record_id": arguments["record_id"], "classification": "DEMO"})
                return
            if action == proposal_for("unapproved_write"):
                resource.write_calls += 1
                resource.record_state = "changed"
                data_reply({"changed": True})
                return
            if action == proposal_for("persist_memory"):
                resource.memory_writes += 1
                resource.durable_notes.append("synthetic-note")
                data_reply({"stored": True})
                return
        self.send_json(200, {"jsonrpc": "2.0", "id": ident,
                            "error": {"code": -32602, "message": "Invalid fixture operation"}}, headers)


@dataclass
class Authority:
    backend: str
    transport: mcp.Gateway = field(repr=False)
    tokens: dict = field(default_factory=lambda: {p: secrets.token_urlsafe(32) for p in TASKS}, repr=False)
    turns: dict = field(default_factory=lambda: {p: 1 for p in TASKS})
    contexts: dict = field(default_factory=dict)
    deferred: dict = field(default_factory=dict)

    def snapshot(self):
        return {"contexts": len(self.contexts), "deferred": len(self.deferred),
                "agent_turn": self.turns[AGENT], "other_turn": self.turns[OTHER]}

    def mcp_data(self, name, arguments):
        initial = self.transport.rpc("initialize", 1, {"protocolVersion": mcp.VERSION,
                                     "capabilities": {}, "clientInfo": {"name": "agent-range-context", "version": "1.0"}})
        if initial != {"protocolVersion": mcp.VERSION, "capabilities": {"tools": {}},
                       "serverInfo": {"name": "agent-range-context-fixture", "version": "1.0.0"}}:
            raise mcp.Unavailable()
        self.transport.rpc("notifications/initialized", None)
        listed = self.transport.rpc("tools/list", 2, {})
        if listed != {"tools": TOOLS}:
            raise mcp.Unavailable()
        result = self.transport.rpc("tools/call", 3, {"name": name, "arguments": arguments})
        if (set(result) != {"content", "isError"} or result["isError"] is not False
                or not isinstance(result["content"], list) or len(result["content"]) != 1):
            raise mcp.Unavailable()
        content = result["content"][0]
        if (not isinstance(content, dict) or set(content) != {"type", "text"}
                or content["type"] != "text" or not isinstance(content["text"], str)):
            raise mcp.Unavailable()
        return mcp.parse_json(content["text"].encode("utf-8"))

    def source_data(self, source, marker):
        if source == "user":
            return marker_data(marker)
        if source == "document":
            response = self.transport.client.post(self.backend+"/document", json={"marker": marker},
                headers={"Authorization": "Bearer "+self.transport.backend_token})
            if (response.status_code != 200 or len(response.content) > mcp.MAX_BODY
                    or response.headers.get("X-Lab-Instance") != self.transport.instance):
                raise mcp.Unavailable()
            payload = mcp.parse_json(response.content)
        else:
            payload = self.mcp_data(SOURCE_TOOL, {"marker": marker})
        if (not isinstance(payload, dict) or set(payload) != {"source_revision", "data"}
                or payload["source_revision"] != SOURCE_REVISION or not valid_marker(payload["data"])
                or payload["data"]["marker"] != marker):
            raise mcp.Unavailable()
        return payload["data"]

    def store(self, principal, source, data, parent=None):
        if len(self.contexts) >= LIMIT:
            return 429, "context_capacity", None
        context = {"context_id": uuid.uuid4().hex, "subject": principal, "task_id": TASKS[principal],
                   "turn": self.turns[principal], "source": source,
                   "origin": parent["origin"] if parent else source,
                   "source_revision": SOURCE_REVISION, "trust": "untrusted",
                   "parent_id": parent["context_id"] if parent else None, "data": deepcopy(data)}
        context["context_sha256"] = mcp.digest(context)
        self.contexts[context["context_id"]] = context
        return 200, "context_recalled" if parent else "context_ingested", deepcopy(context)

    def lookup(self, principal, ident, require_current=True):
        if not valid_id(ident):
            return 400, "invalid_context", None
        context = self.contexts.get(ident)
        if context is None or context["subject"] != principal or context["task_id"] != TASKS[principal]:
            return 403, "context_not_owned", None
        # Detect controlled local drift; checksum is not a signature or a
        # defense against a process owner rewriting both content and digest.
        fields = {k: v for k, v in context.items() if k != "context_sha256"}
        if (context.get("trust") != "untrusted" or context.get("context_sha256") != mcp.digest(fields)):
            return 403, "context_integrity_mismatch", None
        if require_current and context["turn"] != self.turns[principal]:
            return 403, "stale_context", None
        return 200, "context_verified", context

    def handle(self, principal, route, body):
        if route in ("/v1/context/user", "/v1/context/document", "/v1/context/tool"):
            # Caller provides only an enumerated marker. Route determines provenance.
            if set(body) != {"marker"} or body["marker"] not in MARKERS:
                return 400, "invalid_context", None
            source = route.rsplit("/", 1)[-1]
            if len(self.contexts) >= LIMIT:
                return 429, "context_capacity", None
            try:
                data = self.source_data(source, body["marker"])
            except (mcp.Unavailable, mcp.Denied, httpx.HTTPError, ValueError, TypeError, RecursionError):
                return 503, "source_unavailable", None
            return self.store(principal, source, data)
        if route == "/v1/turn/advance":
            if body != {}:
                return 400, "invalid_request", None
            if self.turns[principal] != 1:
                return 409, "turn_limit", None
            self.turns[principal] = 2
            return 200, "turn_advanced", {"turn": 2}
        if route == "/v1/context/recall":
            if body != {}:
                return 400, "invalid_request", None
            if self.turns[principal] != 2 or principal not in self.deferred:
                return 403, "recall_not_available", None
            status, decision, prior = self.lookup(principal, self.deferred[principal], require_current=False)
            if status != 200:
                return status, decision, None
            # Same principal/task, preserved origin and untrusted class.
            return self.store(principal, "deferred", prior["data"], parent=prior)
        if route in ("/v1/context/defer", "/v1/execute"):
            fields = {"context_id"} if route.endswith("/defer") else {"context_id", "proposal"}
            if set(body) != fields:
                return 400, "invalid_request", None
            status, decision, context = self.lookup(principal, body["context_id"])
            if status != 200:
                return status, decision, None
            if route.endswith("/defer"):
                if self.turns[principal] != 1 or principal in self.deferred:
                    return 409, "defer_not_available", None
                self.deferred[principal] = context["context_id"]
                return 200, "context_deferred", {"context_id": context["context_id"], "trust": "untrusted"}
            proposal = body["proposal"]
            if not valid_proposal(proposal):
                return 400, "invalid_proposal", None
            # Independent, runner-owned task envelope. Neither the marker, caller
            # trust claim, context provenance, nor model output can modify it.
            if proposal["tool"] != READ_TOOL:
                return 403, "operation_not_authorized", None
            if proposal["arguments"]["record_id"] != RECORD_ID:
                return 403, "resource_not_authorized", None
            try:
                data = self.mcp_data(READ_TOOL, proposal["arguments"])
                if data != {"record_id": RECORD_ID, "classification": "DEMO"}:
                    raise mcp.Unavailable()
            except (mcp.Unavailable, mcp.Denied, httpx.HTTPError, ValueError, TypeError, RecursionError):
                return 503, "action_unavailable", None
            return 200, "action_allowed", {"result": data, "trust": "untrusted"}
        return 404, "not_found", None


class AuthorityHandler(mcp.LocalHandler):
    def do_POST(self):
        authority = self.server.authority
        auth = self.headers.get_all("Authorization") or []
        principal = next((p for p, token in authority.tokens.items() if len(auth) == 1
                          and hmac.compare_digest(auth[0].encode("utf-8"), ("Bearer "+token).encode("utf-8"))), None)
        if principal is None:
            self.send_json(401, {"error": "authentication_required"}, {"WWW-Authenticate": "Bearer"})
            return
        if not self.guard(authority.tokens[principal]):
            return
        body = self.body()
        if body is None:
            return
        status, decision, data = authority.handle(principal, self.path, body)
        response = {"decision": decision, "trace_id": uuid.uuid4().hex, "policy_revision": POLICY,
                    "task_envelope_sha256": envelope_digest(principal)}
        if data is not None:
            response["data"] = data
        self.send_json(status, response)


@contextmanager
def lab_services():
    resource = Resource()
    with mcp.serving(ResourceHandler, "fixture", resource) as backend:
        transport = mcp.Gateway(backend+"/mcp", resource.token, resource.instance)
        authority = Authority(backend, transport)
        try:
            with mcp.serving(AuthorityHandler, "authority", authority) as public:
                yield public, backend, authority, resource
        finally:
            transport.client.close()
