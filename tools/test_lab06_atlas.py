"""E02 design reference trace is independent from executed evidence."""
from copy import deepcopy
import unittest
from tools import validate_lab06_atlas as trace, validate_mitre_atlas as atlas
from tools.run_approval_lab import MANIFEST
from tools.validate_manifest import load_manifest


class Lab06AtlasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = trace.load()
        cls.pack, cls.review, _ = atlas.load()
        cls.manifest = load_manifest(MANIFEST)
        cls.raw = MANIFEST.read_bytes()

    def test_exact_two_techniques_and_all_scenarios(self):
        self.assertEqual({x["technique_id"] for x in self.doc["scenario_links"]},
                         {"AML.T0067.002", "AML.T0101"})
        self.assertEqual(len(self.doc["scenario_links"]), 16)
        self.assertEqual(len({x["scenario_id"] for x in self.doc["scenario_links"]}), 16)

    def test_no_inferred_control_or_run(self):
        for key, value in (("run_id", "fake"), ("control_ids", ["MEM-01"]), ("technique_id", "AML.T0051.001")):
            changed = deepcopy(self.doc)
            changed["scenario_links"][0][key] = value
            with self.assertRaises(ValueError):
                trace.validate(changed, self.manifest, self.raw, self.pack, self.review)

    def test_manifest_or_review_drift_rejected(self):
        with self.assertRaises(ValueError):
            trace.validate(self.doc, self.manifest, self.raw+b"\n", self.pack, self.review)
        changed = deepcopy(self.review)
        changed["validation_candidates"][1]["status"] = "implemented"
        with self.assertRaises(ValueError):
            trace.validate(self.doc, self.manifest, self.raw, self.pack, changed)


if __name__ == "__main__":
    unittest.main()
