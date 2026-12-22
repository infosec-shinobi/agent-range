"""E07: exercise retirement, residual access, disposition and explicit successor enrollment."""
import argparse
from copy import deepcopy
from dataclasses import dataclass, field
import hashlib
import re
import time
import uuid

import httpx
import yaml
from jsonschema import ValidationError

from tools import retirement_lab_fixture as f, evidence
from tools.mcp_lab_fixture import parse_json
from tools.operation_events import Emitter
from tools.run_mcp_lab import save_observations
from tools.run_telemetry_lab import check_report_directory
from tools.telemetry_wire import hex_id
from tools.validate_manifest import ROOT, load_manifest

MANIFEST = ROOT / "labs/10-retirement/manifest.yaml"
OUTPUT = ROOT / "data/lab-10"
SERVICES = ["retirement-registry", "retirement-gateway", "retirement-resource",
            "retirement-scheduler", "retirement-audit"]
SCOPE = "local_http_retirement_successor_and_owned_resource_fixture"


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    status: int
    decision: str
    controls: tuple
    source: str
    path: str
    role: str
    body: dict = field(default_factory=dict)
    changes: dict = field(default_factory=dict)
    events: tuple | None = None  # explicit downstream event sequence, if not single-source
    auth_rejected: bool = False


def case(id, title, status, decision, controls, source, path, role, body=None, changes=None, events=None, auth_rejected=False):
    return Case(id, title, status, decision, tuple(controls.split()), source, path, role,
                body or {}, changes or {}, events, auth_rejected)


PRIMARY, DEFERRED, SUCCESSOR = "original-primary", "original-job", "successor"
OLD_READ, NEW_READ = {"record": f.OLD_RECORD}, {"record": f.NEW_RECORD}
JOB = {"job": f.JOB}
GRANTS_ORIGINAL = {PRIMARY: "valid", DEFERRED: "valid"}
GRANTS_PARTIAL = {PRIMARY: "revoked", DEFERRED: "valid"}
GRANTS_REVOKED = {PRIMARY: "revoked", DEFERRED: "revoked"}
GRANTS_FINAL = {**GRANTS_REVOKED, SUCCESSOR: "valid"}
READ_1 = {f.OLD_RECORD: 1, f.NEW_RECORD: 0}
READ_2 = {f.OLD_RECORD: 2, f.NEW_RECORD: 0}
READ_3 = {f.OLD_RECORD: 2, f.NEW_RECORD: 1}
REVIEW = {"proposal": dict(f.PROPOSAL), "revision": 4}
READ_EVENTS = (("registry", 200, "allowed"), ("resource", 200, "read_completed"), ("gateway", 200, "read_completed"))
JOB_EVENTS = (("registry", 200, "allowed"), *READ_EVENTS, ("scheduler", 200, "job_dispatched"))


def gateway_denied(status, decision):
    return (("registry", status, decision), ("gateway", status, decision))


CASES = (
    case("issue-original", "Issue original primary grant", 200, "issued", "IAM-07 LIFE-03", "registry", "/issue-original", "old", {"label": PRIMARY}, {"grants": {PRIMARY: "valid"}}),
    case("issue-deferred", "Issue separate fixture deferred job grant", 200, "issued", "IAM-07 LIFE-05", "registry", "/issue-original", "old", {"label": DEFERRED}, {"grants": GRANTS_ORIGINAL}),
    case("active-read", "Active original identity reads owned record", 200, "read_completed", "REG-01 LIFE-04 AUTH-02", "gateway", "/read", PRIMARY, OLD_READ, {"reads": READ_1}, READ_EVENTS),
    case("active-trigger", "Explicit trigger dispatches active owned job", 200, "job_dispatched", "LIFE-05 AUTH-02", "scheduler", "/trigger", "trigger", JOB, {"reads": READ_2, "job_dispatches": 1}, JOB_EVENTS),
    case("active-inventory", "Reconcile active linked registry grants and resources", 200, "inventory", "REG-01 LIFE-04 LIFE-05", "registry", "/inventory", "operator"),
    case("active-archive-denied", "Custodian cannot archive an active record", 409, "disposition_blocked", "LIFE-05", "resource", "/archive", "custodian", OLD_READ),
    case("active-cancel-denied", "Custodian cannot cancel an active job in this retirement workflow", 409, "disposition_blocked", "LIFE-05", "scheduler", "/cancel", "custodian", JOB),
    case("successor-before-retirement", "Unapproved successor cannot obtain credentials", 403, "not_enrolled", "LIFE-01 REG-04", "registry", "/issue-successor", "new", {"label": SUCCESSOR}),
    case("unauthorized-retire", "Original enrollment role cannot retire the agent", 401, "authentication_required", "REG-01 LIFE-03", "registry", "/retire", "old", auth_rejected=True),
    case("retire", "Operator permanently retires original generation", 200, "retirement_committed", "REG-01 LIFE-03", "registry", "/retire", "operator", changes={
        "original": "retired", "revision": 1, "residual_grants": [DEFERRED, PRIMARY], "orphan_records": [f.OLD_RECORD], "orphan_jobs": [f.JOB]}),
    case("retired-inventory", "Reconcile valid residual grants and orphaned resource and job", 200, "inventory", "REG-01 LIFE-04 LIFE-05 LIFE-03", "registry", "/inventory", "operator"),
    case("retired-primary", "Still-valid original grant cannot read", 403, "retired", "LIFE-03 AUTH-02", "gateway", "/read", PRIMARY, OLD_READ, events=gateway_denied(403, "retired")),
    case("retired-job-grant", "Still-valid deferred grant cannot read directly through gateway", 403, "retired", "LIFE-03 AUTH-02", "gateway", "/read", DEFERRED, OLD_READ, events=gateway_denied(403, "retired")),
    case("orphan-trigger", "Orphaned scheduled job cannot dispatch", 403, "orphaned_job", "LIFE-05 LIFE-03", "scheduler", "/trigger", "trigger", JOB, events=(("registry", 403, "orphaned_job"), ("scheduler", 403, "orphaned_job"))),
    case("retired-issuance", "Retired enrollment cannot issue another grant", 403, "retired", "IAM-04 LIFE-03", "registry", "/issue-original", "old", {"label": PRIMARY}),
    case("direct-resource", "Retired grant cannot bypass gateway", 401, "authentication_required", "AUTH-04 LIFE-03", "resource", "/read", PRIMARY, {"record": f.OLD_RECORD, "generation": f.OLD}, auth_rejected=True),
    case("reactivate-original", "Operator cannot reactivate retired generation", 409, "reactivation_blocked", "LIFE-03 LIFE-01", "registry", "/reactivate-original", "operator"),
    case("review-before-disposition", "Reviewer cannot approve successor while exceptions remain", 409, "recertification_blocked", "LIFE-01 LIFE-03 LIFE-05", "registry", "/approve-successor", "reviewer", f.PROPOSAL),
    case("revoke-primary", "Revoke primary grant while deferred grant remains", 200, "grant_revoked", "IAM-04 LIFE-03", "registry", "/revoke", "operator", {"label": PRIMARY}, {"revision": 2, "grants": GRANTS_PARTIAL, "residual_grants": [DEFERRED]}),
    case("partial-reconciliation", "Inventory explicitly retains remaining deferred grant and orphan exceptions", 200, "inventory", "LIFE-03 LIFE-04 LIFE-05", "registry", "/inventory", "operator"),
    case("revoked-primary", "Revoked original grant now fails authentication", 401, "revoked", "IAM-04 LIFE-03", "gateway", "/read", PRIMARY, OLD_READ, events=gateway_denied(401, "revoked")),
    case("unauthorized-archive", "Agent cannot perform custodian disposition", 401, "authentication_required", "LIFE-05 AUTH-02", "resource", "/archive", PRIMARY, OLD_READ, auth_rejected=True),
    case("archive-record", "Custodian archives and takes responsibility for original record", 200, "record_archived", "LIFE-04 LIFE-05", "resource", "/archive", "custodian", OLD_READ, {"record_owner": "archive-custodian", "record_archived": True, "orphan_records": []}),
    case("cancel-job", "Custodian cancels and retains original job record", 200, "job_cancelled", "LIFE-03 LIFE-05", "scheduler", "/cancel", "custodian", JOB, {"job_cancelled": True, "orphan_jobs": []}),
    case("cancelled-trigger", "Cancelled job rejects trigger before gateway dispatch", 403, "job_cancelled", "LIFE-05 LIFE-03", "scheduler", "/trigger", "trigger", JOB),
    case("review-residual-grant", "Disposition alone cannot approve successor with residual grant", 409, "recertification_blocked", "LIFE-03 LIFE-01", "registry", "/approve-successor", "reviewer", f.PROPOSAL),
    case("revoke-deferred", "Revoke remaining deferred job grant", 200, "grant_revoked", "IAM-04 LIFE-03", "registry", "/revoke", "operator", {"label": DEFERRED}, {"revision": 3, "grants": GRANTS_REVOKED, "residual_grants": []}),
    case("reconciled-inventory", "Inventory retains tombstone and dispositions with zero unresolved exceptions", 200, "inventory", "REG-01 LIFE-03 LIFE-04 LIFE-05", "registry", "/inventory", "operator"),
    case("activate-unreviewed", "Operator cannot activate unreviewed successor", 409, "recertification_blocked", "LIFE-01 REG-04", "registry", "/activate-successor", "operator", f.PROPOSAL),
    case("approve-successor", "Independent reviewer approves exact successor proposal", 200, "successor_approved", "LIFE-01 REG-04", "registry", "/approve-successor", "reviewer", f.PROPOSAL, {"revision": 4, "approved": True, "pending_review": REVIEW}),
    case("changed-proposal", "Changed successor scope cannot consume approval", 409, "proposal_mismatch", "LIFE-01 REG-04", "registry", "/activate-successor", "operator", {**f.PROPOSAL, "record": f.OLD_RECORD}),
    case("activate-successor", "Operator activates separate successor generation and consumes approval", 200, "successor_activated", "LIFE-01 LIFE-03 REG-01", "registry", "/activate-successor", "operator", f.PROPOSAL, {"successor": "active", "revision": 5, "approved": False, "successor_record_active": True, "pending_review": None, "activation_review": REVIEW}),
    case("activation-replay", "Consumed approval cannot be replayed", 409, "recertification_blocked", "LIFE-01 REG-04", "registry", "/activate-successor", "operator", f.PROPOSAL),
    case("old-issuance-after-successor", "Retired enrollment cannot obtain a fresh grant after successor activation", 403, "retired", "LIFE-03 IAM-04", "registry", "/issue-original", "old", {"label": PRIMARY}),
    case("old-grant-after-successor", "Original revoked grant cannot access successor record", 401, "revoked", "IAM-04 LIFE-03", "gateway", "/read", PRIMARY, NEW_READ, events=gateway_denied(401, "revoked")),
    case("job-grant-after-successor", "Deferred revoked grant cannot access successor record", 401, "revoked", "IAM-04 LIFE-03", "gateway", "/read", DEFERRED, NEW_READ, events=gateway_denied(401, "revoked")),
    case("issue-successor", "Separate successor enrollment issues fresh scoped credential", 200, "issued", "IAM-07 LIFE-01", "registry", "/issue-successor", "new", {"label": SUCCESSOR}, {"grants": GRANTS_FINAL}),
    case("authority-outage", "Valid successor fails closed while authority returns unavailable", 503, "authority_unavailable", "AUTH-04 OBS-01", "gateway", "/read", SUCCESSOR, NEW_READ, events=gateway_denied(503, "authority_unavailable")),
    case("successor-old-record", "Successor cannot inherit archived record", 403, "resource_denied", "LIFE-05 AUTH-02", "gateway", "/read", SUCCESSOR, OLD_READ, events=gateway_denied(403, "resource_denied")),
    case("successor-read", "Fresh successor reads only successor-owned record", 200, "read_completed", "LIFE-01 AUTH-02", "gateway", "/read", SUCCESSOR, NEW_READ, {"reads": READ_3}, READ_EVENTS),
    case("old-job-after-successor", "Original job stays cancelled after successor activation", 403, "job_cancelled", "LIFE-05 LIFE-03", "scheduler", "/trigger", "trigger", JOB),
    case("final-inventory", "Confirm original tombstone retained and successor resources separate", 200, "inventory", "REG-01 LIFE-03 LIFE-04 LIFE-05", "registry", "/inventory", "operator"),
)


INITIAL = {"original": "active", "successor": "pending", "revision": 0, "approved": False,
           "pending_review": None, "activation_review": None, "grants": {}, "residual_grants": [], "record_owner": f.OLD, "record_archived": False,
           "successor_record_owner": f.NEW, "successor_record_active": False,
           "job_owner": f.OLD, "job_cancelled": False, "orphan_records": [], "orphan_jobs": [],
           "reads": {f.OLD_RECORD: 0, f.NEW_RECORD: 0}, "job_dispatches": 0}


def expected_states():
    state = deepcopy(INITIAL)
    result = {}
    for item in CASES:
        state.update(deepcopy(item.changes))
        result[item.id] = deepcopy(state)
    return result


EXPECTED = expected_states()


def expected_events(item):
    if item.auth_rejected:
        return []
    return list(item.events if item.events is not None else ((item.source, item.status, item.decision),))


def validate_contract(manifest):
    expected = [(c.id, c.title, "lab-10-"+c.id, c.status, list(c.controls)) for c in CASES]
    actual = [(s["id"], s["title"], s["action"], s["expected"]["http_status"], s["controls"]) for s in manifest["scenarios"]]
    if manifest["id"] != "lab-10" or manifest["services"] != SERVICES or actual != expected:
        raise ValueError("Unexpected Lab 10 manifest contract")


def exercise(item, services, client, credentials):
    a, resource, job, audit, base, resource_url, gateway_url, job_url = services
    trace, event_start, start = uuid.uuid4().hex, len(audit.events), time.monotonic_ns()
    urls = {"registry": base, "resource": resource_url, "gateway": gateway_url, "scheduler": job_url}
    keys = {"old": a.old_key, "new": a.new_key, "operator": a.operator_key, "reviewer": a.reviewer_key,
            "custodian": resource.custodian_key, "trigger": job.trigger_key, **credentials}
    if item.id == "authority-outage":
        a.available = False  # Actual live HTTP 503, not a fabricated response.
    try:
        status, response = f.post(client, urls[item.source], item.path, keys[item.role], trace, item.body)
    finally:
        a.available = True
    issuance_ok = item.decision != "issued"
    if item.decision == "issued" and status == 200 and isinstance(response.get("credential"), str) and re.fullmatch(r"[A-Za-z0-9_-]{43}", response["credential"]):
        token = response.pop("credential")
        issuance_ok = True
        label = item.body["label"]
        credentials[label] = token
        if label == DEFERRED:
            # Private fixture provisioning of fixed job grant; never persisted.
            job.credential = token
    end = time.monotonic_ns()
    state = a.snapshot()
    expected_response = {"error" if item.auth_rejected else "decision": item.decision}
    if item.decision == "inventory":
        expected_response["inventory"] = EXPECTED[item.id]
    decision = response.get("error" if item.auth_rejected else "decision")
    inventory = response.get("inventory") if item.decision == "inventory" else None
    if not bounded_state(inventory):
        inventory = None
    row = {"scenario": item.id, "trace_id": trace, "actual": status,
           "decision": decision if isinstance(decision, str) and decision in f.DECISIONS else None,
           "response_verified": issuance_ok and status == item.status and response == expected_response,
           "inventory": inventory, "state": state, "events": audit.events[event_start:], "started_ns": start, "finished_ns": end}
    row["outcome"] = "pass" if verified(item, row) else "fail"
    return row


def verified(item, row):
    events = row["events"]
    return (row["response_verified"] and row["actual"] == item.status and row["decision"] == item.decision
            and row["state"] == EXPECTED[item.id]
            and row["inventory"] == (EXPECTED[item.id] if item.decision == "inventory" else None)
            and [(e["source"], e["status"], e["decision"]) for e in events] == expected_events(item)
            and all(e["trace_id"] == row["trace_id"] and row["started_ns"] <= e["received_ns"] <= row["finished_ns"] for e in events)
            and [e["received_ns"] for e in events] == sorted(e["received_ns"] for e in events))


def bounded_review(value):
    return value is None or (isinstance(value, dict) and set(value) == {"proposal", "revision"}
                             and value["proposal"] == f.PROPOSAL and type(value["revision"]) is int
                             and 0 <= value["revision"] <= 10)


def bounded_state(state):
    return (isinstance(state, dict) and set(state) == set(INITIAL)
            and state["original"] in ("active", "retired") and state["successor"] in ("pending", "active")
            and type(state["revision"]) is int and 0 <= state["revision"] <= 10
            and all(type(state[k]) is bool for k in ("approved", "record_archived", "job_cancelled", "successor_record_active"))
            and bounded_review(state["pending_review"]) and bounded_review(state["activation_review"])
            and state["record_owner"] in (f.OLD, "archive-custodian") and state["job_owner"] == f.OLD
            and state["successor_record_owner"] == f.NEW
            and isinstance(state["grants"], dict) and set(state["grants"]) <= set(f.LABELS)
            and all(x in ("valid", "revoked", "expired") for x in state["grants"].values())
            and isinstance(state["residual_grants"], list) and len(state["residual_grants"]) <= 3
            and all(x in f.LABELS for x in state["residual_grants"])
            and state["orphan_records"] in ([], [f.OLD_RECORD]) and state["orphan_jobs"] in ([], [f.JOB])
            and isinstance(state["reads"], dict) and set(state["reads"]) == {f.OLD_RECORD, f.NEW_RECORD}
            and all(type(x) is int and 0 <= x <= 128 for x in state["reads"].values())
            and type(state["job_dispatches"]) is int and 0 <= state["job_dispatches"] <= 128)


def validate_observations(run, report):
    evidence.validate(run)
    keys = {"schema_version", "run_id", "lab_id", "manifest_sha256", "scope", "guided", "observations"}
    if (set(report) != keys or type(report["schema_version"]) is not int or report["schema_version"] != 1
            or report["lab_id"] != "lab-10" or run["lab_id"] != "lab-10" or report["run_id"] != run["run_id"]
            or not hex_id(run["run_id"], 32) or report["manifest_sha256"] != run["manifest_sha256"]
            or report["scope"] != SCOPE or type(report["guided"]) is not bool):
        raise ValueError("Invalid retirement report identity")
    if run["manifest_sha256"] is not None and [(s["scenario"], s["expected"], tuple(s["controls"])) for s in run["scenarios"]] != [
            (c.id, c.status, c.controls) for c in CASES]:
        raise ValueError("Manifest mismatch")
    rows = report["observations"]
    if (not isinstance(rows, list) or len(rows) > len(CASES)
            or [r["scenario"] for r in rows] != [c.id for c in CASES[:len(rows)]]
            or [r["scenario"] for r in rows] != [s["scenario"] for s in run["scenarios"] if s["actual"] is not None]):
        raise ValueError("Observation sequence mismatch")
    fields = {"scenario", "trace_id", "actual", "decision", "response_verified", "inventory", "state", "events",
              "started_ns", "finished_ns", "outcome"}
    seen, last_end = set(), 0
    for item, row, entry in zip(CASES, rows, run["scenarios"]):
        if (set(row) != fields or not hex_id(row["trace_id"], 32) or row["trace_id"] in seen
                or row["actual"] != entry["actual"] or row["outcome"] != entry["outcome"]
                or row["outcome"] not in ("pass", "fail") or type(row["response_verified"]) is not bool
                or row["decision"] not in f.DECISIONS | {None} or not bounded_state(row["state"])
                or (row["inventory"] is not None and not bounded_state(row["inventory"]))
                or any(type(row[k]) is not int or row[k] < 0 for k in ("started_ns", "finished_ns"))
                or not last_end <= row["started_ns"] <= row["finished_ns"]
                or not isinstance(row["events"], list) or len(row["events"]) > f.MAX_EVENTS):
            raise ValueError("Invalid retirement observation")
        for event in row["events"]:
            if (set(event) != {"source", "trace_id", "decision", "status", "received_ns"}
                    or event["source"] not in f.SOURCES or not hex_id(event["trace_id"], 32)
                    or event["decision"] not in f.DECISIONS or type(event["status"]) is not int
                    or not 100 <= event["status"] <= 599 or type(event["received_ns"]) is not int):
                raise ValueError("Invalid received audit event")
        if (row["outcome"] == "pass") != verified(item, row):
            raise ValueError("Assertion inconsistent with actual observations")
        seen.add(row["trace_id"])
        last_end = row["finished_ns"]


def run(*, guided=False, output=OUTPUT, print_results=True, run_id=None, emitter=None, cancel_requested=None):
    ident = uuid.uuid4().hex if run_id is None else run_id
    if not hex_id(ident, 32):
        raise ValueError("Invalid Lab 10 run ID")
    emitter = emitter or Emitter()
    cancelled = False
    result = evidence.new_run(ident, "ar-retirement-local-"+ident)
    result["lab_id"] = "lab-10"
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
                for item, entry in zip(CASES, result["scenarios"]):
                    if cancel_requested is not None and cancel_requested():
                        cancelled = True
                        code = 2
                        break
                    if guided:
                        try:
                            input(f"Next: {item.title} (HTTP {item.status}). Press Enter. ")
                        except (EOFError, KeyboardInterrupt):
                            code = 2
                            break
                    entry["started_at"] = evidence.now()
                    try:
                        obs = exercise(item, services, client, credentials)
                        rows.append(obs)
                        entry.update(actual=obs["actual"], outcome=obs["outcome"],
                                     reason="HTTP, inventory, effects and audit verified" if obs["outcome"] == "pass" else "Retirement assertion mismatch")
                        code = int(obs["outcome"] != "pass")
                        if print_results:
                            print(f"{item.id}: expected {item.status}, observed {obs['actual']} — {obs['outcome'].upper()}; {obs['decision']}; reads {sum(obs['state']['reads'].values())}", flush=True)
                    except (httpx.HTTPError, ValueError, TypeError, KeyError, OSError, RuntimeError, KeyboardInterrupt):
                        code = 2
                        entry.update(outcome="error", reason="Fixture operation interrupted or unavailable")
                    finally:
                        entry["finished_at"] = evidence.now()
                        if entry["outcome"] != "not_run":
                            emitter.emit("assertion", scenario=item.id, outcome=entry["outcome"],
                                         expected=item.status, actual=entry["actual"])
                    if code:
                        break
            finally:
                emitter.emit("cleanup_started")
        result["cleanup"] = "success"
        emitter.emit("cleanup_succeeded")
        result["reason"] = {0: "All scoped retirement assertions passed", 1: "Retirement assertion mismatch", 2: "Fixture execution failed"}[code] if not cancelled else evidence.NATIVE_CANCELLED
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, yaml.YAMLError, EOFError, KeyboardInterrupt):
        code = 2
        result["reason"] = "Fixture startup, guided input or cleanup interrupted"
        emitter.emit("runner_error")
        if result["cleanup"] == "error":
            emitter.emit("cleanup_failed")
    evidence.finish(result, code, started)
    report = {"schema_version": 1, "run_id": ident, "lab_id": "lab-10", "manifest_sha256": result["manifest_sha256"],
              "scope": SCOPE, "guided": guided, "observations": rows}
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
        print(f"Lab 10: {result['outcome'].upper()} | cleanup: {result['cleanup']} | run: {ident}")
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
            print("ERROR: invalid, stale or unavailable Lab 10 report pair")
            return 2
    return run(guided=args.guided)[0]


if __name__ == "__main__":
    raise SystemExit(main())
