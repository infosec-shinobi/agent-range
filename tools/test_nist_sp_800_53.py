"""G03 selected SP 800-53 control/ enhancement scope and provenance regressions."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import validate_framework_mapping as mapping
from tools import validate_nist_sp_800_53 as sp53


class NistSp80053Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack, cls.register, cls.source = sp53.load()

    def check_changed(self, change, pattern, *, repin=True):
        p, r, s = deepcopy((self.pack, self.register, self.source))
        change(p, r, s)
        if repin:
            r["pack"] = sp53.identity(p)
        with self.assertRaisesRegex(ValueError, pattern):
            sp53.validate(p, r, s)

    def test_exact_source_provenance_and_labels(self):
        self.assertEqual(mapping.content_sha256(self.source), sp53.SOURCE_SHA256)
        entries = {x["id"]: x for x in self.source["selected_entries"]}
        self.assertEqual(entries["ac-6.5"]["label"], "AC-06(05)")
        self.assertEqual(entries["ac-6.5"]["line"], 5762)
        self.assertEqual(entries["sa-24"]["title"], "Design For Cyber Resiliency")
        self.assertEqual(entries["sa-24"]["line"], 66014)
        self.assertEqual(self.source["blob_sha"], sp53.SOURCE_BLOB)
        self.assertEqual(self.source["commit"], sp53.SOURCE_COMMIT)

    def test_scope_counts(self):
        self.assertEqual(len(self.pack["outcomes"]), 77)
        self.assertEqual(len(self.pack["mappings"]), 204)
        self.assertEqual(len({x["control_id"] for x in self.pack["mappings"]}), 65)
        self.assertEqual(Counter(x["relationship"] for x in self.pack["mappings"]),
                         {"supports": 24, "partially_supports": 180})
        self.assertEqual(Counter(x["entry_kind"] for x in self.register["control_gaps"]),
                         {"base_control": 69, "enhancement": 8})
        self.assertEqual(Counter(x["disposition"] for x in self.register["control_gaps"]),
                         {"residual_gap_with_draft_links": 72, "no_native_link_proposed": 5})
        self.assertEqual({x["family_id"] for x in self.register["family_scope"] if not x["selected_entries"]},
                         {"at", "ma", "mp", "pe", "ps"})

    def test_unlinked_selected_not_outside_scope(self):
        no_links = {x["source_id"] for x in self.register["control_gaps"]
                    if x["disposition"] == "no_native_link_proposed"}
        self.assertEqual(no_links, {"pt-2", "sc-12", "sc-13", "sc-28", "sr-11"})
        self.assertTrue(no_links.issubset({x["id"] for x in self.pack["outcomes"]}))
        self.assertFalse(no_links.intersection(x["outcome_id"] for x in self.pack["mappings"]))

    def test_no_parent_inheritance(self):
        pairs = {(x["control_id"], x["outcome_id"]) for x in self.pack["mappings"]}
        self.assertIn(("IAM-07", "ac-6"), pairs)
        self.assertIn(("IAM-07", "ac-6.5"), pairs)
        self.assertIn(("RUN-02", "ac-6"), pairs)
        self.assertNotIn(("RUN-02", "ac-6.5"), pairs)
        self.assertEqual(self.register["enhancement_parent_role"], "cross_reference_only")
        self.assertEqual(self.register["baseline_selection"], "not_performed")
        self.assertEqual(self.register["organization_defined_parameters"], "not_assigned")
        self.assertEqual(self.register["assessment_procedures"], "not_executed")

    def test_current_catalog_and_draft_only(self):
        mapping.load_mapping(sp53.PACK)
        with self.assertRaises(ValueError):
            mapping.load_mapping(sp53.PACK, historical=True)
        self.assertTrue(all(x["review"] == {"status": "draft"} for x in self.pack["mappings"]))

    def test_source_snapshot_drift(self):
        self.check_changed(lambda p, r, s: s["selected_entries"][0].update(title="Other"),
                           "source|publisher inventory digest")

    def test_pack_entry_title_or_locator_drift(self):
        self.check_changed(lambda p, r, s: p["outcomes"][0].update(title="Changed"),
                           "inventory or source locator")
        self.check_changed(lambda p, r, s: p["outcomes"][0].update(source_url=sp53.SOURCE_URL+"#L1"),
                           "inventory or source locator")

    def test_unlinked_entry_cannot_be_removed(self):
        self.check_changed(lambda p, r, s: p.update(outcomes=[o for o in p["outcomes"] if o["id"] != "pt-2"]),
                           "inventory or source locator")

    def test_version_drift(self):
        self.check_changed(lambda p, r, s: p["framework"].update(version="Rev. 5, 2020"),
                           "pack release or semantics")

    def test_cannot_promote_review(self):
        self.check_changed(lambda p, r, s: p["mappings"][0].update(review={
            "status": "reviewed", "reviewer": "Example reviewer",
            "reviewed_on": "2026-12-17", "notes": "Example review"}), "cannot promote")

    def test_pack_pin_required(self):
        self.check_changed(lambda p, r, s: r["pack"].update(sha256="0"*64),
                           "pack pin", repin=False)

    def test_cannot_change_selection_or_parameter_semantics(self):
        for field, value in [("inventory_scope", "complete"), ("baseline_selection", "moderate"),
                             ("organization_defined_parameters", "assigned"),
                             ("assessment_procedures", "executed"),
                             ("enhancement_parent_role", "inherit")]:
            with self.subTest(field=field):
                self.check_changed(lambda p, r, s: r.update({field: value}), "selection or assessment semantics")

    def test_cannot_hide_families(self):
        self.check_changed(lambda p, r, s: r["family_scope"].pop(1), "all 20 families")
        self.check_changed(lambda p, r, s: r["family_scope"][0].update(disposition="complete"), "Family scope")
        self.check_changed(lambda p, r, s: r["family_scope"][1].update(selected_entries=1), "Family scope")

    def test_cannot_infer_enhancement_parent(self):
        def change(p, r, s):
            row = next(x for x in r["control_gaps"] if x["source_id"] == "ac-6.5")
            row["parent_control_id"] = "ac-3"
        self.check_changed(change, "enhancement parent")

    def test_gap_completeness_and_disposition(self):
        self.check_changed(lambda p, r, s: r["control_gaps"].pop(), "Every selected entry")
        self.check_changed(lambda p, r, s: r["control_gaps"][0].update(disposition="no_native_link_proposed"),
                           "Gap disposition")
        self.check_changed(lambda p, r, s: r["control_gaps"][0].update(residual_gap=""), "Residual gap")

    def test_pair_preserves_residual_gap(self):
        self.check_changed(lambda p, r, s: p["mappings"][0].update(limitations=["Different limitation."]),
                           "preserve its source-entry residual gap")

    def test_diagnostic_current(self):
        expected = sp53.render(self.pack, self.register, self.source)
        self.assertEqual(sp53.REPORT.read_text(encoding="utf-8"), expected)
        self.assertIn("outside selected scope", expected)
        self.assertIn("Selected entries without a native relationship", expected)
        self.assertIn("not percent compliance", expected)
        self.assertIn("neither a parent nor an enhancement inherits", expected)


if __name__ == "__main__":
    unittest.main()
