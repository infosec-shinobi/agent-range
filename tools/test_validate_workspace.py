"""Validation report semantics, without running the full suites recursively."""
import contextlib
from importlib import metadata
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import validate_workspace as v


TAP = """# tests 5
# suites 1
# pass 3
# fail 0
# cancelled 0
# skipped 1
# todo 1
"""
COUNTS = dict(tests_run=5, failures=0, errors=0, skipped=2,
              expected_failures=0, unexpected_successes=0)


def python_output(**changes):
    return v.MARKER + json.dumps({**COUNTS, **changes}) + "\n"


class ValidationTests(unittest.TestCase):
    def check(self, result, parser=v.parse_python_counts):
        with patch.object(v, "invoke", return_value=result), contextlib.redirect_stdout(io.StringIO()):
            return v.check_result("test", ["fixed"], parser=parser)

    def test_observation_opt_in_flags_are_explicitly_removed(self):
        self.assertTrue({"EAS_RUN_OBSERVATION_INTEGRATION",
                         "EAS_RUN_SPIRE_OBSERVATION_INTEGRATION",
                         "EAS_RUN_OBSERVATION_ISOLATION_INTEGRATION"} <= set(v.DOCKER_FLAGS))

    def test_opt_in_flags_removed_only_from_child_environment(self):
        with patch.dict(os.environ, {key: "1" for key in v.DOCKER_FLAGS}):
            env = v.offline_environment()
            self.assertTrue(all(key not in env for key in v.DOCKER_FLAGS))
            self.assertTrue(all(os.environ[key] == "1" for key in v.DOCKER_FLAGS))
            self.assertEqual(env["PYTHONUTF8"], "1")

    def test_python_summary_pass_and_skips_without_raw_logs(self):
        result = self.check(subprocess.CompletedProcess([], 0, "secret diagnostic\n" + python_output()))
        self.assertEqual(result["status"], "pass_with_skips")
        self.assertEqual(result["counts"]["passed"], 3)
        self.assertNotIn("secret", json.dumps(result))

    def test_python_failure_and_unexpected_success_fail_even_zero_exit(self):
        for changes in ({"failures": 2}, {"errors": 1}, {"unexpected_successes": 1}):
            with self.subTest(changes=changes):
                result = self.check(subprocess.CompletedProcess([], 0, python_output(**changes)))
                self.assertEqual(result["status"], "fail")
                self.assertNotIn("passed", result["counts"])
        self.assertEqual(self.check(subprocess.CompletedProcess([], 1, python_output()))["status"], "fail")

    def test_all_skipped_is_not_a_pass(self):
        for output, parser in ((python_output(skipped=5), v.parse_python_counts),
                               (TAP.replace("# pass 3", "# pass 0").replace("# skipped 1", "# skipped 4"),
                                v.parse_node_counts)):
            self.assertEqual(self.check(subprocess.CompletedProcess([], 0, output), parser)["reason"],
                             "no_passing_tests")

    def test_unittest_summary_missing_malformed_empty_or_duplicate(self):
        for output in ("OK", v.MARKER + "null", python_output(tests_run=0),
                       python_output(skipped=6), python_output(errors=True),
                       python_output() * 2):
            row = self.check(subprocess.CompletedProcess([], 0, output))
            self.assertEqual((row["status"], row["reason"]), ("fail", "invalid_test_summary"))

    def test_tap_summary_actual_counts_crlf_empty_failed_or_duplicate(self):
        row = self.check(subprocess.CompletedProcess([], 0, TAP.replace("\n", "\r\n")), v.parse_node_counts)
        self.assertEqual((row["status"], row["counts"]["passed"]), ("pass_with_skips", 3))
        bad = TAP.replace("# pass 3", "# pass 2").replace("# fail 0", "# fail 1")
        self.assertEqual(self.check(subprocess.CompletedProcess([], 0, bad), v.parse_node_counts)["status"], "fail")
        for output in ("", TAP * 2, TAP.replace("# tests 5", "# tests 0"),
                       TAP.replace("# tests 5", "# tests 6")):
            self.assertEqual(self.check(subprocess.CompletedProcess([], 0, output), v.parse_node_counts)["reason"],
                             "invalid_test_summary")

    def test_timeout_and_unavailable_process_fail(self):
        for exc, reason in ((subprocess.TimeoutExpired([], 1), "timeout"), (OSError(), "process_unavailable")):
            with patch.object(v, "invoke", side_effect=exc), contextlib.redirect_stdout(io.StringIO()):
                row = v.check_result("test", ["fixed"])
            self.assertEqual((row["status"], row["reason"]), ("fail", reason))

    def test_timeout_keeps_only_bounded_unittest_identity_not_counts_or_diagnostics(self):
        partial = (b"test_first (test_alpha.SomeTests.test_first) ... ok\r\n"
                   b"sensitive diagnostic value\r\n"
                   b"test_second (test_beta.OtherTests.test_second) ... "
                   b"sensitive traceback\n" + python_output().encode())
        console = io.StringIO()
        with (patch.object(v, "invoke", side_effect=subprocess.TimeoutExpired([], 600, output=partial)),
              contextlib.redirect_stdout(console)):
            row = v.check_result("python_backend", ["fixed"], parser=v.parse_python_counts)
        self.assertEqual((row["status"], row["reason"], row["exit_code"]), ("fail", "timeout", None))
        self.assertEqual(row["last_started_test"], "test_beta.OtherTests.test_second")
        self.assertNotIn("counts", row)
        self.assertNotIn("sensitive", json.dumps(row) + console.getvalue())

    def test_timeout_diagnostic_ignores_non_matching_output(self):
        for output in (None, "secret diagnostic", b"test_name (test_mod.Class.different) ... ",
                       "test_name (test_mod.Class.test_name) no start",
                       "test_name (test_mod.In valid.test_name) ... "):
            self.assertIsNone(v.last_started_python_test(output))
        with (patch.object(v, "invoke", side_effect=subprocess.TimeoutExpired([], 600,
                    output="test_name (test_mod.Class.test_name) ... ")),
              contextlib.redirect_stdout(io.StringIO())):
            row = v.check_result("frontend_tests", ["fixed"], parser=v.parse_node_counts)
        self.assertNotIn("last_started_test", row)

    def test_lock_platform_markers_and_version_mismatch(self):
        lock = 'example==1.0\nwinonly==2.0; sys_platform == "win32"'
        installed = {"example": "1.0", "winonly": "2.0"}
        for version, system in (((3, 13), "win32"), ((3, 13), "linux"), ((3, 13), "darwin"), ((3, 14), "linux")):
            self.assertEqual(v.python_lock_issues(lock, version, system, installed.__getitem__), [])
        self.assertEqual(v.python_lock_issues("example==2.0", (3, 13), "linux", installed.__getitem__),
                         ["example: version differs from lock"])

    def test_minimum_python_and_removed_legacy_marker(self):
        for version in ((3, 10), (3, 11), (3, 12)):
            self.assertEqual(v.python_lock_issues("a==1", version, "linux", lambda _: "1"),
                             [v.PYTHON_REQUIRED])
        self.assertIn("Unsupported lock marker", v.python_lock_issues(
            'old==1; python_version < "3.11"', (3, 13), "linux", lambda _: "1"))

    def test_lock_missing_duplicate_and_unsupported_syntax_fail(self):
        def missing(_):
            raise metadata.PackageNotFoundError()
        self.assertEqual(v.python_lock_issues("a==1", (3, 13), "linux", missing), ["a: missing"])
        for lock in ("", "# comment", "a>=1", 'a==1; mystery == "value"', "a==1\na==1"):
            self.assertTrue(v.python_lock_issues(lock, (3, 13), "linux", lambda _: "1"))

    def test_matrix_does_not_render_untested_or_failed_build_as_pass(self):
        state = {"commit": "a" * 40, "dirty": False}

        def result(ident, *args, **kwargs):
            return {"id": ident, "status": "fail" if ident == "frontend_build" else "pass"}

        with (patch.object(v, "revision", return_value=state),
              patch.object(v, "probe", side_effect=["v22.14.0", "10.9.2"]),
              patch.object(v.shutil, "which", return_value="npm"),
              patch.object(v, "check_result", side_effect=result) as call):
            report = v.validate("powershell-7")
        self.assertFalse(report["passed"])
        self.assertEqual(report["checks"][-1]["status"], "not_run")
        self.assertNotIn("packaged_asgi_smoke", [args.args[0] for args in call.call_args_list])
        self.assertTrue(all(row["status"] == "not_run" for row in report["manual_checks"]))
        self.assertFalse(report["docker_opt_in"])
        self.assertEqual(report["platform"]["shell_declared"], "powershell-7")

    def test_missing_node_and_revision_change_fail(self):
        state = {"commit": "a" * 40, "dirty": False}
        changed = {"commit": "b" * 40, "dirty": False}
        with (patch.object(v, "revision", side_effect=[state, changed]),
              patch.object(v, "probe", return_value=None),
              patch.object(v.shutil, "which", return_value=None),
              patch.object(v, "check_result", side_effect=lambda ident, *a, **kw: {"id": ident, "status": "pass"})):
            report = v.validate("bash")
        self.assertFalse(report["passed"])
        self.assertEqual([row["status"] for row in report["checks"][-3:]], ["not_run"] * 3)

    def test_report_exclusive_write_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "validation.json"
            v.write_report(path, {"passed": False})
            with self.assertRaises(FileExistsError):
                v.write_report(path, {"passed": True})
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"passed": False})

    def test_asset_parser_selects_only_module_and_stylesheet(self):
        parser = v.AssetLinks()
        parser.feed('<script type="module" src="/assets/a.js"></script>'
                    '<link rel="stylesheet" href="/assets/a.css">'
                    '<link rel="icon" href="/logo.svg">')
        self.assertEqual(parser.paths, ["/assets/a.js", "/assets/a.css"])


if __name__ == "__main__":
    unittest.main()
