"""Trusted local runner adapter; no arbitrary command or output API."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
from fastapi.responses import StreamingResponse
from dashboard.backend.events import Journal
from dashboard.backend.local_requests import ORIGINS, is_local_json_action
from dashboard.backend.results import linked, load_report, project_report, safe_reason, ResultView
import uuid
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict
from jsonschema import ValidationError
from tools.validate_manifest import ROOT
from tools import evidence

ADAPTERS = {"lab-01": ROOT / "tools/run_lab01.py"}
TIMEOUT = 1000
router = APIRouter(prefix="/api/v1/runs", tags=["runs"])

def now():
    return datetime.now(timezone.utc).isoformat()

class Start(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lab_id: str

class Run(BaseModel):
    run_id: str
    lab_id: str
    project: str
    status: Literal["running", "pass", "fail", "error"]
    started_at: str
    finished_at: str | None = None
    exit_code: int | None = None
    evidence_path: str | None = None
    reason: str
    recovery_required: bool = False

class Snapshot(BaseModel):
    supported_labs: list[str]
    blocked: bool
    latest: Run | None

class Busy(Exception):
    pass

class RunnerNotStarted(Exception):
    pass


def local_environment():
    # Host administrator owns Docker configuration. Pin the inspected local context.
    env = os.environ.copy()
    if env.get("DOCKER_HOST"):
        raise ValueError("Explicit Docker host is not supported")
    context = subprocess.run(["docker","context","show"], cwd=ROOT, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=10, check=True).stdout.strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", context):
        raise ValueError("Invalid Docker context")
    endpoint = subprocess.run(["docker","context","inspect",context,"--format","{{.Endpoints.docker.Host}}"],
        cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, timeout=10, check=True).stdout.strip()
    if not endpoint.startswith(("unix:///", "npipe:////./pipe/")):
        raise ValueError("Only local Docker sockets are supported")
    env["DOCKER_CONTEXT"] = context
    return env

class Manager:
    def __init__(self, directory=ROOT / "data", launch=None):
        self.directory = Path(directory)
        self.marker = self.directory / "dashboard-run.lock"
        self.guard = threading.Lock()
        self.latest = None
        self.journal = None
        self.stream_slots = threading.BoundedSemaphore(8)
        self.launch = launch or self.execute

    def snapshot(self):
        with self.guard:
            return Snapshot(supported_labs=list(ADAPTERS), blocked=self.marker.exists(),
                            latest=self.latest)

    def _claim_marker(self, payload):
        self.directory.mkdir(parents=True, exist_ok=True)
        try:
            with self.marker.open("x", encoding="utf-8") as marker:
                json.dump(payload, marker)
                marker.flush()
                os.fsync(marker.fileno())
        except FileExistsError:
            raise Busy from None

    @contextmanager
    def retention_guard(self):
        with self.guard:
            if linked(self.directory):
                raise ValueError("Linked run state directory")
            latest = self.latest
            if latest and (latest.status == "running" or latest.recovery_required):
                raise Busy
            self._claim_marker({"operation": "evidence-retention"})
        try:
            yield latest
        finally:
            self.marker.unlink()

    def start(self, lab_id):
        if lab_id not in ADAPTERS:
            raise KeyError(lab_id)
        with self.guard:
            run_id = uuid.uuid4().hex
            run = Run(run_id=run_id, lab_id=lab_id, project="eas-a04-"+run_id,
                      status="running", started_at=now(), reason="Runner accepted")
            self._claim_marker({"run_id": run_id, "project": run.project})
            self.latest = run
            self.journal = Journal(run_id)
            self.journal.append('accepted')
            try:
                threading.Thread(target=self.worker, args=(run,), daemon=False).start()
            except RuntimeError:
                self.latest = run.model_copy(update={"status":"error","finished_at":now(),
                    "reason":"Worker could not start","recovery_required":True})
                self.journal.finish("error", True)
            return run

    def execute(self, run):
        try:
            env = local_environment()
        except (OSError, ValueError, subprocess.SubprocessError):
            raise RunnerNotStarted("Local Docker context unavailable or unsupported") from None
        path = self.directory / ("events-"+run.run_id+".jsonl")
        with path.open("xb"):
            pass
        try:
            with subprocess.Popen([sys.executable, "-E", "-s", str(ADAPTERS[run.lab_id]), "--run-id", run.run_id, "--events"],
                cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL) as child:
                deadline = time.monotonic()+TIMEOUT
                try:
                    while True:
                        self.journal.ingest(path)
                        code = child.poll()
                        if code is not None:
                            self.journal.ingest(path)
                            return code
                        if time.monotonic() >= deadline:
                            raise subprocess.TimeoutExpired("trusted runner", TIMEOUT)
                        time.sleep(.25)
                finally:
                    if child.poll() is None:
                        child.kill()
                        child.wait()
        finally:
            try:
                path.unlink()
            except OSError:
                pass

    def worker(self, run):
        code = None
        updates = {"status":"error","reason":"Execution or evidence verification failed",
                   "recovery_required":True}
        try:
            code = self.launch(run)
            path = self.directory / "evidence" / (run.run_id+".json")
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 1000000:
                raise ValueError("Evidence missing or unsafe")
            report = json.loads(path.read_text(encoding="utf-8"))
            evidence.validate(report)
            if (report["run_id"],report["lab_id"],report["project"],report["exit_code"]) != (
                run.run_id,run.lab_id,run.project,code):
                raise ValueError("Evidence mismatch")
            updates["evidence_path"] = "data/evidence/"+run.run_id+".json"
            if report["cleanup"] not in ("success","not_required"):
                updates["reason"] = "Cleanup not confirmed. " + safe_reason(report["reason"])
                return
            updates.update(status=report["outcome"], reason=safe_reason(report["reason"]),
                           recovery_required=False)
        except RunnerNotStarted as exc:
            updates.update(reason=str(exc), recovery_required=False)
        except subprocess.TimeoutExpired:
            updates["reason"] = "Runner deadline exceeded; inspect disposable project"
        except (OSError, ValueError, ValidationError, subprocess.SubprocessError, KeyError, TypeError, RecursionError):
            pass
        finally:
            finished_at = now()
            try:
                if not updates["recovery_required"] and updates.get("evidence_path"):
                    from dashboard.backend.retention import after_completed_run
                    completed = run.model_copy(update={**updates, "exit_code": code, "finished_at": finished_at})
                    after_completed_run(self.directory, completed)
            finally:
                with self.guard:
                    if not updates["recovery_required"]:
                        try:
                            self.marker.unlink()
                        except OSError:
                            updates.update(status="error", reason="Run lock could not be released", recovery_required=True)
                    self.latest = run.model_copy(update={**updates, "exit_code": code, "finished_at": finished_at})
                    self.journal.finish(self.latest.status, self.latest.recovery_required)

manager = Manager()

@router.get("", response_model=Snapshot)
def list_runs(response: Response):
    response.headers["Cache-Control"]="no-store"
    return manager.snapshot()

@router.get("/{run_id}", response_model=Run)
def get_run(run_id: str, response: Response):
    response.headers["Cache-Control"]="no-store"
    run = manager.snapshot().latest
    if run is None or run.run_id != run_id:
        raise HTTPException(404,"Run not found")
    return run

@router.post("", response_model=Run, status_code=202)
def start_run(body: Start, request: Request, response: Response):
    if not is_local_json_action(request, "start-run"):
        raise HTTPException(403,"Execution request rejected")
    response.headers["Cache-Control"]="no-store"
    try:
        return manager.start(body.lab_id)
    except KeyError:
        raise HTTPException(404,"No trusted runner for lab") from None
    except Busy:
        raise HTTPException(409,"Run active or recovery required") from None
    except OSError:
        raise HTTPException(503,"Execution state unavailable") from None


@router.get("/{run_id}/events")
async def run_events(run_id: str, request: Request):
    with manager.guard:
        journal = manager.journal
        slots = manager.stream_slots
        if journal is None or journal.operation_id != run_id:
            raise HTTPException(404, "Run not found")
    origin = request.headers.get("origin")
    if origin is not None and origin not in ORIGINS:
        raise HTTPException(403, "Origin rejected")
    raw = request.headers.get("last-event-id", "0")
    if not re.fullmatch(r"[0-9]{1,4}", raw):
        raise HTTPException(400, "Invalid event cursor")
    cursor = int(raw)
    if cursor > journal.read(0)[2]:
        raise HTTPException(400, "Invalid event cursor")
    if not slots.acquire(blocking=False):
        raise HTTPException(429, "Too many event streams")
    async def body():
        try:
            async for frame in journal.stream(cursor, request):
                yield frame
        finally:
            slots.release()
    return StreamingResponse(body(), media_type="text/event-stream",
        headers={"Cache-Control":"no-store", "X-Accel-Buffering":"no"})


@router.get("/{run_id}/evidence", response_model=ResultView)
def run_evidence(run_id: str, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    origin = request.headers.get("origin")
    if origin is not None and origin not in ORIGINS:
        raise HTTPException(403, "Origin rejected")
    return read_run_evidence(manager, run_id)


def read_run_evidence(current_manager: Manager, run_id: str) -> ResultView:
    latest = current_manager.snapshot().latest
    if latest and latest.run_id == run_id:
        if latest.status == "running":
            raise HTTPException(409, "Run still executing")
        if not latest.evidence_path:
            raise HTTPException(404, "Validated evidence unavailable")
    try:
        report = load_report(current_manager.directory, run_id)
        if latest and latest.run_id == run_id and report["exit_code"] != latest.exit_code:
            raise ValueError("Evidence exit code mismatch")
        return project_report(report)
    except FileNotFoundError:
        raise HTTPException(404, "Evidence not found") from None
    except (OSError, ValueError, ValidationError, KeyError, TypeError, RecursionError):
        raise HTTPException(422, "Evidence invalid or unavailable") from None
