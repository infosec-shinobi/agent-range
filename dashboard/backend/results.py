"""Read-only, projected allowlisted lab evidence; never return raw diagnostics."""
from dataclasses import dataclass
import hashlib
import json
import re
from pathlib import Path
from typing import Literal
from pydantic import BaseModel
from tools import evidence
from tools.validate_manifest import ROOT, parse_manifest
from tools.validate_framework_mapping import _load_catalog, catalog_identity
from dashboard.backend.labs import Control, Scenario

MAX_BYTES = 1000000
RUN_ID_PATTERN = r"[a-f0-9]{32}"
MANIFEST = ROOT / "labs/01-control-plane/manifest.yaml"
SAFE_REASONS = evidence.COMPLETED_CLEANUP_ERRORS | {
    evidence.NATIVE_CANCELLED,
    "All assertions passed", "Security assertion mismatch", "Scenario execution error",
    "Execution incomplete", "Cleanup failed", "Interrupted",
    "Docker Engine unavailable in the selected local context",
    "Compose configuration check failed", "Compose startup failed", "Compose startup and cleanup failed",
    "Manifest, HTTP or Compose operation failed", "Service readiness timed out",
    "Fresh registry required", "Registry state verification failed",
    "Unexpected Lab 01 scenario contract", "Registry transition failed: draft",
    "Registry transition failed: active", "Registry transition failed: suspended",
    "Host port occupied: 8000", "Host port occupied: 8001", "Host port occupied: 8081",
    "Expected status received", "Unexpected HTTP status", "Authentication rejected",
    "Service or dependency failure", "HTTP timeout", "HTTP transport failure",
    "Unknown action", "Authentication required", "Not reached",
    "Scenario preparation or execution interrupted",
    "All scoped fixture assertions passed", "Fixture execution or verification failed",
    "Fixture startup, cleanup or execution failed", "Fixture execution interrupted or unavailable",
    "Unexpected authentication or service failure", "Response or effect verification failed",
    "Expected status, decision and fixture counters verified",
    "Status, decision and effects verified", "Fixture assertion mismatch",
    "Fixture setup, execution or reviewer interrupted", "Fixture interrupted or unavailable",
    "Fixture startup or teardown failed",
    "Status, decision, provenance and effects verified",
    "HTTP, effects and expected trace state verified",
    "All scoped fixture assertions passed (including expected incomplete traces)",
    "Security or telemetry assertion mismatch",
    "Fixture setup, execution or guided input interrupted",
    "HTTP, authority state, effects and received audit verified",
    "Containment assertion mismatch",
    "Fixture operation interrupted or unavailable",
    "All scoped containment assertions passed",
    "HTTP, inventory, effects and audit verified",
    "Retirement assertion mismatch",
    "All scoped retirement assertions passed",
    "Fixture execution failed",
    "Fixture startup, guided input or cleanup interrupted",
}

def safe_reason(value):
    return value if isinstance(value, str) and value in SAFE_REASONS else "Diagnostic withheld; inspect local evidence"

class Assertion(BaseModel):
    scenario: str
    controls: list[str]
    outcome: Literal["pass","fail","error","not_run"]
    expected: int
    actual: int | None
    started_at: str | None
    finished_at: str | None
    reason: str

class ResultView(BaseModel):
    schema_version: Literal[1] = 1
    run_id: str
    lab_id: Literal["lab-01", "lab-05", "lab-06", "lab-07", "lab-08", "lab-09", "lab-10"]
    outcome: Literal["pass","fail","error"]
    exit_code: int
    cleanup: Literal["success","error","not_required"]
    reason: str
    started_at: str
    finished_at: str
    duration_ms: int
    manifest_sha256: str | None
    manifest_matches: bool
    scenarios: list[Assertion]
    controls: list[Control]
    control_effectiveness: Literal["not_assessed"] = "not_assessed"

def linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()

def load_report(directory, run_id):
    return read_report(directory, run_id)[0]


def read_report(directory, run_id):
    if not re.fullmatch(RUN_ID_PATTERN, run_id):
        raise FileNotFoundError("Unknown run")
    directory = Path(directory)
    parent = directory / "evidence"
    path = parent / (run_id + ".json")
    if linked(directory) or linked(parent) or linked(path):
        raise ValueError("Linked evidence rejected")
    if not path.is_file():
        raise FileNotFoundError("Unknown run")
    if path.resolve().parent != parent.resolve():
        raise ValueError("Unsafe evidence path")
    with path.open("rb") as f:
        raw = f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError("Oversized evidence")
    report = json.loads(raw)
    evidence.validate(report)
    if (report["run_id"],report["lab_id"],report["project"]) != (run_id,"lab-01","eas-a04-"+run_id):
        raise ValueError("Evidence identity mismatch")
    return report, raw

@dataclass(frozen=True)
class ResultContract:
    lab_id: str
    manifest_sha256: str
    catalog_schema_version: str
    catalog_sha256: str
    scenarios: dict[str, Scenario]
    controls: dict[str, Control]


def load_result_contract(lab_id="lab-01") -> ResultContract:
    path = {
        "lab-01": MANIFEST,
        "lab-05": ROOT / "labs/05-mcp-tool-authorization/manifest.yaml",
        "lab-06": ROOT / "labs/06-human-approval/manifest.yaml",
        "lab-07": ROOT / "labs/07-context-trust/manifest.yaml",
        "lab-08": ROOT / "labs/08-telemetry/manifest.yaml",
        "lab-09": ROOT / "labs/09-emergency-containment/manifest.yaml",
        "lab-10": ROOT / "labs/10-retirement/manifest.yaml",
    }[lab_id]
    raw = path.read_bytes()
    manifest = parse_manifest(raw.decode("utf-8"))
    if manifest["id"] != lab_id:
        raise ValueError("Result contract lab mismatch")
    catalog = _load_catalog()
    pin = catalog_identity(catalog)
    controls = {c["id"]: Control(**c) for c in catalog["controls"]}
    if len(controls) != len(catalog["controls"]):
        raise ValueError("Duplicate controls")
    return ResultContract(
        lab_id=lab_id,
        manifest_sha256=hashlib.sha256(raw).hexdigest(),
        catalog_schema_version=pin["schema_version"],
        catalog_sha256=pin["sha256"],
        scenarios={s["id"]: Scenario(**s) for s in manifest["scenarios"]},
        controls=controls,
    )


def project_report(report, contract: ResultContract | None = None):
    if contract is None:
        contract = load_result_contract()
    if report["lab_id"] != contract.lab_id:
        raise ValueError("Evidence lab mismatch")
    matches = report["manifest_sha256"] == contract.manifest_sha256
    rows = report["scenarios"]
    ids = [s["scenario"] for s in rows]
    if len(ids) != len(set(ids)) or any(i not in contract.scenarios for i in ids):
        raise ValueError("Unknown or duplicate scenarios")
    if matches and ids != list(contract.scenarios):
        raise ValueError("Incomplete scenario contract")
    for row in rows:
        if any(c not in contract.controls for c in row["controls"]):
            raise ValueError("Unknown controls")
        scenario = contract.scenarios[row["scenario"]]
        if matches and (row["controls"] != scenario.controls or row["expected"] != scenario.expected.http_status):
            raise ValueError("Scenario mapping mismatch")
    # Current catalog labels are contextual, not a historical catalog snapshot.
    return ResultView(**{k: report[k] for k in (
        "run_id", "lab_id", "outcome", "exit_code", "cleanup", "started_at", "finished_at", "duration_ms", "manifest_sha256")},
        reason=safe_reason(report["reason"]), manifest_matches=matches,
        scenarios=[Assertion(**{**s, "reason": safe_reason(s["reason"])}) for s in rows],
        controls=[contract.controls[c] for c in sorted({c for s in rows for c in s["controls"]})])
