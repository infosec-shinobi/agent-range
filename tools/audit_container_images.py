"""Opt-in Lab 01 local-image vulnerability audit; never build, start or pull images."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from tools.audit_dependencies import CONTROL_API_LOCK, audit_pins, canonical
from tools.runtime_policy import PYTHON_REQUIRED, supported_python
from tools.validate_workspace import ROOT, revision, write_report

SERVICES = ("registry", "gateway", "keycloak", "opa")
IMAGE_ID = r"sha256:[0-9a-f]{64}"
SEVERITIES = ("UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL")
SAFE = r"[A-Za-z0-9_.:+/@~-]{1,200}"


def safe(value):
    if not isinstance(value, str) or not re.fullmatch(SAFE, value):
        raise ValueError("Invalid scanner field")
    return value


def summarize(payload, image_id, expected_pins=None):
    """Reject empty or mismatched reports, preserve bounded advisory fields only."""
    if (not isinstance(payload, dict) or payload.get("SchemaVersion") != 2
            or payload.get("ArtifactType") != "container_image"):
        raise ValueError("Unsupported scan report")
    meta = payload.get("Metadata")
    results = payload.get("Results")
    if (not isinstance(meta, dict) or meta.get("ImageID") != image_id
            or not isinstance(results, list) or not results):
        raise ValueError("Missing or mismatched image results")
    os_meta = meta.get("OS") or {}
    if not isinstance(os_meta, dict):
        raise ValueError("Invalid OS metadata")
    eol = os_meta.get("EOSL", False)
    if type(eol) is not bool:
        raise ValueError("Invalid OS lifecycle metadata")
    family = safe(os_meta["Family"]) if os_meta.get("Family") else None
    version = safe(os_meta["Name"]) if os_meta.get("Name") else None
    counts = {"os-pkgs": 0, "lang-pkgs": 0}
    python_pins = {}
    findings = set()
    for row in results:
        if not isinstance(row, dict) or row.get("Class") not in counts:
            raise ValueError("Unexpected vulnerability result class")
        packages = row.get("Packages", [])
        vulns = row.get("Vulnerabilities", [])
        if packages is None:
            packages = []
        if vulns is None:
            vulns = []
        if not isinstance(packages, list) or not isinstance(vulns, list):
            raise ValueError("Incomplete package inventory")
        counts[row["Class"]] += len(packages)
        for package in packages:
            if not isinstance(package, dict):
                raise ValueError("Invalid package row")
            name = canonical(safe(package.get("Name")))
            package_version = safe(package.get("Version"))
            if row.get("Type") == "python-pkg":
                python_pins.setdefault(name, set()).add(package_version)
        for vuln in vulns:
            if not isinstance(vuln, dict) or vuln.get("Severity") not in SEVERITIES:
                raise ValueError("Invalid vulnerability row")
            findings.add((safe(vuln.get("VulnerabilityID")), safe(vuln.get("PkgName")),
                          safe(vuln.get("InstalledVersion")), vuln["Severity"]))
    if sum(counts.values()) == 0 or (family and not counts["os-pkgs"]):
        raise ValueError("No usable OS or application package inventory")
    # Control API images must contain the entire audited lock. Bootstrap
    # packages may be present; additional packages are still scanned.
    if expected_pins is not None and any(
            python_pins.get(name) != {version} for name, version in expected_pins.items()):
        raise ValueError("Control API package inventory differs from lock")
    return {"os_family": family, "os_version": version, "os_eol": eol,
            "package_counts": counts, "finding_count": len(findings),
            "findings": [{"id": i, "package": p, "version": v, "severity": s}
                         for i, p, v, s in sorted(findings)]}


def invoke(args, *, cwd, env, timeout):
    return subprocess.run(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          encoding="utf-8", errors="replace", timeout=timeout, check=False)


def scan(service, image_id, *, cwd, env, pins):
    row = {"service": service, "image_id": image_id, "status": "unavailable"}
    try:
        if not re.fullmatch(IMAGE_ID, image_id):
            raise ValueError("Image ID must be immutable")
        inspected = invoke(["docker", "image", "inspect", "--format", "{{.Id}}", image_id],
                           cwd=cwd, env=env, timeout=20)
        if inspected.returncode != 0 or inspected.stdout.strip() != image_id:
            row["reason"] = "local_image_unavailable"
            return row
        result = invoke([
            "trivy", "--config", str(cwd / "config.yaml"), "image",
            "--image-src", "docker", "--scanners", "vuln", "--pkg-types", "os,library",
            "--list-all-pkgs", "--severity", ",".join(SEVERITIES),
            "--ignorefile", str(cwd / "empty.ignore"), "--ignore-unfixed=false",
            "--cache-dir", str(cwd / "cache"), "--timeout", "5m",
            "--format", "json", "--exit-code", "0", "--no-progress", image_id,
        ], cwd=cwd, env=env, timeout=330)
        if result.returncode:
            row["reason"] = "scanner_nonzero"
            return row
        summary = summarize(json.loads(result.stdout), image_id,
                            pins if service in ("registry", "gateway") else None)
        row.update(summary)
        row["status"] = ("findings" if summary["finding_count"] else
                         "review_required" if summary["os_eol"] or not summary["os_family"]
                         else "pass")
    except subprocess.TimeoutExpired:
        row["reason"] = "timeout"
    except OSError:
        row["reason"] = "scanner_or_docker_unavailable"
    except (ValueError, TypeError):
        row["reason"] = "invalid_or_incomplete_inventory"
    return row


def validate(images):
    before = revision()
    pins = audit_pins(CONTROL_API_LOCK.read_text(encoding="utf-8"), markers=set())
    report = {"schema_version": 1, "scope": "lab01_local_image_vulnerability_audit",
              "revision": before, "started_at": datetime.now(timezone.utc).isoformat(),
              "checks": []}
    # Do not inherit scanner-side severity/ignore/config settings.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TRIVY_")}
    with TemporaryDirectory(prefix="agent-range-image-audit-") as directory:
        cwd = Path(directory)
        (cwd / "config.yaml").write_text("{}\n", encoding="utf-8")
        (cwd / "empty.ignore").write_text("", encoding="utf-8")
        try:
            result = invoke(["trivy", "--version"], cwd=cwd, env=env, timeout=15)
            match = re.search(r"(?m)^Version: ([0-9]+\.[0-9]+\.[0-9]+)\s*$", result.stdout)
            report["scanner_version"] = match[1] if result.returncode == 0 and match else None
        except (OSError, subprocess.TimeoutExpired):
            report["scanner_version"] = None
        for service in SERVICES:
            row = scan(service, images[service], cwd=cwd, env=env, pins=pins)
            report["checks"].append(row)
            print(f"{service}: {row['status']}", flush=True)
    after = revision()
    report["revision_at_end"] = after
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["passed"] = bool(report["scanner_version"] and before == after
                            and before["commit"] and before["dirty"] is False
                            and all(row["status"] == "pass" for row in report["checks"]))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for service in SERVICES:
        parser.add_argument("--" + service, required=True, help="Exact local sha256 image ID")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if not supported_python(sys.version_info):
        parser.error(PYTHON_REQUIRED)
    images = {service: getattr(args, service) for service in SERVICES}
    if any(not re.fullmatch(IMAGE_ID, value) for value in images.values()):
        parser.error("All image IDs must be full lowercase sha256 IDs, not tags")
    path = args.report or ROOT / "data/validation" / f"image-audit-{uuid4().hex}.json"
    if path.exists() or path.is_symlink():
        parser.error("Report path already exists")
    try:
        report = validate(images)
        write_report(path, report)
    except (OSError, ValueError):
        parser.exit(1, "Image audit unavailable; no acceptance.\n")
    print(f"Image audit: {'PASS' if report['passed'] else 'NOT PASS'}; report: {path}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
