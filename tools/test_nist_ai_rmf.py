"""G02 diagnostic crosswalk contract tests (offline, no Docker)."""
from collections import Counter
import json
import re
import unittest

from tools import validate_framework_mapping as mapping

PACK = mapping.ROOT / "docs/frameworks/nist-ai-rmf/1.0/revision-1.json"
REPORT = PACK.with_name("gap-analysis.md")
PDF = "https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf"

# Independent table/page ranges from NIST AI 100-1, January 2023,
# printed pages (PDF page = printed page + 5).
PAGE_RANGES = {
    "GOVERN": [("1", 1, 4, 22), ("1", 5, 7, 23), ("2", 1, 3, 23),
               ("3", 1, 2, 23), ("4", 1, 1, 23), ("4", 2, 3, 24),
               ("5", 1, 2, 24), ("6", 1, 2, 24)],
    "MAP": [("1", 1, 6, 26), ("2", 1, 2, 26), ("2", 3, 3, 27),
            ("3", 1, 5, 27), ("4", 1, 2, 27), ("5", 1, 1, 27),
            ("5", 2, 2, 28)],
    "MEASURE": [("1", 1, 3, 29), ("2", 1, 5, 29), ("2", 6, 13, 30),
                ("3", 1, 2, 30), ("3", 3, 3, 31), ("4", 1, 3, 31)],
    "MANAGE": [("1", 1, 4, 32), ("2", 1, 4, 32), ("3", 1, 2, 32),
               ("4", 1, 3, 33)],
}


class NistAiRmfTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack = mapping.load_mapping(PACK, historical=True)

    def test_exact_published_inventory_and_locators(self):
        expected = {}
        for table, (function, ranges) in enumerate(PAGE_RANGES.items(), 1):
            for category, first, last, page in ranges:
                for n in range(first, last + 1):
                    oid = f"{function} {category}.{n}"
                    expected[oid] = (f"Table {table}, printed p. {page}, {oid}",
                                     f"{PDF}#page={page + 5}")
        observed = {o["id"]: (o["source_locator"], o["source_url"])
                    for o in self.pack["outcomes"]}
        self.assertEqual(len(expected), 72)
        self.assertEqual(len(self.pack["outcomes"]), 72)
        self.assertEqual(observed, expected)
        self.assertEqual(self.pack["framework"]["version"], "1.0")
        self.assertEqual(self.pack["framework"]["source"]["url"],
                         "https://doi.org/10.6028/NIST.AI.100-1")
        self.assertEqual(self.pack["framework"]["origin"], "public")
        self.assertEqual(self.pack["framework"]["kind"], "control_framework")
        self.assertEqual(self.pack["mapping_revision"], 1)

    def test_baseline_catalog_and_all_native_ids_represented(self):
        catalog = mapping._load_catalog("0.1")
        self.assertEqual(catalog["schema_version"], "0.1")
        self.assertEqual(len(catalog["controls"]), 30)
        self.assertEqual(self.pack["catalog"], mapping.catalog_identity(catalog))
        self.assertEqual({m["control_id"] for m in self.pack["mappings"]},
                         {c["id"] for c in catalog["controls"]})
        self.assertEqual(len(self.pack["mappings"]), 53)
        self.assertEqual(sum(m["relationship"] == "partially_supports"
                             for m in self.pack["mappings"]), 49)

    def test_provisional_links_cannot_be_accepted_coverage(self):
        for link in self.pack["mappings"]:
            with self.subTest(control=link["control_id"], outcome=link["outcome_id"]):
                self.assertEqual(link["review"], {"status": "draft"})
                self.assertIn(link["relationship"], ("supports", "partially_supports"))
                self.assertTrue(link["rationale"])
                self.assertTrue(link["limitations"])
        self.assertIn(("REG-01", "GOVERN 1.6", "supports"),
                      {(m["control_id"], m["outcome_id"], m["relationship"])
                       for m in self.pack["mappings"]})
        self.assertIn(("IR-01", "MANAGE 2.4", "supports"),
                      {(m["control_id"], m["outcome_id"], m["relationship"])
                       for m in self.pack["mappings"]})

    def test_complete_gap_report_matches_pack(self):
        linked = {m["outcome_id"] for m in self.pack["mappings"]}
        inventory = {o["id"] for o in self.pack["outcomes"]}
        unmapped = inventory - linked
        self.assertEqual((len(linked), len(unmapped)), (28, 44))
        counts = Counter(o.split()[0] for o in unmapped)
        self.assertEqual(counts, {"GOVERN": 9, "MAP": 14, "MEASURE": 15, "MANAGE": 6})
        text = REPORT.read_text(encoding="utf-8")
        section = text.split("## Unmapped baseline outcomes and proposed disposition", 1)[1]
        section = section.split("## Candidate areas", 1)[0]
        identifiers = re.findall(r"\b(?:GOVERN|MAP|MEASURE|MANAGE) \d+\.\d+\b", section)
        self.assertEqual(len(identifiers), len(unmapped))
        self.assertEqual(set(identifiers), unmapped)
        self.assertIn("**72** | **28** | **44** | **53**", text)
        self.assertIn("Zero links are human-reviewed or accepted", text)


if __name__ == "__main__":
    unittest.main()
