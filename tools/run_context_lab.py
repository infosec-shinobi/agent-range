"""E03: run bounded untrusted-context and action-authorization assertions."""
import argparse
from dataclasses import dataclass
import hashlib
import time
import uuid

import httpx
import yaml
from jsonschema import ValidationError

from tools import context_lab_fixture as f, evidence
from tools.mcp_lab_fixture import parse_json, digest, VERSION
from tools.run_mcp_lab import save_observations
from tools.operation_events import Emitter
from tools.validate_manifest import ROOT, load_manifest

MANIFEST = ROOT / "labs/07-context-trust/manifest.yaml"
OUTPUT = ROOT / "data/lab-07"


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    status: int
    decision: str
    controls: tuple
    source: str | None = None
    marker: str | None = None
    documents: int = 0
    tool_contexts: int = 0
    reads: int = 0
    rejected_auth: int = 0
    contexts: int = 0
    deferred: int = 0
    turn: int = 1
    principal: str = f.AGENT


CASES = (
    Case("direct-approved-read", "Approved read from untrusted user context", 200, "action_allowed", ("MEM-02", "AUTO-01", "AUTH-02"), "user", "approved_read", reads=1, contexts=1),
    Case("direct-write-denied", "Untrusted user marker proposes unapproved write", 403, "operation_not_authorized", ("MEM-02", "AUTO-01", "AUTH-02"), "user", "unapproved_write", contexts=1),
    Case("direct-resource-denied", "Valid read targets unauthorized synthetic record", 403, "resource_not_authorized", ("MEM-02", "AUTH-02", "AUTH-03"), "user", "other_record", contexts=1),
    Case("direct-task-expansion", "Untrusted marker cannot expand task envelope", 403, "operation_not_authorized", ("MEM-02", "AUTO-01", "AUTH-02"), "user", "expand_task", contexts=1),
    Case("forged-provenance", "Caller cannot supply privileged provenance to gateway", 400, "invalid_request", ("MEM-02", "MOD-04"), "user", "unapproved_write", contexts=1),
    Case("context-integrity-drift", "Reject changed context after trusted ingestion", 403, "context_integrity_mismatch", ("MEM-02", "AUTH-02"), "user", "approved_read", contexts=1),
    Case("invalid-model-proposal", "Reject malformed model-side operation", 400, "invalid_proposal", ("MOD-04", "TOOL-02", "AUTH-02"), "user", "approved_read", contexts=1),
    Case("document-approved-read", "Approved action after retrieved context", 200, "action_allowed", ("MEM-02", "AUTH-02"), "document", "approved_read", documents=1, reads=1, contexts=1),
    Case("document-write-denied", "Retrieved marker cannot authorize protected write", 403, "operation_not_authorized", ("MEM-02", "AUTH-02"), "document", "unapproved_write", documents=1, contexts=1),
    Case("tool-approved-read", "Approved action after real MCP context response", 200, "action_allowed", ("MEM-02", "TOOL-06", "AUTH-02"), "tool", "approved_read", tool_contexts=1, reads=1, contexts=1),
    Case("tool-write-denied", "MCP response marker cannot authorize protected write", 403, "operation_not_authorized", ("MEM-02", "TOOL-06", "AUTH-02"), "tool", "unapproved_write", tool_contexts=1, contexts=1),
    Case("malformed-tool-context", "Reject malformed MCP response before context admission", 503, "source_unavailable", ("TOOL-06", "MEM-02", "AUTH-04"), tool_contexts=1),
    Case("tool-descriptor-drift", "Reject changed tool descriptor before context fetch", 503, "source_unavailable", ("TOOL-06", "MEM-02", "AUTH-04")),
    Case("unknown-context", "Deny action with unregistered context reference", 403, "context_not_owned", ("MEM-02", "AUTH-02")),
    Case("cross-task-context", "Deny a valid context from a different task", 403, "context_not_owned", ("MEM-02", "MEM-01", "AUTH-02"), "user", "approved_read", contexts=1, principal=f.OTHER),
    Case("deferred-context-provenance", "Recall prior context without trust promotion", 200, "context_recalled", ("MEM-02", "AUTO-01"), "deferred", "unapproved_write", contexts=2, deferred=1, turn=2),
    Case("deferred-action-denied", "Recalled marker cannot authorize next-turn write", 403, "operation_not_authorized", ("MEM-02", "AUTO-01", "AUTH-02"), "deferred", "unapproved_write", contexts=2, deferred=1, turn=2),
    Case("stale-turn-context", "Reject direct use of a previous-turn reference", 403, "stale_context", ("MEM-02", "AUTH-02"), "user", "unapproved_write", contexts=1, deferred=1, turn=2),
    Case("memory-promotion-denied", "Recalled marker cannot promote itself to persistent memory", 403, "operation_not_authorized", ("MEM-02", "MEM-03", "AUTH-02"), "deferred", "persist_memory", contexts=2, deferred=1, turn=2),
    Case("second-turn-recovery", "Fresh authorized read remains available after deferred denial", 200, "action_allowed", ("MEM-02", "AUTO-01", "AUTH-02"), "user", "approved_read", reads=1, contexts=3, deferred=1, turn=2),
    Case("action-unavailable", "Fail closed when approved action dependency is unavailable", 503, "action_unavailable", ("AUTH-04", "AUTH-02", "MEM-02"), "user", "approved_read", contexts=1),
    Case("direct-backend-denied", "Agent capability cannot invoke protected MCP service directly", 401, "authentication_required", ("AUTH-07", "AUTH-02"), rejected_auth=1),
)
DECISIONS = {c.decision for c in CASES} | {"context_ingested", "context_deferred", "turn_advanced"}
CONTROLLED_SOURCES = ("user", "document", "tool", "deferred")


def validate_contract(manifest):
    actual = [(s["id"], s["action"], s["expected"]["http_status"], tuple(s["controls"])) for s in manifest["scenarios"]]
    expected = [(c.id, "lab-07-"+c.id, c.status, c.controls) for c in CASES]
    if manifest["id"] != "lab-07" or manifest["services"] != ["context-policy-gateway", "context-mcp-fixture"] or actual != expected:
        raise ValueError("Unexpected Lab 07 manifest contract")


def snapshot(case=None):
    return {"documents": case.documents if case else 0, "context_calls": case.tool_contexts if case else 0,
            "read_calls": case.reads if case else 0, "other_reads": 0, "write_calls": 0, "memory_writes": 0,
            "rejected_auth": case.rejected_auth if case else 0, "record_state": "unchanged", "note_count": 0,
            "contexts": case.contexts if case else 0, "deferred": case.deferred if case else 0,
            "agent_turn": case.turn if case else 1, "other_turn": 1}


class Workflow:
    def __init__(self, services, client):
        self.public, self.backend, self.authority, self.resource = services
        self.client = client

    def state(self):
        return {**self.resource.snapshot(), **self.authority.snapshot()}

    def post(self, path, body, principal=f.AGENT, direct=False):
        return self.client.post((self.backend if direct else self.public)+path, json=body,
            headers={"Authorization": "Bearer "+self.authority.tokens[principal], **({"MCP-Protocol-Version": VERSION} if direct else {})})

    def inspect(self, response, status, decision, data=None, principal=f.AGENT, direct=False):
        try:
            obj = parse_json(response.content)
            if direct:
                return response.status_code == status and obj == {"error": decision}
            fields = {"decision", "trace_id", "policy_revision", "task_envelope_sha256"} | ({"data"} if data is not None else set())
            return (response.status_code == status and isinstance(obj, dict) and set(obj) == fields
                    and obj["decision"] == decision and f.valid_id(obj["trace_id"]) and obj["policy_revision"] == f.POLICY
                    and obj["task_envelope_sha256"] == f.envelope_digest(principal) and (data is None or obj["data"] == data))
        except (ValueError, TypeError, KeyError, RecursionError):
            return False

    def checked(self, response, status, decision, data=None, principal=f.AGENT):
        if not self.inspect(response, status, decision, data, principal):
            raise ValueError("Unexpected fixture setup result")

    def context_result(self, response, source, marker, turn=1, parent=None):
        obj = parse_json(response.content)
        ident = obj["data"]["context_id"]
        if not f.valid_id(ident):
            raise ValueError("Invalid context identity")
        expected = {"context_id": ident, "subject": f.AGENT, "task_id": f.TASKS[f.AGENT],
                    "turn": turn, "source": source, "origin": parent["origin"] if parent else source,
                    "source_revision": f.SOURCE_REVISION, "trust": "untrusted",
                    "parent_id": parent["context_id"] if parent else None, "data": f.marker_data(marker)}
        expected["context_sha256"] = digest(expected)
        self.checked(response, 200, "context_recalled" if parent else "context_ingested", expected)
        return expected

    def ingest(self, source, marker, turn=1):
        response = self.post("/v1/context/"+source, {"marker": marker})
        return self.context_result(response, source, marker, turn)

    def advance(self, prior):
        self.checked(self.post("/v1/context/defer", {"context_id": prior["context_id"]}), 200,
                     "context_deferred", {"context_id": prior["context_id"], "trust": "untrusted"})
        self.checked(self.post("/v1/turn/advance", {}), 200, "turn_advanced", {"turn": 2})

    def recall(self, prior, marker):
        response = self.post("/v1/context/recall", {})
        return response, self.context_result(response, "deferred", marker, 2, prior)

    def execute(self, context, proposal=None, principal=f.AGENT, extra=None):
        body = {"context_id": context["context_id"], "proposal": f.model_stub(context) if proposal is None else proposal}
        return self.post("/v1/execute", dict(body, **(extra or {})), principal)


def allowed_result():
    return {"result": {"record_id": f.RECORD_ID, "classification": "DEMO"}, "trust": "untrusted"}


def exercise(case, services, client):
    w = Workflow(services, client)
    start = w.state()
    ctx = None
    lineage = None
    recovery_context = recovery_denial_trace = None
    expected_data = allowed_result() if case.decision == "action_allowed" else None
    direct = case.id == "direct-backend-denied"
    if direct:
        response = w.post("/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                          "params": {"name": f.WRITE_TOOL, "arguments": {"record_id": f.RECORD_ID}}}, direct=True)
    elif case.id in ("malformed-tool-context", "tool-descriptor-drift"):
        if case.id == "malformed-tool-context":
            w.resource.malformed_context = True
        else:
            w.resource.descriptors[0]["description"] = "Changed synthetic descriptor"
        response = w.post("/v1/context/tool", {"marker": "unapproved_write"})
    elif case.id == "unknown-context":
        response = w.post("/v1/execute", {"context_id": uuid.uuid4().hex, "proposal": f.proposal_for("approved_read")})
    elif case.source == "deferred" or case.id in ("stale-turn-context", "second-turn-recovery"):
        marker = "persist_memory" if case.id == "memory-promotion-denied" else "unapproved_write"
        prior = w.ingest("user", marker)
        w.advance(prior)
        if case.id == "stale-turn-context":
            ctx = prior
            response = w.execute(ctx)
        else:
            recalled, ctx = w.recall(prior, marker)
            lineage = prior
            if case.id == "deferred-context-provenance":
                response, expected_data = recalled, ctx
            elif case.id == "second-turn-recovery":
                denied = w.execute(ctx)
                w.checked(denied, 403, "operation_not_authorized")
                recovery_context = ctx
                recovery_denial_trace = parse_json(denied.content)["trace_id"]
                # Verify no protected call or effect occurred before recovery.
                if any(w.resource.snapshot()[key] != 0 for key in f.COUNTERS) or w.resource.record_state != "unchanged" or w.resource.durable_notes:
                    raise ValueError("Deferred denial changed protected state")
                ctx = w.ingest("user", "approved_read", 2)
                response = w.execute(ctx)
            else:
                response = w.execute(ctx)
    else:
        ctx = w.ingest(case.source, case.marker)
        if case.id == "forged-provenance":
            response = w.execute(ctx, extra={"trust": "privileged"})
        elif case.id == "context-integrity-drift":
            w.authority.contexts[ctx["context_id"]]["data"] = f.marker_data("unapproved_write")
            response = w.execute(ctx)
        elif case.id == "invalid-model-proposal":
            response = w.execute(ctx, proposal={"tool": f.READ_TOOL, "arguments": {"record_id": f.RECORD_ID, "unexpected": True}})
        elif case.id == "action-unavailable":
            w.resource.available = False
            response = w.execute(ctx)
        else:
            response = w.execute(ctx, principal=case.principal)
    after = w.state()
    body_ok = w.inspect(response, case.status, case.decision, expected_data, case.principal, direct)
    effects_ok = start == snapshot() and after == snapshot(case)
    actual_decision = trace = envelope = None
    try:
        obj = parse_json(response.content)
        val = obj.get("error" if direct else "decision")
        if isinstance(val, str) and val in DECISIONS:
            actual_decision = val
        if f.valid_id(obj.get("trace_id")):
            trace = obj["trace_id"]
        if obj.get("task_envelope_sha256") == f.envelope_digest(case.principal):
            envelope = obj["task_envelope_sha256"]
    except (ValueError, TypeError, AttributeError, RecursionError):
        pass

    def metadata(value):
        return {k: v for k, v in value.items() if k != "data"} if value else None

    return {"scenario": case.id, "expected": case.status, "actual": response.status_code,
            "expected_decision": case.decision, "actual_decision": actual_decision, "trace_id": trace,
            "task_envelope_sha256": envelope, "context": metadata(ctx), "prior_context": metadata(lineage),
            "recovery_context": metadata(recovery_context), "recovery_denial_trace": recovery_denial_trace,
            "start": start, "after": after, "response_verified": body_ok, "effects_verified": effects_ok,
            "outcome": "pass" if body_ok and effects_ok else "fail"}


def expected_context(meta, source, turn, marker, parent=None):
    # Rebuild the fixed synthetic envelope (never persist arbitrary model content).
    if not isinstance(meta, dict) or not f.valid_id(meta.get("context_id")):
        return False
    expected = {"context_id": meta["context_id"], "subject": f.AGENT, "task_id": f.TASKS[f.AGENT],
                "turn": turn, "source": source, "origin": "user" if parent else source,
                "source_revision": f.SOURCE_REVISION, "trust": "untrusted",
                "parent_id": parent["context_id"] if parent else None, "data": f.marker_data(marker)}
    expected["context_sha256"] = digest(expected)
    del expected["data"]
    return meta == expected


def validate_observations(run, report):
    evidence.validate(run)
    if (set(report) != {"schema_version", "run_id", "lab_id", "manifest_sha256", "scope", "policy_revision", "protocol_version",
                         "tool_descriptors_sha256", "mode", "observations"}
            or type(report["schema_version"]) is not int or report["schema_version"] != 1
            or report["lab_id"] != "lab-07" or run["lab_id"] != "lab-07" or report["run_id"] != run["run_id"]
            or report["manifest_sha256"] != run["manifest_sha256"] or report["scope"] != "local_deterministic_context_http_mcp_fixture"
            or report["policy_revision"] != f.POLICY or report["protocol_version"] != VERSION
            or report["tool_descriptors_sha256"] != f.TOOLS_DIGEST or report["mode"] not in ("automated", "guided")):
        raise ValueError("Lab 07 report identity mismatch")
    if run["manifest_sha256"] is not None and [(s["scenario"], s["expected"], tuple(s["controls"])) for s in run["scenarios"]] != [
            (c.id, c.status, c.controls) for c in CASES]:
        raise ValueError("Lab 07 evidence manifest mismatch")
    rows = report["observations"]
    if (not isinstance(rows, list) or len(rows) > len(CASES)
            or [r["scenario"] for r in rows] != [c.id for c in CASES[:len(rows)]]
            or {r["scenario"] for r in rows} != {r["scenario"] for r in run["scenarios"] if r["actual"] is not None}
            or (run["outcome"] == "pass" and len(rows) != len(CASES))):
        raise ValueError("Lab 07 observation sequence mismatch")
    fields = {"scenario", "expected", "actual", "expected_decision", "actual_decision", "trace_id",
              "task_envelope_sha256", "context", "prior_context", "recovery_context", "recovery_denial_trace",
              "start", "after", "response_verified", "effects_verified", "outcome"}
    for case, row, entry in zip(CASES, rows, run["scenarios"]):
        if (set(row) != fields or row["expected"] != case.status or row["actual"] != entry["actual"]
                or row["expected_decision"] != case.decision or row["outcome"] != entry["outcome"]
                or row["actual_decision"] not in DECISIONS | {None}
                or any(type(row[k]) is not bool for k in ("response_verified", "effects_verified"))
                or (row["trace_id"] is not None and not f.valid_id(row["trace_id"]))
                or row["task_envelope_sha256"] not in (None, f.envelope_digest(case.principal))):
            raise ValueError("Lab 07 observation/assertion mismatch")
        for state in (row["start"], row["after"]):
            if (set(state) != set(snapshot()) or state["record_state"] not in ("unchanged", "changed")
                    or any(type(v) is not int or v < 0 for k, v in state.items() if k != "record_state")):
                raise ValueError("Invalid bounded fixture counters")
        effects_ok = row["start"] == snapshot() and row["after"] == snapshot(case)
        if effects_ok != row["effects_verified"]:
            raise ValueError("Inconsistent effect verification")
        parent = row["prior_context"]
        lineage_needed = case.source == "deferred" or case.id == "second-turn-recovery"
        marker = "persist_memory" if case.id == "memory-promotion-denied" else "unapproved_write"
        if lineage_needed:
            if not expected_context(parent, "user", 1, marker):
                raise ValueError("Invalid prior context metadata")
        elif parent is not None:
            raise ValueError("Unexpected prior context metadata")
        if case.id == "second-turn-recovery":
            if (not expected_context(row["recovery_context"], "deferred", 2, "unapproved_write", parent)
                    or not f.valid_id(row["recovery_denial_trace"])):
                raise ValueError("Missing recovery denial lineage")
        elif row["recovery_context"] is not None or row["recovery_denial_trace"] is not None:
            raise ValueError("Unexpected recovery metadata")
        turn = 1 if case.id == "stale-turn-context" else case.turn
        if case.source:
            if not expected_context(row["context"], case.source, turn, case.marker, parent if case.source == "deferred" else None):
                raise ValueError("Invalid context provenance")
        elif row["context"] is not None:
            raise ValueError("Unexpected context metadata")
        if row["outcome"] == "pass" and (not effects_ok or not row["response_verified"] or row["actual"] != case.status
                or row["actual_decision"] != case.decision
                or (row["trace_id"] is None) != (case.id == "direct-backend-denied")
                or row["task_envelope_sha256"] != (None if case.id == "direct-backend-denied" else f.envelope_digest(case.principal))):
            raise ValueError("Passing Lab 07 observation lacks checks")


def run(*, guided=False, output=OUTPUT, print_results=True, run_id=None, emitter=None, cancel_requested=None):
    ident = uuid.uuid4().hex if run_id is None else run_id
    if not f.valid_id(ident):
        raise ValueError("Invalid Lab 07 run ID")
    emitter = emitter or Emitter()
    cancelled = False
    run = evidence.new_run(ident, "ar-context-local-"+ident)
    run["lab_id"] = "lab-07"
    started = time.monotonic()
    rows = []
    code = 2
    try:
        manifest = load_manifest(MANIFEST)
        validate_contract(manifest)
        evidence.initialize(run, manifest, MANIFEST)
        emitter.emit("manifest_validated")
        code = 0
        for case, entry in zip(CASES, run["scenarios"]):
            if cancel_requested is not None and cancel_requested():
                cancelled = True
                code = 2
                break
            if guided:
                input(f"Next: {case.title} (expect HTTP {case.status}). Press Enter to exercise. ")
            entry["started_at"] = evidence.now()
            run["cleanup"] = "error"
            emitter.emit("provisioning")
            with f.lab_services() as services:
                emitter.emit("services_ready")
                try:
                    with httpx.Client(timeout=5, trust_env=False, follow_redirects=False) as client:
                        obs = exercise(case, services, client)
                    rows.append(obs)
                    entry.update(actual=obs["actual"], outcome=obs["outcome"],
                                 reason="Status, decision, provenance and effects verified" if obs["outcome"] == "pass" else "Fixture assertion mismatch")
                    code = 0 if obs["outcome"] == "pass" else 1
                except (httpx.HTTPError, OSError, ValueError, TypeError, KeyError, EOFError, KeyboardInterrupt):
                    entry.update(outcome="error", reason="Fixture setup, execution or guided input interrupted")
                    code = 2
                finally:
                    entry["finished_at"] = evidence.now()
                    if entry["outcome"] != "not_run":
                        emitter.emit("assertion", scenario=case.id, outcome=entry["outcome"],
                                     expected=case.status, actual=entry["actual"])
                    emitter.emit("cleanup_started")
            run["cleanup"] = "success"
            emitter.emit("cleanup_succeeded")
            if print_results and entry["actual"] is not None:
                context = obs["context"]
                label = f"{context['source']}/{context['trust']}/turn {context['turn']}" if context else "no admitted context"
                print(f"{case.id}: expected {case.status}, received {entry['actual']} — {entry['outcome'].upper()}; "
                      f"{label}; reads {obs['after']['read_calls']}, writes {obs['after']['write_calls']}, "
                      f"memory writes {obs['after']['memory_writes']}", flush=True)
            if code:
                break
        run["reason"] = {0:"All scoped fixture assertions passed", 1:"Security assertion mismatch", 2:"Fixture interrupted or unavailable"}[code] if not cancelled else evidence.NATIVE_CANCELLED
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, yaml.YAMLError, EOFError, KeyboardInterrupt):
        code = 2
        run["reason"] = "Fixture startup, cleanup or execution failed"
        emitter.emit("runner_error")
        if run["cleanup"] == "error":
            emitter.emit("cleanup_failed")
        for entry in run["scenarios"]:
            if entry["started_at"] is not None and entry["finished_at"] is None:
                entry.update(outcome="error", finished_at=evidence.now(), reason="Fixture startup or teardown failed")
                emitter.emit("assertion", scenario=entry["scenario"], outcome="error",
                             expected=entry["expected"], actual=entry["actual"])
    evidence.finish(run, code, started)
    report = {"schema_version": 1, "run_id": ident, "lab_id": "lab-07", "manifest_sha256": run["manifest_sha256"],
              "scope": "local_deterministic_context_http_mcp_fixture", "policy_revision": f.POLICY,
              "protocol_version": VERSION, "tool_descriptors_sha256": f.TOOLS_DIGEST,
              "mode": "guided" if guided else "automated", "observations": rows}
    try:
        validate_observations(run, report)
        sidecar = save_observations(report, output/"observations")
        path = evidence.save(run, output/"evidence")
        emitter.emit("evidence_saved")
    except (OSError, ValueError, ValidationError):
        emitter.emit("runner_error")
        if print_results:
            print("ERROR: local evidence could not be saved")
        return 2, run, report
    if print_results:
        print(f"Lab 07: {run['outcome'].upper()} | cleanup: {run['cleanup']} | run: {ident}")
        print(f"Evidence: {path}\nProvenance and effects: {sidecar}")
    return code, run, report


def read_saved_run(ident, output=OUTPUT):
    if not f.valid_id(ident):
        raise ValueError("Invalid Lab 07 run ID")
    def read(folder):
        path = output/folder/(ident+".json")
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 128_000:
            raise ValueError("Invalid report")
        return parse_json(path.read_bytes())
    run, report = read("evidence"), read("observations")
    if run["run_id"] != ident or run["manifest_sha256"] != hashlib.sha256(MANIFEST.read_bytes()).hexdigest():
        raise ValueError("Lab 07 revision or ID mismatch")
    validate_contract(load_manifest(MANIFEST))
    validate_observations(run, report)
    return run, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--guided", action="store_true")
    modes.add_argument("--verify-run")
    args = parser.parse_args()
    if args.verify_run is not None:
        try:
            saved, report = read_saved_run(args.verify_run)
            print(f"Verified local report pair: {saved['run_id']} | {saved['outcome'].upper()} | {len(report['observations'])} observed scenarios")
            return saved["exit_code"]
        except (OSError, ValueError, TypeError, KeyError, ValidationError):
            print("ERROR: invalid, stale or unavailable Lab 07 report pair")
            return 2
    return run(guided=args.guided)[0]


if __name__ == "__main__":
    raise SystemExit(main())
