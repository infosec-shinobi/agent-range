from contextlib import ExitStack
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from dashboard.backend.main import app
from dashboard.backend.results import MANIFEST
from dashboard.backend.runs import Manager, Run
from tools import evidence
from tools.validate_manifest import load_manifest
from tools.validate_framework_mapping import _load_catalog, catalog_identity

URL = "/api/v1/controls"
BASELINE_ID = "a" * 32
LATER_ID = "b" * 32
EARLIER = "2026-11-25T10:00:00Z"
LATER = "2026-11-25T10:15:00Z"
SCENARIOS = load_manifest(MANIFEST)


def new_report(run_id, outcomes, *, recorded_at=EARLIER):
    report = evidence.new_run(run_id, "eas-a04-" + run_id)
    evidence.initialize(report, SCENARIOS, MANIFEST)
    report.update(started_at=recorded_at, finished_at=recorded_at, reason="private-diagnostic")
    for row, outcome in zip(report["scenarios"], outcomes):
        if outcome == "not_run":
            continue
        actual = row["expected"] if outcome == "pass" else (204 if outcome == "fail" else 503)
        row.update(started_at=recorded_at, finished_at=recorded_at, outcome=outcome, actual=actual)
    if all(row["outcome"] == "pass" for row in report["scenarios"]):
        report.update(outcome="pass", exit_code=0, cleanup="success")
    elif any(row["outcome"] == "fail" for row in report["scenarios"]):
        report.update(outcome="fail", exit_code=1, cleanup="success")
    return report


class ControlCoverageTests(unittest.TestCase):
    def setUp(self):
        resources = ExitStack()
        self.addCleanup(resources.close)
        self.root = Path(resources.enter_context(TemporaryDirectory()))
        self.manager = Manager(self.root)
        resources.enter_context(patch("dashboard.backend.runs.manager", self.manager))
        self.client = resources.enter_context(TestClient(app))

    def save(self, report):
        return evidence.save(report, self.root / "evidence")

    def coverage(self):
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        data = response.json()
        self.assertEqual(data["control_effectiveness"], "not_assessed")
        self.assertNotIn("private-diagnostic", response.text)
        self.assertNotIn(str(self.root), response.text)
        return data, {row["id"]: row for row in data["controls"]}

    def test_empty_archive_returns_catalog_with_untested_controls(self):
        data, rows = self.coverage()
        self.assertEqual(len(rows), 71)
        pin = catalog_identity(_load_catalog())
        self.assertEqual(data["catalog_schema_version"], pin["schema_version"])
        self.assertEqual(data["catalog_sha256"], pin["sha256"])
        self.assertEqual(data["matching_reports"], 0)
        self.assertEqual(data["invalid_reports"], 0)
        self.assertTrue(all(row["coverage"] == "untested" for row in rows.values()))
        self.assertEqual(rows["REG-02"]["scenarios"], [])
        test = rows["REG-01"]["scenarios"][0]
        self.assertEqual(test["scenario_id"], "unregistered-read")
        self.assertEqual(test["expected_http_status"], 403)
        self.assertIsNone(test["latest_attempt"])
        self.assertIsNone(test["latest_result"])
        self.assertFalse((self.root / "evidence").exists())

    def test_complete_pass_only_affects_controls_mapped_to_lab(self):
        saved = self.save(new_report(BASELINE_ID, ["pass"] * 5))
        raw = saved.read_bytes()
        data, rows = self.coverage()
        self.assertEqual(data["matching_reports"], 1)
        self.assertEqual(data["manifest_sha256"], json.loads(raw)["manifest_sha256"])
        self.assertEqual(sum(row["coverage"] == "assertions_passed" for row in rows.values()), 6)
        self.assertEqual(sum(row["coverage"] == "untested" for row in rows.values()), 65)
        self.assertEqual(rows["MOD-01"]["coverage"], "untested")
        self.assertEqual(rows["MOD-01"]["scenarios"], [])
        tests = rows["AUTH-04"]["scenarios"]
        self.assertEqual([test["scenario_id"] for test in tests], ["unregistered-read", "draft-read", "active-delete"])
        self.assertEqual(tests[0]["latest_result"]["run_id"], BASELINE_ID)
        self.assertEqual(tests[0]["latest_result"]["recorded_at"], EARLIER)
        self.assertEqual(tests[0]["latest_result"]["actual"], 403)
        self.assertEqual(saved.read_bytes(), raw)
        detail = self.client.get(f"/api/v1/runs/{BASELINE_ID}/evidence")
        self.assertEqual(detail.status_code, 200)
        self.assertTrue(detail.json()["manifest_matches"])

    def test_failed_assertion_outranks_other_passes_on_the_same_control(self):
        self.save(new_report(BASELINE_ID, ["pass", "fail"]))
        _, rows = self.coverage()
        self.assertEqual(rows["REG-01"]["coverage"], "assertions_passed")
        self.assertEqual(rows["AUTH-04"]["coverage"], "assertion_failed")
        self.assertEqual(rows["AUTH-01"]["coverage"], "untested")
        tests = rows["AUTH-04"]["scenarios"]
        self.assertEqual([test["latest_attempt"]["outcome"] for test in tests], ["pass", "fail", "not_run"])
        self.assertEqual(tests[0]["latest_result"]["run_outcome"], "fail")
        self.assertIsNone(tests[2]["latest_result"])

    def test_later_error_and_not_run_keep_older_results_without_claiming_current_pass(self):
        self.save(new_report(LATER_ID, ["pass"] * 5, recorded_at="2026-11-25T12:00:00+02:00"))
        newer = self.save(new_report(BASELINE_ID, ["error"], recorded_at=LATER))
        os.utime(newer, (1, 1))
        _, rows = self.coverage()
        self.assertEqual(rows["REG-01"]["coverage"], "incomplete")
        denied = rows["REG-01"]["scenarios"][0]
        self.assertEqual(denied["latest_attempt"]["outcome"], "error")
        self.assertEqual(denied["latest_attempt"]["run_id"], BASELINE_ID)
        self.assertEqual(denied["latest_result"]["outcome"], "pass")
        self.assertEqual(denied["latest_result"]["run_id"], LATER_ID)
        self.assertEqual(rows["IR-01"]["coverage"], "incomplete")
        skipped = rows["IR-01"]["scenarios"][0]
        self.assertEqual(skipped["latest_attempt"]["outcome"], "not_run")
        self.assertIsNone(skipped["latest_attempt"]["finished_at"])
        self.assertEqual(skipped["latest_result"]["run_id"], LATER_ID)

    def test_same_time_breaks_ties_by_run_id_and_partial_coverage(self):
        self.save(new_report(LATER_ID, ["pass"]))
        self.save(new_report(BASELINE_ID, ["fail"]))
        _, rows = self.coverage()
        self.assertEqual(rows["REG-01"]["scenarios"][0]["latest_result"]["run_id"], LATER_ID)
        self.assertEqual(rows["AUTH-04"]["coverage"], "incomplete")

    def test_stale_manifest_is_excluded_from_current_coverage_and_can_be_opened_by_id(self):
        stale = new_report(BASELINE_ID, ["pass"] * 5)
        stale["manifest_sha256"] = "e" * 64
        self.save(stale)
        data, rows = self.coverage()
        self.assertEqual(data["matching_reports"], 0)
        self.assertEqual(data["manifest_mismatch_reports"], 1)
        self.assertTrue(all(row["coverage"] == "untested" for row in rows.values()))
        detail = self.client.get(f"/api/v1/runs/{BASELINE_ID}/evidence")
        self.assertEqual(detail.status_code, 200)
        self.assertFalse(detail.json()["manifest_matches"])

    def test_invalid_files_are_isolated_and_unrelated_names_ignored(self):
        self.save(new_report(BASELINE_ID, ["pass"] * 5))
        directory = self.root / "evidence"
        (directory / "unexpected.json").write_text("private-diagnostic", encoding="utf-8")
        (directory / f'{"c" * 32}.json').write_text("not-json", encoding="utf-8")
        (directory / f'{"d" * 32}.json').write_bytes(b" " * 1_000_001)
        mismapped = new_report(LATER_ID, ["pass"] * 5, recorded_at=LATER)
        mismapped["scenarios"][0]["controls"] = ["REG-02"]
        self.save(mismapped)
        inconsistent = new_report("e" * 32, ["fail"], recorded_at=LATER)
        inconsistent["scenarios"][0]["actual"] = inconsistent["scenarios"][0]["expected"]
        self.save(inconsistent)
        missing_timestamp = new_report("f" * 32, ["pass"], recorded_at=LATER)
        missing_timestamp["scenarios"][0]["finished_at"] = None
        self.save(missing_timestamp)
        data, rows = self.coverage()
        self.assertEqual(data["invalid_reports"], 5)
        self.assertEqual(data["matching_reports"], 1)
        self.assertEqual(rows["REG-01"]["scenarios"][0]["latest_result"]["run_id"], BASELINE_ID)
        self.assertEqual(rows["REG-02"]["coverage"], "untested")

    def test_malformed_or_naive_timestamps_do_not_poison_latest_result_ordering(self):
        self.save(new_report(BASELINE_ID, ["pass"], recorded_at=EARLIER.lower()))
        for index, malformed in enumerate(("2026-11-25T10:16:00", "untrusted timestamp")):
            run_id = str(index) * 32
            # Write the invalid data directly because format checking is optional.
            report = new_report(run_id, ["fail"], recorded_at=malformed)
            (self.root / "evidence" / f"{run_id}.json").write_text(json.dumps(report), encoding="utf-8")
        data, rows = self.coverage()
        self.assertEqual(data["invalid_reports"], 2)
        self.assertEqual(rows["REG-01"]["scenarios"][0]["latest_result"]["run_id"], BASELINE_ID)

    def test_current_dashboard_run_waits_for_manager_acknowledgment(self):
        self.save(new_report(BASELINE_ID, ["pass"] * 5))
        run = Run(run_id=BASELINE_ID, lab_id="lab-01", project="eas-a04-" + BASELINE_ID,
                  status="running", started_at=EARLIER, reason="Running")
        self.manager.latest = run
        data, rows = self.coverage()
        self.assertEqual(data["pending_reports"], 1)
        self.assertEqual(rows["REG-01"]["coverage"], "untested")
        self.manager.latest = run.model_copy(update={"status": "error", "exit_code": 2})
        data, _ = self.coverage()
        self.assertEqual(data["invalid_reports"], 1)
        self.manager.latest = run.model_copy(update={"status": "pass", "exit_code": 1,
                                                   "evidence_path": f"data/evidence/{BASELINE_ID}.json"})
        data, _ = self.coverage()
        self.assertEqual(data["invalid_reports"], 1)
        self.manager.latest = self.manager.latest.model_copy(update={"exit_code": 0})
        data, rows = self.coverage()
        self.assertEqual(data["matching_reports"], 1)
        self.assertEqual(rows["REG-01"]["coverage"], "assertions_passed")

    def test_linked_report_is_ignored_and_linked_root_rejected(self):
        outside = self.root / "outside"
        original = evidence.save(new_report(BASELINE_ID, ["pass"] * 5), outside)
        directory = self.root / "evidence"
        directory.mkdir()
        link = directory / original.name
        try:
            link.symlink_to(original)
        except (NotImplementedError, OSError):
            self.skipTest("Symlinks unavailable")
        data, _ = self.coverage()
        self.assertEqual(data["invalid_reports"], 1)
        self.assertEqual(data["matching_reports"], 0)
        link.unlink()
        directory.rmdir()
        directory.symlink_to(outside, target_is_directory=True)
        self.assertEqual(self.client.get(URL).status_code, 503)

    def test_bounded_scan_never_returns_a_partial_sample(self):
        self.save(new_report(BASELINE_ID, ["pass"]))
        for bound in ("MAX_DIRECTORY_ENTRIES", "MAX_REPORTS", "MAX_ARCHIVE_BYTES"):
            with self.subTest(bound=bound), patch("dashboard.backend.evidence_archive." + bound, 0):
                response = self.client.get(URL)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.headers["cache-control"], "no-store")
                self.assertEqual(response.json(), {"detail": "Evidence archive exceeds the coverage scan limits"})

    def test_route_is_read_only_and_rejects_unexpected_origins_and_hosts(self):
        self.assertEqual(self.client.post(URL).status_code, 405)
        self.assertEqual(self.client.get(URL, headers={"Origin": "http://localhost:5173"}).status_code, 200)
        self.assertEqual(self.client.get(URL, headers={"Origin": "null"}).status_code, 403)
        self.assertEqual(self.client.get(URL, headers={"Host": "example.invalid"}).status_code, 400)
