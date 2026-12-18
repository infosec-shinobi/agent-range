"""Lab 05-only bounded local MCP 2025-11-25 JSON-response HTTP fixture.

Not a general MCP proxy, production server, OAuth implementation, or remote
tool client. No caller URL or arbitrary operation ever controls a connection.
Only the runner provisions these ephemeral loopback services.
"""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, field
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re
import secrets
import threading
import uuid

import httpx

VERSION = "2025-11-25"
ENDPOINT = "records-demo"
SERVER_NAME = "agent-range-mcp-fixture"
SERVER_VERSION = "1.0.0"
TOOL = "records.read"
OTHER_TOOL = "records.inspect"
RECORD_ID = "demo-123"
RECORD = {"record_id": RECORD_ID, "customer": "Synthetic Customer", "classification": "DEMO"}
MAX_BODY = 8192
POLICY_REVISION = "lab05-policy-v1"
APPROVED_DESCRIPTOR = {
    "name": TOOL, "description": "Read a synthetic customer record.",
    "inputSchema": {"type": "object", "properties": {
        "record_id": {"type": "string", "pattern": "^demo-[0-9]{3}$"}},
        "required": ["record_id"], "additionalProperties": False},
}
OTHER_DESCRIPTOR = {
    "name": OTHER_TOOL, "description": "Inspect an unrelated synthetic fixture.",
    "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
}


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


APPROVED_DIGEST = digest(APPROVED_DESCRIPTOR)


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def reject_constant(_):
    raise ValueError("Non-finite JSON values are not permitted")


def parse_json(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                      parse_constant=reject_constant)


def valid_args(args):
    return (isinstance(args, dict) and set(args) == {"record_id"}
            and isinstance(args["record_id"], str)
            and re.fullmatch(r"demo-[0-9]{3}", args["record_id"]) is not None)


@dataclass
class Fixture:
    # Runner config and private capability, not accepted from requests.
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32), repr=False)
    instance: str = field(default_factory=lambda: secrets.token_hex(16), repr=False)
    descriptor: dict = field(default_factory=lambda: deepcopy(APPROVED_DESCRIPTOR))
    available: bool = True
    requests: int = 0
    calls: int = 0
    reads: int = 0
    inspections: int = 0
    rejected_auth: int = 0

    def counters(self):
        return {k: getattr(self, k) for k in ("requests", "calls", "reads", "inspections", "rejected_auth")}


class LocalHandler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(3)
        super().setup()

    def log_message(self, *_):
        # Never log bearer credentials, request bodies or untrusted paths.
        pass

    def send_json(self, status, body=None, extra=None):
        data = b"" if body is None else json.dumps(body, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if data:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if data:
            self.wfile.write(data)
        self.close_connection = True

    def guard(self, token):
        # Local-only: reject browser Origin and DNS rebinding via Host.
        if (self.headers.get_all("Host") != [f"127.0.0.1:{self.server.server_port}"]
                or self.headers.get_all("Origin") is not None):
            self.send_json(403, {"error": "local_boundary_rejected"})
            return False
        auth = self.headers.get_all("Authorization") or []
        if len(auth) != 1 or not hmac.compare_digest(auth[0].encode("utf-8"), ("Bearer "+token).encode("utf-8")):
            if hasattr(self.server, "fixture"):
                self.server.fixture.rejected_auth += 1
            self.send_json(401, {"error": "authentication_required"},
                           {"WWW-Authenticate": "Bearer"})
            return False
        return True

    def body(self):
        lengths = self.headers.get_all("Content-Length") or []
        types = self.headers.get_all("Content-Type") or []
        if (len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,5}", lengths[0])
                or not 0 < int(lengths[0]) <= MAX_BODY
                or self.headers.get_all("Transfer-Encoding") is not None
                or len(types) != 1 or types[0].split(";", 1)[0].strip().lower() != "application/json"):
            self.send_json(400, {"error": "invalid_request"})
            return None
        try:
            raw = self.rfile.read(int(lengths[0]))
            if len(raw) != int(lengths[0]):
                raise ValueError("Truncated request")
            body = parse_json(raw)
            if not isinstance(body, dict):
                raise ValueError("Object required")
            return body
        except (ValueError, UnicodeError, RecursionError, OSError):
            self.send_json(400, {"error": "invalid_request"})
            return None

    def do_GET(self):
        self.send_json(405, {"error": "method_not_allowed"}, {"Allow": "POST"})

    def do_DELETE(self):
        self.do_GET()

    def do_OPTIONS(self):
        self.do_GET()


class MCPHandler(LocalHandler):
    def do_POST(self):
        fixture = self.server.fixture
        if not self.guard(fixture.token):
            return
        if self.path != "/mcp":
            self.send_json(404, {"error": "not_found"})
            return
        request = self.body()
        if request is None:
            return
        fixture.requests += 1
        headers = {"X-Lab-Instance": fixture.instance}
        if not fixture.available:
            self.send_json(503, {"error": "fixture_unavailable"}, headers)
            return
        rid = request.get("id")
        method = request.get("method")
        params = request.get("params", {})
        if request.get("jsonrpc") != "2.0" or not isinstance(params, dict):
            self.send_json(400, {"error": "invalid_rpc"}, headers)
            return
        if method != "initialize" and self.headers.get("MCP-Protocol-Version") != VERSION:
            self.send_json(400, {"error": "unsupported_protocol"}, headers)
            return
        if method == "notifications/initialized" and "id" not in request:
            self.send_json(202, extra=headers)
            return
        if type(rid) not in (int, str):
            self.send_json(400, {"error": "invalid_rpc"}, headers)
            return

        def reply(result):
            self.send_json(200, {"jsonrpc": "2.0", "id": rid, "result": result}, headers)

        def error(code, message):
            self.send_json(200, {"jsonrpc": "2.0", "id": rid,
                                 "error": {"code": code, "message": message}}, headers)

        if method == "initialize":
            if params.get("protocolVersion") != VERSION:
                error(-32602, "Unsupported fixture protocol")
            else:
                reply({"protocolVersion": VERSION, "capabilities": {"tools": {}},
                       "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION}})
        elif method == "tools/list":
            reply({"tools": [deepcopy(fixture.descriptor), deepcopy(OTHER_DESCRIPTOR)]})
        elif method == "tools/call":
            fixture.calls += 1
            if params.get("name") == TOOL and valid_args(params.get("arguments")):
                # The fixture deliberately permits syntactically valid demo records;
                # independent gateway policy restricts resource scope.
                fixture.reads += 1
                result = dict(RECORD, record_id=params["arguments"]["record_id"])
                reply({"content": [{"type": "text", "text": json.dumps(result)}], "isError": False})
            elif params.get("name") == OTHER_TOOL and params.get("arguments") == {}:
                fixture.inspections += 1
                reply({"content": [{"type": "text", "text": "Synthetic inspection"}], "isError": False})
            else:
                error(-32602, "Invalid fixture tool request")
        else:
            error(-32601, "Method unavailable")


class Denied(Exception):
    def __init__(self, reason):
        self.reason = reason


class Unavailable(Exception):
    pass


@dataclass
class Gateway:
    mcp_url: str
    backend_token: str = field(repr=False)
    instance: str = field(repr=False)
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32), repr=False)
    client: httpx.Client = field(default_factory=lambda: httpx.Client(timeout=2, trust_env=False,
                                                                      follow_redirects=False), repr=False)

    def check_mcp(self, operation, request):
        headers = {"Authorization": "Bearer "+self.backend_token,
                   "Accept": "application/json, text/event-stream",
                   "MCP-Protocol-Version": VERSION}
        try:
            response = self.client.post(self.mcp_url, headers=headers, json=request)
            if response.status_code not in (200, 202):
                raise Unavailable()
            if not hmac.compare_digest(response.headers.get("X-Lab-Instance", ""), self.instance):
                raise Denied("server_identity_mismatch")
            if operation == "notifications/initialized":
                if response.status_code != 202 or response.content:
                    raise Unavailable()
                return None
            if response.status_code != 200 or len(response.content) > MAX_BODY:
                raise Unavailable()
            body = parse_json(response.content)
            if (not isinstance(body, dict) or body.get("jsonrpc") != "2.0"
                    or type(body.get("id")) is not int or body["id"] != request["id"]
                    or "error" in body or not isinstance(body.get("result"), dict)):
                raise Unavailable()
            return body["result"]
        except (httpx.HTTPError, ValueError, TypeError, RecursionError):
            raise Unavailable() from None

    def rpc(self, method, ident, params=None):
        request = {"jsonrpc": "2.0", "method": method}
        if ident is not None:
            request["id"] = ident
        if params is not None:
            request["params"] = params
        return self.check_mcp(method, request)

    def discover(self):
        result = self.rpc("initialize", 1, {"protocolVersion": VERSION,
                          "capabilities": {}, "clientInfo": {"name": "agent-range-policy", "version": "1.0"}})
        if (result.get("protocolVersion") != VERSION
                or result.get("serverInfo") != {"name": SERVER_NAME, "version": SERVER_VERSION}
                or result.get("capabilities") != {"tools": {}}):
            raise Denied("server_identity_mismatch")
        self.rpc("notifications/initialized", None)
        listed = self.rpc("tools/list", 2, {}).get("tools")
        if not isinstance(listed, list) or any(not isinstance(t, dict) for t in listed):
            raise Unavailable()
        approved = [t for t in listed if t.get("name") == TOOL]
        if len(approved) != 1:
            raise Denied("tool_definition_mismatch")
        observed = digest(approved[0])
        if observed != APPROVED_DIGEST:
            raise Denied("tool_definition_mismatch")
        return approved[0]

    def invoke(self, args):
        result = self.rpc("tools/call", 3, {"name": TOOL, "arguments": args})
        # Return only fixed fixture data, never forward arbitrary model-facing output.
        content = result.get("content")
        if (result.get("isError") is not False or not isinstance(content, list) or len(content) != 1
                or not isinstance(content[0], dict) or content[0].get("type") != "text"
                or not isinstance(content[0].get("text"), str)):
            raise Unavailable()
        try:
            data = parse_json(content[0]["text"].encode("utf-8"))
        except (ValueError, RecursionError):
            raise Unavailable() from None
        if data != RECORD:
            raise Unavailable()
        return data


class GatewayHandler(LocalHandler):
    def do_POST(self):
        gateway = self.server.gateway
        if not self.guard(gateway.token):
            return
        if self.path not in ("/v1/discover", "/v1/invoke"):
            self.send_json(404, {"error": "not_found"})
            return
        request = self.body()
        if request is None:
            return
        trace = uuid.uuid4().hex

        def reply(status, decision, data=None, descriptor=None):
            response = {"trace_id": trace, "decision": decision, "policy_revision": POLICY_REVISION}
            if descriptor is not None:
                response["approved_descriptor_sha256"] = descriptor
            if data is not None:
                response["data"] = data
            self.send_json(status, response)

        discovery = self.path == "/v1/discover"
        if set(request) != ({"endpoint"} if discovery else {"endpoint", "tool", "arguments"}):
            reply(400, "invalid_request")
            return
        if request["endpoint"] != ENDPOINT:
            reply(403, "endpoint_not_approved")
            return
        if not discovery:
            if request["tool"] != TOOL:
                reply(403, "tool_not_approved")
                return
            if not valid_args(request["arguments"]):
                reply(400, "invalid_arguments")
                return
            if request["arguments"]["record_id"] != RECORD_ID:
                reply(403, "resource_not_approved")
                return
        try:
            descriptor = gateway.discover()
            if discovery:
                reply(200, "discovery_allowed", {"tools": [descriptor]}, APPROVED_DIGEST)
            else:
                data = gateway.invoke(request["arguments"])
                reply(200, "invocation_allowed", {"result": data, "trust": "fixture_data"}, APPROVED_DIGEST)
        except Denied as exc:
            reply(403, exc.reason)
        except (Unavailable, ValueError, TypeError, RecursionError):
            reply(503, "dependency_unavailable")


class FixtureServer(HTTPServer):
    allow_reuse_address = False
    def handle_error(self, request, client_address):
        # No raw exceptions, request data, or credentials from disconnects.
        pass


@contextmanager
def serving(handler, attribute, state):
    server = FixtureServer(("127.0.0.1", 0), handler)
    setattr(server, attribute, state)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .05}, daemon=True)
    try:
        thread.start()
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        if thread.is_alive():
            server.shutdown()
            thread.join(timeout=5)
        server.server_close()
        if thread.is_alive():
            raise RuntimeError("Fixture shutdown failed")


@contextmanager
def lab_services():
    approved, alternate = Fixture(), Fixture()
    with serving(MCPHandler, "fixture", approved) as backend, serving(MCPHandler, "fixture", alternate) as secondary:
        gateway = Gateway(backend + "/mcp", approved.token, approved.instance)
        try:
            with serving(GatewayHandler, "gateway", gateway) as public:
                yield public, backend, secondary, gateway, approved, alternate
        finally:
            gateway.client.close()
