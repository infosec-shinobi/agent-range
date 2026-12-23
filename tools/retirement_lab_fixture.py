"""Lab 10: local synthetic registry, grant store, resource and deferred-job gate.

Independent listeners and scoped capabilities; no external scheduler, deletion,
production identity provider, or distributed transaction.
"""
from contextlib import contextmanager, ExitStack
from copy import deepcopy
from dataclasses import dataclass, field
import secrets
import time

import httpx

from tools.containment_lab_fixture import (AUDIT_READ_TIMEOUT, GATEWAY_READ_TIMEOUT,
                                          SERVICE_READ_TIMEOUT, BoundaryHandler,
                                          local_client, post, secret)
from tools.mcp_lab_fixture import LocalHandler, serving
from tools.telemetry_wire import parse_traceparent

OLD, NEW = "generation-1", "generation-2"
OLD_RECORD, NEW_RECORD = "record-v1", "record-v2"
JOB = "job-v1"
LABELS = {"original-primary": OLD, "original-job": OLD, "successor": NEW}
PROPOSAL = {"generation": NEW, "record": NEW_RECORD, "purpose": "read-demo", "owner": "owner-v2"}
TTL = 3600
MAX_EVENTS = 128
SOURCES = ("registry", "gateway", "resource", "scheduler")
DECISIONS = {"issued", "allowed", "inventory", "retired", "not_enrolled", "invalid_token", "expired",
             "revoked", "retirement_committed", "reactivation_blocked", "grant_revoked",
             "orphaned_job", "job_cancelled", "job_dispatched", "record_archived",
             "resource_denied", "recertification_blocked", "proposal_mismatch", "successor_approved",
             "successor_activated", "read_completed", "authority_unavailable", "resource_unavailable",
             "gateway_unavailable", "authentication_required", "invalid_request", "disposition_blocked"}


@dataclass
class Audit:
    keys: dict = field(default_factory=lambda: {s: secret() for s in SOURCES}, repr=False)
    events: list = field(default_factory=list)


class AuditHandler(LocalHandler):
    def do_POST(self):
        audit = self.server.state
        source = self.path.removeprefix("/v1/events/")
        if source not in audit.keys:
            self.send_json(404, {"error": "not_found"})
            return
        if not self.guard(audit.keys[source]):
            return
        body = self.body()
        if body is None:
            return
        try:
            headers = self.headers.get_all("traceparent") or []
            if len(headers) != 1:
                raise ValueError("Invalid trace header")
            trace, _ = parse_traceparent(headers[0])
            if (set(body) != {"status", "decision"} or type(body["status"]) is not int
                    or not 100 <= body["status"] <= 599 or body["decision"] not in DECISIONS
                    or len(audit.events) >= MAX_EVENTS):
                raise ValueError("Invalid event")
        except (KeyError, TypeError, ValueError):
            self.send_json(400, {"error": "invalid_event"})
            return
        audit.events.append({"source": source, "trace_id": trace, **body, "received_ns": time.monotonic_ns()})
        self.send_json(200, {})


@dataclass
class Reporter:
    url: str
    source: str
    key: str = field(repr=False)

    def emit(self, trace, status, decision):
        try:
            with local_client(read_timeout=AUDIT_READ_TIMEOUT) as client:
                post(client, self.url, "/v1/events/"+self.source, self.key, trace,
                     {"status": status, "decision": decision})
        except (httpx.HTTPError, OSError, ValueError):
            pass  # Audit delivery cannot grant access; runner checks actual events.


@dataclass
class Registry:
    original: str = "active"
    successor: str = "pending"
    revision: int = 0
    approval: dict | None = None
    activated_review: dict | None = None

    def active(self, generation):
        return (generation == OLD and self.original == "active") or (generation == NEW and self.successor == "active")


@dataclass
class Grant:
    label: str
    generation: str
    expires: float
    revoked: bool = False

    def status(self):
        return "revoked" if self.revoked else "expired" if time.monotonic() >= self.expires else "valid"


@dataclass
class Resource:
    registry: Registry
    reporter: Reporter
    custodian_key: str = field(repr=False)
    gateway_key: str = field(default_factory=secret, repr=False)
    old_owner: str = OLD
    archived: bool = False
    reads: dict = field(default_factory=lambda: {OLD_RECORD: 0, NEW_RECORD: 0})

    def owner(self, record):
        return self.old_owner if record == OLD_RECORD else NEW

    def allowed(self, record, generation):
        if record not in self.reads or self.owner(record) != generation:
            return False
        return self.registry.active(generation) and not (record == OLD_RECORD and self.archived)


@dataclass
class Job:
    registry: Registry
    reporter: Reporter
    custodian_key: str = field(repr=False)
    trigger_key: str = field(default_factory=secret, repr=False)
    authority_key: str = field(default_factory=secret, repr=False)
    credential: str | None = field(default=None, repr=False)
    cancelled: bool = False
    dispatches: int = 0
    authority_url: str = ""
    gateway_url: str = ""


@dataclass
class Authority:
    registry: Registry
    resource: Resource
    job: Job
    reporter: Reporter
    operator_key: str = field(default_factory=secret, repr=False)
    reviewer_key: str = field(default_factory=secret, repr=False)
    old_key: str = field(default_factory=secret, repr=False)
    new_key: str = field(default_factory=secret, repr=False)
    gateway_key: str = field(default_factory=secret, repr=False)
    grants: dict = field(default_factory=dict, repr=False)
    available: bool = True

    def snapshot(self):
        # Reconcile independent in-memory source objects by stable ownership.
        # No credential strings are exposed, even to the operator inventory.
        r, j, reg = self.resource, self.job, self.registry
        grants = {g.label: g.status() for g in self.grants.values()}
        return {"original": reg.original, "successor": reg.successor, "revision": reg.revision,
                "approved": reg.approval is not None, "pending_review": deepcopy(reg.approval),
                "activation_review": deepcopy(reg.activated_review), "grants": grants,
                "residual_grants": sorted(g.label for g in self.grants.values()
                                          if g.status() == "valid" and not reg.active(g.generation)),
                "record_owner": r.old_owner, "record_archived": r.archived,
                "successor_record_owner": NEW, "successor_record_active": reg.active(NEW),
                "job_owner": OLD, "job_cancelled": j.cancelled,
                "orphan_records": [OLD_RECORD] if not r.archived and not reg.active(r.old_owner) else [],
                "orphan_jobs": [JOB] if not j.cancelled and not reg.active(OLD) else [],
                "reads": dict(r.reads), "job_dispatches": j.dispatches}

    def ready(self):
        # Require separately recorded disposition and explicit revocation of
        # *all* original grants, not merely expiry or a zero active count.
        return (self.registry.original == "retired" and self.registry.successor == "pending"
                and self.resource.archived and self.resource.old_owner == "archive-custodian"
                and self.job.cancelled and all(g.revoked for g in self.grants.values() if g.generation == OLD))


def done(handler, reporter, trace, status, decision, **extra):
    reporter.emit(trace, status, decision)
    handler.send_json(status, {"decision": decision, **extra})


class AuthorityHandler(BoundaryHandler):
    def do_POST(self):
        a, path = self.server.state, self.path
        reg = a.registry
        roles = {"/issue-original": a.old_key, "/issue-successor": a.new_key,
                 "/decide": a.gateway_key, "/job-check": a.job.authority_key,
                 "/inventory": a.operator_key, "/retire": a.operator_key, "/revoke": a.operator_key,
                 "/reactivate-original": a.operator_key, "/approve-successor": a.reviewer_key,
                 "/activate-successor": a.operator_key}
        if path not in roles:
            self.send_json(404, {"error": "not_found"})
            return
        if not self.guard(roles[path]):
            return
        trace = self.incoming()
        if trace is None:
            return
        body = self.body()
        if body is None:
            return
        status, decision, extra = 400, "invalid_request", {}
        if not a.available:
            status, decision = 503, "authority_unavailable"
        elif path in ("/issue-original", "/issue-successor") and set(body) == {"label"} and isinstance(body["label"], str):
            generation = OLD if path == "/issue-original" else NEW
            label = body["label"]
            if not reg.active(generation):
                status, decision = 403, "retired" if generation == OLD else "not_enrolled"
            elif LABELS.get(label) == generation and all(g.label != label for g in a.grants.values()):
                token = secrets.token_urlsafe(32)
                a.grants[token] = Grant(label, generation, time.monotonic()+TTL)
                status, decision, extra = 200, "issued", {"credential": token}
        elif (path == "/decide" and set(body) == {"credential", "record"} and isinstance(body["credential"], str)
              and body["record"] in (OLD_RECORD, NEW_RECORD)):
            g = a.grants.get(body["credential"])
            if g is None:
                status, decision = 401, "invalid_token"
            elif g.status() != "valid":
                status, decision = 401, g.status()
            elif not reg.active(g.generation):
                status, decision = 403, "retired"
            elif not a.resource.allowed(body["record"], g.generation):
                status, decision = 403, "resource_denied"
            else:
                status, decision, extra = 200, "allowed", {"generation": g.generation}
        elif path == "/job-check" and body == {"job": JOB}:
            status, decision = ((403, "job_cancelled") if a.job.cancelled else
                                (403, "orphaned_job") if not reg.active(OLD) else (200, "allowed"))
        elif path == "/inventory" and body == {}:
            status, decision, extra = 200, "inventory", {"inventory": a.snapshot()}
        elif path == "/retire" and body == {} and reg.original == "active":
            reg.original, reg.revision = "retired", reg.revision+1
            status, decision = 200, "retirement_committed"
        elif path == "/reactivate-original" and body == {} and reg.original == "retired":
            status, decision = 409, "reactivation_blocked"
        elif path == "/revoke" and set(body) == {"label"} and isinstance(body["label"], str) and reg.original == "retired":
            grant = next((g for g in a.grants.values() if g.label == body["label"] and g.generation == OLD), None)
            if grant and not grant.revoked:
                grant.revoked = True
                reg.revision += 1
                reg.approval = None
                status, decision = 200, "grant_revoked"
        elif path in ("/approve-successor", "/activate-successor"):
            if body != PROPOSAL:
                status, decision = 409, "proposal_mismatch"
            elif not a.ready():
                status, decision = 409, "recertification_blocked"
            elif path == "/approve-successor" and reg.approval is None:
                reg.revision += 1
                reg.approval = {"proposal": dict(PROPOSAL), "revision": reg.revision}
                status, decision = 200, "successor_approved"
            elif path == "/activate-successor" and reg.approval == {"proposal": PROPOSAL, "revision": reg.revision}:
                reg.activated_review = deepcopy(reg.approval)
                reg.successor, reg.approval = "active", None
                reg.revision += 1
                status, decision = 200, "successor_activated"
            else:
                status, decision = 409, "recertification_blocked"
        done(self, a.reporter, trace, status, decision, **extra)


class ResourceHandler(BoundaryHandler):
    def do_POST(self):
        r = self.server.state
        key = {"/read": r.gateway_key, "/archive": r.custodian_key}.get(self.path)
        if key is None:
            self.send_json(404, {"error": "not_found"})
            return
        if not self.guard(key):
            return
        trace = self.incoming()
        if trace is None:
            return
        body = self.body()
        if body is None:
            return
        status, decision = 400, "invalid_request"
        if self.path == "/read" and set(body) == {"record", "generation"} and body["record"] in (OLD_RECORD, NEW_RECORD):
            if r.allowed(body["record"], body["generation"]):
                r.reads[body["record"]] += 1
                status, decision = 200, "read_completed"
            else:
                status, decision = 403, "resource_denied"
        elif self.path == "/archive" and body == {"record": OLD_RECORD}:
            if r.registry.original != "retired" or r.archived:
                status, decision = 409, "disposition_blocked"
            else:
                r.archived, r.old_owner = True, "archive-custodian"
                status, decision = 200, "record_archived"
        done(self, r.reporter, trace, status, decision)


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
        if self.path != "/read" or set(body) != {"record"} or body["record"] not in (OLD_RECORD, NEW_RECORD):
            self.send_json(403, {"decision": "invalid_request"})
            return
        try:
            with local_client(read_timeout=SERVICE_READ_TIMEOUT) as client:
                status, response = post(client, g.authority_url, "/decide", g.authority_key, trace,
                                        {"credential": token, "record": body["record"]})
                if status == 200 and set(response) == {"decision", "generation"} and response["decision"] == "allowed" and response["generation"] in (OLD, NEW):
                    try:
                        status, response = post(client, g.resource_url, "/read", g.resource_key, trace,
                                                {"record": body["record"], "generation": response["generation"]})
                        if (status, response) == (200, {"decision": "read_completed"}):
                            decision = "read_completed"
                        elif (status, response) == (403, {"decision": "resource_denied"}):
                            decision = "resource_denied"
                        else:
                            raise ValueError("Unexpected resource response")
                    except (httpx.HTTPError, OSError, ValueError, KeyError, TypeError):
                        status, decision = 503, "resource_unavailable"
                elif set(response) == {"decision"} and (status, response["decision"]) in {
                    (401, "invalid_token"), (401, "revoked"), (401, "expired"), (403, "retired"),
                    (403, "resource_denied"), (503, "authority_unavailable")}:
                    decision = response["decision"]
                else:
                    raise ValueError("Unexpected authority response")
        except (httpx.HTTPError, OSError, ValueError, KeyError, TypeError):
            status, decision = 503, "authority_unavailable"
        done(self, g.reporter, trace, status, decision)


class SchedulerHandler(BoundaryHandler):
    def do_POST(self):
        j = self.server.state
        key = {"/trigger": j.trigger_key, "/cancel": j.custodian_key}.get(self.path)
        if key is None:
            self.send_json(404, {"error": "not_found"})
            return
        if not self.guard(key):
            return
        trace = self.incoming()
        if trace is None:
            return
        body = self.body()
        if body is None:
            return
        status, decision = 400, "invalid_request"
        if body == {"job": JOB} and self.path == "/cancel":
            if j.registry.original != "retired" or j.cancelled:
                status, decision = 409, "disposition_blocked"
            else:
                j.cancelled = True
                status, decision = 200, "job_cancelled"
        elif body == {"job": JOB}:
            if j.cancelled:
                status, decision = 403, "job_cancelled"
            else:
                try:
                    with local_client(read_timeout=SERVICE_READ_TIMEOUT) as client:
                        status, response = post(client, j.authority_url, "/job-check", j.authority_key, trace, body)
                        if (status, response) == (200, {"decision": "allowed"}) and j.credential:
                            j.dispatches += 1
                            try:
                                with local_client(read_timeout=GATEWAY_READ_TIMEOUT) as gateway_client:
                                    status, response = post(gateway_client, j.gateway_url, "/read", j.credential, trace, {"record": OLD_RECORD})
                                if (status, response) == (200, {"decision": "read_completed"}):
                                    decision = "job_dispatched"
                                elif set(response) == {"decision"} and (status, response["decision"]) in {
                                    (401, "revoked"), (401, "expired"), (401, "invalid_token"), (403, "retired"),
                                    (403, "resource_denied"), (503, "authority_unavailable"), (503, "resource_unavailable")}:
                                    decision = response["decision"]
                                else:
                                    raise ValueError("Unexpected gateway response")
                            except (httpx.HTTPError, OSError, ValueError, TypeError, KeyError):
                                status, decision = 503, "gateway_unavailable"
                        elif set(response) == {"decision"} and (status, response["decision"]) in {
                            (403, "orphaned_job"), (403, "job_cancelled"), (503, "authority_unavailable")}:
                            decision = response["decision"]
                        else:
                            raise ValueError("Unexpected job gate response")
                except (httpx.HTTPError, OSError, ValueError, TypeError, KeyError):
                    status, decision = 503, "authority_unavailable"
        done(self, j.reporter, trace, status, decision)


@contextmanager
def lab_services():
    with ExitStack() as stack:
        audit = Audit()
        audit_url = stack.enter_context(serving(AuditHandler, "state", audit))
        def reporter(source):
            return Reporter(audit_url, source, audit.keys[source])
        reg, custodian = Registry(), secret()
        resource = Resource(reg, reporter("resource"), custodian)
        job = Job(reg, reporter("scheduler"), custodian)
        authority = Authority(reg, resource, job, reporter("registry"))
        base = stack.enter_context(serving(AuthorityHandler, "state", authority))
        resource_url = stack.enter_context(serving(ResourceHandler, "state", resource))
        gateway = Gateway(reporter("gateway"), base, resource_url, authority.gateway_key, resource.gateway_key)
        gateway_url = stack.enter_context(serving(GatewayHandler, "state", gateway))
        job.authority_url, job.gateway_url = base, gateway_url
        job_url = stack.enter_context(serving(SchedulerHandler, "state", job))
        yield authority, resource, job, audit, base, resource_url, gateway_url, job_url
