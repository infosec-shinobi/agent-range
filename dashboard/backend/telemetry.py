"""E05: read-only, Lab 08-only trace audit projection.

Shared native evidence-read gates; no execution, remote collector queries or raw-file download.
"""
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import JSONResponse

from dashboard.backend import runs, multi_lab_history as history
from dashboard.backend.evidence_history import require_local_origin
from tools import run_telemetry_lab as lab, telemetry_wire as wire

router = APIRouter(prefix="/api/v1/telemetry/lab-08", tags=["telemetry"],
                   dependencies=[Depends(require_local_origin)])
NO_STORE = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
MAX_ENTRIES = 200  # Both evidence and observation directories.
MAX_PAIRS = 100


def reject(status, detail):
    raise HTTPException(status, detail, headers=NO_STORE)


def load_pair(run_id):
    if not history.valid_id(run_id):
        reject(400, "Invalid Lab 08 run ID")
    detail, report = history.validated_pair("lab-08", run_id)
    return detail.evidence.model_dump(), report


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
    manager = runs.manager
    budget = history.Budget()
    try:
        adapter = history.ADAPTERS["lab-08"]
        paths = history.folders(manager.directory, adapter)
        state = history.manager_state(manager)
        ids = history.discover(paths, budget, entry_limit=MAX_ENTRIES, candidate_limit=MAX_PAIRS)
        rows, invalid, pending = [], 0, 0
        for ident in ids:
            try:
                detail, report = history.read_detail_pair(manager, adapter, ident, paths, state, budget)
                rows.append(summary(detail.evidence.model_dump(), report))
            except history.Pending:
                pending += 1
            except history.INVALID + (history.Missing,):
                invalid += 1
        if history.manager_state(manager) != state:
            raise ValueError("Run state changed during scan")
        rows.sort(key=lambda row: history.cursor_key(row["finished_at"], "lab-08", row["run_id"]), reverse=True)
        return {"runs": rows, "invalid_pairs": invalid, "pending_pairs": pending, "scan_limit_reached": False}
    except history.ArchiveLimit:
        return {"runs": [], "invalid_pairs": 0, "pending_pairs": 0, "scan_limit_reached": True}
    except history.INVALID:
        reject(503, "Lab 08 evidence unavailable")


@router.get("/runs/{run_id}")
def get_run(run_id: str, response: Response):
    response.headers.update(NO_STORE)
    return project(*load_pair(run_id))


@router.get("/runs/{run_id}/export")
def export_run(run_id: str):
    return JSONResponse(project(*load_pair(run_id)), headers={**NO_STORE,
        "Content-Disposition": f'attachment; filename="agent-range-lab-08-{run_id}.json"'})
