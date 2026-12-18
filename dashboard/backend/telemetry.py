"""E05: read-only, Lab 08-only trace audit projection.

No execution, archive integration, remote collector queries or raw-file download.
"""
from datetime import datetime
import os

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import JSONResponse
from jsonschema import ValidationError
from yaml import YAMLError

from dashboard.backend.evidence_history import require_local_origin
from tools import run_telemetry_lab as lab, telemetry_wire as wire

router = APIRouter(prefix="/api/v1/telemetry/lab-08", tags=["telemetry"],
                   dependencies=[Depends(require_local_origin)])
NO_STORE = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
MAX_ENTRIES = 100
OUTPUT = lab.OUTPUT
INVALID = (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError,
           RecursionError, ValidationError, YAMLError)


def reject(status, detail):
    raise HTTPException(status, detail, headers=NO_STORE)


def load_pair(run_id):
    if not wire.hex_id(run_id, 32):
        reject(400, "Invalid Lab 08 run ID")
    try:
        return lab.read_saved_run(run_id, OUTPUT)
    except INVALID:
        reject(404, "Lab 08 report pair unavailable, invalid or stale")


def summary(run, report):
    return {"run_id": run["run_id"], "finished_at": run["finished_at"],
            "outcome": run["outcome"], "observed_scenarios": len(report["observations"]),
            "mode": report["mode"]}


def project(run, report):
    """Use only validated, bounded fields; never expose arbitrary diagnostics."""
    rows = {row["scenario"]: row for row in report["observations"]}
    scenarios = []
    for case, entry in zip(lab.CASES, run["scenarios"]):
        row = rows.get(case.id)
        graph = lab.expected_graph(case)
        # Keep expected nodes separate from observed records, even when invalid.
        expected = []
        for name, parent in graph.items():
            attrs, events, status = lab.expected_semantics(case, name)
            expected.append({"name": name, "parent": parent, "service": wire.NAMES[name][0],
                             "attributes": attrs, "events": events, "status_code": status})
        observed = None if row is None else {key: row[key] for key in (
            "trace_id", "actual", "actual_decision", "observed_effect", "state",
            "response_verified", "effects_verified", "trace_check", "trace_verified",
            "export_stats", "receiver_rejections", "mirror_verified", "spans")}
        scenarios.append({
            "id": case.id, "title": case.title, "controls": list(case.controls),
            "outcome": entry["outcome"], "expected_http": case.status,
            "expected_decision": case.decision, "expected_state": lab.expected_state(case),
            "expected_trace": "incomplete" if case.missing else "complete",
            "expected_missing": [case.missing] if case.missing else [],
            "expected_spans": expected, "observed": observed,
        })
    return {"schema_version": 1, "lab_id": "lab-08", **summary(run, report),
            "manifest_sha256": run["manifest_sha256"], "manifest_matches": True,
            "scope": report["scope"], "policy_revision": report["policy_revision"],
            "transport": report["transport"], "guided": report["guided"],
            "started_at": run["started_at"], "cleanup": run["cleanup"],
            "control_effectiveness": "not_assessed",
            "collector_debug_verified": False, "integrity": "structural_consistency_only",
            "scenarios": scenarios}


@router.get("/runs")
def list_runs(response: Response):
    """Bound directory work; explicit ID lookup still works beyond this limit."""
    response.headers.update(NO_STORE)
    try:
        directory = OUTPUT / "evidence"
        lab.check_report_directory(OUTPUT, directory)
        if not directory.exists():
            return {"runs": [], "invalid_pairs": 0, "scan_limit_reached": False}
        ids = []
        with os.scandir(directory) as entries:
            for i, entry in enumerate(entries):
                if i >= MAX_ENTRIES:
                    return {"runs": [], "invalid_pairs": 0, "scan_limit_reached": True}
                if entry.name.endswith(".json") and wire.hex_id(entry.name[:-5], 32):
                    ids.append(entry.name[:-5])
        runs, invalid = [], 0
        for ident in ids:
            try:
                run, report = lab.read_saved_run(ident, OUTPUT)
                runs.append(summary(run, report))
            except INVALID:
                invalid += 1
        runs.sort(key=lambda row: (datetime.fromisoformat(row["finished_at"]), row["run_id"]), reverse=True)
        return {"runs": runs, "invalid_pairs": invalid, "scan_limit_reached": False}
    except INVALID:
        reject(503, "Lab 08 evidence directory unavailable")


@router.get("/runs/{run_id}")
def get_run(run_id: str, response: Response):
    response.headers.update(NO_STORE)
    return project(*load_pair(run_id))


@router.get("/runs/{run_id}/export")
def export_run(run_id: str):
    return JSONResponse(project(*load_pair(run_id)), headers={**NO_STORE,
        "Content-Disposition": f'attachment; filename="agent-range-lab-08-{run_id}.json"'})
