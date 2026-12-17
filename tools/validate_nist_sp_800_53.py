"""Offline validation and deterministic diagnostic for the selected SP 800-53 draft.

The source snapshot records selected control IDs, exact publisher labels and
titles, and locations extracted from a pinned NIST OSCAL catalog. It is NOT the
complete catalog. Base and enhancement relationships never inherit.
"""
import argparse
from collections import Counter, defaultdict
import re
import sys

from tools import validate_framework_mapping as mapping

DIRECTORY = mapping.ROOT / "docs/frameworks/nist-sp-800-53/5.2.0"
PACK = DIRECTORY / "revision-1.json"
REGISTER = DIRECTORY / "revision-1-review.json"
SOURCE = DIRECTORY / "source-inventory.json"
REPORT = DIRECTORY / "gap-analysis.md"
SOURCE_SHA256 = "e41307871c9e9aae66b266948f494a6dacc848cd768229fa686d54da5753d42f"
SOURCE_COMMIT = "78650f02ad9321bb7b817846f8fbd4f2bcd620de"
SOURCE_BLOB = "8cb82b32df2d3f17f28bac9a0bd769c00565780b"
SOURCE_URL = (
    f"https://github.com/usnistgov/oscal-content/blob/{SOURCE_COMMIT}/"
    "src/nist.gov/SP800-53/rev5/xml/NIST_SP-800-53_rev5_catalog.xml"
)
RELEASE_URL = "https://csrc.nist.gov/news/2025/nist-releases-revision-to-sp-800-53-controls"
FAMILIES = "ac at au ca cm cp ia ir ma mp pe pl pm ps pt ra sa sc si sr".split()
DRAFT_STATUS = "author_proposed_pending_human_review"
GAP_KEYS = {"source_id", "source_label", "entry_kind", "parent_control_id",
            "disposition", "suggested_ownership", "residual_gap"}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip()) and value == value.strip() and not any(
        ord(c) < 32 or c == "|" for c in value)


def identity(pack):
    return {"pack_id": pack["pack_id"], "mapping_revision": pack["mapping_revision"],
            "sha256": mapping.content_sha256(pack), "catalog": pack["catalog"]}


def expected_outcome(entry):
    oid = entry["id"]
    return {
        "id": oid, "title": entry["title"],
        "source_locator": f"OSCAL family {oid.split('-')[0].upper()}, {entry['label']}, "
                          f"control/@id={oid}, line {entry['line']}",
        "source_url": f"{SOURCE_URL}#L{entry['line']}",
    }


def validate_source(source):
    _require(mapping.content_sha256(source) == SOURCE_SHA256,
             "Selected publisher inventory digest mismatch")
    _require(source["version"] == "5.2.0" and source["release"] == "2025-08-27"
             and source["oscal_content_release"] == "v1.5.0"
             and source["oscal_version"] == "1.2.2" and source["commit"] == SOURCE_COMMIT
             and source["blob_sha"] == SOURCE_BLOB
             and source["catalog_url"] == SOURCE_URL and source["release_url"] == RELEASE_URL,
             "Source release or catalog provenance mismatch")
    _require([f["id"] for f in source["families"]] == FAMILIES,
             "Publisher family inventory mismatch")
    entries = source["selected_entries"]
    ids = {x["id"] for x in entries}
    _require(len(entries) == len(ids) == 77 and sum("." in oid for oid in ids) == 8,
             "Selected base/enhancement inventory mismatch")
    _require(sorted(e["line"] for e in entries) == [e["line"] for e in entries],
             "Source entries must retain publisher order")
    for entry in entries:
        match = re.fullmatch(r"([a-z]{2})-(\d+)(?:\.(\d+))?", entry["id"])
        _require(match is not None and match[1] in FAMILIES, "Invalid OSCAL ID")
        label = f"{match[1].upper()}-{int(match[2]):02d}"
        if match[3]:
            label += f"({int(match[3]):02d})"
            _require(entry["id"].split(".")[0] in ids, "Missing enhancement parent")
        _require(label == entry["label"] and _nonempty(entry["title"])
                 and type(entry["line"]) is int and entry["line"] > 0,
                 "Publisher label, title or source line mismatch")


def validate(pack, register, source):
    validate_source(source)
    mapping.validate(pack)
    f = pack["framework"]
    _require(pack["pack_id"] == "nist-sp-800-53-5-2-0" and pack["mapping_revision"] == 1
             and f["id"] == "nist-sp-800-53" and f["version"] == "Rev. 5, Release 5.2.0 (August 2025)"
             and f["kind"] == "control_framework" and f["origin"] == "public"
             and f["source"]["url"] == SOURCE_URL
             and f["publisher"] == "National Institute of Standards and Technology",
             "Incorrect SP 800-53 pack release or semantics")
    _require(pack["outcomes"] == [expected_outcome(x) for x in source["selected_entries"]],
             "Selected external entry inventory or source locator mismatch")
    _require(all(x["review"] == {"status": "draft"} for x in pack["mappings"]),
             "Draft SP 800-53 revision cannot promote links")
    metadata = {
        "schema_version": 1, "status": DRAFT_STATUS, "as_of": "2026-12-17",
        "pack": identity(pack), "source_inventory_sha256": SOURCE_SHA256,
        "source_entry_kind": "security_privacy_control_or_enhancement",
        "inventory_scope": "selected_not_exhaustive", "enhancement_parent_role": "cross_reference_only",
        "organization_defined_parameters": "not_assigned", "baseline_selection": "not_performed",
        "assessment_procedures": "not_executed",
    }
    _require(set(register) == set(metadata) | {"family_scope", "control_gaps"}
             and all(register[k] == v for k, v in metadata.items())
             and type(register["schema_version"]) is int,
             "Review metadata, pack pin, selection or assessment semantics mismatch")
    counts = Counter(e["id"].split("-")[0] for e in source["selected_entries"])
    rows = register["family_scope"]
    _require(isinstance(rows, list) and len(rows) == len(FAMILIES), "Family scope must cover all 20 families")
    for row, family in zip(rows, source["families"]):
        fid = family["id"]
        n = counts[fid]
        _require(set(row) == {"family_id", "title", "selected_entries", "disposition", "rationale"}
                 and row["family_id"] == fid and row["title"] == family["title"]
                 and type(row["selected_entries"]) is int and row["selected_entries"] == n
                 and row["disposition"] == ("selected_not_exhaustive" if n else "outside_selected_scope")
                 and _nonempty(row["rationale"]), "Family scope inventory or disposition mismatch")
    gaps = register["control_gaps"]
    _require(isinstance(gaps, list) and len(gaps) == len(source["selected_entries"]),
             "Every selected entry requires a residual gap")
    links = defaultdict(list)
    for link in pack["mappings"]:
        links[link["outcome_id"]].append(link)
    for row, src in zip(gaps, source["selected_entries"]):
        oid = src["id"]
        parent = oid.split(".")[0] if "." in oid else None
        _require(set(row) == GAP_KEYS and row["source_id"] == oid and row["source_label"] == src["label"]
                 and row["entry_kind"] == ("enhancement" if parent else "base_control")
                 and row["parent_control_id"] == parent, "Gap entry or enhancement parent mismatch")
        _require(row["disposition"] == ("residual_gap_with_draft_links" if links[oid] else "no_native_link_proposed"),
                 "Gap disposition does not match explicit links")
        _require(_nonempty(row["suggested_ownership"]) and _nonempty(row["residual_gap"]),
                 "Residual gap or suggested coordination owner missing")
        _require(all(row["residual_gap"] in link["limitations"] for link in links[oid]),
                 "Each pair must preserve its source-entry residual gap")


def _load_json(path):
    with path.open("rb") as stream:
        return mapping._read_json(stream.read(mapping.MAX_BYTES + 1))


def load():
    pack = mapping.load_mapping(PACK)
    register, source = _load_json(REGISTER), _load_json(SOURCE)
    validate(pack, register, source)
    return pack, register, source


def render(pack, register, source):
    by_entry = defaultdict(list)
    for link in pack["mappings"]:
        by_entry[link["outcome_id"]].append(link)
    distinct = {x["control_id"] for x in pack["mappings"]}
    native = {c["id"] for c in mapping._load_catalog()["controls"]}
    outcomes = {o["id"]: o for o in pack["outcomes"]}
    total = len(pack["outcomes"])
    linked = sum(bool(by_entry[o]) for o in outcomes)
    enh = sum(x["entry_kind"] == "enhancement" for x in register["control_gaps"])
    relations = Counter(x["relationship"] for x in pack["mappings"])
    families = register["family_scope"]
    included = sum(x["selected_entries"] > 0 for x in families)
    lines = [
        "# NIST SP 800-53 Rev. 5 · Release 5.2.0 — selected control diagnostic", "",
        "**Draft author proposals; all human review pending. Not a complete catalog, baseline, assessment, compliance finding or dashboard activation.**", "",
        "The selected crosswalk records agent security architecture contributions and coordination gaps. "
        "NIST lists separately scoped controls and enhancements; this subset does not establish organizational applicability, coverage or control effectiveness.", "",
        "## Source pin", "",
        f"- NIST [Release 5.2.0 announcement]({RELEASE_URL}), August 27, 2025. "
        "The official OSCAL derivative is from content v1.5.0 (May 2026), OSCAL 1.2.2.",
        f"- [Publisher catalog at exact commit]({SOURCE_URL}); commit `{SOURCE_COMMIT}`; catalog Git blob `{SOURCE_BLOB}`.",
        f"- Selected [source inventory](source-inventory.json) normalized SHA-256: `{SOURCE_SHA256}`. "
        "Source IDs, exact titles, zero-padded labels and starting XML lines were extracted from the retrieved catalog. The full XML is not vendored.",
        "- G07 remains pinned to the original 2020 Rev. 5 publication with errata. This is a separate 5.2.0 release-specific crosswalk. "
        "Normative NIST publications and release guidance govern if the derivative differs.",
        "- Exact OSCAL keys (e.g. `ac-6.5`) remain machine references; source labels (e.g. AC-06(05)) appear below.", "",
        "## Draft scope", "",
        "| Measure | Count |", "| --- | ---: |",
        f"| Selected entries | {total} ({total-enh} base controls, {enh} enhancements) |",
        f"| Families with selected entries | {included}/20 |",
        f"| Selected entries with explicit draft links | {linked} |",
        f"| Selected entries without a proposed link | {total-linked} |",
        f"| Explicit residual gaps | {len(register['control_gaps'])} |",
        f"| Proposed relationships | {len(pack['mappings'])} ({relations['supports']} direct contributions, {relations['partially_supports']} partial) |",
        f"| Native control IDs referenced | {len(distinct)}/{len(native)} |", "",
        "Counts describe only the authored subset and draft relationship inventory, not percent compliance, mitigation or assessment coverage. "
        "Other entries in included families remain outside the selected scope. Native IDs not referenced here are not assessed by this pack: "
        + ", ".join(sorted(native - distinct)) + ".", "",
        "## Family scope (all 20 published families)", "",
        "| Family | Selected entries | Scope | Rationale |",
        "| --- | ---: | --- | --- |",
    ]
    for row in families:
        lines.append(f"| {row['family_id'].upper()} · {row['title']} | {row['selected_entries']} | "
                     f"{row['disposition'].replace('_', ' ')} | {row['rationale']} |")
    lines += ["", "## Selected entries without a native relationship", "",
              "A blank relationship is an explicit coordination gap, not a finding that a control is absent in a real system. "
              "These entries are selected for review rather than left outside scope.", "",
              "| Source entry | Residual gap | Suggested coordination owner |", "| --- | --- | --- |"]
    for row in register["control_gaps"]:
        if row["disposition"] == "no_native_link_proposed":
            o = outcomes[row["source_id"]]
            lines.append(f"| [{row['source_label']}]({o['source_url']}) · {o['title']} | "
                         f"{row['residual_gap']} | {row['suggested_ownership']} |")
    lines += ["", "## Selected control and enhancement register", "",
              "Direct denotes an explicit contribution, not equivalent satisfaction. All other proposed relationships are partial. "
              "Parent IDs are inert cross-references; neither a parent nor an enhancement inherits links from the other. "
              "Suggested owners are coordination roles, not assignments.", "",
              "| Source entry (exact OSCAL title) | Parent OSCAL key | Native draft contributions | Residual gap | Suggested owner |",
              "| --- | --- | --- | --- | --- |"]
    for row in register["control_gaps"]:
        oid = row["source_id"]
        o = outcomes[oid]
        refs = ", ".join(x["control_id"] + (" (direct)" if x["relationship"] == "supports" else "")
                         for x in by_entry[oid]) or "—"
        parent = f"`{row['parent_control_id']}`" if row["parent_control_id"] else "—"
        lines.append(f"| [{row['source_label']}]({o['source_url']}) · {o['title']} | {parent} | "
                     f"{refs} | {row['residual_gap']} | {row['suggested_ownership']} |")
    lines += ["", "## Review and integration gates", "",
              "1. Review each explicitly proposed pair against the exact source control, native objective and acceptance criteria. "
              "Record authorized reviewer, actual date, rationale and reviewed/rejected status in a subsequent immutable revision.",
              "2. Select actual system scope and organizational requirements, identify applicable controls and enhancements, tailor baselines "
              "where required, set organization-defined parameters and verify inherited/shared control responsibilities separately.",
              "3. Use appropriate SP 800-53A assessment procedures when assessing effectiveness; recording a proposed relationship or passing "
              "a scoped Agent Range assertion does not establish SP 800-53 satisfaction.",
              "4. Preserve the selected inventory, source kind, pack/catalog identity, exact explicit pairs and human review status in G04/G05. "
              "Out-of-scope entries must not be reported as unfulfilled or not applicable, enhancements must not inherit links, "
              "and no cross-framework relationship may be inferred through shared native IDs.", "",
              "## Offline verification", "",
              "```bash",
              "python -m tools.validate_framework_mapping docs/frameworks/nist-sp-800-53/5.2.0/revision-1.json",
              "python -m tools.validate_nist_sp_800_53",
              "python -m unittest tools.test_nist_sp_800_53 -v",
              "```", "",
              f"Normalized pack SHA-256: `{register['pack']['sha256']}`. "
              f"Native catalog {pack['catalog']['schema_version']} SHA-256: `{pack['catalog']['sha256']}`.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="store_true", help="Regenerate the diagnostic report")
    args = parser.parse_args()
    try:
        pack, register, source = load()
        body = render(pack, register, source)
        if args.render:
            REPORT.write_text(body, encoding="utf-8")
        elif REPORT.read_text(encoding="utf-8") != body:
            raise ValueError("Diagnostic report is stale; use --render")
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"Invalid SP 800-53 revision: {exc}", file=sys.stderr)
        return 1
    print(f"Valid selected SP 800-53 pack: {len(pack['outcomes'])} entries, "
          f"{len(pack['mappings'])} draft links, {len(register['control_gaps'])} explicit gaps; human review pending.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
