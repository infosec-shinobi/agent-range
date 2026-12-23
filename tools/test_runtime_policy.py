"""Older interpreters must not run setup, validation or audit."""
import contextlib
import io
import unittest
from unittest.mock import patch

from dashboard import launch
from tools import audit_dependencies, runtime_policy, validate_workspace


class RuntimePolicyTests(unittest.TestCase):
    def test_minimum_is_312_not_a_maximum(self):
        for version in ((3, 10), (3, 11)):
            with patch.object(runtime_policy.sys, "version_info", version):
                with self.assertRaisesRegex(RuntimeError, "Python 3.12"):
                    runtime_policy.require_python()
        for version in ((3, 12), (3, 13), (3, 14), (4, 0)):
            self.assertTrue(runtime_policy.supported_python(version))

    def test_older_launch_refuses_before_setup(self):
        with (patch.object(launch.sys, "version_info", (3, 11)),
              patch.object(launch.sys, "argv", ["launch.py", "--setup"]),
              patch.object(launch, "run") as run,
              contextlib.redirect_stderr(io.StringIO()) as stream,
              self.assertRaises(SystemExit) as error):
            launch.main()
        self.assertEqual(error.exception.code, 2)
        self.assertIn("Python 3.12", stream.getvalue())
        run.assert_not_called()

    def test_older_validator_and_auditor_refuse_before_work(self):
        for module in (validate_workspace, audit_dependencies):
            with (patch.object(module.sys, "version_info", (3, 11)),
                  patch.object(module.sys, "argv", ["command"]),
                  patch.object(module, "validate") as validate,
                  contextlib.redirect_stderr(io.StringIO()) as stream,
                  self.assertRaises(SystemExit) as error):
                module.main()
            self.assertEqual(error.exception.code, 2)
            self.assertIn("Python 3.12", stream.getvalue())
            validate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
