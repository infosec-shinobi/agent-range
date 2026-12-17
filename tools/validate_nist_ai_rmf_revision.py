"""Validate and render the G09 draft RMF migration and review queue offline.

This is deliberately a release-specific diagnostic, not a review approval tool.
A later human-reviewed mapping must have a separate immutable revision.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

from tools import validate_framework_mapping as mapping

DIRECTORY = mapping.ROOT / "docs/frameworks/nist-ai-rmf/1.0"
BASELINE = DIRECTORY / "revision-1.json"
CANDIDATE = DIRECTORY / "revision-2.json"
REGISTER = DIRECTORY / "revision-2-review.json"
REPORT = DIRECTORY / "revision-2-gap-analysis.md"
BASELINE_SHA256 = "320ab9f1a7cee140d3489a9f898afa668e98f14812df5b954b022a597199206a"


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _identity(pack):
    return {"mapping_revision": pack["mapping_revision"],
            "pack_sha256": mapping.content_sha256(pack), "catalog": pack["catalog"]}


def _pairs(pack):
    return {(x["outcome_id"], x["control_id"]): x for x in pack["mappings"]}


def validate(old, new, register):
    mapping.validate(old, historical=True)
    mapping.validate(new)
    _require(mapping.content_sha256(old) == BASELINE_SHA256, "Historical baseline pack drift")
    _require(new["mapping_revision"] == 2 and new["pack_id"] == old["pack_id"]
             and new["framework"] == old["framework"] and new["outcomes"] == old["outcomes"],
             "Framework release, outcome inventory, or revision mismatch")
    _require(set(register) == {"schema_version", "status", "as_of", "baseline", "candidate",
                               "decisions", "outcome_gaps"}
             and register["schema_version"] == 1
             and register["status"] == "author_reassessed_pending_human_review"
             and register["as_of"] == "2026-12-17", "Invalid review register metadata")
    _require(register["baseline"] == _identity(old) and register["candidate"] == _identity(new),
             "Review register digest or catalog pin mismatch")
    historical, current = _pairs(old), _pairs(new)
    _require(all(x["review"] == {"status": "draft"} for x in current.values()),
             "Draft migration cannot promote any relationship")
    _require(all(historical[key]["rationale"] != current[key]["rationale"]
                 and historical[key]["limitations"] != current[key]["limitations"]
                 for key in historical.keys() & current.keys()),
             "Retained links must include reassessed rationale and limitation")
    decisions = register["decisions"]
    observed = set()
    for row in decisions:
        key = row["outcome_id"], row["control_id"]
        _require(key not in observed and key in historical.keys() | current.keys(),
                 "Duplicate or unexpected review decision pair")
        observed.add(key)
        wanted = ("withdrawn" if key not in current else
                  "retained" if key in historical else "added")
        fields = {"outcome_id", "control_id", "author_disposition", "human_review"}
        if wanted == "withdrawn":
            fields.add("withdrawal_reason")
            _require(isinstance(row.get("withdrawal_reason"), str)
                     and row["withdrawal_reason"].strip(), "Missing withdrawal rationale")
        _require(set(row) == fields and row["author_disposition"] == wanted
                 and row["human_review"] == "pending",
                 "Incorrect author disposition or fabricated human decision")
    _require(observed == historical.keys() | current.keys(), "Incomplete decision record")
    outcome_ids = {x["id"] for x in new["outcomes"]}
    linked = {key[0] for key in current}
    observed = set()
    for row in register["outcome_gaps"]:
        oid = row["outcome_id"]
        _require(oid in outcome_ids and oid not in observed, "Unexpected or duplicate gap")
        observed.add(oid)
        wanted = "residual_gap_with_draft_links" if oid in linked else "no_native_link_proposed"
        _require(set(row) == {"outcome_id", "disposition", "suggested_ownership", "residual_gap"}
                 and row["disposition"] == wanted
                 and all(isinstance(row[k], str) and row[k].strip()
                         for k in ("suggested_ownership", "residual_gap")),
                 "Missing or inconsistent residual gap or suggested owner")
    _require(observed == outcome_ids, "Incomplete outcome gap register")
    _require({key[1] for key in current} == {x["id"] for x in mapping._load_catalog()["controls"]},
             "Current control inventory does not match proposed linked control inventory")
    mapping._validate_text(register)


def load():
    old = mapping.load_mapping(BASELINE, historical=True)
    new = mapping.load_mapping(CANDIDATE)
    with REGISTER.open("rb") as source:
        register = mapping._read_json(source.read(mapping.MAX_BYTES + 1))
    validate(old, new, register)
    return old, new, register


def render(old, new, register):
    old_by, new_by = defaultdict(list), defaultdict(list)
    for p, index in [(old, old_by), (new, new_by)]:
        for x in p["mappings"]:
            index[x["outcome_id"]].append(x)
    counts = Counter(x["author_disposition"] for x in register["decisions"])
    kinds = Counter(x["relationship"] for x in new["mappings"])
    lines = [
        "# NIST AI RMF 1.0 · revision 2 diagnostic (G09)", "",
        "Generated from the [draft mapping](revision-2.json) and [review register](revision-2-review.json).",
        "Source: [NIST AI 100-1, January 2023, Core Tables 1–4](https://doi.org/10.6028/NIST.AI.100-1).",
        "This is an author's technical reassessment of proposed control relationships, not an authorized human review or compliance assessment. No pack is active in the dashboard.", "",
        "## Revision summary", "",
        "| Metric | Historical revision 1 | Current draft revision 2 |",
        "| --- | ---: | ---: |",
        f"| Native catalog controls | 30 | {len({x['control_id'] for x in new['mappings']})} |",
        f"| Core outcomes | {len(old['outcomes'])} | {len(new['outcomes'])} |",
        f"| Outcomes with proposed relationships | {len(old_by)} | {len(new_by)} |",
        f"| Outcomes without proposed relationships | {len(old['outcomes'])-len(old_by)} | {len(new['outcomes'])-len(new_by)} |",
        f"| Proposed relationships | {len(old['mappings'])} | {len(new['mappings'])} |",
        f"| Direct support proposals | {sum(x['relationship']=='supports' for x in old['mappings'])} | {kinds['supports']} |",
        f"| Partial support proposals | {sum(x['relationship']=='partially_supports' for x in old['mappings'])} | {kinds['partially_supports']} |",
        "| Accepted relationships | 0 | 0 |",
        "| Human-rejected relationships | 0 | 0 |", "",
        f"Author dispositions: **{counts['retained']} reassessed/retained, {counts['added']} added, {counts['withdrawn']} proposed withdrawals**. All {len(register['decisions'])} pair decisions remain pending human review. Withdrawals are proposed omissions from the new draft, not human rejections. All 72 outcomes retain residual gaps.", "",
        "## Exact identities", "",
        "| Revision | Catalog version | Catalog SHA-256 (normalized) | Mapping SHA-256 (normalized) |",
        "| --- | --- | --- | --- |",
    ]
    for key in ("baseline", "candidate"):
        pin = register[key]
        lines.append(f"| {pin['mapping_revision']} | {pin['catalog']['schema_version']} | `{pin['catalog']['sha256']}` | `{pin['pack_sha256']}` |")
    lines += ["", "## Core function comparison", "",
              "| Function | Outcomes | Previously linked | Currently linked (draft) | Currently unlinked | Proposed links |",
              "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for function in ("GOVERN", "MAP", "MEASURE", "MANAGE"):
        ids = [o["id"] for o in new["outcomes"] if o["id"].startswith(function+" ")]
        n = sum(i in new_by for i in ids)
        lines.append(f"| {function} | {len(ids)} | {sum(i in old_by for i in ids)} | {n} | {len(ids)-n} | {sum(len(new_by.get(i, [])) for i in ids)} |")
    lines += ["", "These are counts of proposed semantic relationships, not compliance percentages. MEASURE 2.7 includes many scoped test intents; no evaluation was executed by this mapping.", "",
              "## Proposed withdrawals", "", "| Outcome | Control | Author rationale |", "| --- | --- | --- |"]
    for entry in register["decisions"]:
        if entry["author_disposition"] == "withdrawn":
            lines.append(f"| {entry['outcome_id']} | {entry['control_id']} | {entry['withdrawal_reason']} |")
    lines += ["", "## Residual gaps for every outcome", "",
              "Ownership is a suggested coordination interface, not a claim of assigned responsibility. Direct and partial relationships remain draft; no gap is considered closed. A blank relationship set is not N/A.", "",
              "| Source outcome | Draft native relationships | Remaining gap | Suggested ownership |",
              "| --- | --- | --- | --- |"]
    outcomes = {o["id"]: o for o in new["outcomes"]}
    for entry in register["outcome_gaps"]:
        oid = entry["outcome_id"]
        refs = ", ".join(x["control_id"] + (" (direct)" if x["relationship"] == "supports" else "")
                         for x in new_by.get(oid, [])) or "—"
        o = outcomes[oid]
        lines.append(f"| [{oid}]({o['source_url']}) · {o['title']} | {refs} | {entry['residual_gap']} | {entry['suggested_ownership']} |")
    lines += ["", "## Review procedure", "",
              "1. Verify the exact source outcome, catalog objective and acceptance criteria, the proposed rationale and limitation, and the actual operating context. The mapping includes prospective evaluation criteria, not test results.",
              "2. For each pair record an accountable human reviewer, date, decision and substantive notes. Review all proposed withdrawals as well as additions and retentions. Keep unresolved records pending; do not infer acceptance from publication.",
              "3. Publish decisions in a subsequent immutable mapping revision, retaining both prior packs and the migration register. The G01 contract supports explicit reviewed/rejected links with reviewer provenance; retain rejected or withdrawn decisions in its companion decision record. Re-pin the catalog and mapping digests.",
              "4. Review residual gaps with suggested organizational owners. Assign owners and establish scope/work plans separately from technical relationships. Do not mark unlinked outcomes inapplicable without explicit risk review.",
              "5. G04 may build the evidence projection mechanism, but only compatible reviewed relationships may contribute to accepted alignment. A link never proves that its entire outcome is satisfied; compatibility, scoped evidence, freshness and applicable limitations remain required.", "",
              "### Verification", "", "```bash",
              "python -m tools.validate_framework_mapping --historical docs/frameworks/nist-ai-rmf/1.0/revision-1.json",
              "python -m tools.validate_framework_mapping docs/frameworks/nist-ai-rmf/1.0/revision-2.json",
              "python -m tools.validate_nist_ai_rmf_revision",
              "python -m unittest tools.test_nist_ai_rmf_revision -v",
              "```", "",
              "Historical catalog 0.1, mapping revision 1, manifests and run evidence are unchanged. No framework scorecard or profile activation occurs in G09.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="store_true", help="Regenerate the diagnostic report")
    args = parser.parse_args()
    try:
        old, new, register = load()
        body = render(old, new, register)
        if args.render:
            REPORT.write_text(body, encoding="utf-8")
        elif REPORT.read_text(encoding="utf-8") != body:
            raise ValueError("Diagnostic report is stale; use --render")
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"Invalid G09 revision: {exc}", file=sys.stderr)
        return 1
    print(f"Valid G09 migration: {len(new['mappings'])} draft links, "
          f"{len(register['decisions'])} pending review decisions, "
          f"{len(register['outcome_gaps'])} explicit outcome gaps.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
