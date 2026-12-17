"""G03 ATLAS source inventory, scope, defensive plan and reading guide regressions."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import validate_framework_mapping as mapping
from tools import validate_mitre_atlas as atlas


class MitreAtlasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack, cls.register, cls.source = atlas.load()
        cls.manifest_raw = atlas.MANIFEST.read_bytes()

    def check_changed(self, change, pattern, *, repin=True, manifest_raw=None):
        p, r, s = deepcopy((self.pack, self.register, self.source))
        change(p, r, s)
        if repin:
            r["pack"] = atlas.identity(p)
        with self.assertRaisesRegex(ValueError, pattern):
            atlas.validate(p, r, s, self.manifest_raw if manifest_raw is None else manifest_raw)

    def test_exact_source_inventory(self):
        self.assertEqual(mapping.content_sha256(self.source), atlas.SOURCE_SHA256)
        self.assertEqual(self.source["blob_sha"], atlas.BLOB)
        self.assertEqual(self.source["content_version"], "2026.11")
        self.assertEqual(self.source["format_version"], "6.2.0")
        self.assertEqual(len(self.source["tactics"]), 16)
        self.assertEqual(len(self.source["techniques"]), 235)
        self.assertEqual(len(self.source["mitigations"]), 44)
        self.assertEqual(Counter(x["kind"] for x in self.source["relationships"]),
                         {"mitigates": 539, "achieves": 264, "specializes": 98})
        entities = {x["id"]: x for x in self.source["techniques"]}
        self.assertEqual(entities["AML.T0051.001"], {
            "id": "AML.T0051.001", "title": "Indirect", "line": 3131})
        self.assertEqual(entities["AML.T0067.002"]["title"], "Action Summaries")

    def test_full_inventory_narrow_draft_scope(self):
        self.assertEqual(len(self.pack["outcomes"]), 235)
        self.assertEqual(len(self.pack["mappings"]), 226)
        self.assertEqual(len({x["control_id"] for x in self.pack["mappings"]}), 61)
        self.assertEqual(len({x["outcome_id"] for x in self.pack["mappings"]}), 58)
        self.assertEqual(Counter(x["disposition"] for x in self.register["technique_gaps"]),
                         {"residual_gap_with_draft_links": 58, "no_native_link_proposed": 4,
                          "outside_selected_mapping_scope": 173})
        self.assertEqual({x["technique_id"] for x in self.register["technique_gaps"]
                          if x["disposition"] == "no_native_link_proposed"},
                         {"AML.T0137.003", "AML.T0145", "AML.T0147", "AML.T0150"})
        self.assertTrue(all(x["relationship"] == "potential_mitigation" and x["review"] == {"status": "draft"}
                            for x in self.pack["mappings"]))

    def test_parent_edges_do_not_infer_native_or_publisher_links(self):
        _, parents, mitigations = atlas.source_indexes(self.source)
        self.assertEqual(parents["AML.T0051.001"], "AML.T0051")
        self.assertIn("AML.M0020", mitigations["AML.T0051"])
        self.assertNotIn("AML.M0020", mitigations["AML.T0051.001"])
        pairs = {(x["outcome_id"], x["control_id"]) for x in self.pack["mappings"]}
        self.assertIn(("AML.T0051", "ASSUR-02"), pairs)
        self.assertNotIn(("AML.T0051.001", "ASSUR-02"), pairs)

    def test_candidate_counts_and_no_execution(self):
        candidates = self.register["validation_candidates"]
        self.assertEqual(len(candidates), 20)
        self.assertEqual(len({x["technique_id"] for r in candidates for x in r["technique_links"]}), 40)
        self.assertEqual(len({cid for r in candidates for x in r["technique_links"] for cid in x["control_ids"]}), 54)
        self.assertTrue(all(r["status"] == "proposed_not_implemented" for r in candidates))
        self.assertFalse(any("run_id" in r or "assertion_id" in r for r in candidates))

    def test_existing_manifest_reading(self):
        reading = self.register["existing_lab_reading"]
        self.assertEqual(reading["manifest_sha256"], atlas.MANIFEST_SHA256)
        self.assertEqual(reading["status"], "design_relevance_only_not_evidence_projection")
        self.assertEqual(len(reading["scenario_links"]), 8)
        self.assertEqual({x["scenario_id"] for x in reading["scenario_links"]},
                         {"unregistered-read", "draft-read", "active-read", "active-delete", "suspended-read"})

    def test_current_not_historical(self):
        mapping.load_mapping(atlas.PACK)
        with self.assertRaises(ValueError):
            mapping.load_mapping(atlas.PACK, historical=True)

    def test_source_snapshot_drift(self):
        self.check_changed(lambda p, r, s: s["relationships"].pop(), "Publisher inventory digest")

    def test_unselected_entry_cannot_be_dropped(self):
        self.check_changed(lambda p, r, s: p["outcomes"].pop(0), "technique inventory or source locator")

    def test_source_title_locator_drift(self):
        self.check_changed(lambda p, r, s: p["outcomes"][0].update(title="Other"), "technique inventory")
        self.check_changed(lambda p, r, s: p["outcomes"][0].update(source_url=atlas.SOURCE_URL+"#L1"),
                           "technique inventory")

    def test_version_drift(self):
        self.check_changed(lambda p, r, s: p["framework"].update(version="2026.10"), "Incorrect ATLAS release")

    def test_native_threat_links_cannot_be_promoted(self):
        self.check_changed(lambda p, r, s: p["mappings"][0].update(review={
            "status": "reviewed", "reviewer": "Example", "reviewed_on": "2026-12-17", "notes": "Example"}),
            "cannot promote")
        self.check_changed(lambda p, r, s: p["mappings"][0].update(relationship="supports"),
                           "Relationship does not match")

    def test_pack_and_inference_metadata(self):
        self.check_changed(lambda p, r, s: r["pack"].update(sha256="0"*64), "pack pin", repin=False)
        for field in ("inventory_scope", "tactic_parent_role", "publisher_mitigation_role"):
            with self.subTest(field=field):
                self.check_changed(lambda p, r, s: r.update({field: "inherit"}), "scope/inference semantics")

    def test_unassessed_not_gap(self):
        self.check_changed(lambda p, r, s: r["technique_gaps"][0].update(residual_gap="Claimed gap"),
                           "Unassessed technique")
        self.check_changed(lambda p, r, s: r["technique_gaps"].pop(), "Missing technique scope")
        def change(p, r, s):
            gap = next(x for x in r["technique_gaps"] if x["disposition"] == "residual_gap_with_draft_links")
            gap["residual_gap"] = ""
        self.check_changed(change, "explicit residual gap")

    def test_selected_gap_limitation_preserved(self):
        self.check_changed(lambda p, r, s: p["mappings"][0].update(limitations=["Different"]),
                           "Pair must retain")

    def test_candidate_cannot_promote_or_add_evidence(self):
        self.check_changed(lambda p, r, s: r["validation_candidates"][0].update(status="implemented"),
                           "Candidate status")
        self.check_changed(lambda p, r, s: r["validation_candidates"][0].update(run_id="fake"),
                           "Unexpected candidate fields")
        self.check_changed(lambda p, r, s: r["validation_candidates"].pop(), "Missing defensive candidate")

    def test_candidate_cannot_borrow_unrelated_control(self):
        self.check_changed(lambda p, r, s: r["validation_candidates"][0]["technique_links"][0]["control_ids"].append("MEM-04"),
                           "exact technique")

    def test_candidate_cannot_inherit_parent_mitigation(self):
        def change(p, r, s):
            ref = next(x for row in r["validation_candidates"] for x in row["technique_links"]
                       if x["technique_id"] == "AML.T0051.001")
            ref["publisher_mitigation_ids"].append("AML.M0020")
        self.check_changed(change, "exact direct source edges")

    def test_manifest_drift_fails_closed(self):
        self.check_changed(lambda p, r, s: None, "manifest pin", manifest_raw=self.manifest_raw + b"\n")

    def test_reading_cannot_invent_assertion_or_result(self):
        self.check_changed(lambda p, r, s: r["existing_lab_reading"]["scenario_links"][0].update(scenario_id="unknown"),
                           "exact explicit technique and manifest")
        self.check_changed(lambda p, r, s: r["existing_lab_reading"]["scenario_links"][0].update(expected_http_status=200),
                           "reading expectation")
        self.check_changed(lambda p, r, s: r["existing_lab_reading"]["scenario_links"][0].update(actual_http_status=403),
                           "no run results")
        self.check_changed(lambda p, r, s: r["existing_lab_reading"]["scenario_links"][0]["control_ids"].append("RUN-01"),
                           "exact explicit technique and manifest")
        self.check_changed(lambda p, r, s: r["existing_lab_reading"].update(status="validated_attack_blocked"),
                           "reading-only semantics")

    def test_lookup_distinguishes_scope_and_actual_evidence(self):
        linked = atlas.lookup("AML.T0053", self.pack, self.register, self.source)
        self.assertIn("ATLAS-L01", linked)
        self.assertIn("active-delete HTTP 403 expected", linked)
        self.assertIn("expected, not observed", linked)
        self.assertIn("publisher mitigation references", linked.lower())
        unselected = atlas.lookup("AML.T0000", self.pack, self.register, self.source)
        self.assertIn("outside selected mapping scope", unselected)
        no_link = atlas.lookup("AML.T0150", self.pack, self.register, self.source)
        self.assertIn("no native link proposed", no_link)
        with self.assertRaisesRegex(ValueError, "Unknown technique"):
            atlas.lookup("AML.T9999", self.pack, self.register, self.source)

    def test_reports_are_current(self):
        self.assertEqual(atlas.REPORT.read_text(encoding="utf-8"),
                         atlas.render(self.pack, self.register, self.source))
        guide = atlas.render_guide(self.pack, self.register, self.source)
        self.assertEqual(atlas.GUIDE.read_text(encoding="utf-8"), guide)
        self.assertIn("proposed, not implemented", guide)
        self.assertIn("no actual", guide.lower())
        self.assertIn("does not prevent deployment", guide)
        self.assertIn("ATLAS-L20", guide)


if __name__ == "__main__":
    unittest.main()
