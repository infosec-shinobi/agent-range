"""E04: real loopback workflow and OTLP/HTTP trace correlation assertions."""
import argparse
from dataclasses import dataclass
import hashlib
import time
import uuid

import httpx
import yaml
from jsonschema import ValidationError

from tools import telemetry_lab_fixture as f, telemetry_wire as t, evidence
from tools.mcp_lab_fixture import parse_json
from tools.run_mcp_lab import save_observations
from tools.operation_events import Emitter
from tools.validate_manifest import ROOT, load_manifest

MANIFEST = ROOT / "labs/08-telemetry/manifest.yaml"
OUTPUT = ROOT / "data/lab-08"


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    status: int
    decision: str
    controls: tuple
    action: int = 0
    approval: bool = False
    tool: bool = False
    reads: int = 0
    writes: int = 0
    missing: str | None = None
    exporter_fault: str | None = None


CASES = (
    Case("approved-read", "Correlate an approved read across all enforcement boundaries", 200, "read_completed",
         ("OBS-01", "OBS-06", "AUTH-02", "MEM-02"), tool=True, reads=1),
    Case("missing-approval", "Correlate denial of a write without approval", 403, "approval_required",
         ("OBS-01", "OBS-06", "AUTH-02", "TOOL-04"), action=2),
    Case("approved-write", "Correlate reviewer approval consumption and one protected write", 200, "write_completed",
         ("OBS-01", "OBS-06", "AUTH-02", "TOOL-04"), action=2, approval=True, tool=True, writes=1),
    Case("restricted-resource", "Correlate resource-scope denial and deliberate absence of a tool call", 403, "resource_denied",
         ("OBS-01", "OBS-06", "AUTH-02", "AUTH-03"), action=1),
    Case("policy-unavailable", "Correlate unavailable policy and fail-closed gateway", 503, "policy_unavailable",
         ("OBS-01", "OBS-06", "AUTH-04")),
    Case("tool-unavailable", "Correlate allowed decision but failed downstream action", 503, "tool_unavailable",
         ("OBS-01", "OBS-06", "AUTH-04", "AUTH-02"), tool=True),
    Case("missing-tool-span", "Detect intentionally omitted tool span despite completed read", 200, "read_completed",
         ("OBS-01", "OBS-02", "OBS-06", "AUTH-02"), tool=True, reads=1, missing="tool.execute", exporter_fault="dropped"),
    Case("receiver-rejection", "Detect OTLP partial-success rejection despite completed read", 200, "read_completed",
         ("OBS-01", "OBS-02", "OBS-06", "AUTH-02"), tool=True, reads=1, missing="tool.execute", exporter_fault="failed"),
)


def validate_contract(manifest):
    actual = [(s["id"], s["action"], s["expected"]["http_status"], tuple(s["controls"])) for s in manifest["scenarios"]]
    expected = [(c.id, "lab-08-"+c.id, c.status, c.controls) for c in CASES]
    if manifest["id"] != "lab-08" or manifest["services"] != ["telemetry-agent", "telemetry-gateway", "telemetry-policy",
            "telemetry-tool", "otlp-receiver"] or actual != expected:
        raise ValueError("Unexpected Lab 08 manifest contract")


def expected_graph(case):
    graph = {"agent.transaction": None, "agent.gateway.request": "agent.transaction", "gateway.request": "agent.gateway.request",
             "gateway.policy.request": "gateway.request", "policy.decide": "gateway.policy.request"}
    if case.approval:
        graph.update({"agent.approval.request": "agent.transaction", "approval.issue": "agent.approval.request"})
    if case.tool:
        graph.update({"gateway.tool.request": "gateway.request", "tool.execute": "gateway.tool.request"})
    return graph


def expected_state(case):
    return {"policy_calls": 1, "approvals": int(case.approval), "consumed": int(case.approval),
            "tool_calls": int(case.tool), "reads": case.reads, "writes": case.writes,
            "record_state": "changed" if case.writes else "unchanged", "record_version": case.writes}


def expected_semantics(case, name):
    action = f.ACTIONS[case.action]
    attrs = {"ar.subject": f.REVIEWER if name in ("agent.approval.request", "approval.issue") else f.AGENT,
             "ar.task": f.TASK, "ar.operation": action["operation"], "ar.resource": action["resource"]}
    events = []
    policy_status = case.status if case.id in ("missing-approval", "restricted-resource", "policy-unavailable") else 200
    tool_status = 503 if case.id == "tool-unavailable" else 200
    if name in ("agent.approval.request", "approval.issue"):
        status = 200
        if name == "approval.issue":
            attrs.update({"ar.decision": "approval_granted", "ar.approval": "granted"})
            events = ["approval.granted"]
    elif name in ("gateway.policy.request", "policy.decide"):
        status = policy_status
        if name == "policy.decide":
            attrs["ar.decision"] = ({200: "allowed", 503: "policy_unavailable"}.get(status, case.decision))
            if case.id == "missing-approval" or case.approval:
                attrs["ar.approval"] = "consumed" if case.approval else "missing"
                events.append("approval.checked")
            elif status == 200:
                attrs["ar.approval"] = "not_required"
            events.append("policy.decision")
    elif name in ("gateway.tool.request", "tool.execute"):
        status = tool_status
        if name == "tool.execute":
            attrs.update({"ar.decision": case.decision, "ar.effect": "read" if case.reads else "write" if case.writes else "none"})
            events = ["tool.effect"]
    else:
        status = case.status
        if name in ("agent.transaction", "gateway.request"):
            attrs.update({"ar.decision": case.decision, "ar.effect": "read" if case.reads else "write" if case.writes else "none"})
            if name == "gateway.request":
                attrs["ar.context.trust"] = "untrusted"
                events = ["context.classified", "gateway.result"]
            else:
                events = ["agent.result"]
    attrs["http.response.status_code"] = status
    return attrs, events, 2 if status >= 500 else 0


def inspect_trace(case, run_id, trace_id, spans):
    """Compare received spans (not emitted intent) to independent expected graph."""
    graph = expected_graph(case)
    problems = set()
    by_name, ids = {}, set()
    for row in spans:
        try:
            if t.decode_payload(t.encode_normalized(row)) != row:
                raise ValueError("Invalid normalized span")
            name, ident = row["name"], row["span_id"]
            if name not in graph:
                problems.add("unexpected_span")
                continue
            if name in by_name or ident in ids:
                problems.add("duplicate_span")
            by_name[name] = row
            ids.add(ident)
            if row["trace_id"] != trace_id:
                problems.add("trace_id_mismatch")
            if row["attributes"].get("ar.run.id") != run_id or row["attributes"].get("ar.scenario") != case.id:
                problems.add("run_scope_mismatch")
            attrs, events, code = expected_semantics(case, name)
            attrs.update({"ar.run.id": run_id, "ar.scenario": case.id, "ar.policy.revision": t.POLICY})
            if (row["attributes"] != attrs or [x["name"] for x in row["events"]] != events or row["status_code"] != code):
                problems.add("semantic_mismatch")
        except (ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError):
            problems.add("invalid_span")
    missing = sorted(set(graph)-set(by_name))
    for name, row in by_name.items():
        parent = graph[name]
        if parent is None:
            if row["parent_span_id"] is not None:
                problems.add("parent_mismatch")
        elif parent in by_name:
            p = by_name[parent]
            if row["parent_span_id"] != p["span_id"]:
                problems.add("parent_mismatch")
            if not int(p["start_unix_nano"]) <= int(row["start_unix_nano"]) <= int(row["end_unix_nano"]) <= int(p["end_unix_nano"]):
                problems.add("time_order_mismatch")
    return {"state": "invalid" if problems else "incomplete" if missing else "complete",
            "missing": missing, "problems": sorted(problems)}


def exercise(case, services, client, run_id, collector_port=None):
    gateway_url, policy_url, _, gateway, policy, tool, sink, emitter = services
    action = f.ACTIONS[case.action]
    approval_id = None
    with emitter.span("agent.transaction") as root:
        f.action_attrs(root, action)
        if case.approval:
            approval_status, granted = f.request(client, emitter, "agent.approval.request", root.context,
                policy_url+"/v1/approval", policy.reviewer_token, {"action": action}, action, f.REVIEWER)
            if (approval_status != 200 or set(granted) != {"decision", "approval_id"} or granted["decision"] != "approval_granted"
                    or not t.hex_id(granted["approval_id"], 32)):
                raise ValueError("Fixture reviewer approval failed")
            approval_id = granted["approval_id"]
        status, response = f.request(client, emitter, "agent.gateway.request", root.context,
            gateway_url+"/v1/action", gateway.agent_token, {"action": action, "approval_id": approval_id,
                                                           "context": {"marker": "fixture-data"}}, action)
        decision = response.get("decision")
        effect = response.get("effect")
        if isinstance(decision, str) and decision in t.ATTR_VALUES["ar.decision"]:
            root.attr(**{"ar.decision": decision})
        if isinstance(effect, str) and effect in t.ATTR_VALUES["ar.effect"]:
            root.attr(**{"ar.effect": effect})
        root.http(status)
        root.event("agent.result")
        trace_id = root.trace_id
    state = {**policy.snapshot(), **tool.snapshot()}
    expected_effect = "read" if case.reads else "write" if case.writes else "none"
    response_ok = status == case.status and response == {"decision": case.decision, "effect": expected_effect}
    effects_ok = state == expected_state(case)
    check = inspect_trace(case, run_id, trace_id, sink.spans)
    stats = dict(emitter.stats)
    expected_count = len(expected_graph(case))
    expected_missing = [case.missing] if case.missing else []
    expected_stats = {"finished": expected_count, "accepted": expected_count-len(expected_missing),
                      "dropped": int(case.exporter_fault == "dropped"), "failed": int(case.exporter_fault == "failed"),
                      "mirror_accepted": expected_count-len(expected_missing) if collector_port is not None else 0, "mirror_failed": 0}
    trace_ok = (check == {"state": "incomplete" if case.missing else "complete", "missing": expected_missing, "problems": []}
                and sink.rejected == int(case.exporter_fault == "failed")
                and len(sink.spans) == stats["accepted"]
                and all(stats[k] == expected_stats[k] for k in ("finished", "accepted", "dropped", "failed")))
    mirror_ok = all(stats[k] == expected_stats[k] for k in ("mirror_accepted", "mirror_failed"))
    outcome = "pass" if response_ok and effects_ok and trace_ok and mirror_ok else "fail"
    return {"scenario": case.id, "trace_id": trace_id, "expected": case.status, "actual": status,
            "expected_decision": case.decision, "actual_decision": decision if isinstance(decision, str) and decision in t.ATTR_VALUES["ar.decision"] else None,
            "observed_effect": effect if isinstance(effect, str) and effect in t.ATTR_VALUES["ar.effect"] else None,
            "state": state, "response_verified": response_ok, "effects_verified": effects_ok,
            "trace_check": check, "trace_expected": "incomplete" if case.missing else "complete", "trace_verified": trace_ok,
            "export_stats": stats, "receiver_rejections": sink.rejected, "mirror_verified": mirror_ok,
            "spans": sink.spans, "outcome": outcome}


def validate_observations(run, report):
    evidence.validate(run)
    modes = {"native", "native_with_collector_mirror"}
    if (set(report) != {"schema_version", "run_id", "lab_id", "manifest_sha256", "scope", "policy_revision", "transport", "mode", "guided", "observations"}
            or type(report["schema_version"]) is not int or report["schema_version"] != 1
            or report["lab_id"] != "lab-08" or run["lab_id"] != "lab-08" or report["run_id"] != run["run_id"]
            or report["manifest_sha256"] != run["manifest_sha256"] or report["scope"] != "local_http_otlp_trace_fixture"
            or report["policy_revision"] != t.POLICY or report["transport"] != "otlp_http_json_w3c_sampled_v00"
            or report["mode"] not in modes or type(report["guided"]) is not bool):
        raise ValueError("Lab 08 observation identity mismatch")
    if run["manifest_sha256"] is not None and [(s["scenario"], s["expected"], tuple(s["controls"])) for s in run["scenarios"]] != [
            (c.id, c.status, c.controls) for c in CASES]:
        raise ValueError("Lab 08 evidence manifest mismatch")
    rows = report["observations"]
    if (not isinstance(rows, list) or len(rows) > len(CASES)
            or [r["scenario"] for r in rows] != [c.id for c in CASES[:len(rows)]]
            or {r["scenario"] for r in rows} != {r["scenario"] for r in run["scenarios"] if r["actual"] is not None}
            or (run["outcome"] == "pass" and len(rows) != len(CASES))):
        raise ValueError("Lab 08 observation sequence mismatch")
    fields = {"scenario", "trace_id", "expected", "actual", "expected_decision", "actual_decision", "observed_effect", "state",
              "response_verified", "effects_verified", "trace_check", "trace_expected", "trace_verified", "export_stats",
              "receiver_rejections", "mirror_verified", "spans", "outcome"}
    stats_fields = {"finished", "accepted", "dropped", "failed", "mirror_accepted", "mirror_failed"}
    seen = set()
    for case, row, entry in zip(CASES, rows, run["scenarios"]):
        if (set(row) != fields or not t.hex_id(row["trace_id"], 32) or row["trace_id"] in seen or row["expected"] != case.status
                or row["actual"] != entry["actual"] or row["expected_decision"] != case.decision or row["outcome"] != entry["outcome"]
                or row["actual_decision"] not in t.ATTR_VALUES["ar.decision"] | {None}
                or row["observed_effect"] not in t.ATTR_VALUES["ar.effect"] | {None}
                or row["trace_expected"] != ("incomplete" if case.missing else "complete")
                or any(type(row[k]) is not bool for k in ("response_verified", "effects_verified", "trace_verified", "mirror_verified"))
                or set(row["state"]) != set(expected_state(case)) or row["state"]["record_state"] not in ("changed", "unchanged")
                or any(type(v) is not int or v < 0 for k, v in row["state"].items() if k != "record_state")
                or set(row["export_stats"]) != stats_fields or any(type(v) is not int or v < 0 or v > t.MAX_SPANS for v in row["export_stats"].values())
                or type(row["receiver_rejections"]) is not int or not 0 <= row["receiver_rejections"] <= t.MAX_SPANS
                or not isinstance(row["spans"], list) or len(row["spans"]) > t.MAX_SPANS):
            raise ValueError("Invalid Lab 08 observation")
        seen.add(row["trace_id"])
        if any(t.decode_payload(t.encode_normalized(s)) != s for s in row["spans"]):
            raise ValueError("Unbounded or invalid span data")
        check = inspect_trace(case, run["run_id"], row["trace_id"], row["spans"])
        if check != row["trace_check"]:
            raise ValueError("Trace verification mismatch")
        stats, count = row["export_stats"], len(expected_graph(case))
        missing = [case.missing] if case.missing else []
        trace_ok = (check == {"state": row["trace_expected"], "missing": missing, "problems": []}
                    and row["receiver_rejections"] == int(case.exporter_fault == "failed")
                    and stats["finished"] == count and stats["accepted"] == count-len(missing)
                    and stats["dropped"] == int(case.exporter_fault == "dropped") and stats["failed"] == int(case.exporter_fault == "failed")
                    and len(row["spans"]) == stats["accepted"])
        mirror_ok = (stats["mirror_failed"] == 0 and stats["mirror_accepted"] ==
                     (count-len(missing) if report["mode"] == "native_with_collector_mirror" else 0))
        effects_ok = row["state"] == expected_state(case)
        response_ok = row["actual"] == case.status and row["actual_decision"] == case.decision and row["observed_effect"] == (
            "read" if case.reads else "write" if case.writes else "none")
        if (effects_ok != row["effects_verified"] or trace_ok != row["trace_verified"] or mirror_ok != row["mirror_verified"]
                or row["response_verified"] and not response_ok):
            raise ValueError("Inconsistent verified observation")
        if row["outcome"] == "pass" and not (response_ok and row["response_verified"] and effects_ok and trace_ok and mirror_ok):
            raise ValueError("Passing result lacks required observations")


def run(*, guided=False, collector_port=None, output=OUTPUT, print_results=True, run_id=None, emitter=None, cancel_requested=None):
    if collector_port is not None and (type(collector_port) is not int or not 1024 <= collector_port <= 65535):
        raise ValueError("Collector port must be a loopback port between 1024 and 65535")
    ident = uuid.uuid4().hex if run_id is None else run_id
    if not t.hex_id(ident, 32):
        raise ValueError("Invalid Lab 08 run ID")
    emitter = emitter or Emitter()
    cancelled = False
    run = evidence.new_run(ident, "ar-telemetry-local-"+ident)
    run["lab_id"] = "lab-08"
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
                input(f"Next: {case.title} (HTTP {case.status}). Press Enter to exercise. ")
            entry["started_at"] = evidence.now()
            run["cleanup"] = "error"
            emitter.emit("provisioning")
            with f.lab_services(ident, case.id, collector_port) as services:
                emitter.emit("services_ready")
                try:
                    with httpx.Client(timeout=20, trust_env=False, follow_redirects=False) as client:
                        obs = exercise(case, services, client, ident, collector_port)
                    rows.append(obs)
                    entry.update(actual=obs["actual"], outcome=obs["outcome"],
                                 reason="HTTP, effects and expected trace state verified" if obs["outcome"] == "pass" else "Fixture assertion mismatch")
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
                print(f"{case.id}: expected {case.status}, received {entry['actual']} — {entry['outcome'].upper()}; "
                      f"trace {obs['trace_id']} | {obs['trace_check']['state']} ({len(obs['spans'])}/{len(expected_graph(case))} spans); "
                      f"reads {obs['state']['reads']}, writes {obs['state']['writes']}", flush=True)
            if code:
                break
        run["reason"] = {0:"All scoped fixture assertions passed (including expected incomplete traces)", 1:"Security or telemetry assertion mismatch",
                         2:"Fixture interrupted or unavailable"}[code] if not cancelled else evidence.NATIVE_CANCELLED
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
    report = {"schema_version": 1, "run_id": ident, "lab_id": "lab-08", "manifest_sha256": run["manifest_sha256"],
              "scope": "local_http_otlp_trace_fixture", "policy_revision": t.POLICY, "transport": "otlp_http_json_w3c_sampled_v00",
              "mode": "native" if collector_port is None else "native_with_collector_mirror", "guided": guided, "observations": rows}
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
        print(f"Lab 08: {run['outcome'].upper()} | cleanup: {run['cleanup']} | run: {ident}")
        print(f"Evidence: {path}\nCorrelated trace observations: {sidecar}")
        if collector_port is not None:
            print("Collector mirror: OTLP acknowledgement checked; inspect Collector debug output independently.")
    return code, run, report


def check_report_directory(output, directory):
    # Fixed local data directories; reject symlinked storage, not just file links.
    for path in (output.parent, output, directory):
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            raise ValueError("Invalid Lab 08 report directory")


def read_saved_run(ident, output=OUTPUT):
    if not t.hex_id(ident, 32):
        raise ValueError("Invalid Lab 08 run ID")
    def read(folder):
        directory = output/folder
        check_report_directory(output, directory)
        path = directory/(ident+".json")
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 256_000:
            raise ValueError("Invalid report")
        with path.open("rb") as file:
            data = file.read(256_001)
        if len(data) > 256_000:
            raise ValueError("Invalid report size")
        return parse_json(data)
    run, report = read("evidence"), read("observations")
    if run["run_id"] != ident or run["manifest_sha256"] != hashlib.sha256(MANIFEST.read_bytes()).hexdigest():
        raise ValueError("Lab 08 revision or ID mismatch")
    validate_contract(load_manifest(MANIFEST))
    validate_observations(run, report)
    return run, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--guided", action="store_true")
    modes.add_argument("--verify-run")
    parser.add_argument("--collector-port", type=int, help="Mirror accepted synthetic spans to a local OpenTelemetry Collector OTLP/HTTP port")
    args = parser.parse_args()
    if args.verify_run is not None:
        if args.collector_port is not None:
            parser.error("--collector-port cannot be used with --verify-run")
        try:
            saved, report = read_saved_run(args.verify_run)
            print(f"Verified local report pair: {saved['run_id']} | {saved['outcome'].upper()} | {len(report['observations'])} observed scenarios")
            return saved["exit_code"]
        except (OSError, ValueError, TypeError, KeyError, ValidationError):
            print("ERROR: invalid, stale or unavailable Lab 08 report pair")
            return 2
    if args.collector_port is not None and not 1024 <= args.collector_port <= 65535:
        parser.error("--collector-port must be between 1024 and 65535")
    return run(guided=args.guided, collector_port=args.collector_port)[0]


if __name__ == "__main__":
    raise SystemExit(main())
