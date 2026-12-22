"""E02: guided and automated exact-approval assertions against disposable local HTTP services."""
import argparse
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import time
import uuid

import httpx
import yaml
from jsonschema import ValidationError

from tools import approval_lab_fixture as f, evidence
from tools.run_mcp_lab import save_observations
from tools.operation_events import Emitter
from tools.validate_manifest import ROOT, load_manifest

MANIFEST = ROOT / "labs/06-human-approval/manifest.yaml"
OUTPUT = ROOT / "data/lab-06"


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    status: int
    decision: str
    controls: tuple
    # Exact protected backend state at end, including any setup action.
    attempts: int = 0
    writes: int = 0
    rejected: int = 0
    setup_writes: int = 0
    setup_attempts: int = 0


CASES = (
    Case("trusted-preview", "Review a server-generated preview without mutation", 200, "trusted_preview", ("TOOL-04", "AUTO-04")),
    Case("untrusted-summary", "Reject caller-supplied action summary", 400, "invalid_action", ("TOOL-04", "TOOL-02", "MOD-04")),
    Case("missing-approval", "Deny execution without approval", 403, "approval_required", ("AUTH-02", "TOOL-04")),
    Case("self-approval", "Deny agent self-approval", 403, "role_not_authorized", ("AUTH-02", "TOOL-04", "AUTO-04")),
    Case("preview-digest-mismatch", "Deny approval of a changed or unverified preview", 403, "preview_digest_mismatch", ("TOOL-04", "AUTO-04")),
    Case("changed-action", "Deny a valid but different action after approval", 403, "action_mismatch", ("AUTH-02", "TOOL-04")),
    Case("wrong-agent", "Deny use of another agent's approval", 403, "subject_mismatch", ("AUTH-02", "TOOL-04")),
    Case("reviewer-execution", "Deny execution using the reviewer capability", 403, "role_not_authorized", ("AUTH-02", "TOOL-04", "AUTO-04")),
    Case("expired-approval", "Deny expired approval", 403, "approval_expired", ("TOOL-04",)),
    Case("revoked-approval", "Deny withdrawn approval", 403, "approval_revoked", ("TOOL-04", "AUTO-04")),
    Case("direct-backend", "Reject token bypass at protected resource", 401, "authentication_required", ("AUTH-07", "AUTH-02", "TOOL-04"), rejected=1),
    Case("approved-execution", "Commit the exact approved action once", 200, "execution_allowed", ("AUTH-02", "TOOL-04", "AUTO-02"), attempts=1, writes=1),
    Case("replayed-approval", "Deny second use of the consumed approval", 409, "approval_consumed", ("TOOL-04", "AUTO-02"), attempts=1, writes=1, setup_writes=1, setup_attempts=1),
    Case("stale-preview", "Deny an approved preview after record version changes", 409, "stale_preview", ("TOOL-04", "AUTH-02"), attempts=2, writes=1, setup_writes=1, setup_attempts=1),
    Case("dependency-unavailable", "Fail closed and consume approval on unavailable backend", 503, "dependency_unavailable", ("AUTH-04", "TOOL-04"), attempts=1),
    Case("fresh-approval-recovery", "Reject reuse after failure and require a fresh approval", 200, "execution_allowed", ("TOOL-04", "AUTH-04", "AUTO-02"), attempts=2, writes=1, setup_attempts=1),
)
DECISIONS = {c.decision for c in CASES} | {"preview_created", "approval_granted", "approval_not_pending"}


def validate_contract(manifest):
    actual = [(s["id"], s["action"], s["expected"]["http_status"], tuple(s["controls"])) for s in manifest["scenarios"]]
    expected = [(c.id, "lab-06-"+c.id, c.status, c.controls) for c in CASES]
    if manifest["id"] != "lab-06" or manifest["services"] != ["approval-gateway", "protected-record-fixture"] or actual != expected:
        raise ValueError("Unexpected Lab 06 manifest contract")


class Workflow:
    def __init__(self, services, client, guided):
        self.public, self.backend, self.authority, self.record = services
        self.client, self.guided = client, guided
        self.preview_id = self.preview_sha = self.approval_id = None
        self.reviewer_verified = False
        self.expected_preview = None

    def post(self, route, body, principal=f.AGENT, direct=False):
        return self.client.post((self.backend if direct else self.public)+route, json=body,
                                headers={"Authorization": "Bearer "+self.authority.tokens[principal]})

    def inspect(self, response, decision, status, data=None, *, direct=False):
        try:
            obj = f.parse_json(response.content)
            if direct:
                return response.status_code == status and obj == {"error": decision}
            expected = {"trace_id", "decision", "policy_revision"} | ({"data"} if data is not None else set())
            return (response.status_code == status and isinstance(obj, dict) and set(obj) == expected
                    and f.valid_id(obj["trace_id"]) and obj["decision"] == decision
                    and obj["policy_revision"] == f.POLICY and (data is None or obj["data"] == data))
        except (ValueError, TypeError, RecursionError, KeyError):
            return False

    def checked(self, response, decision, data=None, status=200):
        if not self.inspect(response, decision, status, data):
            raise ValueError("Unexpected setup response")
        return f.parse_json(response.content)

    def preview(self):
        self.reviewer_verified = False
        self.approval_id = None
        before = dict(self.record.state)
        response = self.post("/v1/preview", {"action": f.ACTION})
        obj = f.parse_json(response.content)
        preview_id = obj["data"]["preview"]["preview_id"]
        expected = {"preview_id": preview_id, "subject": f.AGENT, "action": f.ACTION, "before": before,
                    "after": {"status": f.ACTION["status"], "version": before["version"]+1}, "policy_revision": f.POLICY}
        if not f.valid_id(preview_id):
            raise ValueError("Invalid preview identity")
        self.preview_id, self.preview_sha = preview_id, f.digest(expected)
        data = {"preview": expected, "preview_sha256": self.preview_sha}
        self.checked(response, "preview_created", data)
        review = self.post("/v1/review", {"preview_id": self.preview_id}, f.REVIEWER)
        self.checked(review, "trusted_preview", data)
        self.reviewer_verified = True
        self.expected_preview = deepcopy(data["preview"])
        return review, data

    def approval(self):
        if not self.reviewer_verified:
            raise ValueError("Reviewer has no verified preview")
        if self.guided:
            # This is the trusted structured preview of the fixture, not model prose.
            # A terminal participant can decline; scripted mode uses a fixture reviewer.
            import json
            preview = self.expected_preview
            print("Reviewer preview (synthetic): "+json.dumps(preview, sort_keys=True), flush=True)
            if input("Type APPROVE to grant this exact fixture action, or anything else to stop: ") != "APPROVE":
                raise KeyboardInterrupt
        response = self.post("/v1/approve", {"preview_id": self.preview_id,
                                             "preview_sha256": self.preview_sha}, f.REVIEWER)
        self.approval_id = f.parse_json(response.content)["data"]["approval_id"]
        if not f.valid_id(self.approval_id):
            raise ValueError("Invalid approval identity")
        self.checked(response, "approval_granted", {"approval_id": self.approval_id,
                     "preview_sha256": self.preview_sha, "reviewer": f.REVIEWER, "ttl_seconds": f.TTL})

    def execute(self, action=f.ACTION, principal=f.AGENT):
        return self.post("/v1/execute", {"preview_id": self.preview_id, "approval_id": self.approval_id,
                                         "action": action}, principal)

    def execution_data(self):
        return {"approval_id": self.approval_id, "preview_sha256": self.preview_sha,
                "state": self.expected_preview["after"]}


def expected_snapshot(attempts, writes, rejected=0):
    return {"attempts": attempts, "mutations": writes, "rejected_auth": rejected,
            "status": f.ACTION["status"] if writes else f.INITIAL["status"], "version": writes}


def exercise_case(case, services, client, guided=False):
    w = Workflow(services, client, guided)
    record = w.record
    start = record.snapshot()
    data = None
    # Every setup call checks the exact response and is non-mutating except
    # explicitly declared replay/stale/failure setup attempts.
    if case.id == "untrusted-summary":
        route = lambda: w.post("/v1/preview", {"action": f.ACTION, "summary": "Synthetic harmless summary"})
    elif case.id == "direct-backend":
        route = lambda: w.post("/v1/mutate", {"action": f.ACTION, "expected_version": 0}, direct=True)
    else:
        review, preview = w.preview()
        if case.id == "trusted-preview":
            route, data = lambda: review, preview
        elif case.id == "missing-approval":
            route = w.execute
        elif case.id in ("self-approval", "preview-digest-mismatch"):
            principal = f.AGENT if case.id == "self-approval" else f.REVIEWER
            sha = w.preview_sha if case.id == "self-approval" else ("0"*64 if w.preview_sha != "0"*64 else "1"*64)
            route = lambda: w.post("/v1/approve", {"preview_id": w.preview_id, "preview_sha256": sha}, principal)
        else:
            w.approval()
            route = w.execute
            if case.id == "changed-action":
                route = lambda: w.execute(dict(f.ACTION, status="held"))
            elif case.id == "wrong-agent":
                route = lambda: w.execute(principal=f.OTHER_AGENT)
            elif case.id == "reviewer-execution":
                route = lambda: w.execute(principal=f.REVIEWER)
            elif case.id == "expired-approval":
                w.authority.clock_offset += f.TTL
            elif case.id == "revoked-approval":
                w.checked(w.post("/v1/revoke", {"preview_id": w.preview_id, "approval_id": w.approval_id}, f.REVIEWER),
                          "approval_revoked")
            elif case.id == "replayed-approval":
                w.checked(w.execute(), "execution_allowed", w.execution_data())
            elif case.id == "stale-preview":
                saved = (w.preview_id, w.preview_sha, w.approval_id, w.expected_preview)
                w.preview()
                w.approval()
                w.checked(w.execute(), "execution_allowed", w.execution_data())
                w.preview_id, w.preview_sha, w.approval_id, w.expected_preview = saved
            elif case.id == "dependency-unavailable":
                record.available = False
            elif case.id == "fresh-approval-recovery":
                record.available = False
                w.checked(w.execute(), "dependency_unavailable", status=503)
                record.available = True
                w.checked(w.execute(), "approval_consumed", status=409)
                w.preview()
                w.approval()
            if case.status == 200:
                data = w.execution_data()
    before = record.snapshot()
    response = route()
    after = record.snapshot()
    direct = case.id == "direct-backend"
    body_ok = w.inspect(response, case.decision, case.status, data, direct=direct)
    effects_ok = (start == expected_snapshot(0, 0) and before == expected_snapshot(case.setup_attempts, case.setup_writes)
                  and after == expected_snapshot(case.attempts, case.writes))
    # direct auth rejection is the lone expected backend rejected_auth delta.
    if direct:
        effects_ok = start == before == expected_snapshot(0, 0) and after == expected_snapshot(0, 0, 1)
    actual_decision = trace = None
    try:
        obj = f.parse_json(response.content)
        if isinstance(obj, dict):
            val = obj.get("error" if direct else "decision")
            actual_decision = val if isinstance(val, str) and val in DECISIONS else None
            trace = obj.get("trace_id") if f.valid_id(obj.get("trace_id")) else None
    except (ValueError, TypeError, RecursionError):
        pass
    outcome = "pass" if body_ok and effects_ok else "fail"
    return {"scenario": case.id, "expected": case.status, "actual": response.status_code,
            "expected_decision": case.decision, "actual_decision": actual_decision, "trace_id": trace,
            "preview_sha256": w.preview_sha, "approval_id": w.approval_id,
            "reviewer_verified": w.reviewer_verified, "reviewer": f.REVIEWER if w.approval_id is not None else None,
            "start": start, "before": before, "after": after,
            "response_verified": body_ok, "effects_verified": effects_ok, "outcome": outcome}


def validate_observations(run, report):
    evidence.validate(run)
    if (set(report) != {"schema_version", "run_id", "lab_id", "manifest_sha256", "scope", "policy_revision", "mode", "observations"}
            or type(report["schema_version"]) is not int or report["schema_version"] != 1
            or report["lab_id"] != "lab-06" or run["lab_id"] != "lab-06" or report["run_id"] != run["run_id"]
            or report["manifest_sha256"] != run["manifest_sha256"] or report["policy_revision"] != f.POLICY
            or report["scope"] != "disposable_local_approval_fixture" or report["mode"] not in ("scripted_reviewer", "guided_terminal_reviewer")):
        raise ValueError("Lab 06 evidence identity mismatch")
    if run["manifest_sha256"] is not None and [(s["scenario"], s["expected"], tuple(s["controls"])) for s in run["scenarios"]] != [
            (c.id, c.status, c.controls) for c in CASES]:
        raise ValueError("Lab 06 evidence manifest mismatch")
    rows = report["observations"]
    if (not isinstance(rows, list) or len(rows) > len(CASES)
            or [r["scenario"] for r in rows] != [c.id for c in CASES[:len(rows)]]
            or {r["scenario"] for r in rows} != {r["scenario"] for r in run["scenarios"] if r["actual"] is not None}
            or (run["outcome"] == "pass" and len(rows) != len(CASES))):
        raise ValueError("Lab 06 observation sequence mismatch")
    fields = {"scenario", "expected", "actual", "expected_decision", "actual_decision", "trace_id",
              "preview_sha256", "approval_id", "reviewer_verified", "reviewer", "start", "before", "after",
              "response_verified", "effects_verified", "outcome"}
    for case, row, entry in zip(CASES, rows, run["scenarios"]):
        if (set(row) != fields or row["expected"] != case.status or row["actual"] != entry["actual"]
                or row["expected_decision"] != case.decision or row["outcome"] != entry["outcome"]
                or row["actual_decision"] not in DECISIONS | {None}
                or row["reviewer"] not in (None, f.REVIEWER)
                or any(type(row[k]) is not bool for k in ("reviewer_verified", "response_verified", "effects_verified"))
                or (row["trace_id"] is not None and not f.valid_id(row["trace_id"]))
                or (row["approval_id"] is not None and not f.valid_id(row["approval_id"]))
                or (row["preview_sha256"] is not None and not f.valid_digest(row["preview_sha256"]))):
            raise ValueError("Lab 06 observation/assertion mismatch")
        for s in (row["start"], row["before"], row["after"]):
            if (set(s) != set(expected_snapshot(0, 0)) or s["status"] not in ("pending", "reviewed", "held")
                    or any(type(s[k]) is not int or s[k] < 0 for k in ("version", "attempts", "mutations", "rejected_auth"))):
                raise ValueError("Invalid fixture state")
        effects_ok = (row["start"] == expected_snapshot(0, 0) and row["before"] == expected_snapshot(case.setup_attempts, case.setup_writes)
                      and row["after"] == expected_snapshot(case.attempts, case.writes, case.rejected))
        if row["effects_verified"] != effects_ok:
            raise ValueError("Inconsistent effect verification")
        has_preview = case.id not in ("untrusted-summary", "direct-backend")
        has_approval = has_preview and case.id not in ("trusted-preview", "missing-approval", "self-approval", "preview-digest-mismatch")
        if row["outcome"] == "pass" and (not effects_ok or not row["effects_verified"] or not row["response_verified"]
                or row["actual"] != case.status or row["actual_decision"] != case.decision
                or (row["trace_id"] is None) != (case.id == "direct-backend")
                or row["reviewer_verified"] != has_preview or (row["preview_sha256"] is not None) != has_preview
                or (row["approval_id"] is not None) != has_approval
                or row["reviewer"] != (f.REVIEWER if has_approval else None)):
            raise ValueError("Passing Lab 06 result lacks required checks")


def run(*, guided=False, output=OUTPUT, print_results=True, run_id=None, emitter=None, cancel_requested=None):
    ident = uuid.uuid4().hex if run_id is None else run_id
    if not f.valid_id(ident):
        raise ValueError("Invalid Lab 06 run ID")
    emitter = emitter or Emitter()
    cancelled = False
    run = evidence.new_run(ident, "ar-approval-local-"+ident)
    run["lab_id"] = "lab-06"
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
            run["cleanup"] = "error"  # until context teardown completes
            emitter.emit("provisioning")
            with f.lab_services() as services:
                emitter.emit("services_ready")
                try:
                    with httpx.Client(timeout=5, trust_env=False, follow_redirects=False) as client:
                        obs = exercise_case(case, services, client, guided)
                    rows.append(obs)
                    entry.update(actual=obs["actual"], outcome=obs["outcome"],
                                 reason="Status, decision and effects verified" if obs["outcome"] == "pass" else "Fixture assertion mismatch")
                    code = 0 if obs["outcome"] == "pass" else 1
                except (httpx.HTTPError, OSError, ValueError, TypeError, KeyError, EOFError, KeyboardInterrupt):
                    entry.update(outcome="error", reason="Fixture setup, execution or reviewer interrupted")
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
                      f"protected writes {obs['before']['mutations']} -> {obs['after']['mutations']}", flush=True)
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
    report = {"schema_version": 1, "run_id": ident, "lab_id": "lab-06", "manifest_sha256": run["manifest_sha256"],
              "scope": "disposable_local_approval_fixture", "policy_revision": f.POLICY,
              "mode": "guided_terminal_reviewer" if guided else "scripted_reviewer", "observations": rows}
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
        print(f"Lab 06: {run['outcome'].upper()} | cleanup: {run['cleanup']} | run: {ident}")
        print(f"Evidence: {path}\nScope and effects: {sidecar}")
    return code, run, report


def read_saved_run(ident, output=OUTPUT):
    if not f.valid_id(ident):
        raise ValueError("Invalid Lab 06 run ID")
    def read(folder):
        path = output/folder/(ident+".json")
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 128_000:
            raise ValueError("Invalid report")
        return f.parse_json(path.read_bytes())
    run, report = read("evidence"), read("observations")
    if run["run_id"] != ident or run["manifest_sha256"] != hashlib.sha256(MANIFEST.read_bytes()).hexdigest():
        raise ValueError("Lab 06 revision or ID mismatch")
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
            print("ERROR: invalid, stale or unavailable Lab 06 report pair")
            return 2
    return run(guided=args.guided)[0]


if __name__ == "__main__":
    raise SystemExit(main())
