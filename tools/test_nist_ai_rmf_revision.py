"""Offline G09 revision, cross-version and provenance regressions."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import validate_framework_mapping as mapping
from tools import validate_nist_ai_rmf_revision as revision


class NistAiRmfRevisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old, cls.new, cls.register = revision.load()

    def check_changed(self, change, pattern):
        old, new, reg = deepcopy((self.old, self.new, self.register))
        change(old, new, reg)
        with self.assertRaisesRegex(ValueError, pattern):
            revision.validate(old, new, reg)

    def test_current_and_historical_validation_are_separate(self):
        mapping.load_mapping(revision.BASELINE, historical=True)
        mapping.load_mapping(revision.CANDIDATE)
        with self.assertRaises(ValueError):
            mapping.load_mapping(revision.BASELINE)
        with self.assertRaises(ValueError):
            mapping.load_mapping(revision.CANDIDATE, historical=True)
        self.assertEqual(self.old["outcomes"], self.new["outcomes"])
        self.assertEqual(self.old["framework"], self.new["framework"])
        self.assertEqual(len(self.new["outcomes"]), 72)

    def test_inventory_counts_and_dispositions(self):
        self.assertEqual(len(self.new["mappings"]), 141)
        self.assertEqual(len({x["control_id"] for x in self.new["mappings"]}), 71)
        self.assertEqual(len({x["outcome_id"] for x in self.new["mappings"]}), 43)
        self.assertEqual(Counter(x["author_disposition"] for x in self.register["decisions"]),
                         {"retained": 50, "added": 91, "withdrawn": 3})
        self.assertEqual(Counter(x["disposition"] for x in self.register["outcome_gaps"]),
                         {"residual_gap_with_draft_links": 43, "no_native_link_proposed": 29})
        self.assertTrue(all(x["review"] == {"status": "draft"} for x in self.new["mappings"]))
        self.assertTrue(all(x["human_review"] == "pending" for x in self.register["decisions"]))
        self.assertEqual({(x["outcome_id"], x["control_id"]) for x in self.register["decisions"]
                          if x["author_disposition"] == "withdrawn"},
                         {("GOVERN 6.1", "RUN-01"), ("MAP 3.3", "AUTH-03"), ("MANAGE 3.1", "RUN-01")})

    def test_stale_candidate_digest(self):
        self.check_changed(lambda o, n, r: r["candidate"].update(pack_sha256="0"*64), "digest")

    def test_baseline_drift_even_with_matching_register(self):
        def change(o, n, r):
            o["scope"] += " changed"
            r["baseline"] = revision._identity(o)
        self.check_changed(change, "baseline pack drift")

    def test_inventory_change_with_recomputed_pin(self):
        def change(o, n, r):
            n["outcomes"][0]["title"] += " changed"
            r["candidate"] = revision._identity(n)
        self.check_changed(change, "inventory")

    def test_missing_decision(self):
        self.check_changed(lambda o, n, r: r["decisions"].pop(), "Incomplete decision")

    def test_wrong_disposition(self):
        self.check_changed(lambda o, n, r: r["decisions"][0].update(author_disposition="added"),
                           "Incorrect author disposition")

    def test_fabricated_human_decision(self):
        self.check_changed(lambda o, n, r: r["decisions"][0].update(human_review="accepted"),
                           "fabricated human decision")

    def test_draft_revision_cannot_promote_links(self):
        def change(o, n, r):
            n["mappings"][0]["review"] = {"status": "reviewed", "reviewer": "Synthetic test reviewer",
                                           "reviewed_on": "2026-12-17", "notes": "Fixture only"}
            # Use valid actual schema fields so rejection is specific to G09.
            r["candidate"] = revision._identity(n)
        self.check_changed(change, "Draft migration cannot promote")

    def test_missing_withdrawal_reason(self):
        def change(o, n, r):
            next(x for x in r["decisions"] if x["author_disposition"] == "withdrawn").pop("withdrawal_reason")
        self.check_changed(change, "Missing withdrawal rationale")

    def test_incomplete_gap_register(self):
        self.check_changed(lambda o, n, r: r["outcome_gaps"].pop(), "Incomplete outcome gap")

    def test_gap_without_owner(self):
        self.check_changed(lambda o, n, r: r["outcome_gaps"][0].update(suggested_ownership=""),
                           "residual gap or suggested owner")

    def test_report_is_current(self):
        self.assertEqual(revision.REPORT.read_text(encoding="utf-8"),
                         revision.render(self.old, self.new, self.register))


if __name__ == "__main__":
    unittest.main()
