from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from dashboard.backend.main import app
from dashboard.backend import retention
from dashboard.backend.settings import DEFAULTS, SettingsStore, UpdateSettings
from dashboard.backend.runs import Manager, Run
from dashboard.backend.test_control_coverage import new_report
from dashboard.backend.run_adapters import ADAPTERS
from tools import (evidence, run_mcp_lab, run_approval_lab, run_context_lab,
                   run_telemetry_lab, run_containment_lab, run_retirement_lab)

URL = "/api/v1/evidence/multi-lab"
SAME_ID = "a" * 32
FAIL_ID = "b" * 32
GUIDED_ID = "c" * 32


class MultiLabHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Actual loopback fixtures; share immutable originals among isolated test directories.
        cls.source = TemporaryDirectory()
        cls.addClassCleanup(cls.source.cleanup)
        root = Path(cls.source.name)
        evidence.save(new_report(SAME_ID, ["pass"] * 5), root / "evidence")
        for lab_id, runner, count in [
            ("lab-05", run_mcp_lab, 11), ("lab-06", run_approval_lab, 16),
            ("lab-07", run_context_lab, 22), ("lab-08", run_telemetry_lab, 8),
            ("lab-09", run_containment_lab, 23), ("lab-10", run_retirement_lab, 42),
        ]:
            code, report, _ = runner.run(output=root/lab_id, print_results=False, run_id=SAME_ID)
            if code or len(report["scenarios"]) != count or report["cleanup"] != "success":
                raise AssertionError(f"{lab_id} real fixture did not complete: {report['reason']}")
        lab = run_retirement_lab
        original = lab.exercise

        def omit_audit(case, *args):
            if case.id == "orphan-trigger":
                with patch.object(lab.f.Reporter, "emit", return_value=None):
                    return original(case, *args)
            return original(case, *args)

        with patch.object(lab, "exercise", side_effect=omit_audit):
            code, report, _ = lab.run(output=root/"lab-10", print_results=False, run_id=FAIL_ID)
        if code != 1 or report["cleanup"] != "success":
            raise AssertionError("Expected observed audit-loss failure")
        with patch("builtins.input", side_effect=EOFError):
            code, _, _ = run_approval_lab.run(guided=True, output=root/"lab-06",
                                            print_results=False, run_id=GUIDED_ID)
        if code != 2:
            raise AssertionError("Expected interrupted guided run")

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(TemporaryDirectory()))
        shutil.copytree(self.source.name, self.root, dirs_exist_ok=True)
        self.manager = Manager(self.root)
        stack.enter_context(patch("dashboard.backend.runs.manager", self.manager))
        self.client = stack.enter_context(TestClient(app))

    def get(self, lab, run_id=SAME_ID):
        return self.client.get(f"{URL}/{lab}/{run_id}")

    def page(self, **params):
        response = self.client.get(URL, params=params)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    def mutate(self, lab, folder, change, run_id=SAME_ID):
        path = self.root/lab/folder/(run_id+".json")
        data = json.loads(path.read_text())
        change(data)
        path.write_text(json.dumps(data), encoding="utf-8")

    def test_real_reports_recovered_after_manager_restart_and_legacy_unchanged(self):
        page = self.page()
        self.assertEqual(page["lab_ids"], list(ADAPTERS))
        self.assertEqual(page["matching_reports"], 9)
        self.assertEqual(sum(c["valid_reports"] for c in page["counts"]), 9)
        self.assertTrue(all(c["invalid_reports"] == c["pending_reports"] == 0 for c in page["counts"]))
        total = 0
        for lab in list(ADAPTERS)[1:]:
            response = self.get(lab)
            self.assertEqual(response.status_code, 200, response.text)
            detail = response.json()
            self.assertEqual(detail["validation_scope"], "native_report_pair")
            view = detail["evidence"]
            self.assertEqual(view["lab_id"], lab)
            self.assertEqual(view["run_id"], SAME_ID)
            self.assertEqual(view["control_effectiveness"], "not_assessed")
            self.assertEqual(view["outcome"], "pass")
            self.assertTrue(all(row["outcome"] == "pass" for row in view["scenarios"]))
            total += len(view["scenarios"])
            self.assertNotIn("observations", detail)
            self.assertNotIn("project", view)
        self.assertEqual(total, 122)
        self.assertEqual(self.get("lab-01").json()["validation_scope"], "legacy_http_report")
        old = self.client.get("/api/v1/evidence").json()
        self.assertEqual(old["lab_ids"], ["lab-01"])
        self.assertEqual(old["matching_reports"], 1)
        self.assertEqual(self.client.get(f"/api/v1/evidence/{FAIL_ID}/export?format=json").status_code, 404)

    def test_failed_equal_http_and_guided_error_not_discarded(self):
        row = self.get("lab-10", FAIL_ID).json()["evidence"]
        self.assertEqual(row["outcome"], "fail")
        failure = next(r for r in row["scenarios"] if r["outcome"] == "fail")
        self.assertEqual((failure["scenario"], failure["actual"], failure["expected"]),
                         ("orphan-trigger", 403, 403))
        self.assertEqual(len(self.page(outcome="fail")["runs"]), 1)
        guided = self.get("lab-06", GUIDED_ID).json()
        self.assertEqual((guided["recorded_mode"], guided["guided"], guided["evidence"]["outcome"]),
                         ("guided_terminal_reviewer", True, "error"))
        self.assertEqual(self.get("lab-05").json()["recorded_mode"], "not_recorded")
        self.assertEqual(self.get("lab-08").json()["recorded_mode"], "native")

    def test_composite_identity_and_keyset_pagination(self):
        seen = []
        cursor = None
        # Exactly nine immutable fixture reports: at most five nonempty pages.
        # A bad cursor must fail promptly rather than hang the hosted suite.
        cursors = set()
        for _ in range(5):
            page = self.page(limit=2, **({"cursor": cursor} if cursor else {}))
            self.assertTrue(page["runs"], "Pagination returned an unexpected empty page")
            seen.extend((r["lab_id"], r["run_id"]) for r in page["runs"])
            cursor = page["next_cursor"]
            if cursor is None:
                break
            self.assertNotIn(cursor, cursors, "Pagination repeated a cursor")
            cursors.add(cursor)
        else:
            self.fail("Pagination exceeded five pages for nine known reports")
        self.assertEqual(len(seen), 9)
        self.assertEqual(len(set(seen)), 9)
        self.assertEqual(len(self.page(lab_id="lab-09")["runs"]), 1)
        self.assertEqual(self.client.get(URL, params={"cursor": "bad"}).status_code, 400)
        self.assertEqual(self.get("lab-02").status_code, 422)
        self.assertEqual(self.get("lab-09", "f"*32).status_code, 404)

    def test_invalid_missing_and_orphan_pairs(self):
        self.mutate("lab-06", "evidence", lambda data: data.update(manifest_sha256="0"*64))
        (self.root/"lab-07"/"observations"/(SAME_ID+".json")).unlink()
        (self.root/"lab-08"/"evidence"/(SAME_ID+".json")).unlink()
        self.mutate("lab-09", "evidence", lambda data: data.update(project="wrong"))
        counts = {c["lab_id"]: c for c in self.page()["counts"]}
        for lab in ("lab-06", "lab-07", "lab-08", "lab-09"):
            self.assertEqual(counts[lab]["invalid_reports"], 1)
            self.assertEqual(self.get(lab).status_code, 422)
        self.assertEqual(counts["lab-10"]["valid_reports"], 2)

    def test_current_manager_and_restart_marker_gate_exact_pair(self):
        adapter = ADAPTERS["lab-06"]
        self.manager.latest = Run(run_id=SAME_ID, lab_id="lab-06", project=adapter.project_prefix+SAME_ID,
                                 status="running", started_at="2026-12-20T00:00:00Z", reason="Test")
        self.assertEqual(self.get("lab-06").status_code, 409)
        self.assertEqual(self.page(lab_id="lab-06")["counts"][0]["pending_reports"], 1)
        self.assertEqual(self.get("lab-05").status_code, 200)
        self.manager.latest = None
        self.manager.marker.write_text(json.dumps({"project": adapter.project_prefix+SAME_ID, "run_id": SAME_ID}))
        self.assertEqual(self.get("lab-06").status_code, 409)
        self.assertEqual(self.get("lab-01").status_code, 200)
        self.manager.marker.write_text("bad marker")
        self.assertEqual(self.client.get(URL).status_code, 503)

    def test_terminal_manager_mode_and_exit_mismatch_rejected(self):
        adapter = ADAPTERS["lab-06"]
        self.manager.latest = Run(run_id=GUIDED_ID, lab_id="lab-06", project=adapter.project_prefix+GUIDED_ID,
                                 status="error", started_at="2026-12-20T00:00:00Z", reason="Test",
                                 evidence_path="example", exit_code=2)
        self.assertEqual(self.get("lab-06", GUIDED_ID).status_code, 422)
        self.manager.latest = self.manager.latest.model_copy(update={
            "run_id": SAME_ID, "project": adapter.project_prefix+SAME_ID, "exit_code": 1})
        self.assertEqual(self.get("lab-06").status_code, 422)
        self.manager.latest = self.manager.latest.model_copy(update={"exit_code": 0, "evidence_path": None})
        self.assertEqual(self.get("lab-06").status_code, 422)

    def test_limits_exact_lookup_and_origin_gate(self):
        with patch("dashboard.backend.multi_lab_history.MAX_CANDIDATES", 1):
            self.assertEqual(self.client.get(URL).status_code, 503)
            self.assertEqual(self.get("lab-10").status_code, 200)
            self.assertEqual(self.page(lab_id="lab-09")["matching_reports"], 1)
        with patch("dashboard.backend.multi_lab_history.MAX_ENTRIES", 1):
            self.assertEqual(self.client.get(URL).status_code, 503)
        with patch("dashboard.backend.multi_lab_history.MAX_SCAN_BYTES", 1):
            self.assertEqual(self.client.get(URL).status_code, 503)
        self.assertEqual(self.client.get(URL, headers={"Origin":"https://untrusted.example"}).status_code, 403)

    def test_unsafe_files_and_directories_and_empty_archive(self):
        path = self.root/"lab-05"/"observations"/(SAME_ID+".json")
        path.write_bytes(b"x"*128_001)
        self.assertEqual(self.get("lab-05").status_code, 422)
        path.unlink()
        path.mkdir()
        self.assertEqual(self.get("lab-05").status_code, 422)
        path.rmdir()
        parent = self.root/"lab-05"/"observations"
        parent.rmdir()
        parent.write_text("not a directory")
        self.assertEqual(self.client.get(URL).status_code, 503)
        self.assertEqual(self.get("lab-06").status_code, 200)
        with TemporaryDirectory() as empty:
            with patch("dashboard.backend.runs.manager", Manager(empty)):
                self.assertEqual(self.page()["matching_reports"], 0)
                self.assertEqual(list(Path(empty).iterdir()), [])

    def test_timestamps_withheld_diagnostics_and_legacy_manifest_mismatch(self):
        detail = self.get("lab-01").json()["evidence"]
        self.assertEqual(detail["reason"], "Diagnostic withheld; inspect local evidence")
        report_path = self.root/"evidence"/(SAME_ID+".json")
        report = json.loads(report_path.read_text())
        report["manifest_sha256"] = "1"*64
        report_path.write_text(json.dumps(report), encoding="utf-8")
        self.assertFalse(self.get("lab-01").json()["evidence"]["manifest_matches"])
        self.mutate("lab-05", "evidence", lambda data: data.update(finished_at="not-a-time"))
        self.assertEqual(self.get("lab-05").status_code, 422)
        self.assertEqual(self.page(lab_id="lab-05")["counts"][0]["invalid_reports"], 1)

    def test_sanitized_exports_all_labs_with_composite_identity_and_no_writes(self):
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        for lab, adapter in ADAPTERS.items():
            detail = self.get(lab).json()
            response = self.client.get(f"{URL}/{lab}/{SAME_ID}/export", params={"format": "json"})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertEqual(response.headers["x-content-type-options"], "nosniff")
            self.assertEqual(response.headers["content-disposition"],
                             f'attachment; filename="agent-range-{lab}-{SAME_ID}.json"')
            exported = response.json()
            self.assertEqual(set(exported), {"schema_version", "validation_scope", "recorded_mode", "guided", "evidence"})
            expected = detail["evidence"].copy()
            del expected["controls"]  # contextual catalog text, not historical evidence
            self.assertEqual(exported["evidence"], expected)
            self.assertEqual(exported["validation_scope"], detail["validation_scope"])
            self.assertEqual(exported["recorded_mode"], detail["recorded_mode"])
            self.assertEqual(exported["guided"], detail["guided"])
            self.assertNotIn("observations", exported)
            self.assertNotIn("project", exported["evidence"])
            markdown = self.client.get(f"{URL}/{lab}/{SAME_ID}/export?format=markdown")
            self.assertEqual(markdown.status_code, 200)
            self.assertTrue(markdown.headers["content-type"].startswith("text/markdown"))
            self.assertEqual(markdown.headers["content-disposition"],
                             f'attachment; filename="agent-range-{lab}-{SAME_ID}.md"')
            self.assertIn(f"Lab: `{lab}`", markdown.text)
            self.assertIn(f"Recorded mode: `{detail['recorded_mode']}`", markdown.text)
            self.assertIn("Control effectiveness: Unassessed", markdown.text)
            if lab == "lab-01":
                self.assertIn("Diagnostic withheld; inspect local evidence", markdown.text)
            self.assertIn("Legacy HTTP report only" if adapter.requires_docker else "Native report and observation pair",
                          markdown.text)
        self.assertEqual(before, {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        legacy = self.client.get(f"/api/v1/evidence/{SAME_ID}/export?format=json")
        self.assertEqual(legacy.status_code, 200)
        self.assertEqual(legacy.json()["lab_id"], "lab-01")
        self.assertNotIn("validation_scope", legacy.json())

    def test_exports_keep_equal_http_failure_and_interrupted_guided_mode(self):
        response = self.client.get(f"{URL}/lab-10/{FAIL_ID}/export?format=json")
        failed = response.json()["evidence"]
        row = next(r for r in failed["scenarios"] if r["outcome"] == "fail")
        self.assertEqual((failed["outcome"], row["expected"], row["actual"]), ("fail", 403, 403))
        md = self.client.get(f"{URL}/lab-10/{FAIL_ID}/export?format=markdown").text
        self.assertIn("| `orphan-trigger` | FAIL | 403 | 403 |", md)
        guided = self.client.get(f"{URL}/lab-06/{GUIDED_ID}/export?format=json").json()
        self.assertEqual((guided["recorded_mode"], guided["guided"], guided["evidence"]["outcome"]),
                         ("guided_terminal_reviewer", True, "error"))

    def test_export_revalidates_pairs_and_pending_marks_without_scan_or_fallback(self):
        url = f"{URL}/lab-10/{SAME_ID}/export?format=json"
        self.assertEqual(self.get("lab-10").status_code, 200)
        with patch("dashboard.backend.multi_lab_history.MAX_CANDIDATES", 1):
            self.assertEqual(self.client.get(URL).status_code, 503)
            self.assertEqual(self.client.get(url).status_code, 200)
        self.manager.marker.write_text(json.dumps({"project": ADAPTERS["lab-10"].project_prefix+SAME_ID,
                                                   "run_id": SAME_ID}))
        pending = self.client.get(url)
        self.assertEqual(pending.status_code, 409)
        self.assertNotIn("content-disposition", pending.headers)
        self.manager.marker.unlink()
        (self.root/"lab-10"/"observations"/(SAME_ID+".json")).unlink()
        for fmt in ("json", "markdown"):
            response = self.client.get(f"{URL}/lab-10/{SAME_ID}/export?format={fmt}")
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertNotIn("content-disposition", response.headers)
        self.assertEqual(self.client.get(f"{URL}/lab-10/{'f'*32}/export?format=json").status_code, 404)
        self.assertEqual(self.client.get(f"{URL}/lab-02/{SAME_ID}/export?format=json").status_code, 422)
        self.assertEqual(self.client.get(f"{URL}/lab-01/{SAME_ID}/export?format=html").status_code, 422)
        self.assertEqual(self.client.get(url, headers={"Origin": "https://untrusted.example"}).status_code, 403)

    def test_legacy_history_detail_export_pin_and_coverage_ignore_native_id_collision(self):
        adapter = ADAPTERS["lab-05"]
        self.manager.latest = Run(run_id=SAME_ID, lab_id=adapter.lab_id, project=adapter.project_prefix+SAME_ID,
                                 status="running", started_at="2026-12-20T00:00:00Z", reason="Test")
        url = f"/api/v1/evidence/{SAME_ID}"
        headers = {"Origin": "http://localhost:8090", "X-EAS-Action": "pin-evidence"}
        def assert_legacy():
            page = self.client.get("/api/v1/evidence").json()
            self.assertEqual((page["matching_reports"], page["pending_reports"], page["invalid_reports"]), (1, 0, 0))
            response = self.client.get(url+"/detail")
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertEqual(response.json()["lab_id"], "lab-01")
            self.assertEqual(len(response.json()["scenarios"]), 5)
            self.assertEqual(self.client.get(url+"/export?format=json").json()["lab_id"], "lab-01")
            self.assertEqual(self.client.get("/api/v1/controls").json()["matching_reports"], 1)
            self.assertEqual(self.client.put(f"/api/v1/retention/pins/{SAME_ID}", headers=headers,
                                             json={"pinned": True}).status_code, 200)
        assert_legacy()
        self.assertEqual(self.client.get(f"/api/v1/runs/{SAME_ID}/evidence").status_code, 409)
        self.manager.latest = self.manager.latest.model_copy(update={
            "status": "pass", "exit_code": 0, "evidence_path": adapter.evidence_path(SAME_ID)})
        assert_legacy()
        active = self.client.get(f"/api/v1/runs/{SAME_ID}/evidence").json()
        self.assertEqual((active["lab_id"], len(active["scenarios"])), ("lab-05", 11))
        self.assertEqual(self.client.get(url+"/detail", headers={"Origin": "https://untrusted.example"}).status_code, 403)
        self.assertEqual(self.get("lab-05").status_code, 200)

    def test_legacy_cleanup_and_activation_never_include_native_pairs_even_on_id_collision(self):
        # Actual native pairs (including failed and interrupted guided cases) are
        # unchanged while an explicitly activated legacy policy removes its own report.
        native_before = {p.relative_to(self.root): p.read_bytes()
                         for p in self.root.glob("lab-*/*/*.json")}
        self.assertGreater(len(native_before), 12)
        newer = "e"*32
        evidence.save(new_report(newer, ["pass"]*5, recorded_at="2026-12-19T00:00:00Z"), self.root/"evidence")
        store = SettingsStore(self.root)
        store.update(UpdateSettings(expected_revision=0, evidence_retention=DEFAULTS.evidence_retention.model_copy(
            update={"enabled": True, "max_saved_runs": 1})))
        adapter = ADAPTERS["lab-05"]
        self.manager.latest = Run(run_id=SAME_ID, lab_id=adapter.lab_id, project=adapter.project_prefix+SAME_ID,
                                 status="pass", exit_code=0, evidence_path=adapter.evidence_path(SAME_ID),
                                 started_at="2026-12-20T00:00:00Z", reason="Test")
        url = "/api/v1/retention"
        preview = self.client.get(url+"/preview").json()
        self.assertEqual(preview["saved_reports"], 2)
        self.assertEqual([row["run_id"] for row in preview["candidates"]], [SAME_ID])
        headers = {"Origin": "http://localhost:8090", "X-EAS-Action": "activate-retention"}
        self.assertEqual(self.client.post(url+"/activate", headers=headers,
                                         json={"preview_token": preview["preview_token"]}).status_code, 200)
        retention.after_completed_run(self.root, self.manager.latest)
        self.assertTrue((self.root/"evidence"/(SAME_ID+".json")).exists())
        self.assertFalse((self.root/"retention-audit.jsonl").exists())
        preview = self.client.get(url+"/preview").json()
        headers["X-EAS-Action"] = "cleanup-evidence"
        cleaned = self.client.post(url+"/cleanup", headers=headers, json={"preview_token": preview["preview_token"]})
        self.assertEqual(cleaned.status_code, 200, cleaned.text)
        self.assertEqual(cleaned.json()["removed_run_ids"], [SAME_ID])
        self.assertEqual(native_before, {p.relative_to(self.root): p.read_bytes()
                                        for p in self.root.glob("lab-*/*/*.json")})
        self.assertEqual(self.get("lab-05").status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/evidence/{SAME_ID}/detail").status_code, 404)
        self.assertEqual(self.client.get(f"/api/v1/evidence/{SAME_ID}/export?format=json").status_code, 404)
        headers["X-EAS-Action"] = "pin-evidence"
        self.assertEqual(self.client.put(url+f"/pins/{SAME_ID}", headers=headers, json={"pinned": True}).status_code, 404)
        self.assertEqual(self.client.put(url+f"/pins/lab-05/{SAME_ID}", headers=headers, json={"pinned": True}).status_code, 404)

    def scoped_coverage(self, **params):
        response = self.client.get("/api/v1/controls/multi-lab", params=params)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    def test_scoped_coverage_real_pairs_with_equal_http_failure_and_guided_interruption(self):
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*.json")}
        page = self.scoped_coverage()
        self.assertEqual(page["control_effectiveness"], "not_assessed")
        self.assertEqual(len(page["controls"]), 71)
        self.assertEqual(sum(bool(c["scenarios"]) for c in page["controls"]), 32)
        sources = {s["lab_id"]: s for s in page["sources"]}
        self.assertEqual(sum(s["scenario_count"] for s in sources.values()), 127)
        self.assertEqual(sum(s["matching_reports"] for s in sources.values()), 9)
        scenarios = {(s["lab_id"], s["scenario_id"]): s for c in page["controls"] for s in c["scenarios"]}
        self.assertEqual(len(scenarios), 127)
        fail = scenarios["lab-10", "orphan-trigger"]["latest_attempt"]
        self.assertEqual((fail["outcome"], fail["expected"], fail["actual"], fail["run_id"]),
                         ("fail", 403, 403, FAIL_ID))
        self.assertEqual(fail["validation_scope"], "native_report_pair")
        self.assertTrue(all(c["coverage"] == "assertion_failed" for c in page["controls"]
                            if any((s["lab_id"], s["scenario_id"]) == ("lab-10", "orphan-trigger")
                                   for s in c["scenarios"])))
        guided = [s for (lab, _), s in scenarios.items() if lab == "lab-06"]
        self.assertTrue(all(s["latest_attempt"]["run_id"] == GUIDED_ID for s in guided))
        self.assertTrue(all(s["latest_attempt"]["guided"] is True for s in guided))
        self.assertTrue(all(s["latest_result"]["run_id"] == SAME_ID for s in guided))
        self.assertTrue(all(s["latest_result"]["outcome"] == "pass" for s in guided))
        self.assertTrue(all(s["latest_attempt"]["outcome"] in ("not_run", "error") for s in guided))
        self.assertEqual(before, {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*.json")})
        legacy = self.client.get("/api/v1/controls").json()
        self.assertEqual(legacy["matching_reports"], 1)
        self.assertEqual(sum(c["coverage"] == "assertions_passed" for c in legacy["controls"]), 6)

    def test_scoped_coverage_empty_and_selected_lab_semantics(self):
        # Since every current mapped scenario now has a validated passing result,
        # the complete happy-path scope shows 32 mapped controls, not 71.
        for lab_id, ident in (("lab-10", FAIL_ID), ("lab-06", GUIDED_ID)):
            for folder in ("evidence", "observations"):
                (self.root/lab_id/folder/(ident+".json")).unlink()
        all_labs = self.scoped_coverage()
        self.assertEqual(sum(c["coverage"] == "assertions_passed" for c in all_labs["controls"]), 32)
        self.assertEqual(sum(c["coverage"] == "untested" for c in all_labs["controls"]), 39)
        lab = self.scoped_coverage(lab_id="lab-05")
        self.assertEqual(len(lab["sources"]), 1)
        self.assertEqual(lab["sources"][0]["scenario_count"], 11)
        self.assertTrue(all(s["lab_id"] == "lab-05" for c in lab["controls"] for s in c["scenarios"]))
        self.assertTrue(all(c["coverage"] == "assertions_passed" for c in lab["controls"] if c["scenarios"]))
        with TemporaryDirectory() as empty:
            with patch("dashboard.backend.runs.manager", Manager(empty)):
                page = self.scoped_coverage()
                self.assertEqual(len(page["controls"]), 71)
                self.assertTrue(all(c["coverage"] == "untested" for c in page["controls"]))
                self.assertEqual(list(Path(empty).iterdir()), [])
        self.assertEqual(self.client.get("/api/v1/controls/multi-lab?lab_id=lab-02").status_code, 422)
        self.assertEqual(self.client.get("/api/v1/controls/multi-lab", headers={
            "Origin": "https://untrusted.example"}).status_code, 403)

    def test_scoped_coverage_invalid_pending_and_manifest_mismatch_are_not_passes(self):
        # Keep the current valid Lab 05 pair alongside an orphan to demonstrate
        # that a valid historical pass cannot establish current complete coverage.
        orphan = self.root/"lab-05"/"observations"/("d"*32+".json")
        shutil.copyfile(self.root/"lab-05"/"observations"/(SAME_ID+".json"), orphan)
        page = self.scoped_coverage(lab_id="lab-05")
        self.assertEqual(page["sources"][0]["invalid_reports"], 1)
        self.assertTrue(all(c["coverage"] == "incomplete" for c in page["controls"] if c["scenarios"]))
        self.assertTrue(all(s["source_unresolved"] and s["latest_attempt"]["outcome"] == "pass"
                            for c in page["controls"] for s in c["scenarios"]))
        adapter = ADAPTERS["lab-07"]
        self.manager.marker.write_text(json.dumps({"project": adapter.project_prefix+SAME_ID, "run_id": SAME_ID}))
        pending = self.scoped_coverage(lab_id="lab-07")
        self.assertEqual(pending["sources"][0]["pending_reports"], 1)
        self.assertTrue(all(c["coverage"] == "incomplete" for c in pending["controls"] if c["scenarios"]))
        self.assertTrue(all(s["latest_attempt"] is None for c in pending["controls"] for s in c["scenarios"]))
        self.manager.marker.unlink()
        path = self.root/"evidence"/(SAME_ID+".json")
        data = json.loads(path.read_text())
        data["manifest_sha256"] = "1"*64
        path.write_text(json.dumps(data), encoding="utf-8")
        legacy = self.scoped_coverage(lab_id="lab-01")
        self.assertEqual(legacy["sources"][0]["manifest_mismatch_reports"], 1)
        self.assertTrue(all(c["coverage"] == "untested" for c in legacy["controls"]))
        self.mutate("lab-08", "evidence", lambda row: row.update(manifest_sha256="1"*64))
        native = self.scoped_coverage(lab_id="lab-08")
        self.assertEqual(native["sources"][0]["invalid_reports"], 1)
        self.assertTrue(all(c["coverage"] == "incomplete" for c in native["controls"] if c["scenarios"]))

    def test_scoped_coverage_scan_bounds_contract_drift_and_marker_failure(self):
        url = "/api/v1/controls/multi-lab"
        with patch("dashboard.backend.multi_lab_history.MAX_CANDIDATES", 1):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 503)
            self.assertIn("scan limits", response.json()["detail"])
            self.assertEqual(self.client.get(url+"?lab_id=lab-05").status_code, 200)
        from dashboard.backend.multi_lab_coverage import load_contracts
        contracts = load_contracts("lab-05")
        with patch("dashboard.backend.multi_lab_coverage.load_contracts", side_effect=[contracts, {}]):
            self.assertEqual(self.client.get(url+"?lab_id=lab-05").status_code, 503)
        self.manager.marker.write_text("invalid marker")
        self.assertEqual(self.client.get(url).status_code, 503)

    def test_file_identity_and_hardlink_rejection(self):
        path = self.root/"lab-08"/"evidence"/(SAME_ID+".json")
        from dashboard.backend.multi_lab_history import file_identity
        original = path.lstat()
        def changed_identity(info):
            identity = file_identity(info)
            if info.st_ino == original.st_ino and changed_identity.calls:
                return (*identity[:-1], identity[-1]+1)
            if info.st_ino == original.st_ino:
                changed_identity.calls += 1
            return identity
        changed_identity.calls = 0
        with patch("dashboard.backend.multi_lab_history.file_identity", side_effect=changed_identity):
            self.assertEqual(self.get("lab-08").status_code, 422)
        try:
            os.link(path, path.with_suffix(".bak"))
        except OSError:
            self.skipTest("Hardlinks unsupported in this environment")
        self.assertEqual(self.get("lab-08").status_code, 422)

    def test_linked_file_or_directory_rejected(self):
        path = self.root/"lab-08"/"observations"/(SAME_ID+".json")
        target = path.with_suffix(".bak")
        path.rename(target)
        try:
            path.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unsupported in this environment")
        self.assertEqual(self.get("lab-08").status_code, 422)
        path.unlink()
        target.rename(path)
        parent = path.parent
        backup = parent.with_name("backup")
        parent.rename(backup)
        parent.symlink_to(backup, target_is_directory=True)
        self.assertEqual(self.client.get(URL).status_code, 503)
        self.assertEqual(self.get("lab-08").status_code, 503)


if __name__ == "__main__":
    unittest.main()
