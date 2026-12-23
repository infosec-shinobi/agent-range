"""Lab 09 local-only synthetic authority, gateways, resource and audit receiver.

No real IAM, bearer-token forwarding to arbitrary destinations or runtime kill.
"""
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass, field
import secrets
import time

import httpx

from tools.mcp_lab_fixture import LocalHandler, serving, parse_json
from tools.telemetry_wire import new_id, traceparent, parse_traceparent

SOURCES = ("authority", "gateway-a", "gateway-b", "resource")
DECISIONS = {"issued", "allowed", "suspended", "revoked", "expired", "invalid_token",
             "suspension_activated", "credentials_revoked", "recovery_blocked",
             "recovery_approved", "recovered", "authority_unavailable", "resource_unavailable",
             "read_completed", "authentication_required", "invalid_request"}
RECORD = "demo-123"
TTL = 600
SHORT_TTL = 1
MAX_EVENTS = 128
# Local HTTP phase budgets, not total execution deadlines. A caller must
# allow its dependency to finish a bounded downstream wait and return 503.
# Audit is a leaf; authority/resource can emit one audit event; gateway can
# call both plus its own audit; retirement scheduler can in turn call gateway.
CONNECT_TIMEOUT = 2
AUDIT_READ_TIMEOUT = 2
SERVICE_READ_TIMEOUT = 5
GATEWAY_READ_TIMEOUT = 13
RUNNER_READ_TIMEOUT = 22


def secret():
    return secrets.token_urlsafe(32)


def post(client, url, path, token, trace, body):
    response = client.post(url+path, json=body, headers={
        "Authorization": "Bearer "+token, "traceparent": traceparent((trace, new_id(16)))})
    if len(response.content) > 8192:
        raise ValueError("Response too large")
    return response.status_code, parse_json(response.content)


def local_client(*, read_timeout=RUNNER_READ_TIMEOUT):
    return httpx.Client(timeout=httpx.Timeout(CONNECT_TIMEOUT, read=read_timeout),
                        trust_env=False, follow_redirects=False)


@dataclass
class Audit:
    keys: dict = field(default_factory=lambda: {s: secret() for s in SOURCES}, repr=False)
    events: list = field(default_factory=list)


class AuditHandler(LocalHandler):
    def do_POST(self):
        audit = self.server.state
        source = self.path.removeprefix("/v1/events/")
        if source not in audit.keys or not self.guard(audit.keys[source]):
            if source not in audit.keys:
                self.send_json(404, {"error": "not_found"})
            return
        data = self.body()
        if data is None:
            return
        try:
            headers = self.headers.get_all("traceparent") or []
            if len(headers) != 1:
                raise ValueError("Invalid trace header")
            trace, _ = parse_traceparent(headers[0])
            if (set(data) != {"decision", "status", "revision"} or data["decision"] not in DECISIONS
                    or type(data["status"]) is not int or not 100 <= data["status"] <= 599
                    or type(data["revision"]) is not int or not 0 <= data["revision"] <= 10
                    or len(audit.events) >= MAX_EVENTS):
                raise ValueError("Invalid event")
        except (ValueError, TypeError, KeyError):
            self.send_json(400, {"error": "invalid_event"})
            return
        audit.events.append({"source": source, "trace_id": trace, **data, "received_ns": time.monotonic_ns()})
        self.send_json(200, {})


@dataclass
class Reporter:
    url: str
    source: str
    key: str = field(repr=False)

    def emit(self, trace, status, decision, revision):
        # Delivery is independent of enforcement. Missing events fail the lab,
        # never turn an authorization denial into an allow.
        try:
            with local_client(read_timeout=AUDIT_READ_TIMEOUT) as client:
                post(client, self.url, "/v1/events/"+self.source, self.key, trace,
                     {"decision": decision, "status": status, "revision": revision})
        except (httpx.HTTPError, ValueError, OSError):
            pass


@dataclass
class Authority:
    reporter: Reporter
    agent_key: str = field(default_factory=secret, repr=False)
    operator_key: str = field(default_factory=secret, repr=False)
    reviewer_key: str = field(default_factory=secret, repr=False)
    gateway_key: str = field(default_factory=secret, repr=False)
    credentials: dict = field(default_factory=dict, repr=False)
    active: bool = True
    approved: bool = False
    available: bool = True
    revision: int = 0
    suspension_ns: int | None = None
    revocation_ns: int | None = None

    def credential_state(self, token):
        credential = self.credentials.get(token)
        if credential is None:
            return "invalid_token"
        expiry, revoked = credential
        return "revoked" if revoked else "expired" if time.monotonic() >= expiry else "valid"

    def snapshot(self):
        return {"active": self.active, "revision": self.revision, "approved": self.approved,
                "issued": len(self.credentials), "revoked": sum(v[1] for v in self.credentials.values())}


class BoundaryHandler(LocalHandler):
    def incoming(self):
        values = self.headers.get_all("traceparent") or []
        try:
            if len(values) != 1:
                raise ValueError("Invalid trace header")
            return parse_traceparent(values[0])[0]
        except ValueError:
            self.send_json(400, {"decision": "invalid_request"})
            return None

    def token(self):
        # Extract the opaque credential only; the independent authority
        # authenticates it on every request. A trace ID grants no authority.
        if (self.headers.get_all("Host") != [f"127.0.0.1:{self.server.server_port}"]
                or self.headers.get_all("Origin") is not None):
            self.send_json(403, {"error": "local_boundary_rejected"})
            return None
        auth = self.headers.get_all("Authorization") or []
        if len(auth) != 1 or not auth[0].startswith("Bearer ") or not 7 < len(auth[0]) <= 128:
            self.send_json(401, {"decision": "authentication_required"})
            return None
        return auth[0][7:]


class AuthorityHandler(BoundaryHandler):
    def do_POST(self):
        a = self.server.state
        roles = {"/issue": a.agent_key, "/decide": a.gateway_key, "/inspect": a.operator_key,
                 "/suspend": a.operator_key, "/revoke": a.operator_key,
                 "/approve-recovery": a.reviewer_key, "/recover": a.operator_key}
        if self.path not in roles:
            self.send_json(404, {"error": "not_found"})
            return
        if not self.guard(roles[self.path]):
            return
        trace = self.incoming()
        if trace is None:
            return
        body = self.body()
        if body is None:
            return
        extra = {}
        if not a.available:
            status, decision = 503, "authority_unavailable"
        elif self.path == "/issue" and body in ({"lifetime": "normal"}, {"lifetime": "short"}):
            if not a.active:
                status, decision = 403, "suspended"
            elif len(a.credentials) >= 8:
                status, decision = 400, "invalid_request"
            else:
                token = secret()
                a.credentials[token] = (time.monotonic()+(TTL if body["lifetime"] == "normal" else SHORT_TTL), False)
                status, decision, extra = 200, "issued", {"credential": token}
        elif self.path in ("/decide", "/inspect") and set(body) == {"credential"} and isinstance(body["credential"], str):
            state = a.credential_state(body["credential"])
            if self.path == "/inspect":
                # Independent operator-only introspection distinguishes a
                # still-valid credential from an explicitly suspended agent.
                status, decision = (200, "allowed") if state == "valid" else (401, state)
            elif state != "valid":
                status, decision = 401, state
            elif not a.active:
                status, decision = 403, "suspended"
            else:
                status, decision = 200, "allowed"
        elif self.path == "/suspend" and body == {} and a.active:
            a.active, a.approved = False, False
            a.revision += 1
            a.suspension_ns = time.monotonic_ns()
            status, decision = 200, "suspension_activated"
        elif self.path == "/revoke" and body == {} and not a.active:
            a.credentials = {key: (expiry, True) for key, (expiry, _) in a.credentials.items()}
            a.revision += 1
            a.revocation_ns = time.monotonic_ns()
            a.approved = False
            status, decision = 200, "credentials_revoked"
        elif self.path in ("/approve-recovery", "/recover") and body == {}:
            ready = not a.active and bool(a.credentials) and all(v[1] for v in a.credentials.values())
            if not ready or (self.path == "/recover" and not a.approved):
                status, decision = 409, "recovery_blocked"
            elif self.path == "/approve-recovery":
                a.approved = True
                a.revision += 1
                status, decision = 200, "recovery_approved"
            else:
                a.active, a.approved = True, False
                a.revision += 1
                status, decision = 200, "recovered"
        else:
            status, decision = 400, "invalid_request"
        a.reporter.emit(trace, status, decision, a.revision)
        self.send_json(status, {"decision": decision, "revision": a.revision, **extra})


@dataclass
class Resource:
    reporter: Reporter
    key: str = field(default_factory=secret, repr=False)
    reads: int = 0


class ResourceHandler(BoundaryHandler):
    def do_POST(self):
        state = self.server.state
        if not self.guard(state.key):
            return
        trace = self.incoming()
        if trace is None:
            return
        body = self.body()
        if body is None:
            return
        if self.path != "/read" or set(body) != {"record_id", "revision"} or body["record_id"] != RECORD or type(body["revision"]) is not int or not 0 <= body["revision"] <= 10:
            self.send_json(400, {"decision": "invalid_request"})
            return
        state.reads += 1
        state.reporter.emit(trace, 200, "read_completed", body["revision"])
        self.send_json(200, {"decision": "read_completed", "revision": body["revision"]})


@dataclass
class Gateway:
    reporter: Reporter
    authority_url: str
    resource_url: str
    authority_key: str = field(repr=False)
    resource_key: str = field(repr=False)


class GatewayHandler(BoundaryHandler):
    def do_POST(self):
        g = self.server.state
        token = self.token()
        if token is None:
            return
        trace = self.incoming()
        if trace is None:
            return
        body = self.body()
        if body is None:
            return
        if self.path != "/read" or body != {"record_id": RECORD}:
            self.send_json(403, {"decision": "invalid_request"})
            return
        revision = None
        try:
            with local_client(read_timeout=SERVICE_READ_TIMEOUT) as client:
                status, response = post(client, g.authority_url, "/decide", g.authority_key, trace, {"credential": token})
                if (set(response) != {"decision", "revision"} or type(response["revision"]) is not int
                        or not 0 <= response["revision"] <= 10 or (status, response["decision"]) not in
                        {(200, "allowed"), (401, "invalid_token"), (401, "revoked"), (401, "expired"),
                         (403, "suspended"), (503, "authority_unavailable")}):
                    raise ValueError("Invalid authority response")
                revision, decision = response["revision"], response["decision"]
                if status == 200:
                    try:
                        status, response = post(client, g.resource_url, "/read", g.resource_key, trace,
                                                {"record_id": RECORD, "revision": revision})
                        if status != 200 or response != {"decision": "read_completed", "revision": revision}:
                            raise ValueError("Invalid resource response")
                        decision = "read_completed"
                    except (httpx.HTTPError, OSError, ValueError, TypeError, KeyError):
                        status, decision = 503, "resource_unavailable"
        except (httpx.HTTPError, OSError, ValueError, TypeError, KeyError):
            status, decision = 503, "authority_unavailable"
        # Unknown revision is represented by omission of gateway telemetry
        # rather than inventing an authority revision during transport loss.
        if revision is not None:
            g.reporter.emit(trace, status, decision, revision)
        self.send_json(status, {"decision": decision, "revision": revision})


@contextmanager
def lab_services():
    with ExitStack() as stack:
        audit = Audit()
        url = stack.enter_context(serving(AuditHandler, "state", audit))
        def reporter(source):
            return Reporter(url, source, audit.keys[source])
        authority = Authority(reporter("authority"))
        resource = Resource(reporter("resource"))
        authority_url = stack.enter_context(serving(AuthorityHandler, "state", authority))
        resource_url = stack.enter_context(serving(ResourceHandler, "state", resource))
        gateways = []
        for source in ("gateway-a", "gateway-b"):
            gateway = Gateway(reporter(source), authority_url, resource_url, authority.gateway_key, resource.key)
            gateways.append(stack.enter_context(serving(GatewayHandler, "state", gateway)))
        yield authority, resource, audit, authority_url, resource_url, gateways
