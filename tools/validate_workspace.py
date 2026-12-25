"""F04: repeatable, non-Docker workspace validation and a local JSON summary."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from html.parser import HTMLParser
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time
import unittest
from uuid import uuid4

from tools.runtime_policy import PYTHON_REQUIRED, supported_python

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "dashboard/frontend"
LOCK = ROOT / "dashboard/backend/requirements-lock.txt"
SUITES = {"tools": "tools", "backend": "dashboard/backend"}
DOCKER_FLAGS = ("EAS_RUN_INTEGRATION", "EAS_RUN_FREE_LAB_INTEGRATION",
                "EAS_RUN_OBSERVATION_INTEGRATION", "EAS_RUN_SPIRE_OBSERVATION_INTEGRATION",
                "EAS_RUN_OBSERVATION_ISOLATION_INTEGRATION")
MANUAL_CHECKS = ("powershell_or_bash_lab_walkthroughs", "interactive_browser",
                 "lab01_docker", "free_lab_docker", "spire_openbao_collector")
MARKER = "AGENT_RANGE_UNITTEST_COUNTS="
COUNT_KEYS = ("tests_run", "failures", "errors", "skipped",
              "expected_failures", "unexpected_successes")
GOOD = {"pass", "pass_with_skips"}


def offline_environment():
    env = os.environ.copy()
    for key in DOCKER_FLAGS:
        env.pop(key, None)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return env


def invoke(args, cwd=ROOT, *, timeout=600):
    """Fixed argv only; raw process output is for the local console, not JSON."""
    return subprocess.run(args, cwd=cwd, env=offline_environment(),
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, encoding="utf-8",
                          errors="replace", timeout=timeout, check=False)


def probe(args, pattern):
    try:
        result = invoke(args, timeout=15)
        value = result.stdout.strip()
        return value if result.returncode == 0 and re.fullmatch(pattern, value) else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def revision():
    head = probe(["git", "rev-parse", "HEAD"], r"[0-9a-f]{40,64}")
    try:
        state = invoke(["git", "status", "--porcelain", "--untracked-files=normal"], timeout=15)
        dirty = bool(state.stdout.strip()) if state.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        dirty = None
    return {"commit": head, "dirty": dirty}


def python_lock_issues(text, version, system, installed=metadata.version):
    """Verify the exact, deliberately simple pins in the project's host lock."""
    if not supported_python(version):
        return [PYTHON_REQUIRED]
    # Fail closed on any future marker syntax rather than ignoring a pin.
    markers = {'sys_platform == "win32"': system == "win32"}
    issues, seen = [], set()
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        match = re.fullmatch(r"([A-Za-z0-9_-]+)==([A-Za-z0-9_.+-]+)(?:; (.+))?", line)
        if not match:
            issues.append("Unsupported lock entry")
            continue
        name, pin, marker = match.groups()
        if marker is not None and marker not in markers:
            issues.append("Unsupported lock marker")
            continue
        if marker is not None and not markers[marker]:
            continue
        normalized = re.sub(r"[-_]+", "-", name).lower()
        if normalized in seen:
            issues.append("Duplicate active lock entry")
            continue
        seen.add(normalized)
        try:
            if installed(name) != pin:
                issues.append(f"{name}: version differs from lock")
        except metadata.PackageNotFoundError:
            issues.append(f"{name}: missing")
    return issues if seen else issues + ["Empty active lock"]


def check_lock():
    issues = python_lock_issues(LOCK.read_text(encoding="utf-8"), sys.version_info[:2], sys.platform)
    for issue in issues:
        print(issue)
    return int(bool(issues))


def python_suite(name):
    # Also protect a direct invocation of the private child entry point.
    for key in DOCKER_FLAGS:
        os.environ.pop(key, None)
    suite = unittest.defaultTestLoader.discover(SUITES[name], pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=2, durations=10).run(suite)
    counts = dict(tests_run=result.testsRun, failures=len(result.failures),
                  errors=len(result.errors), skipped=len(result.skipped),
                  expected_failures=len(result.expectedFailures),
                  unexpected_successes=len(result.unexpectedSuccesses))
    print(MARKER + json.dumps(counts), flush=True)
    return 0 if result.wasSuccessful() and result.testsRun else 1


def last_started_python_test(output):
    """Bounded diagnostic from unittest's verbose test prefix, not a result.

    TimeoutExpired.output can be bytes even in text mode. Never persist or
    replay the raw partial output, which could contain diagnostic data.
    """
    if isinstance(output, bytes):
        output = output.decode("utf-8", errors="replace")
    if not isinstance(output, str):
        return None
    pattern = (r"(?m)^(test_[A-Za-z0-9_]{1,100}) "
               r"\((test_[A-Za-z0-9_]{1,100}\.[A-Za-z][A-Za-z0-9_]{0,100}\.\1)\) \.\.\.")
    last = None
    for match in re.finditer(pattern, output):
        last = match.group(2)
    return last


def parse_python_counts(output):
    lines = [line[len(MARKER):] for line in output.splitlines() if line.startswith(MARKER)]
    if len(lines) != 1:
        raise ValueError("Missing or ambiguous unittest counts")
    result = json.loads(lines[0])
    if (not isinstance(result, dict) or set(result) != set(COUNT_KEYS)
            or any(type(n) is not int or n < 0 for n in result.values())
            or result["tests_run"] == 0
            or result["skipped"] + result["expected_failures"] > result["tests_run"]):
        raise ValueError("Invalid unittest counts")
    return result


def parse_node_counts(output):
    # node:test's TAP reporter emits a single root summary even for nested suites.
    matches = re.findall(r"(?m)^# tests (\d+)\r?\n# suites \d+\r?\n# pass (\d+)\r?\n"
                      r"# fail (\d+)\r?\n# cancelled (\d+)\r?\n# skipped (\d+)\r?\n# todo (\d+)\r?$", output)
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous TAP summary")
    keys = ("tests_run", "passed", "failures", "cancelled", "skipped", "todo")
    result = dict(zip(keys, map(int, matches[0])))
    if not result["tests_run"] or sum(result[k] for k in keys[1:]) != result["tests_run"]:
        raise ValueError("Invalid TAP counts")
    return result


class AssetLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "script" and values.get("type") == "module":
            self.paths.append(values.get("src"))
        elif tag == "link" and values.get("rel") == "stylesheet":
            self.paths.append(values.get("href"))


def check_package():
    """Exercise actual compiled assets through the in-process packaged ASGI app."""
    from fastapi.testclient import TestClient
    from dashboard.backend.main import app

    def require(condition, check):
        if not condition:
            raise ValueError(check)

    with TestClient(app) as client:
        index = client.get("/")
        require(index.status_code == 200, "Packaged index missing")
        require(index.headers.get("cache-control") == "no-store", "Index cache policy")
        require("frame-ancestors 'none'" in index.headers.get("content-security-policy", ""),
                "Index CSP")
        require(index.headers.get("x-content-type-options") == "nosniff", "Index nosniff")
        parser = AssetLinks()
        parser.feed(index.text)
        paths = parser.paths
        require(all(isinstance(p, str) and re.fullmatch(r"/assets/[A-Za-z0-9_.-]+\.(js|css)", p)
                    for p in paths), "Unexpected asset path")
        require(any(p.endswith(".js") for p in paths) and any(p.endswith(".css") for p in paths),
                "Missing JS or CSS asset")
        for path in paths:
            response = client.get(path)
            require(response.status_code == 200 and bool(response.content), "Asset unavailable")
        require(client.get("/api/v1/health").json() ==
                {"status": "ok", "service": "playground-api", "api_version": "v1"}, "Health")
        for path in ("/README.md", "/data/evidence/test.json", "/assets/%2e%2e/README.md"):
            require(client.get(path).status_code == 404, "Private path exposed")
        require(client.get("/api/v1/health", headers={"Host": "example.invalid"}).status_code == 400,
                "Untrusted host")
    print("Actual packaged index, JS/CSS, health, headers and negative paths passed.")
    return 0


def check_result(check_id, args, cwd=ROOT, parser=None):
    start = time.monotonic()
    print(f"\n=== {check_id} ===", flush=True)
    row = {"id": check_id, "status": "fail", "exit_code": None}
    try:
        result = invoke(args, cwd)
        row["exit_code"] = result.returncode
        print(result.stdout, end="" if result.stdout.endswith("\n") else "\n", flush=True)
        if parser:
            counts = parser(result.stdout)
            row["counts"] = counts
            unsuccessful = any(counts.get(key, 0) for key in
                               ("failures", "errors", "cancelled", "unexpected_successes"))
            skipped = any(counts.get(key, 0) for key in ("skipped", "todo", "expected_failures"))
            if not result.returncode and not unsuccessful:
                if "passed" not in counts:
                    counts["passed"] = counts["tests_run"] - counts["skipped"] - counts["expected_failures"]
                if counts["passed"] > 0:
                    row["status"] = "pass_with_skips" if skipped else "pass"
                else:
                    row["reason"] = "no_passing_tests"
        elif result.returncode == 0:
            row["status"] = "pass"
    except subprocess.TimeoutExpired as exc:
        row["reason"] = "timeout"
        if check_id in {f"python_{name}" for name in SUITES} and parser is parse_python_counts:
            last = last_started_python_test(exc.output)
            if last is not None:
                row["last_started_test"] = last
                print(f"Last observed unittest start (not a result or root cause): {last}", flush=True)
    except OSError:
        row["reason"] = "process_unavailable"
    except (ValueError, TypeError):
        row["reason"] = "invalid_test_summary"
    row["duration_seconds"] = round(time.monotonic() - start, 2)
    print(f"{check_id}: {row['status']}", flush=True)
    return row


def not_run(check_id, reason):
    return {"id": check_id, "status": "not_run", "reason": reason, "exit_code": None,
            "duration_seconds": 0}


def validate(shell):
    before = revision()
    node = probe(["node", "--version"], r"v\d+\.\d+\.\d+")
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    npm_version = probe([npm, "--version"], r"\d+\.\d+\.\d+") if npm else None
    report = {
        "schema_version": 1, "started_at": datetime.now(timezone.utc).isoformat(),
        "scope": "automated_non_docker_workspace",
        "platform": {"os": platform.system(), "release": platform.release(),
                     "machine": platform.machine(), "python": platform.python_version(),
                     "node": node, "npm": npm_version, "shell_declared": shell},
        "revision": before, "docker_opt_in": False,
        "manual_checks": [{"id": ident, "status": "not_run"} for ident in MANUAL_CHECKS],
        "checks": [],
    }
    rows = report["checks"]
    python = [sys.executable, "-m"]
    module = python + ["tools.validate_workspace"]
    rows.append(check_result("roadmap_snapshot", python + ["tools.update_roadmap_snapshot", "--check"]))
    rows.append(check_result("python_lock", module + ["--internal", "lock"]))
    rows.append(check_result("python_dependency_consistency", python + ["pip", "check"]))
    for name in SUITES:
        rows.append(check_result(f"python_{name}", module + ["--internal", name],
                                 parser=parse_python_counts))
    if node and int(node[1:].split(".")[0]) >= 22 and npm_version:
        rows.append(check_result("frontend_tests", [npm, "test"], FRONTEND, parse_node_counts))
        build = check_result("frontend_build", [npm, "run", "build"], FRONTEND)
        rows.append(build)
        rows.append(check_result("packaged_asgi_smoke", module + ["--internal", "package"])
                    if build["status"] == "pass" else not_run("packaged_asgi_smoke", "build_failed"))
    else:
        for ident in ("frontend_tests", "frontend_build", "packaged_asgi_smoke"):
            rows.append(not_run(ident, "node_22_or_newer_and_npm_required"))
    after = revision()
    report["revision_at_end"] = after
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["passed"] = all(row["status"] in GOOD for row in rows) and (
        before["commit"] is not None and before["dirty"] is not None and before == after)
    return report


def write_report(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=True)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shell", default="unspecified",
                        choices=("unspecified", "bash", "powershell-5.1", "powershell-7", "ci"),
                        help="Self-reported invoking shell (not independently detected)")
    parser.add_argument("--report", type=Path, help="New JSON file; defaults to data/validation/<unique>.json")
    parser.add_argument("--internal", choices=(*SUITES, "lock", "package"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not supported_python(sys.version_info):
        parser.error(PYTHON_REQUIRED)
    # Preserve console readability on legacy Windows encodings without altering JSON.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if args.internal in SUITES:
        return python_suite(args.internal)
    if args.internal == "lock":
        return check_lock()
    if args.internal == "package":
        return check_package()
    path = args.report or ROOT / "data" / "validation" / f"validation-{uuid4().hex}.json"
    # Refuse overwrite before running checks; exclusive creation also protects against races.
    if path.exists() or path.is_symlink():
        parser.error("Report path already exists; choose a new file")
    report = validate(args.shell)
    try:
        write_report(path, report)
    except OSError:
        parser.exit(1, "Could not create validation report; choose a new writable path.\n")
    print(f"\nAutomated checks: {'PASS' if report['passed'] else 'FAIL'}; report: {path}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
