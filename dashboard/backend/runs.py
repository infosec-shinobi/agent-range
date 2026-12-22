"""Trusted local runner adapter; no arbitrary command or output API."""
from contextlib import contextmanager
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import threading
import time
from fastapi.responses import StreamingResponse
from dashboard.backend.events import Journal
from dashboard.backend.local_requests import ORIGINS, is_local_json_action
from dashboard.backend.results import linked, safe_reason, ResultView
from dashboard.backend.run_adapters import ADAPTERS
import uuid
from datetime import datetime, timezone
from typing import Annotated, Literal
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, StringConstraints
from jsonschema import ValidationError
from yaml import YAMLError
from tools.validate_manifest import ROOT
from tools import evidence

router = APIRouter(prefix="/api/v1/runs", tags=["runs"])

def now():
    return datetime.now(timezone.utc).isoformat()

class Start(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lab_id: str

class RunIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{32}$")]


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
    cancel_requested: bool = False

class Snapshot(BaseModel):
    supported_labs: list[str]
    blocked: bool
    latest: Run | None
    lock_recovery_run_id: str | None = None


@dataclass(frozen=True)
class DockerEngine:
    context: str
    server_id: str


@dataclass(frozen=True)
class RunnerExit:
    code: int
    engine: DockerEngine | None


class Busy(Exception):
    pass

class RunnerNotStarted(Exception):
    pass


class CancellationBlocked(Exception):
    pass


def docker_query(env, *args, timeout=5):
    return subprocess.run(["docker", *args], cwd=ROOT, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=timeout, check=True).stdout.strip()


def local_environment(timeout=10):
    # Host administrator owns Docker configuration. Pin the inspected local context.
    env = os.environ.copy()
    if env.get("DOCKER_HOST"):
        raise ValueError("Explicit Docker host is not supported")
    context = docker_query(env, "context", "show", timeout=timeout)
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", context):
        raise ValueError("Invalid Docker context")
    endpoint = subprocess.run(["docker","context","inspect",context,"--format","{{.Endpoints.docker.Host}}"],
        cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, timeout=10, check=True).stdout.strip()
    if not endpoint.startswith(("unix:///", "npipe:////./pipe/")):
        raise ValueError("Only local Docker sockets are supported")
    env["DOCKER_CONTEXT"] = context
    return env

def docker_engine(env):
    server_id = docker_query(env, "info", "--format", "{{.ID}}")
    if not re.fullmatch(r"[A-Za-z0-9:-]{8,128}", server_id):
        raise ValueError("Docker Engine identity unavailable")
    return DockerEngine(env["DOCKER_CONTEXT"], server_id)


class RecoveryBlocked(Exception):
    pass


class Manager:
    def __init__(self, directory=ROOT / "data", launch=None):
        self.directory = Path(directory)
        self.marker = self.directory / "dashboard-run.lock"
        self.guard = threading.Lock()
        self.recovery_guard = threading.Lock()
        self.recovery_engine = None
        self.latest = None
        self.journal = None
        self.cancel_event = threading.Event()
        self.owned_marker = None
        self.stream_slots = threading.BoundedSemaphore(8)
        self.launch = launch or self.execute

    def snapshot(self):
        with self.guard:
            return self._snapshot()

    def _snapshot(self):
        marker_exists = self.marker.exists()
        blocked = marker_exists or bool(self.latest and (self.latest.status == "running" or self.latest.recovery_required))
        recovery_id = self.latest.run_id if marker_exists and self.recovery_engine and self.latest else None
        return Snapshot(supported_labs=list(ADAPTERS), blocked=blocked, latest=self.latest,
                        lock_recovery_run_id=recovery_id)

    def _claim_marker(self, payload):
        self.directory.mkdir(parents=True, exist_ok=True)
        try:
            with self.marker.open("x", encoding="utf-8") as marker:
                json.dump(payload, marker)
                marker.flush()
                os.fsync(marker.fileno())
            return self._marker_identity(self.marker.lstat())
        except FileExistsError:
            raise Busy from None

    @staticmethod
    def _marker_identity(info):
        return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)

    def _release_owned_marker(self):
        if (linked(self.directory) or linked(self.marker) or
                self._marker_identity(self.marker.lstat()) != self.owned_marker):
            raise OSError("Execution marker changed")
        self.marker.unlink()
        self.owned_marker = None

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
            if linked(self.directory):
                raise OSError("Linked run state directory")
            if self.latest and (self.latest.status == "running" or self.latest.recovery_required):
                raise Busy
            run_id = uuid.uuid4().hex
            adapter = ADAPTERS[lab_id]
            run = Run(run_id=run_id, lab_id=lab_id, project=adapter.project_prefix+run_id,
                      status="running", started_at=now(), reason="Runner accepted")
            self.owned_marker = self._claim_marker({"run_id": run_id, "project": run.project})
            self.latest = run
            self.cancel_event = threading.Event()
            self.recovery_engine = None
            self.journal = Journal(run_id, scenarios=adapter.scenarios)
            self.journal.append('accepted')
            try:
                threading.Thread(target=self.worker, args=(run,), daemon=False).start()
            except RuntimeError:
                self.latest = run.model_copy(update={"status":"error","finished_at":now(),
                    "reason":"Worker could not start","recovery_required":True})
                self.journal.finish("error", True)
            return run

    def request_cancel(self, run_id):
        with self.guard:
            latest = self.latest
            if (latest is None or latest.run_id != run_id or latest.status != "running" or
                    ADAPTERS[latest.lab_id].requires_docker):
                raise CancellationBlocked("Only the current running native lab can be cancelled.")
            # Idempotent request, not a claim that the child stopped. Only
            # the worker owns the child and performs signal delivery.
            self.cancel_event.set()
            self.latest = latest.model_copy(update={"cancel_requested": True})
            return self._snapshot()

    def execute(self, run):
        adapter = ADAPTERS[run.lab_id]
        env = os.environ.copy()
        engine = None
        if adapter.requires_docker:
            try:
                env = local_environment()
            except (OSError, ValueError, subprocess.SubprocessError):
                raise RunnerNotStarted("Local Docker context unavailable or unsupported") from None
            try:
                engine = docker_engine(env)
            except (OSError, ValueError, subprocess.SubprocessError):
                # The runner handles preflight failures and writes its normal report.
                pass
        else:
            try:
                adapter.check_output(self.directory, run.run_id)
            except (OSError, ValueError):
                raise RunnerNotStarted("Native output directory unavailable or unsafe") from None
        cancel = self.cancel_event
        if not adapter.requires_docker and cancel.is_set():
            raise RunnerNotStarted("Native cancellation requested before runner launch")
        path = self.directory / ("events-"+run.run_id+".jsonl")
        with path.open("xb"):
            pass
        try:
            with subprocess.Popen([sys.executable, "-E", "-s", *adapter.command(run.run_id, self.directory)],
                cwd=ROOT, env=env, stdin=subprocess.DEVNULL if adapter.requires_docker else subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL) as child:
                deadline = time.monotonic()+adapter.timeout
                delivered = False
                try:
                    while True:
                        self.journal.ingest(path)
                        code = child.poll()
                        if code is not None:
                            self.journal.ingest(path)
                            return RunnerExit(code, engine)
                        if time.monotonic() >= deadline:
                            raise subprocess.TimeoutExpired("trusted runner", adapter.timeout)
                        if not adapter.requires_docker and not delivered:
                            if cancel.is_set():
                                # Exactly one fixed byte, no user-supplied input
                                # or process ID. The original deadline still applies.
                                try:
                                    os.write(child.stdin.fileno(), b"C")
                                except (OSError, ValueError):
                                    pass  # exit/report decides the actual outcome
                                delivered = True
                            else:
                                cancel.wait(.25)
                                continue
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
        adapter = ADAPTERS[run.lab_id]
        code = None
        recovery_engine = None
        updates = {"status":"error","reason":"Execution or evidence verification failed",
                   "recovery_required":True}
        try:
            result = self.launch(run)
            code = result.code if isinstance(result, RunnerExit) else result
            if adapter.requires_docker:
                report = adapter.read(self.directory, run.run_id)
            else:
                from dashboard.backend.multi_lab_history import verify_native_completion
                report = verify_native_completion(self, adapter, run, code)
            if report["exit_code"] != code:
                raise ValueError("Evidence mismatch")
            updates["evidence_path"] = adapter.evidence_path(run.run_id)
            if report["cleanup"] not in ("success","not_required"):
                updates["reason"] = "Cleanup not confirmed. " + safe_reason(report["reason"])
                if adapter.requires_docker and isinstance(result, RunnerExit) and report["reason"] in evidence.COMPLETED_CLEANUP_ERRORS:
                    recovery_engine = result.engine
                return
            updates.update(status=report["outcome"], reason=safe_reason(report["reason"]),
                           recovery_required=False)
        except RunnerNotStarted as exc:
            updates.update(reason=str(exc), recovery_required=False)
        except subprocess.TimeoutExpired:
            updates["reason"] = ("Runner deadline exceeded; inspect disposable project" if adapter.requires_docker
                                 else "Runner deadline exceeded; confirm native process stopped before recovery")
        except (OSError, ValueError, ValidationError, YAMLError, subprocess.SubprocessError, KeyError, TypeError, RecursionError):
            pass
        finally:
            finished_at = now()
            try:
                if adapter.requires_docker and not updates["recovery_required"] and updates.get("evidence_path"):
                    from dashboard.backend.retention import after_completed_run
                    completed = run.model_copy(update={**updates, "exit_code": code, "finished_at": finished_at})
                    after_completed_run(self.directory, completed)
            finally:
                with self.guard:
                    if not updates["recovery_required"]:
                        try:
                            self._release_owned_marker()
                        except OSError:
                            updates.update(status="error", reason="Run lock could not be released", recovery_required=True)
                    self.latest = run.model_copy(update={**updates, "exit_code": code, "finished_at": finished_at,
                        "cancel_requested": self.cancel_event.is_set()})
                    self.recovery_engine = recovery_engine
                    self.journal.finish(self.latest.status, self.latest.recovery_required)

    def _recovery_marker(self, run_id):
        latest = self.latest
        if (not self.recovery_engine or not latest or latest.run_id != run_id or
                latest.status != "error" or not latest.recovery_required):
            raise RecoveryBlocked("This lock requires manual recovery.")
        try:
            if linked(self.directory) or linked(self.marker):
                raise ValueError("Linked run marker")
            marker = self.marker.stat()
            if not stat.S_ISREG(marker.st_mode):
                raise ValueError("Invalid run marker")
            with self.marker.open("rb") as file:
                raw = file.read(513)
            if len(raw) > 512 or json.loads(raw) != {"run_id": run_id, "project": latest.project}:
                raise ValueError("Run marker mismatch")
        except (OSError, ValueError, RecursionError):
            raise RecoveryBlocked("The lock changed. Refresh Autopilot before trying again.") from None
        return (marker.st_dev, marker.st_ino, marker.st_size, marker.st_mtime_ns, marker.st_ctime_ns)

    def clear_execution_lock(self, run_id):
        if not self.recovery_guard.acquire(blocking=False):
            raise RecoveryBlocked("Docker recovery checks are already in progress.")
        try:
            with self.guard:
                marker = self._recovery_marker(run_id)
                engine = self.recovery_engine
                project = self.latest.project
            label = "label=com.docker.compose.project=" + project
            try:
                env = local_environment(timeout=5)
                if docker_engine(env) != engine:
                    raise RecoveryBlocked("Switch to the local Docker Engine that ran this lab, then retry.")
                for args in (("ps", "--all"), ("network", "ls"), ("volume", "ls")):
                    if docker_query(env, *args, "--quiet", "--filter", label):
                        raise RecoveryBlocked("This project's Docker resources still exist. Follow the recovery instructions, then retry.")
                if docker_engine(env) != engine:
                    raise RecoveryBlocked("Docker Engine changed during verification. Retry the recovery check.")
            except (OSError, ValueError, subprocess.SubprocessError):
                raise RecoveryBlocked("Docker verification failed. Start Docker and check the local context, then retry.") from None
            with self.guard:
                if self._recovery_marker(run_id) != marker:
                    raise RecoveryBlocked("The lock changed. Refresh Autopilot before trying again.")
                self.marker.unlink()
                self.recovery_engine = None
                self.latest = self.latest.model_copy(update={
                    "recovery_required": False,
                    "reason": self.latest.reason.removeprefix("Cleanup not confirmed. "),
                })
                return self._snapshot()
        finally:
            self.recovery_guard.release()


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


@router.post("/cancel", response_model=Snapshot, status_code=202)
def cancel_run(body: RunIdentity, request: Request, response: Response):
    headers = {"Cache-Control": "no-store"}
    if not is_local_json_action(request, "cancel-run"):
        raise HTTPException(403, "Cancellation request rejected", headers=headers)
    response.headers.update(headers)
    try:
        return manager.request_cancel(body.run_id)
    except CancellationBlocked as exc:
        raise HTTPException(409, str(exc), headers=headers) from None


@router.post("/recovery", response_model=Snapshot)
def clear_execution_lock(body: RunIdentity, request: Request, response: Response):
    headers = {"Cache-Control": "no-store"}
    if not is_local_json_action(request, "clear-execution-lock"):
        raise HTTPException(403, "Recovery request rejected", headers=headers)
    response.headers.update(headers)
    try:
        return manager.clear_execution_lock(body.run_id)
    except RecoveryBlocked as exc:
        raise HTTPException(409, str(exc), headers=headers) from None
    except OSError:
        raise HTTPException(503, "The execution lock could not be removed. Review its file permissions.", headers=headers) from None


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


def read_run_evidence(current_manager: Manager, run_id: str, *, archive_only=False) -> ResultView:
    latest = current_manager.snapshot().latest
    # A legacy archive caller explicitly requests Lab 01, even if a native
    # latest run happens to share its ID. Unscoped Autopilot keeps latest-run
    # semantics; historical callers must select the archive or composite route.
    if archive_only and latest and latest.lab_id != "lab-01":
        latest = None
    if latest and latest.run_id == run_id:
        if latest.status == "running":
            raise HTTPException(409, "Run still executing")
        if not latest.evidence_path:
            raise HTTPException(404, "Validated evidence unavailable")
        if not ADAPTERS[latest.lab_id].requires_docker:
            # Use the same bounded exact-pair validation as history, exports and
            # scenario facts. Pin the latest run so a concurrent lab switch
            # cannot turn this request into a historical (less restricted) read.
            from dashboard.backend.multi_lab_history import validated_pair
            detail, _ = validated_pair(latest.lab_id, run_id, manager=current_manager,
                                       expected_current=latest)
            return detail.evidence
    try:
        # The run-ID-only fallback remains Lab 01; multi-lab history has its own exact route.
        adapter = ADAPTERS[latest.lab_id] if latest and latest.run_id == run_id else ADAPTERS["lab-01"]
        report = adapter.read(current_manager.directory, run_id)
        if latest and latest.run_id == run_id and report["exit_code"] != latest.exit_code:
            raise ValueError("Evidence exit code mismatch")
        return adapter.project(report)
    except FileNotFoundError:
        raise HTTPException(404, "Evidence not found") from None
    except (OSError, ValueError, ValidationError, YAMLError, KeyError, TypeError, RecursionError):
        raise HTTPException(422, "Evidence invalid or unavailable") from None
