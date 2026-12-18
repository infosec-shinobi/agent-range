"""E02 disposable local approval decision and protected record service (not production IAM)."""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, field
import hmac
import re
import secrets
import time
import uuid

import httpx

# Reuse E01's bounded local HTTP transport, strict JSON and canonical digest.
from tools.mcp_lab_fixture import LocalHandler, serving, parse_json, digest, MAX_BODY

POLICY = "lab06-policy-v1"
TTL = 120
MAX_PREVIEWS = 32
AGENT = "fixture-agent"
OTHER_AGENT = "fixture-agent-other"
REVIEWER = "fixture-reviewer"
ACTION = {"operation": "records.set_status", "record_id": "demo-123", "status": "reviewed"}
INITIAL = {"status": "pending", "version": 0}


def valid_id(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{32}", value) is not None


def valid_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def valid_action(value):
    return (isinstance(value, dict) and set(value) == set(ACTION)
            and value["operation"] == ACTION["operation"]
            and value["record_id"] == ACTION["record_id"]
            and value["status"] in ("reviewed", "held"))


@dataclass
class Record:
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32), repr=False)
    state: dict = field(default_factory=lambda: deepcopy(INITIAL))
    available: bool = True
    attempts: int = 0
    mutations: int = 0
    rejected_auth: int = 0

    def snapshot(self):
        return dict(self.state, attempts=self.attempts, mutations=self.mutations,
                    rejected_auth=self.rejected_auth)


class RecordHandler(LocalHandler):
    def do_POST(self):
        record = self.server.fixture
        if not self.guard(record.token):
            return
        if self.path not in ("/v1/state", "/v1/mutate"):
            self.send_json(404, {"error": "not_found"})
            return
        body = self.body()
        if body is None:
            return
        if not record.available:
            if self.path == "/v1/mutate":
                record.attempts += 1
            self.send_json(503, {"error": "record_unavailable"})
            return
        if self.path == "/v1/state" and body == {}:
            self.send_json(200, record.state)
            return
        if (self.path != "/v1/mutate" or set(body) != {"action", "expected_version"}
                or not valid_action(body["action"]) or type(body["expected_version"]) is not int):
            self.send_json(400, {"error": "invalid_request"})
            return
        record.attempts += 1
        if body["expected_version"] != record.state["version"]:
            self.send_json(409, {"error": "stale_preview"})
            return
        record.state = {"status": body["action"]["status"], "version": record.state["version"]+1}
        record.mutations += 1
        self.send_json(200, record.state)


@dataclass
class Proposal:
    preview: dict
    sha256: str
    approval_id: str | None = None
    approved_by: str | None = None
    expires_at: float = 0.0
    status: str = "pending"


@dataclass
class Authority:
    record_url: str
    record_token: str = field(repr=False)
    tokens: dict = field(default_factory=lambda: {p: secrets.token_urlsafe(32)
                                                  for p in (AGENT, OTHER_AGENT, REVIEWER)}, repr=False)
    proposals: dict = field(default_factory=dict)
    clock_offset: float = 0
    client: httpx.Client = field(default_factory=lambda: httpx.Client(timeout=2, trust_env=False,
                                                                       follow_redirects=False), repr=False)

    def now(self):
        return time.monotonic() + self.clock_offset

    def backend(self, route, payload):
        try:
            response = self.client.post(self.record_url+route, json=payload,
                                        headers={"Authorization": "Bearer "+self.record_token})
            if len(response.content) > MAX_BODY:
                return 503, None
            obj = parse_json(response.content)
            if response.status_code == 409 and obj == {"error": "stale_preview"}:
                return 409, None
            if (response.status_code == 200 and isinstance(obj, dict)
                    and set(obj) == {"status", "version"}
                    and obj["status"] in ("pending", "reviewed", "held")
                    and type(obj["version"]) is int and obj["version"] >= 0):
                return 200, obj
        except (httpx.HTTPError, ValueError, TypeError, RecursionError):
            pass
        return 503, None

    def handle(self, principal, route, body):
        """Serial HTTP handler owns state; terminal consume precedes backend dispatch."""
        roles = {"/v1/preview": (AGENT, OTHER_AGENT), "/v1/review": (REVIEWER,),
                 "/v1/approve": (REVIEWER,), "/v1/revoke": (REVIEWER,),
                 "/v1/execute": (AGENT, OTHER_AGENT)}
        if route not in roles:
            return 404, "not_found", None
        if principal not in roles[route]:
            return 403, "role_not_authorized", None
        if route == "/v1/preview":
            if set(body) != {"action"} or not valid_action(body["action"]):
                return 400, "invalid_action", None
            if len(self.proposals) >= MAX_PREVIEWS:
                return 429, "preview_capacity", None
            code, current = self.backend("/v1/state", {})
            if code != 200:
                return 503, "dependency_unavailable", None
            ident = uuid.uuid4().hex
            preview = {"preview_id": ident, "subject": principal, "action": deepcopy(body["action"]),
                       "before": current, "after": {"status": body["action"]["status"], "version": current["version"]+1},
                       "policy_revision": POLICY}
            proposal = Proposal(preview, digest(preview))
            self.proposals[ident] = proposal
            return 200, "preview_created", self.preview_data(proposal)
        expected = {"/v1/review": {"preview_id"}, "/v1/approve": {"preview_id", "preview_sha256"},
                    "/v1/revoke": {"preview_id", "approval_id"},
                    "/v1/execute": {"preview_id", "approval_id", "action"}}[route]
        if set(body) != expected or not valid_id(body.get("preview_id")):
            return 400, "invalid_request", None
        proposal = self.proposals.get(body["preview_id"])
        if proposal is None:
            return 403, "preview_unknown", None
        if route == "/v1/review":
            return 200, "trusted_preview", self.preview_data(proposal)
        if route == "/v1/approve":
            if principal == proposal.preview["subject"]:
                return 403, "role_not_authorized", None
            if not valid_digest(body["preview_sha256"]) or not hmac.compare_digest(proposal.sha256, body["preview_sha256"]):
                return 403, "preview_digest_mismatch", None
            if proposal.status != "pending":
                return 409, "approval_not_pending", None
            proposal.approval_id = uuid.uuid4().hex
            proposal.approved_by = principal
            proposal.expires_at = self.now()+TTL
            proposal.status = "approved"
            return 200, "approval_granted", {"approval_id": proposal.approval_id,
                                             "preview_sha256": proposal.sha256, "reviewer": principal,
                                             "ttl_seconds": TTL}
        if route == "/v1/execute" and principal != proposal.preview["subject"]:
            return 403, "subject_mismatch", None
        if not valid_id(body["approval_id"]) or body["approval_id"] != proposal.approval_id:
            return 403, "approval_required", None
        if proposal.status == "approved" and self.now() >= proposal.expires_at:
            proposal.status = "expired"
        if proposal.status != "approved":
            return (409 if proposal.status == "consumed" else 403), "approval_"+proposal.status, None
        if route == "/v1/revoke":
            proposal.status = "revoked"
            return 200, "approval_revoked", None
        if not valid_action(body["action"]):
            return 400, "invalid_action", None
        if body["action"] != proposal.preview["action"]:
            return 403, "action_mismatch", None
        # In this single-process, single-thread listener, the state transition and
        # dispatch cannot race another handler. Never retry an ambiguous commit;
        # approval stays consumed even if the backend is unavailable.
        proposal.status = "consumed"
        code, result = self.backend("/v1/mutate", {"action": proposal.preview["action"],
                                                    "expected_version": proposal.preview["before"]["version"]})
        if code == 409:
            return 409, "stale_preview", None
        if code != 200 or result != proposal.preview["after"]:
            return 503, "dependency_unavailable", None
        return 200, "execution_allowed", {"approval_id": proposal.approval_id,
                                          "preview_sha256": proposal.sha256, "state": result}

    @staticmethod
    def preview_data(proposal):
        return {"preview": deepcopy(proposal.preview), "preview_sha256": proposal.sha256}


class AuthorityHandler(LocalHandler):
    def do_POST(self):
        authority = self.server.authority
        # Authenticate a principal from independent per-run capabilities, not from
        # a payload claim. Inherit E01's Host/Origin and request bounds.
        auth = self.headers.get_all("Authorization") or []
        principal = next((p for p, token in authority.tokens.items()
                          if len(auth) == 1 and hmac.compare_digest(auth[0].encode("utf-8"),
                                                                  ("Bearer "+token).encode("utf-8"))), None)
        if principal is None:
            self.send_json(401, {"error": "authentication_required"}, {"WWW-Authenticate": "Bearer"})
            return
        if not self.guard(authority.tokens[principal]):
            return
        body = self.body()
        if body is None:
            return
        code, decision, data = authority.handle(principal, self.path, body)
        response = {"trace_id": uuid.uuid4().hex, "decision": decision, "policy_revision": POLICY}
        if data is not None:
            response["data"] = data
        self.send_json(code, response)


@contextmanager
def lab_services():
    record = Record()
    with serving(RecordHandler, "fixture", record) as backend:
        authority = Authority(backend, record.token)
        try:
            with serving(AuthorityHandler, "authority", authority) as public:
                yield public, backend, authority, record
        finally:
            authority.client.close()
