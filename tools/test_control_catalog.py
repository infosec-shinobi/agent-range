"""G08 structural, historical-resolution and applicability regressions."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from tools import validate_control_catalog as controls
from tools import validate_framework_mapping as mapping
from tools import validate_manifest
from tools.test_nist_ai_rmf import PACK


class ControlCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.baseline, cls.research = controls.read_inputs()
        cls.by_id = controls.validate(cls.data, cls.baseline, cls.research)

    def invalid(self, mutate, message):
        data = deepcopy(self.data)
        mutate(data)
        with self.assertRaisesRegex(ValueError, message):
            controls.validate(data, self.baseline, self.research)

    def test_canonical_distribution_and_baseline_preserved(self):
        self.assertEqual(len(self.by_id), 71)
        self.assertEqual(len(self.baseline["controls"]), 30)
        self.assertEqual(mapping.catalog_identity(self.baseline), controls.BASELINE_PIN)
        self.assertNotEqual(mapping.catalog_identity(self.data), controls.BASELINE_PIN)
        self.assertEqual(Counter(c["domain"] for c in self.by_id.values()), controls.EXPECTED_DISTRIBUTION)
        former = {c["id"]: c for c in self.baseline["controls"]}
        self.assertTrue(set(former) <= self.by_id.keys())
        for cid, previous in former.items():
            self.assertEqual(self.by_id[cid]["name"], previous["name"])
            self.assertEqual(self.by_id[cid]["lab_status"], previous["lab_status"])
            self.assertNotEqual(self.by_id[cid]["objective"], previous["objective"])
        self.assertEqual(sum(c["lab_status"] == "initial lab coverage" for c in self.by_id.values()), 7)
        self.assertTrue(all(c["lab_status"] == "planned" for cid, c in self.by_id.items() if cid not in former))
        self.assertEqual(Counter(c["evidence_kind"] for c in self.by_id.values()), {"technical":45,"manual":6,"hybrid":20})

    def test_generated_docs_are_current(self):
        for path, content in ((controls.MATRIX, controls.matrix(self.data)),
                              (controls.HANDBOOK, controls.handbook(self.data)),
                              (controls.PROFILES, controls.profile_document(self.data))):
            self.assertEqual(path.read_text(encoding="utf-8"), content, path.name)

    def test_duplicate_missing_or_mislabeled_ids_rejected(self):
        self.invalid(lambda d: d["controls"].append(deepcopy(d["controls"][0])), "Duplicate")
        self.invalid(lambda d: d["controls"].pop(0), "Historical canonical IDs")
        self.invalid(lambda d: d["controls"][0].update(domain="TOOL"), "distribution|Domain mismatch")

    def test_new_definition_cannot_claim_coverage_or_skip_provenance(self):
        def change(d, **values):
            next(c for c in d["controls"] if c["id"] == "MOD-01").update(values)
        self.invalid(lambda d: change(d, lab_status="initial lab coverage"), "New control")
        self.invalid(lambda d: change(d, design_provenance={"gap_id":"GAP-MOD-02","change":"added"}), "provenance mismatch")
        self.invalid(lambda d: change(d, objective=" "), "Invalid catalog schema")
        self.invalid(lambda d: change(d, accepted=True), "Invalid catalog schema")
        self.invalid(lambda d: change(d, test="Different"), "Legacy test text drift")

    def test_unknown_capabilities_and_invalid_inheritance_rejected(self):
        self.invalid(lambda d: d["controls"][0]["applicability"]["any_capability"].append("unknown_cap"), "Unknown capability")
        self.invalid(lambda d: d["controls"][0]["applicability"].update(profiles=["custom_organizational"]), "Invalid catalog schema")
        self.invalid(lambda d: d["profiles"]["high_autonomy"].update(inherits=[]), "Invalid profile inheritance")
        self.invalid(lambda d: d["controls"][0].update(tier="advanced"), "Tier/profile mismatch")

    def test_profiles_are_additive_and_custom_is_not_implemented(self):
        base = controls.profile_preview(self.data)
        combined = controls.profile_preview(self.data, ("sensitive_data","high_autonomy","multi_agent"))
        self.assertEqual(len(base), 71)
        self.assertEqual(sum(row["selected"] for row in base), 50)
        self.assertEqual(sum(row["selected"] for row in combined), 71)
        self.assertTrue({r["control_id"] for r in base if r["selected"]} <=
                        {r["control_id"] for r in combined if r["selected"]})
        with self.assertRaisesRegex(ValueError, "Unknown overlay"):
            controls.profile_preview(self.data, ("custom_organizational",))

    def test_capabilities_independently_select_required_controls_and_unknown_is_visible(self):
        def rows(states=None, overlays=()):
            return {r["control_id"]: r for r in controls.profile_preview(self.data, overlays, states)}
        baseline = rows()
        self.assertFalse(baseline["IAM-05"]["selected"])
        self.assertEqual(baseline["IAM-05"]["scope_status"], "unknown")
        delegated = rows({"user_delegation":"present"})
        self.assertTrue(delegated["IAM-05"]["selected"])
        self.assertEqual(delegated["IAM-05"]["selected_by_profiles"], [])
        self.assertEqual(delegated["IAM-05"]["triggered_capabilities"], ["user_delegation"])
        self.assertEqual(delegated["IAM-05"]["scope_status"], "triggered")
        absent = rows({"user_delegation":"absent"}, ("high_autonomy",))
        self.assertTrue(absent["IAM-05"]["selected"])  # Direct profile membership retained.
        self.assertEqual(absent["IAM-05"]["scope_status"], "not_triggered")
        self.assertEqual(rows({"persistent_memory":"absent"})["MEM-01"]["scope_status"], "unknown")
        self.assertEqual(rows({"persistent_memory":"absent","retrieval":"absent"})["MEM-01"]["scope_status"], "not_triggered")
        self.assertEqual(rows({"multi_agent":"present"})["MULTI-03"]["scope_status"], "unknown")
        self.assertTrue(rows({"multi_hop_delegation":"present"})["MULTI-03"]["selected"])
        with self.assertRaisesRegex(ValueError, "Unknown capability"):
            rows({"nonexistent":"present"})
        with self.assertRaisesRegex(ValueError, "Unknown capability state"):
            rows({"user_delegation":True})

    def test_historical_pack_requires_explicit_mode_and_exact_snapshot(self):
        previous = mapping.load_mapping(PACK, historical=True)
        self.assertEqual(previous["catalog"], controls.BASELINE_PIN)
        with self.assertRaisesRegex(ValueError, "current canonical catalog"):
            mapping.load_mapping(PACK)
        current_example = mapping.load_mapping(mapping.ROOT / "examples/framework-mapping.json")
        self.assertEqual(current_example["mapping_revision"], 2)
        self.assertEqual(current_example["catalog"], mapping.catalog_identity(self.data))
        with self.assertRaisesRegex(ValueError, "Unknown historical catalog"):
            mapping.validate(current_example, historical=True)
        example1 = mapping.load_mapping(mapping.ROOT / "examples/framework-mapping-revision-1.json", historical=True)
        self.assertEqual(example1["mapping_revision"], 1)
        invalid = deepcopy(previous)
        invalid["mappings"][0]["control_id"] = "MOD-01"
        with self.assertRaisesRegex(ValueError, "Unknown canonical"):
            mapping.validate(invalid, historical=True)
        invalid = deepcopy(previous)
        invalid["catalog"]["sha256"] = "f"*64
        with self.assertRaisesRegex(ValueError, "historical catalog snapshot"):
            mapping.validate(invalid, historical=True)

    def test_historical_snapshot_tampering_rejected_even_with_matching_altered_pin(self):
        drift = deepcopy(self.baseline)
        drift["controls"][0]["objective"] += " tampered"
        with TemporaryDirectory() as temp:
            path = Path(temp) / "altered.json"
            path.write_text(json.dumps(drift), encoding="utf-8")
            with patch.dict(mapping.HISTORICAL_CATALOGS, {"0.1":(path, controls.BASELINE_PIN["sha256"])}):
                pack = json.loads(PACK.read_text(encoding="utf-8"))
                pack["catalog"] = mapping.catalog_identity(drift)
                with self.assertRaisesRegex(ValueError, "Historical catalog version or digest mismatch"):
                    mapping.validate(pack, historical=True)

    def test_historical_lab01_manifest_preserves_baseline_ids(self):
        base_ids = {c["id"] for c in self.baseline["controls"]}
        path = mapping.ROOT / "labs/01-control-plane/manifest.yaml"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         "22507262a3a9c4e92d035dea38288b573f12b418920f9aacfe84eb12ae5f7335")
        for scenario in validate_manifest.load_manifest(path)["scenarios"]:
            self.assertTrue(set(scenario["controls"]) <= base_ids)

    def test_current_lab_manifests_reference_canonical_ids(self):
        # New manifests may intentionally exercise catalog 0.2 additions;
        # historical manifest identity and legacy IDs remain pinned above.
        manifests = list((mapping.ROOT / "labs").glob("*/manifest.yaml"))
        self.assertTrue(manifests)
        for path in manifests:
            data = validate_manifest.load_manifest(path)
            for scenario in data["scenarios"]:
                self.assertTrue(set(scenario["controls"]) <= self.by_id.keys(), path.name)


if __name__ == "__main__":
    unittest.main()
