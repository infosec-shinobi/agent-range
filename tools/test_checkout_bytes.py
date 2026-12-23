"""Exercise the actual Git checkout conversion boundary for byte-pinned inputs."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CheckoutBytesTests(unittest.TestCase):
    def test_pinned_contracts_survive_autocrlf_checkout(self):
        # Use an isolated index, not the user's checkout or Git configuration.
        # The original Lab 01 manifest is deliberately pinned by byte digest.
        paths = sorted(
            path.relative_to(ROOT)
            for pattern in ("labs/*/manifest.yaml", "labs/*/atlas-trace.json",
                            "docs/frameworks/mitre-atlas/**/*.json", "schemas/*.json")
            for path in ROOT.glob(pattern)
        )
        self.assertIn(Path("labs/01-control-plane/manifest.yaml"), paths)
        self.assertGreaterEqual(len(paths), 7)
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)

            def git(*args):
                subprocess.run(["git", "-c", "core.autocrlf=true", *args],
                               cwd=root, check=True, capture_output=True, timeout=30)

            git("init", "--quiet")
            shutil.copyfile(ROOT / ".gitattributes", root / ".gitattributes")
            for path in paths:
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / path, root / path)
            git("add", "--", ".gitattributes", *(path.as_posix() for path in paths))
            git("checkout-index", "--all", "--prefix=checkout/")
            for path in paths:
                with self.subTest(path=path):
                    self.assertEqual((root / "checkout" / path).read_bytes(),
                                     (ROOT / path).read_bytes())
            raw = (root / "checkout/labs/01-control-plane/manifest.yaml").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),
                             "22507262a3a9c4e92d035dea38288b573f12b418920f9aacfe84eb12ae5f7335")


if __name__ == "__main__":
    unittest.main()
