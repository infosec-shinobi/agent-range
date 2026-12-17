"""Offline G03 OWASP risk pack inventory, scenario and provenance checks."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import validate_framework_mapping as mapping
from tools import validate_owasp_agentic_top10 as owasp


class OwaspAgenticTop10Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack, cls.register = owasp.load()

    def check_changed(self, change, pattern):
        pack, register = deepcopy((self.pack, self.register))
        change(pack, register)
        with self.assertRaisesRegex(ValueError, pattern):
            owasp.validate(pack, register)

    def test_exact_risk_inventory_and_locators(self):
        self.assertEqual([o["id"] for o in self.pack["outcomes"]],
                         [f"ASI{i:02d}" for i in range(1, 11)])
        self.assertEqual([o["source_url"].rsplit("=", 1)[-1] for o in self.pack["outcomes"]],
                         ["10", "13", "16", "19", "22", "25", "28", "31", "34", "37"])
        self.assertEqual(self.pack["framework"]["version"], owasp.VERSION)
        self.assertEqual(self.pack["framework"]["kind"], "risk_taxonomy")
        self.assertEqual(self.register["source_attribution"]["license_url"], owasp.LICENSE)
        self.assertTrue(owasp.SOURCE.is_file())

    def test_draft_counts_and_candidate_scope(self):
        self.assertEqual(len(self.pack["mappings"]), 148)
        self.assertEqual(len({m["control_id"] for m in self.pack["mappings"]}), 67)
        self.assertEqual(Counter(m["outcome_id"] for m in self.pack["mappings"]),
                         {"ASI01": 13, "ASI02": 17, "ASI03": 20, "ASI04": 16,
                          "ASI05": 11, "ASI06": 12, "ASI07": 12, "ASI08": 17,
                          "ASI09": 10, "ASI10": 20})
        self.assertTrue(all(m["relationship"] == "addresses_risk" and
                            m["review"] == {"status": "draft"} for m in self.pack["mappings"]))
        self.assertEqual(len(self.register["risk_gaps"]), 10)
        self.assertEqual(len(self.register["validation_candidates"]), 20)
        self.assertEqual(len({c for s in self.register["validation_candidates"]
                              for c in s["control_ids"]}), 50)
        self.assertTrue(all(s["status"] == "proposed_not_implemented"
                            for s in self.register["validation_candidates"]))

    def test_current_catalog_mode_only(self):
        mapping.load_mapping(owasp.PACK)
        with self.assertRaises(ValueError):
            mapping.load_mapping(owasp.PACK, historical=True)

    def test_substituted_source_locator_even_with_repin(self):
        def change(p, r):
            p["outcomes"][0]["source_url"] = owasp.PDF + "#page=13"
            r["pack"] = owasp.identity(p)
        self.check_changed(change, "inventory or locator mismatch")

    def test_wrong_taxonomy_kind(self):
        def change(p, r):
            p["framework"]["kind"] = "control_framework"
            for link in p["mappings"]:
                link["relationship"] = "supports"
            r["pack"] = owasp.identity(p)
        self.check_changed(change, "Incorrect OWASP risk taxonomy")

    def test_incompatible_relationship(self):
        self.check_changed(lambda p, r: p["mappings"][0].update(relationship="supports"),
                           "Relationship does not match")

    def test_no_promotion_even_with_review_provenance(self):
        def change(p, r):
            p["mappings"][0]["review"] = {"status": "reviewed", "reviewer": "Synthetic fixture",
                                          "reviewed_on": "2026-12-17", "notes": "Fixture only"}
            r["pack"] = owasp.identity(p)
        self.check_changed(change, "cannot promote")

    def test_stale_pack_digest(self):
        self.check_changed(lambda p, r: r["pack"].update(sha256="0"*64), "digest mismatch")

    def test_source_attribution_required(self):
        self.check_changed(lambda p, r: r["source_attribution"].pop("license_url"),
                           "source attribution")

    def test_missing_gap_and_owner(self):
        self.check_changed(lambda p, r: r["risk_gaps"].pop(), "Incomplete")
        self.check_changed(lambda p, r: r["risk_gaps"][0].update(suggested_ownership=""),
                           "Missing residual gap")

    def test_missing_or_duplicate_candidate(self):
        self.check_changed(lambda p, r: r["validation_candidates"].pop(),
                           "Incomplete or reordered")
        self.check_changed(lambda p, r: r["validation_candidates"].append(
            deepcopy(r["validation_candidates"][0])), "duplicate or mismatched")

    def test_candidate_requires_own_risk_control_link(self):
        self.check_changed(lambda p, r: r["validation_candidates"][0]["control_ids"].append("IAM-01"),
                           "unique proposed links for its own risk")
        self.check_changed(lambda p, r: r["validation_candidates"][0]["control_ids"].append("AUTO-01"),
                           "unique proposed links for its own risk")

    def test_candidate_cannot_claim_execution(self):
        self.check_changed(lambda p, r: r["validation_candidates"][0].update(status="passed"),
                           "remain proposed and unimplemented")
        for extra, value in (("run_id", "invented-run"), ("lab_id", "invented-lab"),
                             ("actual_result", "pass"), ("command", "fixture")):
            with self.subTest(extra=extra):
                self.check_changed(lambda p, r: r["validation_candidates"][0].update({extra: value}),
                                   "Unexpected validation candidate fields")

    def test_candidate_requires_positive_negative_and_evidence(self):
        self.check_changed(lambda p, r: r["validation_candidates"][0].update(expected_evidence=""),
                           "Missing candidate fixture")
        self.check_changed(lambda p, r: r["validation_candidates"][0].update(
            denied_expectation=r["validation_candidates"][0]["allowed_expectation"]),
            "distinguish allowed and denied")

    def test_report_matches_validated_data(self):
        self.assertEqual(owasp.REPORT.read_text(encoding="utf-8"),
                         owasp.render(self.pack, self.register))


if __name__ == "__main__":
    unittest.main()
