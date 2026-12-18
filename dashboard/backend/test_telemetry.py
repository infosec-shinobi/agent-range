"""E05: actual run projection, negative audit and evidence access tests."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from dashboard.backend import telemetry as api
from dashboard.backend.main import app
from tools import run_telemetry_lab as lab

BASE = "/api/v1/telemetry/lab-08/runs"


class TraceExplorerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = tempfile.TemporaryDirectory()
        code, cls.saved_run, cls.report = lab.run(output=Path(cls.source.name), print_results=False)
        if code != 0:
            raise AssertionError("Native lab failed")
        cls.ident = cls.saved_run["run_id"]

    @classmethod
    def tearDownClass(cls):
        cls.source.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)/"lab-08"
        shutil.copytree(self.source.name, self.root)
        self.patcher = patch.object(api, "OUTPUT", self.root)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.url = BASE+"/"+self.ident

    def path(self, folder):
        return self.root/folder/(self.ident+".json")

    def write(self, folder, data):
        self.path(folder).write_text(json.dumps(data), encoding="utf-8")

    def test_real_projection_and_export(self):
        result = self.client.get(self.url)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.headers["cache-control"], "no-store")
        view = result.json()
        self.assertEqual(view["integrity"], "structural_consistency_only")
        self.assertFalse(view["collector_debug_verified"])
        self.assertEqual(view["control_effectiveness"], "not_assessed")
        rows = view["scenarios"]
        self.assertEqual(sum(len(s["expected_spans"]) for s in rows), 52)
        self.assertEqual(sum(len(s["observed"]["spans"]) for s in rows), 50)
        self.assertEqual([s["observed"]["trace_check"]["state"] for s in rows], ["complete"]*6+["incomplete"]*2)
        self.assertEqual([s["outcome"] for s in rows], ["pass"]*8)
        # Denial is a complete trace with no tool expected or invoked.
        denial = rows[1]
        self.assertNotIn("tool.execute", [s["name"] for s in denial["expected_spans"]])
        self.assertEqual(denial["observed"]["state"]["tool_calls"], 0)
        for gap in rows[-2:]:
            self.assertEqual(gap["observed"]["state"]["reads"], 1)
            self.assertEqual(gap["observed"]["trace_check"]["missing"], ["tool.execute"])
            self.assertTrue(gap["observed"]["effects_verified"])
        self.assertEqual(rows[-2]["observed"]["export_stats"]["dropped"], 1)
        self.assertEqual(rows[-1]["observed"]["receiver_rejections"], 1)
        # Export revalidates and contains exactly the dashboard audit projection.
        export = self.client.get(self.url+"/export")
        self.assertEqual(export.status_code, 200)
        self.assertEqual(export.json(), view)
        self.assertIn(self.ident+".json", export.headers["content-disposition"])
        self.assertNotIn("reason", view)
        self.assertNotIn("project", view)

    def test_list_excludes_invalid_and_no_stale_export(self):
        self.assertEqual(self.client.get(BASE).json()["runs"][0]["run_id"], self.ident)
        self.path("observations").unlink()
        self.assertEqual(self.client.get(BASE).json(), {"runs": [], "invalid_pairs": 1, "scan_limit_reached": False})
        for path in (self.url, self.url+"/export"):
            self.assertEqual(self.client.get(path).status_code, 404)

    def test_invalid_run_id_and_origin(self):
        self.assertEqual(self.client.get(BASE+"/not-a-run").status_code, 400)
        self.assertEqual(self.client.get(BASE+"/"+"0"*32).status_code, 400)
        for url in (BASE, self.url, self.url+"/export"):
            self.assertEqual(self.client.get(url, headers={"origin":"https://not-local.invalid"}).status_code, 403)
            self.assertEqual(self.client.get(url, headers={"origin":"http://localhost:8090"}).status_code, 200)

    def test_report_pair_tampering_is_rejected(self):
        for alteration in ("missing", "parent", "foreign", "attribute", "counter", "manifest"):
            run, report = deepcopy(self.saved_run), deepcopy(self.report)
            row = report["observations"][0]
            if alteration == "missing":
                row["spans"].pop()
            elif alteration == "parent":
                row["spans"][0]["parent_span_id"] = "f"*16
            elif alteration == "foreign":
                row["trace_id"] = "f"*32
            elif alteration == "attribute":
                row["spans"][0]["attributes"]["raw_prompt"] = "private"
            elif alteration == "counter":
                row["state"]["reads"] = 0
            else:
                run["manifest_sha256"] = report["manifest_sha256"] = "f"*64
            self.write("evidence", run)
            self.write("observations", report)
            with self.subTest(alteration=alteration):
                self.assertEqual(self.client.get(self.url).status_code, 404)
                self.assertEqual(self.client.get(self.url+"/export").status_code, 404)

    def test_consistent_failed_trace_retains_actual_invalidity(self):
        run, report = deepcopy(self.saved_run), deepcopy(self.report)
        row = report["observations"][0]
        row["spans"][0]["parent_span_id"] = "f"*16
        row["trace_check"] = lab.inspect_trace(lab.CASES[0], self.ident, row["trace_id"], row["spans"])
        self.assertEqual(row["trace_check"]["state"], "invalid")
        row.update(trace_verified=False, outcome="fail")
        run.update(exit_code=1, outcome="fail")
        run["scenarios"][0]["outcome"] = "fail"
        report["observations"] = [row]
        for e in run["scenarios"][1:]:
            e.update(actual=None, outcome="not_run", started_at=None, finished_at=None)
        self.write("evidence", run)
        self.write("observations", report)
        result = self.client.get(self.url)
        self.assertEqual(result.status_code, 200)
        view = result.json()
        self.assertEqual(view["outcome"], "fail")
        obs = view["scenarios"][0]["observed"]
        self.assertFalse(obs["trace_verified"])
        self.assertIn("parent_mismatch", obs["trace_check"]["problems"])
        self.assertEqual(obs["state"]["reads"], 1)
        self.assertTrue(all(s["observed"] is None for s in view["scenarios"][1:]))

    def test_unknown_free_text_is_not_exposed(self):
        run = deepcopy(self.saved_run)
        run["reason"] = "private raw diagnostic"
        run["project"] = "private project name"
        run["scenarios"][0]["reason"] = "private response"
        self.write("evidence", run)
        export = self.client.get(self.url+"/export")
        self.assertEqual(export.status_code, 200)
        self.assertNotIn("private", export.text)

    def test_malformed_and_oversized(self):
        for data in (b"[]", b'{"run_id":"a","run_id":"b"}', b"X"*256001):
            self.path("observations").write_bytes(data)
            self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_symlink_report_and_directory(self):
        original = self.path("observations")
        dest = self.root/"outside.json"
        original.rename(dest)
        try:
            original.symlink_to(dest)
        except OSError:
            self.skipTest("Symbolic links unavailable")
        self.assertEqual(self.client.get(self.url).status_code, 404)
        original.unlink()
        dest.rename(original)
        moved = self.root/"moved"
        (self.root/"evidence").rename(moved)
        (self.root/"evidence").symlink_to(moved, target_is_directory=True)
        self.assertEqual(self.client.get(BASE).status_code, 503)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_bounded_scan_explicit_lookup(self):
        with patch.object(api, "MAX_ENTRIES", 0):
            self.assertTrue(self.client.get(BASE).json()["scan_limit_reached"])
            self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_no_write_route(self):
        self.assertEqual(self.client.post(self.url, json={}).status_code, 405)


if __name__ == "__main__":
    unittest.main()
