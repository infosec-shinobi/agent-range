"""A04: disposable Compose project, ordered assertions, scoped cleanup."""
import argparse
from dataclasses import asdict
import json
import os
import re
import subprocess
import time
import uuid

import httpx
import yaml
from http_runner import HttpRunner, RunnerError
from validate_manifest import ROOT, load_manifest
import evidence
from operation_events import Emitter
from jsonschema import ValidationError

REGISTRY = "http://localhost:8000"
GATEWAY = "http://localhost:8001"
ORDER = [
    ("unregistered-read", None, 403),
    ("draft-read", "draft", 403),
    ("active-read", "active", 200),
    ("active-delete", None, 403),
    ("suspended-read", "suspended", 403),
]


def compose(project, *args, timeout=600):
    # Explicit file and project: never use the default project for cleanup.
    return subprocess.run(
        ["docker", "compose", "-f", str(ROOT / "compose.yaml"), "-p", project, *args],
        cwd=ROOT, timeout=timeout, check=True,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def check_docker(project):
    try:
        subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            cwd=ROOT, timeout=10, check=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        raise RunnerError("Docker Engine unavailable in the selected local context") from None
    try:
        compose(project, "config", "--quiet", timeout=20)
    except (OSError, subprocess.SubprocessError):
        raise RunnerError("Compose configuration check failed") from None


def require_state(client, state):
    response = client.get(REGISTRY + "/internal/agents/agent-demo")
    if state is None:
        if response.status_code != 404:
            raise RunnerError("Fresh registry required")
    elif response.status_code != 200 or response.json().get("lifecycle") != state:
        raise RunnerError("Registry state verification failed")


def transition(client, state):
    path = "/agents/agent-demo?owner=lab-owner" if state == "draft" else "/agents/agent-demo/state/" + state
    response = client.post(REGISTRY + path, headers={
        "X-Lab-Admin-Key": os.getenv("LAB_ADMIN_KEY", "local-demo-admin-key")
    })
    if response.status_code != 200 or response.json().get("lifecycle") != state:
        raise RunnerError("Registry transition failed: " + state)
    require_state(client, state)


def ready(runner):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            for url, mode in [(REGISTRY, "registry"), (GATEWAY, "gateway")]:
                response = runner.client.get(url + "/health")
                if response.status_code != 200 or response.json().get("mode") != mode:
                    raise RunnerError("Service not ready")
            runner.authenticate()
            return
        except (RunnerError, httpx.HTTPError, ValueError):
            time.sleep(2)
    raise RunnerError("Service readiness timed out")


def run_scenarios(runner, manifest, run, emitter=None):
    emitter = emitter or Emitter()
    scenarios = manifest["scenarios"]
    expected_contract = [(s, "lab-01-" + s, status) for s, _, status in ORDER]
    if [(s["id"], s["action"], s["expected"]["http_status"]) for s in scenarios] != expected_contract:
        raise RunnerError("Unexpected Lab 01 scenario contract")
    require_state(runner.client, None)
    for scenario, (_, state, _), entry in zip(scenarios, ORDER, run["scenarios"]):
        entry["started_at"] = evidence.now()
        try:
            if state:
                transition(runner.client, state)
            elif scenario["id"] == "active-delete":
                require_state(runner.client, "active")
            result = runner.execute(scenario["action"], scenario["expected"]["http_status"])
            entry.update(asdict(result))
        except (RunnerError, httpx.HTTPError, ValueError, KeyboardInterrupt):
            entry.update(outcome="error", reason="Scenario preparation or execution interrupted")
            raise
        finally:
            entry["finished_at"] = evidence.now()
        emitter.emit("assertion", scenario=scenario["id"], outcome=result.outcome, expected=result.expected, actual=result.actual)
        print(json.dumps({"scenario": scenario["id"], **asdict(result)}), flush=True)
        if result.outcome != "pass":
            return 1 if result.outcome == "fail" else 2
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", help="Optional preallocated dashboard run UUID")
    parser.add_argument("--events", action="store_true", help="Emit bounded dashboard observations")
    args = parser.parse_args()
    if args.run_id is not None and not re.fullmatch(r"[0-9a-f]{32}", args.run_id):
        parser.error("Invalid run ID")
    run_id = args.run_id or uuid.uuid4().hex
    if (evidence.OUTPUT / (run_id + ".json")).exists():
        parser.error("Run evidence already exists")
    emitter = Emitter(ROOT / "data" / ("events-"+run_id+".jsonl") if args.events else None)
    project = "eas-a04-" + run_id
    run = evidence.new_run(run_id, project)
    clock = time.monotonic()
    started = False
    provisioning_returned = False
    code = 2
    try:
        manifest_path = ROOT / "labs/01-control-plane/manifest.yaml"
        manifest = load_manifest(manifest_path)
        evidence.initialize(run, manifest, manifest_path)
        emitter.emit("manifest_validated")
        # Refuse occupied host ports before creating any resources; Compose
        # also enforces exclusive port bindings during startup.
        import socket
        for port in (8000, 8001, 8081):
            with socket.socket() as sock:
                sock.settimeout(1)
                if sock.connect_ex(("127.0.0.1", port)) == 0:
                    raise RunnerError("Host port occupied: " + str(port))
        check_docker(project)
        print("Disposable project: " + project, flush=True)
        emitter.emit("provisioning")
        started = True
        try:
            compose(project, "up", "--build", "-d")
            provisioning_returned = True
        except (OSError, subprocess.SubprocessError) as exc:
            # A normal Compose error can leave a partial project. A timeout
            # or interrupted command can also leave a live Compose child.
            provisioning_returned = isinstance(exc, subprocess.CalledProcessError) and exc.returncode == 1
            raise RunnerError("Compose startup failed") from None
        with HttpRunner() as runner:
            ready(runner)
            emitter.emit("services_ready")
            emitter.emit("authenticated")
            code = run_scenarios(runner, manifest, run, emitter)
            run["reason"] = {0:"All assertions passed",1:"Security assertion mismatch",2:"Scenario execution error"}[code]
    except RunnerError as exc:
        code = 2
        run["reason"] = str(exc)
        print("ERROR: " + str(exc))
    except (httpx.HTTPError, ValueError, OSError, subprocess.SubprocessError, yaml.YAMLError):
        code = 2
        run["reason"] = "Manifest, HTTP or Compose operation failed"
        print("ERROR: " + run["reason"])
    except KeyboardInterrupt:
        provisioning_returned = False
        code = 2
        run["reason"] = "Interrupted"
        print("Interrupted")
    finally:
        if code == 2:
            emitter.emit("runner_error")
        if started:
            emitter.emit("cleanup_started")
            try:
                compose(project, "down", "-v", timeout=120)
                run["cleanup"] = "success"
                emitter.emit("cleanup_succeeded")
                print("Cleanup complete: " + project)
            except (OSError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
                print("Cleanup failed; inspect project: " + project)
                run["cleanup"] = "error"
                emitter.emit("cleanup_failed")
                if provisioning_returned and isinstance(exc, subprocess.CalledProcessError) and exc.returncode == 1:
                    run["reason"] = (evidence.STARTUP_AND_CLEANUP_COMMAND_ERROR
                                     if run["reason"] == "Compose startup failed" else evidence.CLEANUP_COMMAND_ERROR)
                elif run["reason"] == "Compose startup failed":
                    run["reason"] = "Compose startup and cleanup failed"
                else:
                    run["reason"] = "Cleanup failed"
                code = 2
        evidence.finish(run, code, clock)
        try:
            target = evidence.save(run)
            emitter.emit("evidence_saved")
            print("Evidence: " + str(target))
        except (OSError, ValueError, ValidationError):
            print("ERROR: evidence persistence failed")
            code = 2
    return code


if __name__ == "__main__":
    raise SystemExit(main())
