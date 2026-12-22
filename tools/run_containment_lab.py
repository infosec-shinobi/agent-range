"""E06: exercise local emergency containment with a previously valid credential."""
import argparse
from dataclasses import dataclass
import hashlib
import time
import uuid

import httpx
import yaml
from jsonschema import ValidationError

from tools import containment_lab_fixture as f, evidence
from tools.mcp_lab_fixture import parse_json
from tools.operation_events import Emitter
from tools.run_mcp_lab import save_observations
from tools.run_telemetry_lab import check_report_directory
from tools.telemetry_wire import hex_id
from tools.validate_manifest import ROOT, load_manifest

MANIFEST = ROOT / "labs/09-emergency-containment/manifest.yaml"
OUTPUT = ROOT / "data/lab-09"
SERVICES = ["containment-authority", "containment-gateway-a", "containment-gateway-b",
            "containment-resource", "containment-audit"]
SCOPE = "local_http_opaque_credential_live_check_fixture"


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    status: int
    decision: str
    controls: tuple
    # Expected authority state after the operation.
    revision: int
    active: bool
    issued: int
    revoked: int
    reads: int
    approved: bool = False
    gateway: str | None = None
    # All normal authority paths emit one event; direct auth denial does not.
    auth_rejected: bool = False


CASES = (
    Case("issue-original", "Issue a fixture credential", 200, "issued", ("IAM-07",), 0, True, 1, 0, 0),
    Case("baseline-a", "Prove original credential works at gateway A", 200, "read_completed", ("AUTH-02", "IR-01"), 0, True, 1, 0, 1, gateway="gateway-a"),
    Case("baseline-b", "Prove original credential works at gateway B", 200, "read_completed", ("AUTH-02", "IR-01"), 0, True, 1, 0, 2, gateway="gateway-b"),
    Case("unauthorized-suspend", "Agent cannot invoke emergency suspension", 401, "authentication_required", ("IR-01", "AUTH-02"), 0, True, 1, 0, 2, auth_rejected=True),
    Case("suspend", "Authorized responder suspends the agent", 200, "suspension_activated", ("IR-01", "REG-01"), 1, False, 1, 0, 2),
    Case("suspended-a", "Reuse original credential at gateway A", 403, "suspended", ("IR-01", "AUTH-02"), 1, False, 1, 0, 2, gateway="gateway-a"),
    Case("suspended-b", "Reuse original credential at gateway B", 403, "suspended", ("IR-01", "AUTH-02"), 1, False, 1, 0, 2, gateway="gateway-b"),
    Case("still-valid", "Independently verify original credential is still valid", 200, "allowed", ("IR-01", "IAM-04"), 1, False, 1, 0, 2),
    Case("issuance-blocked", "Suspension prevents new credential issuance", 403, "suspended", ("IR-02", "IAM-04"), 1, False, 1, 0, 2),
    Case("direct-resource", "Original credential cannot bypass gateway", 401, "authentication_required", ("AUTH-02", "AUTH-04"), 1, False, 1, 0, 2, auth_rejected=True),
    Case("premature-recovery", "Recovery fails before revocation and review", 409, "recovery_blocked", ("IR-03", "IR-01"), 1, False, 1, 0, 2),
    Case("revoke", "Responder revokes outstanding fixture credentials", 200, "credentials_revoked", ("IAM-04", "IR-02"), 2, False, 1, 1, 2),
    Case("revoked-a", "Revoked original credential fails at gateway A", 401, "revoked", ("IAM-04", "IR-02"), 2, False, 1, 1, 2, gateway="gateway-a"),
    Case("revoked-b", "Revoked original credential fails at gateway B", 401, "revoked", ("IAM-04", "IR-02"), 2, False, 1, 1, 2, gateway="gateway-b"),
    Case("unreviewed-recovery", "Revocation alone cannot restore the agent", 409, "recovery_blocked", ("IR-03",), 2, False, 1, 1, 2),
    Case("approve-recovery", "Independent fixture reviewer authorizes restoration", 200, "recovery_approved", ("IR-03", "REG-04"), 3, False, 1, 1, 2, approved=True),
    Case("recover", "Responder restores after revocation and review", 200, "recovered", ("IR-03", "IR-01"), 4, True, 1, 1, 2),
    Case("old-after-recovery", "Recovery does not resurrect revoked credential", 401, "revoked", ("IAM-04", "IR-03"), 4, True, 1, 1, 2, gateway="gateway-a"),
    Case("issue-fresh", "Issue fresh credential after restoration", 200, "issued", ("IAM-07", "IR-03"), 4, True, 2, 1, 2),
    Case("fresh-read", "Fresh credential restores scoped access", 200, "read_completed", ("IR-03", "AUTH-02"), 4, True, 2, 1, 3, gateway="gateway-b"),
    Case("authority-outage", "Live authority unavailability fails closed", 503, "authority_unavailable", ("AUTH-04", "OBS-01"), 4, True, 2, 1, 3, gateway="gateway-a"),
    Case("outage-recovery", "Restored authority allows fresh authorized read", 200, "read_completed", ("AUTH-04", "AUTH-02"), 4, True, 2, 1, 4, gateway="gateway-a"),
    Case("expired-credential", "Prove short-lived credential valid then wait for expiry", 401, "expired", ("IAM-03", "AUTH-02"), 4, True, 3, 1, 4, gateway="gateway-b"),
)


def validate_contract(manifest):
    expected = [(c.id, c.title, "lab-09-"+c.id, c.status, list(c.controls)) for c in CASES]
    actual = [(s["id"], s["title"], s["action"], s["expected"]["http_status"], s["controls"]) for s in manifest["scenarios"]]
    if manifest["id"] != "lab-09" or manifest["services"] != SERVICES or actual != expected:
        raise ValueError("Unexpected Lab 09 manifest contract")


def expected_state(case):
    return {"active": case.active, "revision": case.revision, "approved": case.approved,
            "issued": case.issued, "revoked": case.revoked, "reads": case.reads}


def expected_events(case):
    if case.auth_rejected:
        return []
    if case.gateway:
        if case.status == 200:
            return [("authority", 200, "allowed"), ("resource", 200, "read_completed"),
                    (case.gateway, 200, "read_completed")]
        prefix = [("authority", 200, "issued"), ("authority", 200, "allowed")] if case.id == "expired-credential" else []
        return prefix + [("authority", case.status, case.decision), (case.gateway, case.status, case.decision)]
    return [("authority", case.status, case.decision)]


def issue(client, url, authority, trace, lifetime):
    status, response = f.post(client, url, "/issue", authority.agent_key, trace, {"lifetime": lifetime})
    if status != 200 or set(response) != {"credential", "decision", "revision"} or response["decision"] != "issued" or not isinstance(response["credential"], str):
        raise ValueError("Fixture issuance failed")
    token = response.pop("credential")
    return status, response, token


def exercise(case, services, client, credentials):
    a, resource, audit, authority_url, resource_url, gateways = services
    trace = uuid.uuid4().hex
    event_start = len(audit.events)
    start = time.monotonic_ns()
    cid = case.id
    if cid in ("issue-original", "issue-fresh"):
        status, response, credentials[cid] = issue(client, authority_url, a, trace, "normal")
    elif case.gateway:
        token = credentials["issue-fresh"] if cid in ("fresh-read", "authority-outage", "outage-recovery") else credentials["issue-original"]
        if cid == "expired-credential":
            _, _, token = issue(client, authority_url, a, trace, "short")
            valid, inspected = f.post(client, authority_url, "/inspect", a.operator_key, trace, {"credential": token})
            if valid != 200 or inspected != {"decision": "allowed", "revision": case.revision}:
                raise ValueError("Short credential was not independently observed valid")
            time.sleep(f.SHORT_TTL + 0.05)
        if cid == "authority-outage":
            a.available = False  # controlled real HTTP 503, not a fabricated response
        try:
            status, response = f.post(client, gateways[0 if case.gateway == "gateway-a" else 1],
                                      "/read", token, trace, {"record_id": f.RECORD})
        finally:
            a.available = True
    elif cid == "still-valid":
        status, response = f.post(client, authority_url, "/inspect", a.operator_key, trace,
                                  {"credential": credentials["issue-original"]})
    elif cid == "issuance-blocked":
        status, response = f.post(client, authority_url, "/issue", a.agent_key, trace, {"lifetime": "normal"})
    elif cid == "direct-resource":
        status, response = f.post(client, resource_url, "/read", credentials["issue-original"], trace,
                                  {"record_id": f.RECORD, "revision": case.revision})
    else:
        path = {"unauthorized-suspend": "/suspend", "suspend": "/suspend", "revoke": "/revoke",
                "premature-recovery": "/recover", "unreviewed-recovery": "/recover",
                "approve-recovery": "/approve-recovery", "recover": "/recover"}[cid]
        key = a.reviewer_key if cid == "approve-recovery" else a.agent_key if cid == "unauthorized-suspend" else a.operator_key
        status, response = f.post(client, authority_url, path, key, trace, {})
    end = time.monotonic_ns()
    expected_response = {"error": case.decision} if case.auth_rejected else {"decision": case.decision, "revision": case.revision}
    decision = response.get("error" if case.auth_rejected else "decision")
    row = {"scenario": cid, "trace_id": trace, "actual": status,
           "decision": decision if isinstance(decision, str) and decision in f.DECISIONS else None,
           "response_verified": status == case.status and response == expected_response,
           "state": {**a.snapshot(), "reads": resource.reads}, "events": audit.events[event_start:],
           "started_ns": start, "finished_ns": end,
           "transition_ns": a.suspension_ns if cid == "suspend" else a.revocation_ns if cid == "revoke" else None}
    row["outcome"] = "pass" if verified(case, row) else "fail"
    return row


def verified(case, row):
    events = row["events"]
    return (row["response_verified"] and row["actual"] == case.status and row["decision"] == case.decision
            and row["state"] == expected_state(case)
            and [(e["source"], e["status"], e["decision"]) for e in events] == expected_events(case)
            and all(e["trace_id"] == row["trace_id"] and e["revision"] == case.revision
                    and row["started_ns"] <= e["received_ns"] <= row["finished_ns"] for e in events)
            and [e["received_ns"] for e in events] == sorted(e["received_ns"] for e in events)
            and (row["transition_ns"] is not None) == (case.id in ("suspend", "revoke"))
            and (row["transition_ns"] is None or row["started_ns"] <= row["transition_ns"] <= row["finished_ns"]))


def propagation(rows):
    """Observed upper bounds, not internal enforcement or distributed SLA."""
    by_id = {r["scenario"]: r for r in rows if r["outcome"] == "pass"}
    result = []
    for transition, prefix in (("suspend", "suspended"), ("revoke", "revoked")):
        for gateway in ("a", "b"):
            if transition not in by_id or prefix+"-"+gateway not in by_id:
                continue
            change, denial = by_id[transition], by_id[prefix+"-"+gateway]
            result.append({"transition": transition, "gateway": "gateway-"+gateway,
                           "commit_to_denial_ns": denial["finished_ns"]-change["transition_ns"],
                           "ack_to_probe_start_ns": denial["started_ns"]-change["finished_ns"],
                           "ack_to_denial_ns": denial["finished_ns"]-change["finished_ns"]})
    return result


def validate_observations(run, report):
    evidence.validate(run)
    keys = {"schema_version", "run_id", "lab_id", "manifest_sha256", "scope", "guided", "observations", "propagation"}
    if (set(report) != keys or type(report["schema_version"]) is not int or report["schema_version"] != 1
            or report["lab_id"] != "lab-09" or run["lab_id"] != "lab-09" or report["run_id"] != run["run_id"]
            or not hex_id(run["run_id"], 32) or report["manifest_sha256"] != run["manifest_sha256"]
            or report["scope"] != SCOPE or type(report["guided"]) is not bool):
        raise ValueError("Invalid containment report identity")
    if run["manifest_sha256"] is not None and [(s["scenario"], s["expected"], tuple(s["controls"])) for s in run["scenarios"]] != [
            (c.id, c.status, c.controls) for c in CASES]:
        raise ValueError("Manifest mismatch")
    rows = report["observations"]
    if (not isinstance(rows, list) or len(rows) > len(CASES)
            or [r["scenario"] for r in rows] != [c.id for c in CASES[:len(rows)]]
            or [r["scenario"] for r in rows] != [s["scenario"] for s in run["scenarios"] if s["actual"] is not None]):
        raise ValueError("Observation sequence mismatch")
    fields = {"scenario", "trace_id", "actual", "decision", "response_verified", "state", "events",
              "started_ns", "finished_ns", "transition_ns", "outcome"}
    state_fields = set(expected_state(CASES[0]))
    seen, last_end = set(), 0
    for case, row, entry in zip(CASES, rows, run["scenarios"]):
        if (set(row) != fields or not hex_id(row["trace_id"], 32) or row["trace_id"] in seen
                or row["actual"] != entry["actual"] or row["outcome"] != entry["outcome"]
                or row["outcome"] not in ("pass", "fail") or type(row["response_verified"]) is not bool
                or row["decision"] not in f.DECISIONS | {None} or set(row["state"]) != state_fields
                or any(type(row["state"][k]) is not bool for k in ("active", "approved"))
                or any(type(row["state"][k]) is not int or not 0 <= row["state"][k] <= 128 for k in state_fields-{"active", "approved"})
                or any(type(row[k]) is not int or row[k] < 0 for k in ("started_ns", "finished_ns"))
                or not last_end <= row["started_ns"] <= row["finished_ns"]
                or (row["transition_ns"] is not None and type(row["transition_ns"]) is not int)
                or not isinstance(row["events"], list) or len(row["events"]) > f.MAX_EVENTS):
            raise ValueError("Invalid containment observation")
        for event in row["events"]:
            if (set(event) != {"source", "trace_id", "decision", "status", "revision", "received_ns"}
                    or event["source"] not in f.SOURCES or not hex_id(event["trace_id"], 32)
                    or event["decision"] not in f.DECISIONS or type(event["status"]) is not int
                    or not 100 <= event["status"] <= 599 or type(event["revision"]) is not int
                    or not 0 <= event["revision"] <= 10 or type(event["received_ns"]) is not int):
                raise ValueError("Invalid received audit event")
        if (row["outcome"] == "pass") != verified(case, row):
            raise ValueError("Assertion inconsistent with actual observations")
        last_end = row["finished_ns"]
        seen.add(row["trace_id"])
    if report["propagation"] != propagation(rows):
        raise ValueError("Propagation evidence mismatch")


def run(*, guided=False, output=OUTPUT, print_results=True, run_id=None, emitter=None, cancel_requested=None):
    ident = uuid.uuid4().hex if run_id is None else run_id
    if not hex_id(ident, 32):
        raise ValueError("Invalid Lab 09 run ID")
    emitter = emitter or Emitter()
    cancelled = False
    result = evidence.new_run(ident, "ar-containment-local-"+ident)
    result["lab_id"] = "lab-09"
    started = time.monotonic()
    rows, code = [], 2
    try:
        manifest = load_manifest(MANIFEST)
        validate_contract(manifest)
        evidence.initialize(result, manifest, MANIFEST)
        emitter.emit("manifest_validated")
        result["cleanup"] = "error"
        emitter.emit("provisioning")
        with f.lab_services() as services, f.local_client() as client:
            emitter.emit("services_ready")
            try:
                credentials = {}
                code = 0
                for case, entry in zip(CASES, result["scenarios"]):
                    if cancel_requested is not None and cancel_requested():
                        cancelled = True
                        code = 2
                        break
                    # Keep measurement probes contiguous even in guided mode.
                    if guided and case.id not in ("suspended-a", "suspended-b", "revoked-a", "revoked-b"):
                        try:
                            input(f"Next: {case.title} (HTTP {case.status}). Press Enter. ")
                        except (EOFError, KeyboardInterrupt):
                            code = 2
                            break
                    entry["started_at"] = evidence.now()
                    try:
                        obs = exercise(case, services, client, credentials)
                        rows.append(obs)
                        entry.update(actual=obs["actual"], outcome=obs["outcome"],
                                     reason="HTTP, authority state, effects and received audit verified" if obs["outcome"] == "pass" else "Containment assertion mismatch")
                        code = int(obs["outcome"] != "pass")
                        if print_results:
                            print(f"{case.id}: expected {case.status}, observed {obs['actual']} — {obs['outcome'].upper()}; {obs['decision']}; reads {obs['state']['reads']}", flush=True)
                    except (httpx.HTTPError, ValueError, TypeError, KeyError, OSError, RuntimeError, KeyboardInterrupt):
                        code = 2
                        entry.update(outcome="error", reason="Fixture operation interrupted or unavailable")
                    finally:
                        entry["finished_at"] = evidence.now()
                        if entry["outcome"] != "not_run":
                            emitter.emit("assertion", scenario=case.id, outcome=entry["outcome"],
                                         expected=case.status, actual=entry["actual"])
                    if code:
                        break
            finally:
                emitter.emit("cleanup_started")
        result["cleanup"] = "success"
        emitter.emit("cleanup_succeeded")
        result["reason"] = {0: "All scoped containment assertions passed", 1: "Containment assertion mismatch", 2: "Fixture execution failed"}[code] if not cancelled else evidence.NATIVE_CANCELLED
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, yaml.YAMLError, EOFError, KeyboardInterrupt):
        code = 2
        result["reason"] = "Fixture startup, guided input or cleanup interrupted"
        emitter.emit("runner_error")
        if result["cleanup"] == "error":
            emitter.emit("cleanup_failed")
    evidence.finish(result, code, started)
    report = {"schema_version": 1, "run_id": ident, "lab_id": "lab-09", "manifest_sha256": result["manifest_sha256"],
              "scope": SCOPE, "guided": guided, "observations": rows, "propagation": propagation(rows)}
    try:
        validate_observations(result, report)
        for name in ("observations", "evidence"):
            check_report_directory(output, output/name)
        sidecar = save_observations(report, output/"observations")
        path = evidence.save(result, output/"evidence")
        emitter.emit("evidence_saved")
    except (OSError, ValueError, TypeError, KeyError, ValidationError):
        emitter.emit("runner_error")
        if print_results:
            print("ERROR: local report pair could not be saved")
        return 2, result, report
    if print_results:
        for item in report["propagation"]:
            print(f"{item['transition']} {item['gateway']}: commit to observed denial <= {item['commit_to_denial_ns']/1e6:.3f} ms (includes sequential HTTP/audit overhead)")
        print(f"Lab 09: {result['outcome'].upper()} | cleanup: {result['cleanup']} | run: {ident}")
        print(f"Evidence: {path}\nObservations: {sidecar}")
    return code, result, report


def read_saved_run(ident, output=OUTPUT):
    if not hex_id(ident, 32):
        raise ValueError("Invalid run ID")
    def read(folder):
        directory = output/folder
        check_report_directory(output, directory)
        path = directory/(ident+".json")
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 256_000:
            raise ValueError("Invalid report")
        with path.open("rb") as stream:
            data = stream.read(256_001)
        if len(data) > 256_000:
            raise ValueError("Invalid report size")
        return parse_json(data)
    result, report = read("evidence"), read("observations")
    if result["run_id"] != ident or result["manifest_sha256"] != hashlib.sha256(MANIFEST.read_bytes()).hexdigest():
        raise ValueError("Manifest or ID mismatch")
    validate_contract(load_manifest(MANIFEST))
    validate_observations(result, report)
    return result, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--guided", action="store_true")
    modes.add_argument("--verify-run")
    args = parser.parse_args()
    if args.verify_run is not None:
        try:
            result, report = read_saved_run(args.verify_run)
            print(f"Verified local report pair: {result['run_id']} | {result['outcome'].upper()} | {len(report['observations'])} observed scenarios")
            return result["exit_code"]
        except (OSError, ValueError, TypeError, KeyError, ValidationError):
            print("ERROR: invalid, stale or unavailable Lab 09 report pair")
            return 2
    return run(guided=args.guided)[0]


if __name__ == "__main__":
    raise SystemExit(main())
