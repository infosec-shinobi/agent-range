"""Validate the July 2024 GenAI profile draft and render its gap diagnostic.

Offline, release-specific checks supplement the generic G01 pack validator.
Suggested actions remain distinct from Core outcomes; no parent inference,
human approval, applicability, or evidence projection occurs here.
"""
import argparse
from collections import Counter, defaultdict
import re
import sys

from tools import validate_framework_mapping as mapping

DIRECTORY = mapping.ROOT / "docs/frameworks/nist-ai-600-1/2024-07"
PACK = DIRECTORY / "revision-1.json"
REGISTER = DIRECTORY / "revision-1-review.json"
REPORT = DIRECTORY / "gap-analysis.md"
PARENT = mapping.ROOT / "docs/frameworks/nist-ai-rmf/1.0/revision-2.json"
PDF = "https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf"
PARENT_SHA256 = "43e586400f729bff68835a80d2e0fbc8af2df4852c64cfa46dc946d978dc94b1"
FUNCTIONS = {"GV": "GOVERN", "MP": "MAP", "MS": "MEASURE", "MG": "MANAGE"}

# Independent inventory of the published section 3 (printed pp. 13–46).
# PDF page = printed page + 4. One malformed identifier is printed at p. 19;
# retain it verbatim, with an explicit parent cross-reference instead of aliasing.
PAGE_RANGES = {
    13: [("GV-1.1", 1, 1)],
    14: [("GV-1.2", 1, 2), ("GV-1.3", 1, 3)],
    15: [("GV-1.3", 4, 7), ("GV-1.4", 1, 2)],
    16: [("GV-1.5", 1, 3), ("GV-1.6", 1, 3)],
    17: [("GV-1.7", 1, 2), ("GV-2.1", 1, 5)],
    18: [("GV-3.2", 1, 5), ("GV-4.1", 1, 2)],
    19: [("GV-4.1", 3, 3), ("GV-4.2", 1, 3), ("GV4.3--001", 0, 0), ("GV-4.3", 2, 2)],
    20: [("GV-4.3", 3, 3), ("GV-5.1", 1, 2), ("GV-6.1", 1, 4)],
    21: [("GV-6.1", 5, 10), ("GV-6.2", 1, 2)],
    22: [("GV-6.2", 3, 7), ("MP-1.1", 1, 1)],
    23: [("MP-1.1", 2, 4), ("MP-1.2", 1, 2)],
    24: [("MP-2.1", 1, 2), ("MP-2.2", 1, 2), ("MP-2.3", 1, 1)],
    25: [("MP-2.3", 2, 5), ("MP-3.4", 1, 6)],
    26: [("MP-4.1", 1, 9)],
    27: [("MP-4.1", 10, 10), ("MP-5.1", 1, 6)],
    28: [("MP-5.2", 1, 2), ("MS-1.1", 1, 5)],
    29: [("MS-1.1", 6, 9), ("MS-1.3", 1, 3)],
    30: [("MS-2.2", 1, 4), ("MS-2.3", 1, 3)],
    31: [("MS-2.3", 4, 4), ("MS-2.5", 1, 6)],
    32: [("MS-2.6", 1, 7)],
    33: [("MS-2.7", 1, 8)],
    34: [("MS-2.7", 9, 9), ("MS-2.8", 1, 4)],
    35: [("MS-2.9", 1, 2), ("MS-2.10", 1, 3)],
    36: [("MS-2.11", 1, 4)],
    37: [("MS-2.11", 5, 5), ("MS-2.12", 1, 4)],
    38: [("MS-2.13", 1, 1), ("MS-3.2", 1, 1), ("MS-3.3", 1, 3)],
    39: [("MS-3.3", 4, 5), ("MS-4.2", 1, 5)],
    40: [("MG-1.3", 1, 2), ("MG-2.2", 1, 5)],
    41: [("MG-2.2", 6, 9), ("MG-2.3", 1, 1), ("MG-2.4", 1, 1)],
    42: [("MG-2.4", 2, 4), ("MG-3.1", 1, 4)],
    43: [("MG-3.1", 5, 5), ("MG-3.2", 1, 6)],
    44: [("MG-3.2", 7, 9), ("MG-4.1", 1, 6)],
    45: [("MG-4.1", 7, 7), ("MG-4.2", 1, 3), ("MG-4.3", 1, 2)],
    46: [("MG-4.3", 3, 3)],
}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def expected_inventory():
    result = {}
    for page, ranges in PAGE_RANGES.items():
        for prefix, first, last in ranges:
            ids = [prefix] if first == last == 0 else [
                f"{prefix}-{i:03d}" for i in range(first, last + 1)]
            for oid in ids:
                result[oid] = (f"Section 3, printed p. {page}, {oid}",
                               f"{PDF}#page={page + 4}")
    return result


def parent_id(action_id):
    if action_id == "GV4.3--001":
        return "GOVERN 4.3"
    match = re.fullmatch(r"(GV|MP|MS|MG)-(\d\.\d+)-\d{3}", action_id)
    _require(match is not None, "Invalid published action ID")
    return FUNCTIONS[match.group(1)] + " " + match.group(2)


def identity(pack):
    return {"pack_id": pack["pack_id"], "mapping_revision": pack["mapping_revision"],
            "sha256": mapping.content_sha256(pack), "catalog": pack["catalog"]}


def validate(pack, register, parent):
    mapping.validate(pack)
    mapping.validate(parent)
    _require(pack["pack_id"] == "nist-ai-600-1-2024-07"
             and pack["mapping_revision"] == 1
             and pack["framework"]["id"] == "nist-ai-600-1"
             and pack["framework"]["version"] == "July 2024"
             and pack["framework"]["origin"] == "public"
             and pack["framework"]["kind"] == "control_framework"
             and pack["framework"]["source"]["url"] == "https://doi.org/10.6028/NIST.AI.600-1",
             "Incorrect GenAI profile source or mapping revision")
    observed = {o["id"]: (o["source_locator"], o["source_url"]) for o in pack["outcomes"]}
    _require(len(pack["outcomes"]) == 212 and list(observed) == list(expected_inventory())
             and observed == expected_inventory(), "Published action inventory or locator mismatch")
    _require(all(x["review"] == {"status": "draft"} for x in pack["mappings"]),
             "Draft profile revision cannot promote links")
    _require(mapping.content_sha256(parent) == PARENT_SHA256
             and parent["pack_id"] == "nist-ai-rmf-1-0"
             and parent["mapping_revision"] == 2 and parent["catalog"] == pack["catalog"],
             "Parent Core revision or catalog drift")
    _require(set(register) == {"schema_version", "status", "as_of", "pack", "parent_core",
                               "source_entry_kind", "parent_core_role", "action_gaps"}
             and register["schema_version"] == 1
             and register["status"] == "author_proposed_pending_human_review"
             and register["source_entry_kind"] == "suggested_action"
             and register["parent_core_role"] == "cross_reference_only"
             and register["as_of"] == "2026-12-17", "Invalid draft review metadata")
    _require(register["pack"] == identity(pack) and register["parent_core"] == identity(parent),
             "Pack, catalog or parent Core digest mismatch")
    core_ids = {x["id"] for x in parent["outcomes"]}
    linked = {x["outcome_id"] for x in pack["mappings"]}
    seen = []
    for entry in register["action_gaps"]:
        oid = entry["action_id"]
        _require(oid in observed and oid not in seen, "Unknown or duplicate action gap")
        seen.append(oid)
        _require(set(entry) == {"action_id", "parent_outcome_id", "disposition",
                                "suggested_ownership", "residual_gap"},
                 "Unexpected review fields")
        _require(entry["parent_outcome_id"] == parent_id(oid)
                 and entry["parent_outcome_id"] in core_ids,
                 "Incorrect parent Core cross-reference")
        wanted = "residual_gap_with_draft_links" if oid in linked else "no_native_link_proposed"
        _require(entry["disposition"] == wanted and
                 all(isinstance(entry[k], str) and entry[k].strip()
                     for k in ("suggested_ownership", "residual_gap")),
                 "Inconsistent gap disposition or missing owner/residual gap")
    _require(seen == list(observed), "Incomplete or reordered action gap register")
    mapping._validate_text(register)


def load():
    pack = mapping.load_mapping(PACK)
    parent = mapping.load_mapping(PARENT)
    with REGISTER.open("rb") as source:
        register = mapping._read_json(source.read(mapping.MAX_BYTES + 1))
    validate(pack, register, parent)
    return pack, register, parent


def render(pack, register, parent):
    outcomes = {o["id"]: o for o in pack["outcomes"]}
    by_action = defaultdict(list)
    for link in pack["mappings"]:
        by_action[link["outcome_id"]].append(link)
    counts = Counter(x["relationship"] for x in pack["mappings"])
    linked_controls = {x["control_id"] for x in pack["mappings"]}
    native = {x["id"] for x in mapping._load_catalog()["controls"]}
    lines = [
        "# NIST AI 600-1 · Generative AI Profile diagnostic (G03)", "",
        "Generated from the [draft action mapping](revision-1.json) and [action gap/review register](revision-1-review.json).",
        "Source: [NIST AI 600-1, July 2024, section 3](https://doi.org/10.6028/NIST.AI.600-1), printed pp. 13–46.",
        "All 212 published suggested action IDs are inventoried; their titles are Agent Range paraphrases. Applicability depends on the AI actor, use case, risk and lifecycle stage.", "",
        "## Interpretation", "",
        "The profile complements AI RMF 1.0 with contextual actions. This pack uses the existing G01 `control_framework` kind and support relationships for action-level contribution: the companion register explicitly identifies entries as `suggested_action`, with parent Core references marked `cross_reference_only`. These actions are neither new canonical controls nor standalone normative requirements. A mapping to one action never implies any parent outcome or sibling action is satisfied. G04/G05 must retain this distinction; do not infer a relationship from a shared parent.", "",
        "Each draft relationship has specific rationale and limitations. Even a direct support relationship is not a finding of implementation, test execution or compliance. All human reviews are pending; no pack is active. The printed source ID `GV4.3--001` (p. 19) is preserved exactly, with explicit parent GOVERN 4.3, not silently replaced by a fabricated corrected ID.", "",
        "## Inventory and proposed relationships", "",
        "| Metric | Count |", "| --- | ---: |",
        f"| Published action IDs inventoried | {len(outcomes)} |",
        f"| Actions with draft relationships | {len(by_action)} |",
        f"| Actions without proposed relationships | {len(outcomes)-len(by_action)} |",
        f"| Proposed control/action relationships | {len(pack['mappings'])} |",
        f"| Direct support proposals | {counts['supports']} |",
        f"| Partial support proposals | {counts['partially_supports']} |",
        f"| Distinct native control IDs linked | {len(linked_controls)} of {len(native)} |",
        "| Accepted or rejected human reviews | 0 |",
        f"| Explicit residual gaps | {len(register['action_gaps'])} |", "",
        "Native controls with no proposed action link: " + ", ".join(sorted(native - linked_controls)) + ". An unmapped control is not unnecessary or ineffective: it may address more specific agent boundaries than this profile describes.", "",
        "| AI RMF function | Suggested actions | Actions with draft links | Unlinked actions | Proposed links |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for prefix, function in FUNCTIONS.items():
        ids = [oid for oid in outcomes if oid.startswith(prefix)]
        n = sum(oid in by_action for oid in ids)
        lines.append(f"| {function} | {len(ids)} | {n} | {len(ids)-n} | {sum(len(by_action.get(oid, [])) for oid in ids)} |")
    pin, core = register["pack"], register["parent_core"]
    lines += ["", "These counts describe the proposed semantic relationships, never compliance or effectiveness percentages.", "",
              "## Pinned identities", "",
              "| Object | Revision | Normalized SHA-256 |", "| --- | ---: | --- |",
              f"| GenAI profile pack | {pin['mapping_revision']} | `{pin['sha256']}` |",
              f"| Parent Core pack (cross-reference only) | {core['mapping_revision']} | `{core['sha256']}` |",
              f"| Native catalog {pin['catalog']['schema_version']} | — | `{pin['catalog']['sha256']}` |", "",
              "## Action-level gap register", "",
              "Every action retains a residual gap and suggested organizational coordination owner. These are review prompts, not findings of deficiency or assigned ownership. No proposed link means no meaningful native relationship was selected, not N/A. Independent model evaluation, dataset lineage, safety, fairness, privacy obligations, stakeholder feedback and legal/procurement activity remain separate disciplines.", "",
              "| Source action (paraphrased title) | Core parent | Draft controls | Residual gap | Suggested owner |",
              "| --- | --- | --- | --- | --- |"]
    for entry in register["action_gaps"]:
        oid = entry["action_id"]
        o = outcomes[oid]
        refs = ", ".join(x["control_id"] + (" (direct)" if x["relationship"] == "supports" else "")
                         for x in by_action.get(oid, [])) or "—"
        lines.append(f"| [{oid}]({o['source_url']}) · {o['title']} | {entry['parent_outcome_id']} | {refs} | {entry['residual_gap']} | {entry['suggested_ownership']} |")
    lines += ["", "## Authorized review and use", "",
              "1. Review each draft pair against the exact source action, control objective and acceptance criteria. Record actual reviewer, date, substantive notes and reviewed/rejected status in a new immutable pack revision; retain this draft and its exact catalog pin.",
              "2. Confirm AI actor, lifecycle, risk and deployment context before assigning applicability. Resolve and assign residual gaps; an organizational coordination owner is only suggested here.",
              "3. Keep parent cross-references inert. Do not automatically propagate action links to the AI RMF Core or merge the two inventories. A future evidence projection must preserve the source kind, exact pack revision, compatible catalog, review status, scoped evidence and limitations.",
              "4. Do not connect lab assertions to actions merely because they share a control ID. Proposed tests and descriptive control objectives are not executed evidence.", "",
              "## Offline verification", "", "```bash",
              "python -m tools.validate_framework_mapping docs/frameworks/nist-ai-600-1/2024-07/revision-1.json",
              "python -m tools.validate_nist_ai_600_1",
              "python -m unittest tools.test_nist_ai_600_1 -v", "```", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="store_true", help="Regenerate the diagnostic report")
    args = parser.parse_args()
    try:
        pack, register, parent = load()
        body = render(pack, register, parent)
        if args.render:
            REPORT.write_text(body, encoding="utf-8")
        elif REPORT.read_text(encoding="utf-8") != body:
            raise ValueError("Diagnostic report is stale; use --render")
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"Invalid GenAI profile revision: {exc}", file=sys.stderr)
        return 1
    print(f"Valid GenAI profile: {len(pack['outcomes'])} actions, {len(pack['mappings'])} draft links, "
          f"{len(register['action_gaps'])} explicit residual gaps; human review pending.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
