"""Offline framework mapping contract regressions; no network or Docker."""
import copy
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import validate_framework_mapping as mapping


EXAMPLE = mapping.ROOT / "examples/framework-mapping.json"


class FrameworkMappingTests(unittest.TestCase):
    def setUp(self):
        self.pack = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    def invalid(self, mutate, diagnostic=None):
        candidate = copy.deepcopy(self.pack)
        mutate(candidate)
        if diagnostic:
            with self.assertRaisesRegex(ValueError, diagnostic):
                mapping.validate(candidate)
        else:
            with self.assertRaises(ValueError):
                mapping.validate(candidate)

    def test_schema_and_example_many_to_many_and_unmapped(self):
        loaded = mapping.load_mapping(EXAMPLE)
        self.assertEqual(loaded, self.pack)
        edges = {(edge["control_id"], edge["outcome_id"]) for edge in loaded["mappings"]}
        self.assertEqual(edges, {("REG-01", "EX-1"), ("REG-02", "EX-1"), ("REG-01", "EX-2")})
        self.assertEqual({x["id"] for x in loaded["outcomes"]} - {outcome for _, outcome in edges}, {"EX-3"})
        self.assertTrue(all(edge["review"]["status"] == "draft" for edge in loaded["mappings"]))
        self.assertEqual(loaded["framework"]["origin"], "synthetic")
        loaded["mappings"] = []
        mapping.validate(loaded)  # Empty mapping list is a legitimate unmapped inventory.

    def test_pack_and_framework_version_are_independent(self):
        self.pack["mapping_revision"] = 2
        mapping.validate(self.pack)
        self.pack["framework"]["version"] = "example-2"
        mapping.validate(self.pack)
        self.assertNotEqual(mapping.content_sha256(self.pack), mapping.content_sha256(mapping.load_mapping(EXAMPLE)))
        for field, values in {
            "schema_version": [2, "1", True, 1.0],
            "mapping_revision": [0, -1, True, 1.0, 2**53, "2"],
        }.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    self.invalid(lambda p: p.update({field: value}))
        self.invalid(lambda p: p["framework"].update(version=" "))

    def test_catalog_pin_and_digest_normalization(self):
        canonical = mapping._load_catalog()
        self.assertEqual(self.pack["catalog"], mapping.catalog_identity(canonical))
        self.assertEqual(
            mapping.catalog_identity(canonical),
            mapping.catalog_identity(json.loads(json.dumps(canonical, sort_keys=True, indent=2).replace("\n", "\r\n"))),
        )
        drifted = copy.deepcopy(canonical)
        drifted["controls"][0]["objective"] += " Revised."
        with patch.object(mapping, "_load_catalog", return_value=drifted):
            self.invalid(lambda p: None, "catalog version or digest")
        self.invalid(lambda p: p["catalog"].update(sha256="a"*64), "catalog version or digest")
        self.invalid(lambda p: p["catalog"].update(schema_version="0.1"), "catalog version or digest")

    def test_unknown_and_duplicate_references(self):
        self.invalid(lambda p: p["mappings"][0].update(control_id="ZZZ-99"), "Unknown canonical")
        self.invalid(lambda p: p["mappings"][0].update(outcome_id="EX-999"), "Unknown framework")
        self.invalid(lambda p: p["outcomes"].append(copy.deepcopy(p["outcomes"][0])), "Duplicate outcome")
        self.invalid(lambda p: p["mappings"].append({**p["mappings"][0], "relationship": "supports"}), "Duplicate control/outcome")

    def test_kind_restricts_relations(self):
        for kind, relationship in (
            ("control_framework", "supports"),
            ("control_framework", "partially_supports"),
            ("risk_taxonomy", "addresses_risk"),
            ("threat_taxonomy", "potential_mitigation"),
        ):
            with self.subTest(kind=kind, relationship=relationship):
                candidate = copy.deepcopy(self.pack)
                candidate["framework"]["kind"] = kind
                for edge in candidate["mappings"]:
                    edge["relationship"] = relationship
                mapping.validate(candidate)
        for kind in ("risk_taxonomy", "threat_taxonomy"):
            self.invalid(lambda p: p["framework"].update(kind=kind), "Relationship does not match")
        for relationship in ("addresses_risk", "potential_mitigation"):
            self.invalid(lambda p: p["mappings"][0].update(relationship=relationship), "Relationship does not match")

    def test_review_provenance_and_limitations(self):
        for status in ("reviewed", "rejected"):
            with self.subTest(status=status):
                self.invalid(lambda p: p["mappings"][0].update(review={"status": status}))
                candidate = copy.deepcopy(self.pack)
                candidate["mappings"][0]["review"] = {
                    "status": status, "reviewer": "Example reviewer",
                    "reviewed_on": "2026-12-16", "notes": "Synthetic review fixture.",
                }
                mapping.validate(candidate)
                candidate["mappings"][0]["review"]["reviewed_on"] = "2026-02-30"
                with self.assertRaises(ValueError):
                    mapping.validate(candidate)
        self.invalid(lambda p: p["mappings"][0]["review"].update(reviewer="Pretend reviewer"))
        self.invalid(lambda p: p["mappings"][0]["review"].update(reviewed_on="2026-12-16"))
        self.invalid(lambda p: p["mappings"][0].update(rationale=" "))
        self.invalid(lambda p: p["mappings"][0].update(limitations=[]))
        self.invalid(lambda p: p.update(limitations=[]))
        self.invalid(lambda p: p.update(scope=""))

    def test_published_source_requires_reference_and_safe_https_metadata(self):
        self.pack["framework"]["origin"] = "public"
        self.invalid(lambda p: None)
        self.pack["framework"]["source"]["url"] = "https://example.invalid/standard/v1"
        self.pack["outcomes"][0]["source_url"] = "https://example.invalid/standard/v1#ex-1"
        mapping.validate(self.pack)
        self.invalid(lambda p: p["framework"]["source"].pop("reference"))
        self.invalid(lambda p: p["outcomes"][0].pop("source_locator"))
        for value in ("http://example.invalid", "javascript:alert(1)", "file:///tmp/x",
                      "https://user:password@example.invalid", "https:///path",
                      "https://example.invalid:9999", "https://example.invalid\\other",
                      "https://example.invalid\n", "https://%65xample.invalid"):
            with self.subTest(value=value):
                self.invalid(lambda p: p["framework"]["source"].update(url=value))
                self.invalid(lambda p: p["outcomes"][0].update(source_url=value))
        self.pack["framework"]["origin"] = "organization"
        del self.pack["framework"]["source"]["url"]
        mapping.validate(self.pack)  # Private source reference may remain offline.

    def test_no_execution_or_compliance_fields(self):
        for field, value in (("command", "example"), ("script", "example"), ("url", "https://example.invalid"),
                             ("compliant", True), ("score", 100), ("evidence", []), ("run_id", "example")):
            with self.subTest(field=field):
                self.invalid(lambda p: p.update({field: value}))
                self.invalid(lambda p: p["mappings"][0].update({field: value}))
        self.invalid(lambda p: p["outcomes"][0].update(status="passed"))
        self.invalid(lambda p: p["framework"]["source"].update(fetch=True))
        self.invalid(lambda p: p["mappings"][0]["review"].update(assertion="pass"))

    def test_bounded_parser_and_ambiguous_json(self):
        for raw in (
            b"x" * (mapping.MAX_BYTES + 1), b"\xff",
            b'{"schema_version": 1, "schema_version": 1}',
            b'{"source":{"url":"a","url":"b"}}',
            b'{"mapping_revision":NaN}', b'{"mapping_revision":Infinity}',
            b"[" * 10000 + b"]" * 10000,
            b"[]", b"null", b"{}", b'{"unterminated":',
        ):
            with self.subTest(size=len(raw), prefix=raw[:30]):
                with self.assertRaises(ValueError):
                    mapping.parse_mapping(raw)
        self.invalid(lambda p: p["outcomes"][0].update(title="\ud800"))
        self.invalid(lambda p: p["outcomes"][0].update(title="invalid\x00"))
        self.invalid(lambda p: p["outcomes"][0].update(id="EX-1\n"))
        self.invalid(lambda p: p["outcomes"][0].update(title="x"*201))
        self.invalid(lambda p: p.update(outcomes=p["outcomes"]*668))
        self.invalid(lambda p: p.update(mappings=p["mappings"]*3334))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "oversized.json"
            path.write_bytes(b" " * (mapping.MAX_BYTES + 1))
            with self.assertRaisesRegex(ValueError, "size limit"):
                mapping.load_mapping(path)

    def test_cli_valid_and_invalid_exit_status(self):
        for path, valid in ((EXAMPLE, True), (EXAMPLE.with_name("missing.json"), False)):
            with self.subTest(path=path), patch("sys.argv", ["validator", str(path)]):
                stdout, stderr = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    self.assertEqual(mapping.main(), 0 if valid else 1)
                if valid:
                    self.assertIn("VALID: synthetic-assurance-example revision 2", stdout.getvalue())
                    self.assertIn("compliance are not verified", stdout.getvalue())
                else:
                    self.assertIn("INVALID:", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
