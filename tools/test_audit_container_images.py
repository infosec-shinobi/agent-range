"""F05.2d: fail-closed image audit contract; no Docker or network in regression."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import yaml

from tools import audit_container_images as audit

ID = "sha256:" + "a" * 64
REPORT = {
    "SchemaVersion": 2, "ArtifactType": "container_image",
    "Metadata": {"ImageID": ID, "OS": {"Family": "debian", "Name": "13"}},
    "Results": [
        {"Class": "os-pkgs", "Type": "debian", "Packages": [{"Name": "libc6", "Version": "1"}]},
        {"Class": "lang-pkgs", "Type": "python-pkg", "Packages": [{"Name": "Example", "Version": "2"}]},
    ],
}
PINS = {"example": "2"}


class ImageAuditTests(unittest.TestCase):
    def test_valid_inventory_and_no_raw_metadata(self):
        payload = deepcopy(REPORT)
        payload["Metadata"]["ImageConfig"] = {"secret": "not in output"}
        summary = audit.summarize(payload, ID, PINS)
        self.assertEqual(summary["package_counts"], {"os-pkgs": 1, "lang-pkgs": 1})
        self.assertEqual(summary["os_version"], "13")
        self.assertEqual(summary["finding_count"], 0)
        self.assertNotIn("secret", str(summary))

    def test_duplicate_findings_and_eol(self):
        payload = deepcopy(REPORT)
        payload["Metadata"]["OS"]["EOSL"] = True
        payload["Results"][0]["Vulnerabilities"] = [
            {"VulnerabilityID": "CVE-2026-12345", "PkgName": "libc6",
             "InstalledVersion": "1", "Severity": "HIGH", "Description": "secret"},
        ] * 2
        result = audit.summarize(payload, ID)
        self.assertTrue(result["os_eol"])
        self.assertEqual(result["finding_count"], 1)
        self.assertNotIn("secret", str(result))

    def test_missing_mismatched_incomplete_reports_fail(self):
        for payload in ({}, {**REPORT, "ArtifactType": "filesystem"},
                        {**REPORT, "Metadata": {"ImageID": "sha256:"+"b"*64}},
                        {**REPORT, "Results": []},
                        {**REPORT, "Results": REPORT["Results"][1:]},
                        {**REPORT, "Results": [{"Class": "unknown", "Packages": []}]},
                        {**REPORT, "Results": [{**REPORT["Results"][0], "Vulnerabilities": {}}]}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                audit.summarize(payload, ID, PINS)
        with self.assertRaises(ValueError):
            audit.summarize(REPORT, ID, {"example": "3"})

    def test_exact_local_image_and_no_remote_fallback(self):
        with TemporaryDirectory() as tmp:
            with patch.object(audit, "invoke", side_effect=[
                subprocess.CompletedProcess([], 0, ID+"\n", ""),
                subprocess.CompletedProcess([], 0, json.dumps(REPORT), ""),
            ]) as call:
                row = audit.scan("registry", ID, cwd=Path(tmp), env={}, pins=PINS)
            self.assertEqual(row["status"], "pass")
            args = call.call_args_list[1].args[0]
            self.assertEqual(args[-1], ID)
            self.assertEqual(args[args.index("--image-src")+1], "docker")
            self.assertIn("--ignore-unfixed=false", args)
            self.assertEqual(args[args.index("--scanners")+1], "vuln")

    def test_scanner_error_and_missing_image_do_not_pass(self):
        with TemporaryDirectory() as tmp:
            for responses, reason in (
                ([subprocess.CompletedProcess([], 1, "", "secret")], "local_image_unavailable"),
                ([subprocess.CompletedProcess([], 0, ID, ""),
                  subprocess.CompletedProcess([], 1, json.dumps(REPORT), "secret")], "scanner_nonzero"),
                ([subprocess.CompletedProcess([], 0, ID, ""),
                  subprocess.TimeoutExpired([], 1)], "timeout"),
            ):
                with patch.object(audit, "invoke", side_effect=responses):
                    row = audit.scan("registry", ID, cwd=Path(tmp), env={}, pins=PINS)
                self.assertEqual(row["status"], "unavailable")
                self.assertEqual(row["reason"], reason)
                self.assertNotIn("secret", str(row))

    def test_all_service_checks_attempted_and_failed_row_blocks_gate(self):
        state = {"commit": "a"*40, "dirty": False}
        rows = [{"status": status} for status in ("pass", "findings", "pass", "pass")]
        with (patch.object(audit, "revision", return_value=state),
              patch.object(audit, "invoke", return_value=subprocess.CompletedProcess([], 0, "Version: 0.99.1", "")),
              patch.object(audit, "scan", side_effect=rows) as scan):
            report = audit.validate(dict.fromkeys(audit.SERVICES, ID))
        self.assertEqual(scan.call_count, 4)
        self.assertFalse(report["passed"])

    def test_docker_workflow_is_manual_and_ephemeral(self):
        flow = yaml.load((audit.ROOT / ".github/workflows/lab01-docker-validation.yml").read_text(),
                         Loader=yaml.BaseLoader)
        self.assertEqual(set(flow["on"]), {"workflow_dispatch"})
        self.assertEqual(flow["permissions"], {"contents": "read"})
        job = flow["jobs"]["lab01"]
        self.assertEqual(job["runs-on"], "ubuntu-24.04")
        self.assertNotIn("continue-on-error", job)
        commands = "\n".join(step.get("run", "") for step in job["steps"])
        self.assertIn("EAS_RUN_INTEGRATION=1", commands)
        self.assertIn("test_compose_integration.py", commands)
        self.assertNotIn("docker system prune", commands)
        for step in job["steps"]:
            if "uses" in step:
                self.assertRegex(step["uses"], r"^actions/(checkout|setup-python)@[0-9a-f]{40}$")
            self.assertNotIn("continue-on-error", step)


if __name__ == "__main__":
    unittest.main()
