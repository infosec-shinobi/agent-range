"""Closed reporting, independent fixed regression witnesses, no inferred qualification."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import model_security_report as r

REV = {"commit": "a"*40, "dirty": False}


class ReportTests(unittest.TestCase):
    def test_fixed_group_members_are_actual_exact_tests(self):
        seen = set()
        for group in r.GROUPS.values():
            self.assertTrue(group.tests)
            for name in group.tests:
                self.assertNotIn(name, seen)
                seen.add(name)
                suite = unittest.defaultTestLoader.loadTestsFromName(name)
                self.assertEqual([test.id() for test in suite], [name])
        self.assertEqual(set(r.LIVE), set(r.P))

    def test_actual_disabled_group_subprocess(self):
        result = r._group_results("disabled_default")
        self.assertEqual(set(result), set(r.GROUPS["disabled_default"].tests))
        self.assertEqual(set(result.values()), {"controlled_pass"})

    def test_child_distinguishes_failed_skipped_and_expected_failure(self):
        class Fixture(unittest.TestCase):
            def test_pass(self):
                pass

            def test_failure(self):
                self.fail("private-failure")

            def test_skip(self):
                self.skipTest("private-skip")

            @unittest.expectedFailure
            def test_expected(self):
                self.fail("private-expected")

            def test_subtest(self):
                with self.subTest(secret="private-subtest"):
                    self.fail("private-failure")

        cases = [Fixture(name) for name in ("test_pass", "test_failure", "test_skip",
                                           "test_expected", "test_subtest")]
        group = r.Group((r.P.OFFLINE,), tuple(case.id() for case in cases), "test")
        with patch.object(unittest.defaultTestLoader, "loadTestsFromName",
                          side_effect=[unittest.TestSuite([case]) for case in cases]):
            result = r._run_tests(group)
        self.assertEqual(list(result.values()), ["controlled_pass", "controlled_failure",
            "unavailable", "unavailable", "controlled_failure"])
        self.assertNotIn("private-", json.dumps(result))

    def test_result_parser_rejects_unknown_extra_duplicate_and_missing(self):
        group = r.GROUPS["disabled_default"]
        name = group.tests[0]
        normal = json.dumps({name: "controlled_pass"})
        private = "private-key-prompt-response"
        for raw in ("", r.MARKER + "{}", r.MARKER + json.dumps({name: private}),
                    r.MARKER + json.dumps({name: "controlled_pass", private: "controlled_pass"}),
                    r.MARKER + normal + "\n" + r.MARKER + normal,
                    r.MARKER + '{"'+name+'":"controlled_pass","'+name+'":"controlled_pass"}'):
            with patch.object(r.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, raw.encode())):
                self.assertEqual(r._group_results("disabled_default"), {name: "unavailable"})
        for failure in (OSError(private), subprocess.TimeoutExpired(private, 1)):
            with patch.object(r.subprocess, "run", side_effect=failure):
                self.assertEqual(r._group_results("disabled_default"), {name: "unavailable"})
        with patch.object(r.subprocess, "run", return_value=subprocess.CompletedProcess([], 4,
                          (r.MARKER+normal).encode())):
            self.assertEqual(r._group_results("disabled_default"), {name: "unavailable"})
        with patch.object(r.subprocess, "run", return_value=subprocess.CompletedProcess([], 0,
                          (private + "\n" + r.MARKER + normal).encode())):
            self.assertEqual(r._group_results("disabled_default"), {name: "controlled_pass"})

    @staticmethod
    def outcomes(gid):
        return dict.fromkeys(r.GROUPS[gid].tests, "controlled_pass")

    def test_no_inherited_matches_or_runtime_qualification(self):
        def outcomes(gid):
            values = self.outcomes(gid)
            if gid == "real_credentials":
                values[next(iter(values))] = "unavailable"
            if gid == "gateway_recovery":
                values[next(iter(values))] = "controlled_failure"
            return values

        with patch.object(r, "revision", return_value=REV), patch.object(r, "_group_results", side_effect=outcomes):
            report = r.run_controlled()
        self.assertEqual(report["checks"]["real_credentials"]["status"], "unavailable")
        self.assertEqual(report["checks"]["gateway_recovery"]["status"], "controlled_failure")
        self.assertEqual(report["checks"]["gateway_authority"]["status"], "controlled_pass")
        self.assertEqual(report["qualification"], "not_assessed")
        self.assertEqual(report["default"], "no_model")
        self.assertNotIn("passed", report)
        self.assertNotIn("score", report)
        for p in r.P:
            row = report["profiles"][p.value]
            self.assertEqual(row["qualification"], "not_assessed")
            self.assertTrue(all(v == "not_assessed" for v in row["runtime_checks"].values()))
            witnesses = row["regression_witnesses"]
            self.assertEqual(set(witnesses), {gid for gid, group in r.GROUPS.items() if p in group.profiles})
        self.assertEqual(report["profiles"]["no_model"]["common_case_applicability"]["authorized"], "not_applicable")
        self.assertNotIn("real_budget", report["profiles"]["offline_synthetic"]["regression_witnesses"])

    def test_changed_or_unknown_revision_invalidates_success_but_not_failure(self):
        for second in ({"commit": "b"*40, "dirty": False}, {"commit": None, "dirty": False}):
            def outcomes(gid):
                values = self.outcomes(gid)
                if gid == "gateway_recovery":
                    values[next(iter(values))] = "controlled_failure"
                return values
            with patch.object(r, "revision", side_effect=[REV, second]), patch.object(r, "_group_results", side_effect=outcomes):
                result = r.run_controlled()
            self.assertEqual(result["revision_observation"], "unavailable_or_changed")
            self.assertEqual(result["checks"]["gateway_recovery"]["status"], "controlled_failure")
            self.assertEqual(result["checks"]["disabled_default"]["status"], "unavailable")
            self.assertNotIn("controlled_pass", json.dumps(result))

    def test_dirty_candidate_is_explicit_not_qualified(self):
        with patch.object(r, "revision", return_value=REV | {"dirty": True}), patch.object(r, "_group_results", side_effect=self.outcomes):
            result = r.run_controlled()
        self.assertTrue(result["revision"]["dirty"])
        self.assertEqual(result["qualification"], "not_assessed")

    def test_cli_explicit_only_exclusive_and_unavailable_nonzero(self):
        with redirect_stderr(io.StringIO()):
            for args in ([], ["--live"], ["--controlled", "--endpoint", "https://example.invalid"]):
                with self.assertRaises(SystemExit):
                    r.main(args)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            with patch.object(r, "run_controlled", return_value={"checks": {"fixed": {"status": "unavailable"}}}) as run:
                self.assertEqual(r.main(["--controlled", "--report", str(path)]), 1)
                self.assertEqual(json.loads(path.read_text()), run.return_value)
                if r.os.name == "posix":
                    self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                with redirect_stderr(io.StringIO()):
                    self.assertEqual(r.main(["--controlled", "--report", str(path)]), 1)
                run.assert_called_once()
            with patch.object(r, "run_controlled", return_value={"checks": {"fixed": {"status": "controlled_pass"}}}), redirect_stdout(io.StringIO()) as out:
                self.assertEqual(r.main(["--controlled"]), 0)
                self.assertEqual(json.loads(out.getvalue())["checks"]["fixed"]["status"], "controlled_pass")


if __name__ == "__main__":
    unittest.main()
