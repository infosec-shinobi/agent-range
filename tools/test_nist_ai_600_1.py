"""G03 GenAI profile release, source inventory and provenance regressions."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import validate_framework_mapping as mapping
from tools import validate_nist_ai_600_1 as genai


class NistGenAiProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack, cls.register, cls.parent = genai.load()

    def check_changed(self, change, pattern):
        p, r, parent = deepcopy((self.pack, self.register, self.parent))
        change(p, r, parent)
        with self.assertRaisesRegex(ValueError, pattern):
            genai.validate(p, r, parent)

    def test_exact_published_action_inventory(self):
        self.assertEqual(len(self.pack["outcomes"]), 212)
        self.assertEqual(Counter(o["id"][:2] for o in self.pack["outcomes"]),
                         {"GV": 58, "MP": 39, "MS": 72, "MG": 43})
        inventory = {o["id"]: o for o in self.pack["outcomes"]}
        self.assertEqual(inventory["GV-1.1-001"]["source_url"], genai.PDF + "#page=17")
        self.assertEqual(inventory["GV4.3--001"]["source_url"], genai.PDF + "#page=23")
        self.assertNotIn("GV-4.3-001", inventory)
        self.assertEqual(inventory["MS-2.13-001"]["source_url"], genai.PDF + "#page=42")
        self.assertEqual(inventory["MG-4.2-003"]["source_url"], genai.PDF + "#page=49")
        self.assertEqual(inventory["MG-4.3-003"]["source_url"], genai.PDF + "#page=50")
        self.assertEqual(genai.parent_id("GV4.3--001"), "GOVERN 4.3")

    def test_counts_and_no_accepted_alignment(self):
        self.assertEqual(len(self.pack["mappings"]), 164)
        self.assertEqual(len({x["outcome_id"] for x in self.pack["mappings"]}), 83)
        self.assertEqual(len({x["control_id"] for x in self.pack["mappings"]}), 61)
        self.assertEqual(Counter(x["relationship"] for x in self.pack["mappings"]),
                         {"supports": 6, "partially_supports": 158})
        self.assertEqual(Counter(x["disposition"] for x in self.register["action_gaps"]),
                         {"residual_gap_with_draft_links": 83, "no_native_link_proposed": 129})
        self.assertTrue(all(x["review"] == {"status": "draft"} for x in self.pack["mappings"]))
        self.assertEqual(self.register["source_entry_kind"], "suggested_action")
        self.assertEqual(self.register["parent_core_role"], "cross_reference_only")

    def test_current_not_historical(self):
        mapping.load_mapping(genai.PACK)
        with self.assertRaises(ValueError):
            mapping.load_mapping(genai.PACK, historical=True)

    def test_omitted_unlinked_action(self):
        def change(p, r, parent):
            p["outcomes"].pop(0)  # legal obligations intentionally unlinked
            r["pack"] = genai.identity(p)
        self.check_changed(change, "action inventory")

    def test_altered_source_locator(self):
        def change(p, r, parent):
            p["outcomes"][0]["source_url"] = genai.PDF + "#page=18"
            r["pack"] = genai.identity(p)
        self.check_changed(change, "locator mismatch")

    def test_no_silent_correction_of_printed_id(self):
        def change(p, r, parent):
            next(o for o in p["outcomes"] if o["id"] == "GV4.3--001")["id"] = "GV-4.3-001"
            r["pack"] = genai.identity(p)
        self.check_changed(change, "action inventory")

    def test_mismatched_pack_digest(self):
        self.check_changed(lambda p, r, parent: r["pack"].update(sha256="0"*64), "digest mismatch")

    def test_parent_drift_even_if_repin(self):
        def change(p, r, parent):
            parent["outcomes"][0]["title"] += " changed"
            r["parent_core"] = genai.identity(parent)
        self.check_changed(change, "Parent Core revision or catalog drift")

    def test_wrong_parent_even_when_parent_exists(self):
        def change(p, r, parent):
            r["action_gaps"][0]["parent_outcome_id"] = "GOVERN 1.2"
        self.check_changed(change, "Incorrect parent Core cross-reference")

    def test_no_automatic_parent_projection(self):
        self.check_changed(lambda p, r, parent: r.update(parent_core_role="inherit_links"),
                           "Invalid draft review metadata")

    def test_no_link_promotion_even_with_provenance(self):
        def change(p, r, parent):
            p["mappings"][0]["review"] = {"status": "reviewed", "reviewer": "Synthetic fixture",
                                          "reviewed_on": "2026-12-17", "notes": "Fixture only"}
            r["pack"] = genai.identity(p)
        self.check_changed(change, "Draft profile revision cannot promote")

    def test_missing_gap_and_inconsistent_disposition(self):
        self.check_changed(lambda p, r, parent: r["action_gaps"].pop(), "Incomplete")
        self.check_changed(lambda p, r, parent: r["action_gaps"][0].update(
            disposition="residual_gap_with_draft_links"), "Inconsistent gap")

    def test_missing_gap_owner(self):
        self.check_changed(lambda p, r, parent: r["action_gaps"][0].update(suggested_ownership=""),
                           "missing owner")

    def test_report_matches_sources(self):
        self.assertEqual(genai.REPORT.read_text(encoding="utf-8"),
                         genai.render(self.pack, self.register, self.parent))


if __name__ == "__main__":
    unittest.main()
