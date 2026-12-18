"""Lab 08-only minimal OTLP/HTTP JSON trace transport, not a general SDK/collector.

Fixed vocabulary and bounded messages keep synthetic telemetry free of raw
payloads, credentials, prompts, URLs and exception text.
"""
from contextlib import contextmanager
from dataclasses import dataclass, field
import re
import secrets
import threading
import time

import httpx

from tools.mcp_lab_fixture import LocalHandler, parse_json, serving

SCOPE = "agent-range.lab08"
VERSION = "1.0.0"
POLICY = "lab08-policy-v1"
SERVICES = {"agent", "gateway", "policy", "tool"}
# name: (service, OTLP SpanKind)
NAMES = {
    "agent.transaction": ("agent", 1),
    "agent.approval.request": ("agent", 3),
    "approval.issue": ("policy", 2),
    "agent.gateway.request": ("agent", 3),
    "gateway.request": ("gateway", 2),
    "gateway.policy.request": ("gateway", 3),
    "policy.decide": ("policy", 2),
    "gateway.tool.request": ("gateway", 3),
    "tool.execute": ("tool", 2),
}
EVENTS = {"agent.result", "approval.granted", "context.classified", "policy.decision",
          "approval.checked", "tool.effect", "gateway.result"}
SCENARIOS = {"approved-read", "missing-approval", "approved-write", "restricted-resource",
             "policy-unavailable", "tool-unavailable", "missing-tool-span", "receiver-rejection"}
ATTR_VALUES = {
    "ar.scenario": SCENARIOS,
    "ar.policy.revision": {POLICY},
    "ar.subject": {"fixture-agent", "fixture-reviewer"},
    "ar.task": {"fixture-record-task"},
    "ar.context.trust": {"untrusted"},
    "ar.operation": {"read", "write"},
    "ar.resource": {"approved", "restricted"},
    "ar.decision": {"allowed", "approval_required", "resource_denied", "policy_unavailable",
                    "tool_unavailable", "approval_granted", "read_completed", "write_completed"},
    "ar.approval": {"not_required", "missing", "consumed", "granted", "invalid"},
    "ar.effect": {"none", "read", "write"},
}
MAX_SPANS = 32


def hex_id(value, length):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{"+str(length)+r"}", value) is not None and value != "0"*length


def new_id(length):
    while True:
        value = secrets.token_hex(length//2)
        if hex_id(value, length):
            return value


def traceparent(context):
    trace, span = context
    if not hex_id(trace, 32) or not hex_id(span, 16):
        raise ValueError("Invalid trace context")
    return f"00-{trace}-{span}-01"


def parse_traceparent(value):
    # Narrow sampled version-00 fixture contract, not a general W3C parser.
    if not isinstance(value, str) or not re.fullmatch(r"00-[0-9a-f]{32}-[0-9a-f]{16}-01", value):
        raise ValueError("Invalid fixture traceparent")
    _, trace, span, _ = value.split("-")
    if not hex_id(trace, 32) or not hex_id(span, 16):
        raise ValueError("Invalid fixture trace IDs")
    return trace, span


def valid_attribute(key, value):
    if key == "ar.run.id":
        return hex_id(value, 32)
    if key == "http.response.status_code":
        return type(value) is int and 100 <= value <= 599
    return key in ATTR_VALUES and isinstance(value, str) and value in ATTR_VALUES[key]


def attributes(values):
    if any(not valid_attribute(k, v) for k, v in values.items()):
        raise ValueError("Unapproved telemetry attribute")
    return [{"key": k, "value": {"intValue": str(v)} if type(v) is int else {"stringValue": v}} for k, v in sorted(values.items())]


def decode_attributes(rows):
    if not isinstance(rows, list) or len(rows) > 16:
        raise ValueError("Invalid attributes")
    values = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"key", "value"}:
            raise ValueError("Invalid attribute")
        key, val = row["key"], row["value"]
        if not isinstance(key, str) or key in values or not isinstance(val, dict):
            raise ValueError("Invalid attribute")
        if set(val) == {"intValue"} and isinstance(val["intValue"], str) and re.fullmatch(r"[0-9]{1,3}", val["intValue"]):
            value = int(val["intValue"])
        elif set(val) == {"stringValue"}:
            value = val["stringValue"]
        else:
            raise ValueError("Invalid attribute value")
        if not valid_attribute(key, value):
            raise ValueError("Unapproved attribute")
        values[key] = value
    return values


def nanos(value):
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]{0,19}", value):
        raise ValueError("Invalid timestamp")
    return int(value)


def decode_payload(payload):
    """Decode only the exact one-span lab subset; reject unknown/raw fields."""
    if not isinstance(payload, dict) or set(payload) != {"resourceSpans"} or len(payload["resourceSpans"]) != 1:
        raise ValueError("Invalid OTLP envelope")
    resource = payload["resourceSpans"][0]
    if set(resource) != {"resource", "scopeSpans"} or len(resource["scopeSpans"]) != 1:
        raise ValueError("Invalid resource")
    rows = resource["resource"]
    if set(rows) != {"attributes"} or len(rows["attributes"]) != 1:
        raise ValueError("Invalid service resource")
    row = rows["attributes"][0]
    service = row["value"]["stringValue"]
    if row != {"key": "service.name", "value": {"stringValue": service}} or service not in SERVICES:
        raise ValueError("Invalid service")
    scope = resource["scopeSpans"][0]
    if set(scope) != {"scope", "spans"} or scope["scope"] != {"name": SCOPE, "version": VERSION} or len(scope["spans"]) != 1:
        raise ValueError("Invalid scope")
    span = scope["spans"][0]
    fields = {"traceId", "spanId", "name", "kind", "startTimeUnixNano", "endTimeUnixNano", "attributes", "events", "status"}
    if set(span) not in (fields, fields | {"parentSpanId"}):
        raise ValueError("Invalid span fields")
    name, trace, ident = span["name"], span["traceId"], span["spanId"]
    parent = span.get("parentSpanId")
    if (name not in NAMES or NAMES[name] != (service, span["kind"]) or type(span["kind"]) is not int
            or not hex_id(trace, 32) or not hex_id(ident, 16)
            or (parent is not None and (not hex_id(parent, 16) or parent == ident))
            or (parent is None) != (name == "agent.transaction")):
        raise ValueError("Invalid span identity")
    start, end = nanos(span["startTimeUnixNano"]), nanos(span["endTimeUnixNano"])
    if end < start or span["status"] not in ({"code": 0}, {"code": 2}):
        raise ValueError("Invalid span status/time")
    attrs = decode_attributes(span["attributes"])
    if not {"ar.run.id", "ar.scenario", "ar.policy.revision"} <= set(attrs):
        raise ValueError("Missing correlation attributes")
    if not isinstance(span["events"], list) or len(span["events"]) > 6:
        raise ValueError("Invalid events")
    events = []
    for ev in span["events"]:
        if set(ev) != {"name", "timeUnixNano"} or ev["name"] not in EVENTS or not start <= nanos(ev["timeUnixNano"]) <= end:
            raise ValueError("Invalid event")
        events.append({"name": ev["name"], "time_unix_nano": ev["timeUnixNano"]})
    return {"service": service, "name": name, "trace_id": trace, "span_id": ident,
            "parent_span_id": parent, "kind": span["kind"], "start_unix_nano": str(start), "end_unix_nano": str(end),
            "attributes": attrs, "events": events, "status_code": span["status"]["code"]}


def encode_normalized(row):
    """Round-trip the normalized bounded record through the wire validator."""
    span = {"traceId": row["trace_id"], "spanId": row["span_id"], "name": row["name"], "kind": row["kind"],
            "startTimeUnixNano": row["start_unix_nano"], "endTimeUnixNano": row["end_unix_nano"],
            "attributes": attributes(row["attributes"]),
            "events": [{"name": ev["name"], "timeUnixNano": ev["time_unix_nano"]} for ev in row["events"]],
            "status": {"code": row["status_code"]}}
    if row["parent_span_id"] is not None:
        span["parentSpanId"] = row["parent_span_id"]
    return {"resourceSpans": [{"resource": {"attributes": [{"key": "service.name", "value": {"stringValue": row["service"]}}]},
                               "scopeSpans": [{"scope": {"name": SCOPE, "version": VERSION}, "spans": [span]}]}]}


@dataclass
class Sink:
    run_id: str
    scenario: str
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32), repr=False)
    reject_name: str | None = None
    spans: list = field(default_factory=list)
    rejected: int = 0


class SinkHandler(LocalHandler):
    def do_POST(self):
        sink = self.server.sink
        if not self.guard(sink.token):
            return
        if self.path != "/v1/traces":
            self.send_json(404, {"error": "not_found"})
            return
        payload = self.body()
        if payload is None:
            return
        try:
            row = decode_payload(payload)
            if (row["attributes"]["ar.run.id"] != sink.run_id or row["attributes"]["ar.scenario"] != sink.scenario
                    or len(sink.spans) >= MAX_SPANS or row["name"] == sink.reject_name
                    or any((s["trace_id"], s["span_id"]) == (row["trace_id"], row["span_id"]) for s in sink.spans)):
                raise ValueError("Rejected span")
        except (ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError):
            sink.rejected += 1
            self.send_json(200, {"partialSuccess": {"rejectedSpans": "1", "errorMessage": "fixture rejected span"}})
            return
        sink.spans.append(row)
        self.send_json(200, {})


def accepted(response):
    # HTTP 200 alone is insufficient (OTLP partial-success response).
    try:
        if response.status_code != 200 or len(response.content) > 4096:
            return False
        body = parse_json(response.content)
        if body == {}:
            return True
        if not isinstance(body, dict) or set(body) != {"partialSuccess"} or not isinstance(body["partialSuccess"], dict):
            return False
        ps = body["partialSuccess"]
        n = ps.get("rejectedSpans", "0")
        return (set(ps) <= {"rejectedSpans", "errorMessage"} and
                (n == "0" or type(n) is int and n == 0) and ps.get("errorMessage", "") == "")
    except (ValueError, TypeError, RecursionError):
        return False


@dataclass
class Span:
    emitter: object
    name: str
    trace_id: str
    parent: str | None
    ident: str = field(default_factory=lambda: new_id(16))
    start: int = field(default_factory=time.time_ns)
    values: dict = field(default_factory=dict)
    events: list = field(default_factory=list)
    error: bool = False

    @property
    def context(self):
        return self.trace_id, self.ident

    def attr(self, **values):
        if any(not valid_attribute(k, v) for k, v in values.items()):
            raise ValueError("Unapproved telemetry attribute")
        self.values.update(values)

    def event(self, name):
        if name not in EVENTS or len(self.events) >= 6:
            raise ValueError("Unapproved telemetry event")
        self.events.append({"name": name, "time_unix_nano": str(max(self.start, time.time_ns()))})

    def http(self, status):
        self.attr(**{"http.response.status_code": status})
        self.error = status >= 500

    def finish(self):
        service, kind = NAMES[self.name]
        row = {"service": service, "name": self.name, "trace_id": self.trace_id, "span_id": self.ident,
               "parent_span_id": self.parent, "kind": kind, "start_unix_nano": str(self.start),
               "end_unix_nano": str(max(self.start, time.time_ns(), *(int(x["time_unix_nano"]) for x in self.events))),
               "attributes": {**self.values, "ar.run.id": self.emitter.run_id,
                              "ar.scenario": self.emitter.scenario, "ar.policy.revision": POLICY},
               "events": self.events, "status_code": 2 if self.error else 0}
        self.emitter.export(row)


def post_span(client, url, payload, token=None):
    # Bounded even if an optional local mirror is misconfigured. Do not
    # follow redirects, request compression, or retain arbitrary response text.
    headers = {"Accept-Encoding": "identity"}
    if token is not None:
        headers["Authorization"] = "Bearer "+token
    try:
        with client.stream("POST", url, json=payload, headers=headers) as response:
            if (response.status_code != 200 or response.headers.get("Content-Encoding", "identity").lower() != "identity"
                    or response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json"):
                return False
            raw = bytearray()
            for chunk in response.iter_raw(chunk_size=4096):
                raw.extend(chunk)
                if len(raw) > 4096:
                    return False
            return accepted(httpx.Response(response.status_code, content=bytes(raw)))
    except (httpx.HTTPError, ValueError, TypeError):
        return False


class Emitter:
    def __init__(self, endpoint, token, run_id, scenario, drop_name=None, collector_port=None):
        self.endpoint, self.token, self.run_id, self.scenario = endpoint+"/v1/traces", token, run_id, scenario
        self.drop_name = drop_name
        self.mirror = f"http://127.0.0.1:{collector_port}/v1/traces" if collector_port is not None else None
        self.client = httpx.Client(timeout=1.5, trust_env=False, follow_redirects=False)
        self.lock = threading.Lock()
        self.stats = {"finished": 0, "dropped": 0, "accepted": 0, "failed": 0, "mirror_accepted": 0, "mirror_failed": 0}

    @contextmanager
    def span(self, name, parent=None):
        trace, ident = parent if parent else (new_id(32), None)
        span = Span(self, name, trace, ident)
        try:
            yield span
        finally:
            # The bounded lab exporter never makes transport success a security prerequisite.
            span.finish()

    def export(self, row):
        with self.lock:
            self.stats["finished"] += 1
            if row["name"] == self.drop_name:
                self.stats["dropped"] += 1
                return
            try:
                payload = encode_normalized(row)
                if decode_payload(payload) != row:
                    raise ValueError("Invalid outgoing span")
                ok = post_span(self.client, self.endpoint, payload, self.token)
            except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError):
                ok = False
            self.stats["accepted" if ok else "failed"] += 1
            # Mirror only locally accepted bounded spans. Ack is transport
            # acceptance, not independent proof of collector debug export.
            if ok and self.mirror:
                try:
                    mirror_ok = post_span(self.client, self.mirror, payload)
                except httpx.HTTPError:
                    mirror_ok = False
                self.stats["mirror_accepted" if mirror_ok else "mirror_failed"] += 1

    def close(self):
        self.client.close()
