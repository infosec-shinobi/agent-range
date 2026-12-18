"""E03 design-only ATLAS links remain distinct from executed evidence."""
from copy import deepcopy
import unittest

from tools import validate_lab07_atlas as trace, validate_mitre_atlas as atlas
from tools.run_context_lab import MANIFEST
from tools.validate_manifest import load_manifest


class Lab07AtlasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = trace.load()
        cls.pack, cls.review, _ = atlas.load()
        cls.manifest = load_manifest(MANIFEST)
        cls.raw = MANIFEST.read_bytes()

    def test_all_candidates_techniques_and_scenarios(self):
        self.assertEqual({x["technique_id"] for x in self.doc["scenario_links"]}, trace.TECHNIQUES)
        self.assertEqual({x["candidate_id"] for x in self.doc["scenario_links"]}, set(trace.CANDIDATES))
        self.assertEqual(len(self.doc["scenario_links"]), 26)
        self.assertEqual(len({x["scenario_id"] for x in self.doc["scenario_links"]}), 22)

    def test_no_inferred_control_candidate_or_run(self):
        for key, value in (("run_id", "fake"), ("control_ids", ["MEM-01"]), ("candidate_id", "ATLAS-L04"),
                           ("technique_id", "AML.T0051.001")):
            changed = deepcopy(self.doc)
            changed["scenario_links"][0][key] = value
            with self.assertRaises(ValueError):
                trace.validate(changed, self.manifest, self.raw, self.pack, self.review)

    def test_manifest_or_review_drift_rejected(self):
        with self.assertRaises(ValueError):
            trace.validate(self.doc, self.manifest, self.raw+b"\n", self.pack, self.review)
        changed = deepcopy(self.review)
        changed["validation_candidates"][2]["status"] = "implemented"
        with self.assertRaises(ValueError):
            trace.validate(self.doc, self.manifest, self.raw, self.pack, changed)


if __name__ == "__main__":
    unittest.main()
