"""F05 advisory audit result handling; mock registries, never contact one in tests."""
from copy import deepcopy
import json
import subprocess
import unittest
from unittest.mock import patch

from tools import audit_dependencies as audit


PINS = {"example": "1.0", "conditional": "2"}
PYTHON = {"dependencies": [{"name": "example", "version": "1.0", "vulns": []},
                            {"name": "conditional", "version": "2", "vulns": []}],
          "fixes": []}
NPM = {"auditReportVersion": 2, "vulnerabilities": {},
       "metadata": {"vulnerabilities": {"info": 0, "low": 0, "moderate": 0, "high": 0,
                                        "critical": 0, "total": 0},
                    "dependencies": {"total": 12}}}


class DependencyAuditTests(unittest.TestCase):
    def test_all_host_pins_include_conditional_entries(self):
        pins = audit.audit_pins(audit.LOCK.read_text(encoding="utf-8"))
        self.assertNotIn("exceptiongroup", pins)
        self.assertEqual(pins["colorama"], "0.4.6")
        self.assertEqual(pins["fastapi"], "0.168.4")
        self.assertGreater(len(pins), 20)

    def test_pin_inventory_rejects_changes_instead_of_silently_omitting(self):
        for text in ("", "example>=1", "example @ https://example.invalid",
                     "example==1; sys_platform == 'win32'", "Example==1\nexample==2", 'old==1; python_version < "3.11"'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                audit.audit_pins(text)

    def test_python_exact_results_and_advisory_identifiers(self):
        self.assertEqual(audit.python_summary(PYTHON, PINS)["audited_pins"], 2)
        result = deepcopy(PYTHON)
        result["dependencies"][1]["vulns"] = [{"id": "GHSA-example-test-0000", "description": "raw"}] * 2
        self.assertEqual(audit.python_summary(result, PINS), {
            "audited_pins": 2, "reported_finding_count": 2, "finding_count": 1,
            "findings": [{"package": "conditional", "version": "2", "id": "GHSA-example-test-0000"}],
        })

    def test_python_rejects_missing_wrong_duplicate_or_skipped_dependency(self):
        for dependencies in ([], PYTHON["dependencies"][:1], PYTHON["dependencies"] * 2,
                             [{"name": "conditional", "skip_reason": "unavailable"}],
                             [{**PYTHON["dependencies"][0], "version": "9"}, PYTHON["dependencies"][1]]):
            with self.subTest(dependencies=dependencies), self.assertRaises(ValueError):
                audit.python_summary({"dependencies": dependencies}, PINS)

    def test_npm_requires_nonempty_inventory_and_consistent_counts(self):
        self.assertEqual(audit.npm_summary(NPM)["finding_count"], 0)
        for payload in ({}, {"error": "network"}, {**NPM, "auditReportVersion": 1},
                        {**NPM, "metadata": {"vulnerabilities": NPM["metadata"]["vulnerabilities"],
                                             "dependencies": {"total": 0}}},
                        {**NPM, "vulnerabilities": {"example": {"severity": "high"}}}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                audit.npm_summary(payload)
        payload = deepcopy(NPM)
        payload["vulnerabilities"]["@test/example"] = {"severity": "high", "via": ["raw"]}
        payload["metadata"]["vulnerabilities"].update(high=1, total=1)
        self.assertEqual(audit.npm_summary(payload)["findings"], [
            {"package": "@test/example", "severity": "high"}])

    def test_stdout_json_and_stderr_are_separate(self):
        result = subprocess.CompletedProcess([], 0, json.dumps(PYTHON), "No known vulnerabilities found")
        with patch.object(audit.subprocess, "run", return_value=result):
            row = audit.audit("python", ["fixed"], lambda payload: audit.python_summary(payload, PINS))
        self.assertEqual(row["status"], "pass")
        self.assertNotIn("No known", str(row))

    def test_findings_and_nonzero_clean_or_unavailable_scans_fail(self):
        finding = deepcopy(NPM)
        finding["vulnerabilities"]["example"] = {"severity": "low"}
        finding["metadata"]["vulnerabilities"].update(low=1, total=1)
        for code, payload, expected in ((1, finding, "findings"), (0, finding, "findings"),
                                        (1, NPM, "unavailable"), (0, {"error": "secret"}, "unavailable")):
            with patch.object(audit.subprocess, "run",
                              return_value=subprocess.CompletedProcess([], code, json.dumps(payload), "secret")):
                row = audit.audit("npm", ["fixed"], audit.npm_summary)
            self.assertEqual(row["status"], expected)
            self.assertNotIn("secret", str(row))

    def test_timeout_and_missing_scanner_not_pass(self):
        for error in (OSError(), subprocess.TimeoutExpired([], 1)):
            with patch.object(audit.subprocess, "run", side_effect=error):
                row = audit.audit("npm", ["fixed"], audit.npm_summary)
            self.assertEqual(row["status"], "unavailable")

    def test_other_scanner_attempted_after_first_failure(self):
        state = {"commit": "a" * 40, "dirty": False}
        rows = [{"id": "python_lock_audit", "status": "unavailable"},
                {"id": "control_api_lock_audit", "status": "pass"},
                {"id": "npm_lock_audit", "status": "pass"}]
        with (patch.object(audit, "revision", return_value=state),
              patch.object(audit, "probe", return_value="11.0.0"),
              patch.object(audit.shutil, "which", return_value="npm"),
              patch.object(audit, "audit", side_effect=rows) as scan):
            report = audit.validate()
        self.assertFalse(report["passed"])
        self.assertEqual(scan.call_count, 3)

    def test_separate_service_lock_includes_crypto_and_rejects_markers(self):
        pins = audit.audit_pins(audit.CONTROL_API_LOCK.read_text(encoding="utf-8"), markers=set())
        self.assertEqual(pins["pyjwt"], "2.15.1")
        self.assertIn("cryptography", pins)
        self.assertIn("cffi", pins)
        self.assertNotIn("colorama", pins)
        with self.assertRaises(ValueError):
            audit.audit_pins('colorama==0.4.6; sys_platform == "win32"', markers=set())

    def test_missing_service_lock_fails_even_when_other_scans_pass(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        state = {"commit": "a" * 40, "dirty": False}
        with (TemporaryDirectory() as tmp,
              patch.object(audit, "CONTROL_API_LOCK", Path(tmp) / "missing.txt"),
              patch.object(audit, "revision", return_value=state),
              patch.object(audit, "probe", return_value="11.0.0"),
              patch.object(audit.shutil, "which", return_value="npm"),
              patch.object(audit, "audit", side_effect=[
                  {"id": "python_lock_audit", "status": "pass"},
                  {"id": "npm_lock_audit", "status": "pass"},
              ]) as scan):
            report = audit.validate()
        self.assertFalse(report["passed"])
        self.assertEqual(scan.call_count, 2)
        self.assertEqual(report["checks"][1]["id"], "control_api_lock_audit")
        self.assertEqual(report["checks"][1]["status"], "unavailable")


if __name__ == "__main__":
    unittest.main()
