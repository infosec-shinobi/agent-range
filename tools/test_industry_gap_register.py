"""Offline G07 research register consistency checks."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import render_industry_gap_register as gap


class IndustryGapRegisterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.catalog, cls.rmf = gap.read_inputs()

    def validate(self, data):
        return gap.validate(data, self.catalog, self.rmf)

    def test_candidate_distribution_matches_user_design(self):
        self.assertEqual(self.validate(self.data),
                         {"extend": 41, "refine": 8, "coordinate": 5, "defer": 2})
        self.assertEqual(len(self.catalog["controls"]), 30)
        additions = [g["proposed_control_id"] for g in self.data["gaps"]
                     if g["disposition"] == "extend"]
        self.assertEqual(Counter(i.split("-")[0] for i in additions),
                         {"REG": 2, "IAM": 3, "AUTH": 3, "RUN": 3, "TOOL": 4,
                          "OBS": 2, "IR": 2, "LIFE": 1, "MOD": 5, "MEM": 4,
                          "AUTO": 4, "MULTI": 4, "ASSUR": 4})

    def test_report_current(self):
        self.assertEqual(gap.REPORT.read_text(encoding="utf-8"),
                         gap.render(self.data, self.catalog, self.rmf))

    def test_canonical_id_collision_rejected(self):
        changed = deepcopy(self.data)
        changed["gaps"][0]["proposed_control_id"] = "REG-01"
        with self.assertRaisesRegex(ValueError, "existing proposed"):
            self.validate(changed)

    def test_unknown_baseline_or_proposal_rejected(self):
        for field in ("baseline_controls", "related_proposals"):
            changed = deepcopy(self.data)
            changed["gaps"][0][field].append("FAKE-99")
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "Unknown"):
                self.validate(changed)

    def test_wrong_source_kind_or_unknown_rmf_id_rejected(self):
        changed = deepcopy(self.data)
        changed["sources"]["OWASP"]["kind"] = "control_catalog"
        with self.assertRaisesRegex(ValueError, "misclassified"):
            self.validate(changed)
        changed = deepcopy(self.data)
        changed["gaps"][0]["references"].append({"source":"RMF","locator":"GOVERN 99.9"})
        with self.assertRaisesRegex(ValueError, "Unknown RMF"):
            self.validate(changed)

    def test_baseline_digest_change_rejected(self):
        changed = deepcopy(self.data)
        changed["catalog"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            self.validate(changed)

    def test_profile_and_disposition_cannot_create_unscoped_control(self):
        changed = deepcopy(self.data)
        changed["gaps"][0]["profile_candidates"] = ["C"]
        with self.assertRaisesRegex(ValueError, "Invalid profile"):
            self.validate(changed)
        changed = deepcopy(self.data)
        changed["gaps"][0]["disposition"] = "coordinate"
        with self.assertRaisesRegex(ValueError, "must not introduce"):
            self.validate(changed)

    def test_missing_refinement_rejected(self):
        changed = deepcopy(self.data)
        changed["gaps"] = [g for g in changed["gaps"] if g["id"] != "REF-01"]
        with self.assertRaisesRegex(ValueError, "Every original"):
            self.validate(changed)


if __name__ == "__main__":
    unittest.main()
