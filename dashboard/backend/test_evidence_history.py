from contextlib import ExitStack
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from dashboard.backend.main import app
from dashboard.backend.runs import Manager, Run
from dashboard.backend.test_control_coverage import BASELINE_ID, EARLIER, LATER, LATER_ID, new_report
from tools import evidence

URL = "/api/v1/evidence"


class EvidenceHistoryTests(unittest.TestCase):
    def setUp(self):
        resources = ExitStack()
        self.addCleanup(resources.close)
        self.root = Path(resources.enter_context(TemporaryDirectory()))
        self.manager = Manager(self.root)
        resources.enter_context(patch("dashboard.backend.runs.manager", self.manager))
        self.client = resources.enter_context(TestClient(app))

    def save(self, report):
        return evidence.save(report, self.root / "evidence")

    def page(self, **params):
        response = self.client.get(URL, params=params)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    def export(self, run_id=BASELINE_ID, format="json"):
        return self.client.get(f"{URL}/{run_id}/export", params={"format": format})

    def test_empty_archive_has_available_labs_and_no_cursor(self):
        page = self.page()
        self.assertEqual(page["runs"], [])
        self.assertEqual(page["lab_ids"], ["lab-01"])
        self.assertEqual(page["matching_reports"], 0)
        self.assertIsNone(page["next_cursor"])
        self.assertFalse((self.root / "evidence").exists())

    def test_keyset_pagination_does_not_repeat_after_inserting_a_newer_report(self):
        self.save(new_report("1" * 32, ["error"], recorded_at=EARLIER))
        self.save(new_report(BASELINE_ID, ["pass"] * 5, recorded_at=LATER))
        self.save(new_report(LATER_ID, ["pass", "fail"], recorded_at="2026-11-25T05:15:00-05:00"))
        first = self.page(limit=1)
        self.assertEqual([run["run_id"] for run in first["runs"]], [LATER_ID])
        self.assertEqual(first["matching_reports"], 3)
        self.save(new_report("c" * 32, ["error"], recorded_at="2026-11-26T01:00:00Z"))
        second = self.page(limit=1, cursor=first["next_cursor"])
        self.assertEqual([run["run_id"] for run in second["runs"]], [BASELINE_ID])
        last = self.page(limit=1, cursor=second["next_cursor"])
        self.assertEqual([run["run_id"] for run in last["runs"]], ["1" * 32])
        self.assertIsNone(last["next_cursor"])

    def test_lab_outcome_and_inclusive_dates_use_utc(self):
        self.save(new_report(BASELINE_ID, ["pass"], recorded_at="2026-11-25T23:30:00-01:00"))
        self.save(new_report(LATER_ID, ["fail"], recorded_at="2026-11-27T01:00:00+02:00"))
        page = self.page(lab_id="lab-01", outcome="error", from_date="2026-11-26", to_date="2026-11-26")
        self.assertEqual([run["run_id"] for run in page["runs"]], [BASELINE_ID])
        self.assertEqual(page["runs"][0]["passed_assertions"], 1)
        self.assertEqual(page["runs"][0]["total_assertions"], 5)
        self.assertEqual(self.page(lab_id="lab-02")["runs"], [])
        self.assertEqual(self.page(outcome="error", to_date="2026-11-25")["runs"], [])
        self.assertEqual(self.page(outcome="fail", from_date="2026-11-26", to_date="2026-11-26")["matching_reports"], 1)

    def test_history_is_projected_after_restart_and_keeps_manifest_drift(self):
        stale = new_report(BASELINE_ID, ["pass"] * 5)
        stale["manifest_sha256"] = "e" * 64
        path = self.save(stale)
        original = path.read_bytes()
        (path.parent / f"{LATER_ID}.json").write_text("private-diagnostic", encoding="utf-8")
        (path.parent / "other.json").write_text("unknown", encoding="utf-8")
        with patch("dashboard.backend.runs.manager", Manager(self.root)):
            page = self.page()
            self.assertEqual(page["invalid_reports"], 1)
            self.assertFalse(page["runs"][0]["manifest_matches"])
            self.assertEqual(page["runs"][0]["run_id"], BASELINE_ID)
            self.assertNotIn("private-diagnostic", json.dumps(page))
            self.assertEqual(self.export().json()["manifest_sha256"], "e" * 64)
        self.assertEqual(path.read_bytes(), original)

    def test_json_and_markdown_export_share_exact_evidence_and_redaction(self):
        report = new_report(BASELINE_ID, ["pass", "fail"])
        report["scenarios"][0]["reason"] = "Bearer sample-private-marker"
        saved = self.save(report)
        original = saved.read_bytes()
        detail = self.client.get(f"/api/v1/runs/{BASELINE_ID}/evidence").json()
        response = self.export()
        self.assertEqual(response.status_code, 200)
        projected = response.json()
        self.assertEqual(projected["run_id"], BASELINE_ID)
        self.assertEqual(projected["scenarios"], detail["scenarios"])
        self.assertEqual(projected["manifest_sha256"], detail["manifest_sha256"])
        self.assertEqual(projected["control_effectiveness"], "not_assessed")
        self.assertNotIn("project", projected)
        self.assertNotIn("controls", projected)
        markdown = self.export(format="markdown")
        self.assertEqual(markdown.status_code, 200)
        self.assertIn("text/markdown", markdown.headers["content-type"])
        self.assertIn(f"`{BASELINE_ID}`", markdown.text)
        self.assertIn("| `unregistered-read` | PASS | 403 | 403 |", markdown.text)
        self.assertIn("| `active-delete` | NOT RUN | 403 | — |", markdown.text)
        for exported, extension in ((response, "json"), (markdown, "md")):
            self.assertEqual(exported.headers["content-disposition"], f'attachment; filename="agent-range-{BASELINE_ID}.{extension}"')
            self.assertEqual(exported.headers["cache-control"], "no-store")
            self.assertEqual(exported.headers["x-content-type-options"], "nosniff")
            for private in ("sample-private-marker", "private-diagnostic", str(self.root)):
                self.assertNotIn(private, exported.text)
        self.assertEqual(saved.read_bytes(), original)

    def test_pending_and_unaccepted_runs_cannot_be_exported(self):
        self.save(new_report(BASELINE_ID, ["pass"] * 5))
        run = Run(run_id=BASELINE_ID, lab_id="lab-01", project="eas-a04-" + BASELINE_ID,
                  status="running", started_at=EARLIER, reason="Running")
        self.manager.latest = run
        self.assertEqual(self.page()["pending_reports"], 1)
        self.assertEqual(self.export().status_code, 409)
        self.manager.latest = run.model_copy(update={"status": "error", "exit_code": 2})
        self.assertEqual(self.page()["invalid_reports"], 1)
        self.assertEqual(self.export().status_code, 404)

    def test_invalid_timestamp_or_identity_never_reaches_download(self):
        path = self.save(new_report(BASELINE_ID, ["pass"] * 5))
        data = json.loads(path.read_bytes())
        data["finished_at"] = "private-diagnostic"
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(self.page()["invalid_reports"], 1)
        self.assertEqual(self.export().status_code, 422)
        data.update(finished_at=EARLIER, run_id=LATER_ID)
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(self.export().status_code, 422)
        self.assertEqual(self.export(run_id="unknown").status_code, 404)
        self.assertEqual(self.client.get(f"{URL}/%2e%2e%2fprivate/export?format=json").status_code, 404)

    def test_bounds_parameters_and_origin(self):
        self.save(new_report(BASELINE_ID, ["pass"]))
        for params in ({"limit": 0}, {"limit": 51}, {"outcome": "running"}, {"from_date": "bad"}, {"lab_id": "../lab"}):
            self.assertEqual(self.client.get(URL, params=params).status_code, 422)
        self.assertEqual(self.client.get(URL, params={"cursor": "invalid"}).status_code, 400)
        self.assertEqual(self.client.get(URL, params={"from_date": "2026-11-26", "to_date": "2026-11-25"}).status_code, 400)
        self.assertEqual(self.export(format="html").status_code, 422)
        for url in (URL, f"{URL}/{BASELINE_ID}/export?format=json"):
            self.assertEqual(self.client.get(url, headers={"Origin": "https://example.invalid"}).status_code, 403)
            self.assertEqual(self.client.get(url, headers={"Host": "example.invalid"}).status_code, 400)
            self.assertEqual(self.client.post(url).status_code, 405)
        with patch("dashboard.backend.evidence_archive.MAX_REPORTS", 0):
            self.assertEqual(self.client.get(URL).status_code, 503)
            self.assertEqual(self.export().status_code, 200)
