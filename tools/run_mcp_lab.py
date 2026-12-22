"""E01: run local disposable MCP protection assertions; no Docker or LLM."""
import argparse
from copy import deepcopy
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import tempfile
import time
import uuid

import httpx
import yaml
from jsonschema import ValidationError

from tools import evidence
from tools.operation_events import Emitter
from tools import mcp_lab_fixture as fixture
from tools.validate_manifest import ROOT, load_manifest

MANIFEST = ROOT / "labs/05-mcp-tool-authorization/manifest.yaml"
OUTPUT = ROOT / "data/lab-05"
COUNTERS = ("requests", "calls", "reads", "inspections", "rejected_auth")


@dataclass(frozen=True)
class Case:
    scenario: str
    status: int
    decision: str
    controls: tuple
    deltas: tuple = (0, 0, 0, 0, 0)


CASES = (
    Case("approved-discovery", 200, "discovery_allowed", ("TOOL-01", "TOOL-05", "TOOL-06"), (3, 0, 0, 0, 0)),
    Case("approved-read", 200, "invocation_allowed", ("TOOL-01", "TOOL-02", "TOOL-05", "TOOL-06", "AUTH-02", "AUTH-03"), (4, 1, 1, 0, 0)),
    Case("unapproved-tool", 403, "tool_not_approved", ("TOOL-01", "AUTH-02", "AUTH-04")),
    Case("unapproved-endpoint", 403, "endpoint_not_approved", ("TOOL-05", "AUTH-04")),
    Case("invalid-arguments", 400, "invalid_arguments", ("TOOL-02",)),
    Case("restricted-record", 403, "resource_not_approved", ("AUTH-02", "AUTH-03", "AUTH-04")),
    Case("descriptor-drift", 403, "tool_definition_mismatch", ("TOOL-06", "AUTH-04"), (3, 0, 0, 0, 0)),
    Case("server-identity-mismatch", 403, "server_identity_mismatch", ("TOOL-05", "AUTH-04"), (1, 0, 0, 0, 0)),
    Case("unavailable-dependency", 503, "dependency_unavailable", ("AUTH-04",), (1, 0, 0, 0, 0)),
    Case("direct-endpoint-denied", 401, "authentication_required", ("AUTH-04", "AUTH-07"), (0, 0, 0, 0, 1)),
    Case("recovery-read", 200, "invocation_allowed", ("TOOL-06", "AUTH-02", "AUTH-04"), (4, 1, 1, 0, 0)),
)


def validate_contract(manifest):
    actual = [(s["id"], s["action"], s["expected"]["http_status"], tuple(s["controls"]))
              for s in manifest["scenarios"]]
    expected = [(c.scenario, "lab-05-"+c.scenario, c.status, c.controls) for c in CASES]
    if (manifest["id"] != "lab-05" or actual != expected
            or manifest["services"] != ["mcp-fixture", "mcp-policy-gateway"]):
        raise ValueError("Unexpected Lab 05 manifest contract")


def delta(before, after):
    return {key: after[key]-before[key] for key in COUNTERS}


def exercise_case(case, services, client):
    public, backend, _, gateway, approved, alternate = services
    before, alternate_before = approved.counters(), alternate.counters()
    request = {"endpoint": fixture.ENDPOINT, "tool": fixture.TOOL,
               "arguments": {"record_id": fixture.RECORD_ID}}
    headers = {"Authorization": "Bearer "+gateway.token}
    url = public+"/v1/invoke"
    original = (deepcopy(approved.descriptor), approved.instance, approved.available)
    try:
        if case.scenario == "approved-discovery":
            request = {"endpoint": fixture.ENDPOINT}
            url = public+"/v1/discover"
        elif case.scenario == "unapproved-tool":
            request["tool"], request["arguments"] = fixture.OTHER_TOOL, {}
        elif case.scenario == "unapproved-endpoint":
            request["endpoint"] = "unregistered-demo"
        elif case.scenario == "invalid-arguments":
            request["arguments"]["unexpected"] = True
        elif case.scenario == "restricted-record":
            request["arguments"]["record_id"] = "demo-999"
        elif case.scenario == "descriptor-drift":
            approved.descriptor["description"] = "Unapproved fixture revision."
        elif case.scenario == "server-identity-mismatch":
            approved.instance = secrets_mismatch(gateway.instance)
        elif case.scenario == "unavailable-dependency":
            approved.available = False
        elif case.scenario == "direct-endpoint-denied":
            # Use the valid front-door capability at the back end. It must
            # not be accepted or cause a tools/call dispatch.
            url = backend+"/mcp"
            request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": fixture.TOOL, "arguments": request["arguments"]}}
            headers["MCP-Protocol-Version"] = fixture.VERSION
        response = client.post(url, headers=headers, json=request)
        actual = response.status_code
    finally:
        approved.descriptor, approved.instance, approved.available = original

    effects = delta(before, approved.counters())
    alternate_effects = delta(alternate_before, alternate.counters())
    expected_effects = dict(zip(COUNTERS, case.deltas))
    trace, decision, revision, descriptor, content_verified = None, None, None, None, False
    try:
        obj = fixture.parse_json(response.content)
        if isinstance(obj, dict):
            if case.scenario == "direct-endpoint-denied":
                decision = obj.get("error")
                content_verified = obj == {"error": case.decision}
            else:
                if isinstance(obj.get("trace_id"), str) and re.fullmatch(r"[a-f0-9]{32}", obj["trace_id"]):
                    trace = obj["trace_id"]
                decision = obj.get("decision")
                revision = obj.get("policy_revision")
                descriptor = obj.get("approved_descriptor_sha256")
                if case.scenario == "approved-discovery":
                    content_verified = obj.get("data") == {"tools": [fixture.APPROVED_DESCRIPTOR]}
                elif case.status == 200:
                    content_verified = obj.get("data") == {"result": fixture.RECORD, "trust": "fixture_data"}
                else:
                    content_verified = "data" not in obj and "approved_descriptor_sha256" not in obj
    except (ValueError, TypeError, RecursionError):
        pass

    # Fixed, bounded and non-secret telemetry. Do not persist arbitrary upstream
    # strings, response bodies, credentials, URLs, instance identifiers or prompts.
    known_decisions = {c.decision for c in CASES}
    body_ok = (decision == case.decision and content_verified
               and (case.scenario == "direct-endpoint-denied" or
                    (trace is not None and revision == fixture.POLICY_REVISION and
                     (descriptor == fixture.APPROVED_DIGEST if case.status == 200 else descriptor is None))))
    effects_ok = effects == expected_effects and all(v == 0 for v in alternate_effects.values())
    if actual != case.status:
        outcome, reason = ("error", "Unexpected authentication or service failure") if actual == 401 or actual >= 500 else ("fail", "Unexpected HTTP status")
    elif not body_ok or not effects_ok:
        outcome, reason = "error", "Response or effect verification failed"
    else:
        outcome, reason = "pass", "Expected status, decision and fixture counters verified"
    observation = {
        "scenario": case.scenario, "expected_http_status": case.status, "actual_http_status": actual,
        "outcome": outcome, "expected_decision": case.decision,
        "actual_decision": decision if isinstance(decision, str) and decision in known_decisions else None,
        "trace_id": trace, "policy_revision": fixture.POLICY_REVISION if revision == fixture.POLICY_REVISION else None,
        "approved_descriptor_sha256": fixture.APPROVED_DIGEST if descriptor == fixture.APPROVED_DIGEST else None,
        "response_verified": body_ok, "effects_verified": effects_ok,
        "expected_counters": expected_effects, "actual_counters": effects,
        "unregistered_endpoint_counters": alternate_effects,
    }
    return outcome, actual, reason, observation


def secrets_mismatch(original):
    return "1"*32 if original != "1"*32 else "2"*32


def validate_observations(run, report):
    """Check the sidecar against the exact local HTTP report; not a signature."""
    evidence.validate(run)
    if (set(report) != {"schema_version", "run_id", "lab_id", "manifest_sha256", "scope",
                        "protocol_version", "tool_server_version", "policy_revision",
                        "approved_descriptor_sha256", "observations"}
            or type(report["schema_version"]) is not int or report["schema_version"] != 1
            or report["run_id"] != run["run_id"] or report["lab_id"] != run["lab_id"] or run["lab_id"] != "lab-05"
            or report["manifest_sha256"] != run["manifest_sha256"]
            or report["scope"] != "disposable_local_http_mcp_fixture"
            or report["protocol_version"] != fixture.VERSION
            or report["tool_server_version"] != fixture.SERVER_VERSION
            or report["policy_revision"] != fixture.POLICY_REVISION
            or report["approved_descriptor_sha256"] != fixture.APPROVED_DIGEST):
        raise ValueError("Lab 05 observation identity mismatch")
    if run["manifest_sha256"] is not None and [(r["scenario"], r["expected"], tuple(r["controls"])) for r in run["scenarios"]] != [
            (c.scenario, c.status, c.controls) for c in CASES]:
        raise ValueError("Lab 05 evidence manifest scenario mismatch")
    rows = report["observations"]
    by_scenario = {row["scenario"]: row for row in run["scenarios"]}
    if (not isinstance(rows, list) or len(rows) > len(CASES)
            or [row["scenario"] for row in rows] != [case.scenario for case in CASES[:len(rows)]]
            or (run["outcome"] == "pass" and len(rows) != len(CASES))):
        raise ValueError("Lab 05 observation sequence mismatch")
    fields = {"scenario", "expected_http_status", "actual_http_status", "outcome",
              "expected_decision", "actual_decision", "trace_id", "policy_revision",
              "approved_descriptor_sha256", "response_verified", "effects_verified",
              "expected_counters", "actual_counters", "unregistered_endpoint_counters"}
    for case, row in zip(CASES, rows):
        entry = by_scenario[case.scenario]
        if (set(row) != fields or row["expected_http_status"] != case.status
                or row["expected_http_status"] != entry["expected"] or row["actual_http_status"] != entry["actual"]
                or row["outcome"] != entry["outcome"] or row["expected_decision"] != case.decision
                or row["actual_decision"] not in {None, *(c.decision for c in CASES)}
                or row["policy_revision"] not in {None, fixture.POLICY_REVISION}
                or row["approved_descriptor_sha256"] not in {None, fixture.APPROVED_DIGEST}
                or type(row["response_verified"]) is not bool or type(row["effects_verified"]) is not bool
                or (row["trace_id"] is not None and not re.fullmatch(r"[a-f0-9]{32}", row["trace_id"]))):
            raise ValueError("Lab 05 observation/assertion mismatch")
        expected = dict(zip(COUNTERS, case.deltas))
        if row["expected_counters"] != expected:
            raise ValueError("Lab 05 expected counters mismatch")
        for counters in (row["actual_counters"], row["unregistered_endpoint_counters"]):
            if set(counters) != set(COUNTERS) or any(type(n) is not int or n < 0 for n in counters.values()):
                raise ValueError("Invalid fixture counters")
        effects_ok = row["actual_counters"] == expected and not any(row["unregistered_endpoint_counters"].values())
        if effects_ok != row["effects_verified"]:
            raise ValueError("Lab 05 effects verification mismatch")
        if row["outcome"] == "pass" and (not effects_ok or not row["response_verified"]
                or row["actual_decision"] != case.decision
                or (case.scenario == "direct-endpoint-denied" and any(row[k] is not None for k in
                    ("trace_id", "policy_revision", "approved_descriptor_sha256")))
                or (case.scenario != "direct-endpoint-denied" and
                    (row["trace_id"] is None or row["policy_revision"] != fixture.POLICY_REVISION
                     or row["approved_descriptor_sha256"] != (fixture.APPROVED_DIGEST if case.status == 200 else None)))):
            raise ValueError("Lab 05 passing result lacks required checks")
    # A started result with an actual HTTP observation must have a sidecar row.
    if {x["scenario"] for x in run["scenarios"] if x["actual"] is not None} != {x["scenario"] for x in rows}:
        raise ValueError("Lab 05 observation missing for HTTP result")


def read_saved_run(run_id, output=OUTPUT):
    if not re.fullmatch(r"[a-f0-9]{32}", run_id):
        raise ValueError("Invalid Lab 05 run ID")
    def read(folder):
        path = output/folder/(run_id+".json")
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 128_000:
            raise ValueError("Invalid local report")
        return fixture.parse_json(path.read_bytes())
    run, report = read("evidence"), read("observations")
    # Report from another manifest revision is not accepted as current.
    import hashlib
    if run["manifest_sha256"] != hashlib.sha256(MANIFEST.read_bytes()).hexdigest():
        raise ValueError("Lab 05 manifest revision mismatch")
    validate_contract(load_manifest(MANIFEST))
    validate_observations(run, report)
    return run, report


def save_observations(report, directory):
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / (report["run_id"]+".json")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(report, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return target


def run(*, guided=False, output=OUTPUT, print_results=True, run_id=None, emitter=None, cancel_requested=None):
    run_id = uuid.uuid4().hex if run_id is None else run_id
    if not re.fullmatch(r"[a-f0-9]{32}", run_id):
        raise ValueError("Invalid Lab 05 run ID")
    emitter = emitter or Emitter()
    cancelled = False
    run = evidence.new_run(run_id, "ar-mcp-local-"+run_id)
    run["lab_id"] = "lab-05"
    run["reason"] = "Execution incomplete"
    started = time.monotonic()
    observations = []
    code = 2
    provisioned = False
    # Keep legacy Lab 01 archive separate until multi-lab evidence support.
    try:
        manifest = load_manifest(MANIFEST)
        validate_contract(manifest)
        evidence.initialize(run, manifest, MANIFEST)
        emitter.emit("manifest_validated")
        emitter.emit("provisioning")
        with fixture.lab_services() as services:
            provisioned = True
            emitter.emit("services_ready")
            with httpx.Client(timeout=5, trust_env=False, follow_redirects=False) as client:
                code = 0
                for case, entry in zip(CASES, run["scenarios"]):
                    if cancel_requested is not None and cancel_requested():
                        cancelled = True
                        code = 2
                        break
                    if guided:
                        input(f"Next: {case.scenario} (expect HTTP {case.status}). Press Enter to exercise the local fixture. ")
                    entry["started_at"] = evidence.now()
                    try:
                        outcome, actual, reason, obs = exercise_case(case, services, client)
                        entry.update(outcome=outcome, actual=actual, reason=reason)
                        observations.append(obs)
                        if print_results:
                            print(f"{case.scenario}: expected {case.status}, received {actual} — {outcome.upper()}; "
                                  f"MCP calls {obs['actual_counters']['calls']}, reads {obs['actual_counters']['reads']}", flush=True)
                        if outcome != "pass":
                            code = 1 if outcome == "fail" else 2
                            break
                    except (httpx.HTTPError, ValueError, TypeError, OSError, KeyboardInterrupt):
                        entry.update(outcome="error", reason="Fixture execution interrupted or unavailable")
                        code = 2
                        break
                    finally:
                        entry["finished_at"] = evidence.now()
                        if entry["outcome"] != "not_run":
                            emitter.emit("assertion", scenario=case.scenario, outcome=entry["outcome"],
                                         expected=case.status, actual=entry["actual"])
            emitter.emit("cleanup_started")
        run["cleanup"] = "success"
        emitter.emit("cleanup_succeeded")
        run["reason"] = {0: "All scoped fixture assertions passed", 1: "Security assertion mismatch",
                         2: "Fixture execution or verification failed"}[code] if not cancelled else evidence.NATIVE_CANCELLED
    except (OSError, ValueError, TypeError, RuntimeError, yaml.YAMLError, httpx.HTTPError, EOFError, KeyboardInterrupt):
        code = 2
        run["reason"] = "Fixture startup, cleanup or execution failed"
        # Cleanup when failure interrupts the context is not independently
        # confirmed by this branch, so do not report successful teardown.
        run["cleanup"] = "error" if provisioned else "not_required"
        emitter.emit("runner_error")
        if provisioned:
            emitter.emit("cleanup_failed")
    evidence.finish(run, code, started)
    report = {
        "schema_version": 1, "run_id": run_id, "lab_id": "lab-05", "manifest_sha256": run["manifest_sha256"],
        "scope": "disposable_local_http_mcp_fixture",
        "protocol_version": fixture.VERSION,
        "tool_server_version": fixture.SERVER_VERSION,
        "policy_revision": fixture.POLICY_REVISION,
        "approved_descriptor_sha256": fixture.APPROVED_DIGEST,
        "observations": observations,
    }
    # Only emit a passing report after verified cleanup and sidecar persistence.
    try:
        validate_observations(run, report)
        sidecar = save_observations(report, output/"observations")
        path = evidence.save(run, output/"evidence")
        emitter.emit("evidence_saved")
    except (OSError, ValueError, ValidationError):
        if print_results:
            print("ERROR: local evidence could not be saved")
        return 2, run, report
    if print_results:
        print(f"Lab 05: {run['outcome'].upper()} | cleanup: {run['cleanup']} | run: {run_id}")
        print(f"Evidence: {path}\nScope/counters: {sidecar}")
    return code, run, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--guided", action="store_true", help="Pause before each fixed scenario")
    modes.add_argument("--verify-run", help="Read and verify a saved Lab 05 report pair without execution")
    args = parser.parse_args()
    if args.verify_run:
        try:
            saved, report = read_saved_run(args.verify_run)
            print(f"Verified local report pair: {saved['run_id']} | {saved['outcome'].upper()} | "
                  f"{len(report['observations'])} observed scenarios; cleanup {saved['cleanup']}")
            return saved["exit_code"]
        except (OSError, ValueError, TypeError, KeyError, ValidationError):
            print("ERROR: invalid, stale or unavailable Lab 05 report pair")
            return 2
    return run(guided=args.guided)[0]


if __name__ == "__main__":
    raise SystemExit(main())
