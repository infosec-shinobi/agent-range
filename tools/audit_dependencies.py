"""F05: opt-in online advisory audit of the exact host, control API and frontend locks."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from importlib import metadata
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from tools.runtime_policy import PYTHON_REQUIRED, supported_python
from tools.validate_workspace import FRONTEND, LOCK, ROOT, offline_environment, probe, revision, write_report

NAME = r"[A-Za-z0-9_-]+"
VERSION = r"[A-Za-z0-9_.+-]+"
MARKERS = {'sys_platform == "win32"'}
CONTROL_API_LOCK = ROOT / "services/control-api/requirements-lock.txt"
SEVERITIES = ("info", "low", "moderate", "high", "critical")


def canonical(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def audit_pins(text, *, markers=MARKERS):
    """Include conditional pins too: advisory inventory, not an install lock."""
    pins = {}
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        match = re.fullmatch(rf"({NAME})==({VERSION})(?:; (.+))?", line)
        if not match or (match[3] is not None and match[3] not in markers):
            raise ValueError("Unsupported Python lock entry")
        name, version = canonical(match[1]), match[2]
        if name in pins:
            raise ValueError("Duplicate Python lock pin")
        pins[name] = version
    if not pins:
        raise ValueError("Empty Python lock")
    return pins


def python_summary(payload, pins):
    if not isinstance(payload, dict) or not isinstance(payload.get("dependencies"), list):
        raise ValueError("Invalid Python audit summary")
    observed, findings = {}, set()
    reported = 0
    for row in payload["dependencies"]:
        if (not isinstance(row, dict) or not isinstance(row.get("name"), str)
                or "skip_reason" in row or not isinstance(row.get("version"), str)
                or not isinstance(row.get("vulns"), list)):
            raise ValueError("Incomplete Python advisory result")
        name = canonical(row["name"])
        if name in observed or pins.get(name) != row["version"]:
            raise ValueError("Unexpected Python dependency")
        observed[name] = row["version"]
        for vulnerability in row["vulns"]:
            ident = vulnerability.get("id") if isinstance(vulnerability, dict) else None
            if not isinstance(ident, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", ident):
                raise ValueError("Invalid advisory ID")
            reported += 1
            findings.add((name, row["version"], ident))
    if observed != pins:
        raise ValueError("Missing Python dependency results")
    return {"audited_pins": len(pins), "reported_finding_count": reported,
            "finding_count": len(findings),
            "findings": [{"package": name, "version": version, "id": ident}
                         for name, version, ident in sorted(findings)]}


def npm_summary(payload):
    if not isinstance(payload, dict) or "error" in payload or payload.get("auditReportVersion") != 2:
        raise ValueError("Invalid npm audit summary")
    metadata = payload.get("metadata")
    counts = metadata.get("vulnerabilities") if isinstance(metadata, dict) else None
    deps = metadata.get("dependencies") if isinstance(metadata, dict) else None
    vulnerabilities = payload.get("vulnerabilities")
    if (not isinstance(deps, dict) or type(deps.get("total")) is not int or deps["total"] <= 0
            or not isinstance(counts, dict) or not isinstance(vulnerabilities, dict)
            or any(type(counts.get(key)) is not int or counts[key] < 0
                   for key in (*SEVERITIES, "total"))
            or counts["total"] != sum(counts[key] for key in SEVERITIES)
            or counts["total"] != len(vulnerabilities)):
        raise ValueError("Incomplete npm audit counts")
    findings = []
    actual = dict.fromkeys(SEVERITIES, 0)
    for name, row in vulnerabilities.items():
        if (not isinstance(name, str) or not re.fullmatch(r"(@[\w.-]+/)?[\w.-]+", name)
                or not isinstance(row, dict) or row.get("severity") not in SEVERITIES):
            raise ValueError("Invalid npm finding")
        severity = row["severity"]
        actual[severity] += 1
        findings.append({"package": name, "severity": severity})
    if any(actual[key] != counts[key] for key in SEVERITIES):
        raise ValueError("Mismatched npm severity counts")
    return {"reported_dependency_count": deps["total"], "finding_count": counts["total"],
            "severity_counts": {key: counts[key] for key in SEVERITIES}, "findings": findings}


def audit(check_id, args, parser, cwd=ROOT):
    row = {"id": check_id, "status": "unavailable", "exit_code": None}
    try:
        # The scanners print machine JSON on stdout and operational details
        # on stderr. Never concatenate stderr into the JSON response.
        result = subprocess.run(args, cwd=cwd, env=offline_environment(), stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8",
                                errors="replace", timeout=180, check=False)
        row["exit_code"] = result.returncode
        summary = parser(json.loads(result.stdout))
        row.update(summary)
        if summary["finding_count"]:
            row["status"] = "findings"
        elif result.returncode == 0:
            row["status"] = "pass"
        else:
            row["reason"] = "scanner_nonzero"
    except subprocess.TimeoutExpired:
        row["reason"] = "timeout"
    except OSError:
        row["reason"] = "scanner_unavailable"
    except (ValueError, TypeError):
        row["reason"] = "incomplete_or_invalid_scan"
    # Do not copy arbitrary scanner errors, descriptions, URLs or local paths.
    print(f"{check_id}: {row['status']}", flush=True)
    return row


def validate():
    npm = shutil.which("npm.cmd" if sys.platform == "win32" else "npm")
    try:
        version = metadata.version("pip-audit")
    except metadata.PackageNotFoundError:
        version = None
    before = revision()
    report = {"schema_version": 2, "scope": "online_dependency_advisory_audit",
              "started_at": datetime.now(timezone.utc).isoformat(), "revision": before,
              "auditors": {"pip_audit": version,
                           "npm": probe([npm, "--version"], r"\d+\.\d+\.\d+") if npm else None},
              "checks": []}
    for check_id, lock, markers in (
        ("python_lock_audit", LOCK, MARKERS),
        ("control_api_lock_audit", CONTROL_API_LOCK, set()),
    ):
        try:
            pins = audit_pins(lock.read_text(encoding="utf-8"), markers=markers)
            with TemporaryDirectory(prefix="agent-range-audit-") as tmp:
                path = Path(tmp) / "all-pins.txt"
                path.write_text("".join(f"{name}=={version}\n" for name, version in sorted(pins.items())),
                                encoding="utf-8")
                report["checks"].append(audit(
                    check_id, [sys.executable, "-m", "pip_audit", "--strict",
                               "--no-deps", "--disable-pip", "--progress-spinner", "off",
                               "--format", "json", "-r", str(path)],
                    lambda payload: python_summary(payload, pins)))
        except (OSError, ValueError):
            report["checks"].append({"id": check_id, "status": "unavailable",
                                     "exit_code": None, "reason": "invalid_or_unavailable_lock"})
    report["checks"].append(audit(
        "npm_lock_audit", [npm, "audit", "--package-lock-only", "--audit-level=low", "--json",
                           "--fetch-retries=0", "--fetch-timeout=30000"], npm_summary, FRONTEND)
        if npm else {"id": "npm_lock_audit", "status": "unavailable", "exit_code": None,
                     "reason": "scanner_unavailable"})
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    after = revision()
    report["revision_at_end"] = after
    report["passed"] = (all(row["status"] == "pass" for row in report["checks"]) and
                        before["commit"] is not None and before["dirty"] is not None and before == after)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path,
                        help="New summary file (default: ignored data/validation directory)")
    args = parser.parse_args()
    if not supported_python(sys.version_info):
        parser.error(PYTHON_REQUIRED)
    path = args.report or ROOT / "data/validation" / f"audit-{uuid4().hex}.json"
    if path.exists() or path.is_symlink():
        parser.error("Report path already exists; choose a new file")
    report = validate()
    try:
        write_report(path, report)
    except OSError:
        parser.exit(1, "Could not create audit report.\n")
    print(f"Dependency audit: {'PASS' if report['passed'] else 'NOT PASS'}; report: {path}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
