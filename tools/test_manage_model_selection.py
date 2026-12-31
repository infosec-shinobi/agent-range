"""Terminal-only owner workflow; controlled local POSIX storage."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


@unittest.skipUnless(os.name == "posix", "private POSIX owner storage; Windows ACL unqualified")
class ModelSelectionCliTests(unittest.TestCase):
    def test_independent_owner_processes_edit_reopen_and_audit(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve() / "private-sentinel"
            def invoke(action, scope="scope-sentinel", document=None):
                result = subprocess.run([
                    sys.executable, "-m", "tools.manage_model_selection", "--root",
                    str(root), "--scope", scope, action,
                ], input=document or b"", capture_output=True, timeout=15, check=False)
                self.assertEqual(result.stderr, b"")
                self.assertNotIn(b"private-sentinel", result.stdout)
                self.assertNotIn(b"scope-sentinel", result.stdout)
                return result.returncode, json.loads(result.stdout)

            def document(revision=0):
                return json.dumps({
                    "schema_version": 1, "scope_id": "scope-sentinel",
                    "expected_revision": revision, "gateway": "litellm",
                    "upstream": "synthetic", "opt_in": True,
                }).encode()

            self.assertEqual(invoke("show")[0], 1)
            self.assertFalse(root.exists())
            code, output = invoke("init")
            self.assertEqual((code, output["selection"]["revision"]), (0, 0))
            self.assertEqual(invoke("edit", document=document())[0], 0)
            code, output = invoke("show")
            self.assertEqual((code, output["selection"]["revision"]), (0, 1))
            self.assertEqual(invoke("edit", document=document())[1]["reason"], "revision_conflict")
            self.assertEqual(invoke("show", scope="other")[0], 1)
            self.assertEqual(invoke("edit", document=b"x"*2049)[0], 1)
            code, output = invoke("history")
            self.assertEqual(code, 0)
            self.assertEqual([r["revision"] for r in output["history"]], [0, 1])
            self.assertEqual([r["gateway"] for r in output["history"]], ["none", "litellm"])
            self.assertEqual(invoke("init")[0], 1)
            self.assertEqual(invoke("show")[1]["selection"]["revision"], 1)


if __name__ == "__main__":
    unittest.main()
