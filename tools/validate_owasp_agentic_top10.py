"""Validate and render the OWASP ASI 2026 draft risk pack offline.

Risk-category links express potential design contributions. The companion
candidate register is inert, contains no actual observations or executable
content, and cannot create scenarios, manifests, evidence, or review verdicts.
"""
import argparse
from collections import Counter, defaultdict
import sys

from tools import validate_framework_mapping as mapping

DIRECTORY = mapping.ROOT / "docs/frameworks/owasp-agentic-top10/2026"
PACK = DIRECTORY / "revision-1.json"
REGISTER = DIRECTORY / "revision-1-review.json"
REPORT = DIRECTORY / "gap-analysis.md"
SOURCE = DIRECTORY / "SOURCE.md"
PDF = ("https://genai.owasp.org/wp-content/uploads/2026/11/"
       "OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf")
VERSION = "2026 edition (December 2025)"
PUBLISHER = "OWASP Gen AI Security Project - Agentic Security Initiative"
LICENSE = "https://creativecommons.org/licenses/by-sa/4.0/"
# Exact category titles and section/mitigation locations from the publisher
# guide's table of contents (printed pp. 9–38; PDF page = printed page + 1).
INVENTORY = {
    "ASI01": ("Agent Goal Hijack", 9, 11, 10, 11),
    "ASI02": ("Tool Misuse and Exploitation", 12, 14, 13, 14),
    "ASI03": ("Identity and Privilege Abuse", 15, 17, 17, 17),
    "ASI04": ("Agentic Supply Chain Vulnerabilities", 18, 20, 20, 20),
    "ASI05": ("Unexpected Code Execution (RCE)", 21, 23, 22, 23),
    "ASI06": ("Memory & Context Poisoning", 24, 26, 25, 26),
    "ASI07": ("Insecure Inter-Agent Communication", 27, 29, 28, 29),
    "ASI08": ("Cascading Failures", 30, 32, 32, 32),
    "ASI09": ("Human-Agent Trust Exploitation", 33, 35, 34, 35),
    "ASI10": ("Rogue Agents", 36, 38, 37, 38),
}
RISK_FIELDS = {"risk_id", "risk_summary", "residual_gap", "suggested_ownership"}
SCENARIO_FIELDS = {"scenario_id", "risk_id", "title", "status", "control_ids",
                   "fixture_scope", "allowed_expectation", "denied_expectation",
                   "expected_evidence", "limitations"}
SCENARIO_TEXT = SCENARIO_FIELDS - {"scenario_id", "risk_id", "status", "control_ids"}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _text(value):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 2000


def identity(pack):
    return {"pack_id": pack["pack_id"], "mapping_revision": pack["mapping_revision"],
            "sha256": mapping.content_sha256(pack), "catalog": pack["catalog"]}


def expected_inventory():
    return {
        oid: (title, f"{oid}, printed pp. {start}–{end}; mitigation guidance pp. {ms}–{me}",
              f"{PDF}#page={start + 1}")
        for oid, (title, start, end, ms, me) in INVENTORY.items()
    }


def validate(pack, register):
    mapping.validate(pack)
    f = pack["framework"]
    _require(pack["pack_id"] == "owasp-agentic-top10-2026" and pack["mapping_revision"] == 1
             and f["id"] == "owasp-agentic-top10" and f["version"] == VERSION
             and f["publisher"] == PUBLISHER and f["kind"] == "risk_taxonomy"
             and f["origin"] == "public" and f["source"]["url"] == PDF,
             "Incorrect OWASP risk taxonomy release or source")
    observed = {o["id"]: (o["title"], o["source_locator"], o["source_url"])
                for o in pack["outcomes"]}
    _require(list(observed) == list(INVENTORY) and observed == expected_inventory(),
             "Published ASI risk inventory or locator mismatch")
    _require(all(x["relationship"] == "addresses_risk" and x["review"] == {"status": "draft"}
                 for x in pack["mappings"]), "Draft risk pack cannot promote links")
    _require(set(register) == {"schema_version", "status", "as_of", "pack", "source_entry_kind",
                               "source_attribution", "risk_gaps", "validation_candidates"}
             and type(register["schema_version"]) is int and register["schema_version"] == 1
             and register["status"] == "author_proposed_pending_human_review"
             and register["source_entry_kind"] == "risk_category"
             and register["as_of"] == "2026-12-17", "Invalid draft risk review metadata")
    _require(register["pack"] == identity(pack), "Risk pack or catalog digest mismatch")
    attribution = register["source_attribution"]
    _require(set(attribution) == {"project", "asset", "edition", "source_url",
                                   "license_url", "source_disclosure"}
             and attribution["project"] == PUBLISHER
             and attribution["asset"] == "OWASP Top 10 for Agentic Applications 2026"
             and attribution["edition"] == "Version 2026, December 2025"
             and attribution["source_url"] == PDF and attribution["license_url"] == LICENSE
             and _text(attribution["source_disclosure"]), "Missing or inconsistent source attribution")
    pairs = {(x["outcome_id"], x["control_id"]) for x in pack["mappings"]}
    _require({x[0] for x in pairs} == set(INVENTORY),
             "All ten categories must have proposed relationships in this revision")
    _require(isinstance(register["risk_gaps"], list) and
             isinstance(register["validation_candidates"], list), "Invalid register list")
    seen = []
    for item in register["risk_gaps"]:
        _require(isinstance(item, dict) and set(item) == RISK_FIELDS,
                 "Unexpected risk gap fields")
        _require(item["risk_id"] in INVENTORY and item["risk_id"] not in seen,
                 "Unknown or duplicate risk gap")
        _require(all(_text(item[k]) for k in RISK_FIELDS - {"risk_id"}),
                 "Missing residual gap, risk summary or suggested owner")
        seen.append(item["risk_id"])
    _require(seen == list(INVENTORY), "Incomplete or reordered risk gap register")
    expected_ids = [f"{oid}-S{n:02d}" for oid in INVENTORY for n in (1, 2)]
    scenario_ids = []
    for item in register["validation_candidates"]:
        _require(isinstance(item, dict) and set(item) == SCENARIO_FIELDS,
                 "Unexpected validation candidate fields (no executed results or lab/run references)")
        oid = item["risk_id"]
        sid = item["scenario_id"]
        _require(oid in INVENTORY and sid in {f"{oid}-S01", f"{oid}-S02"}
                 and sid not in scenario_ids, "Unknown, duplicate or mismatched candidate ID")
        scenario_ids.append(sid)
        _require(item["status"] == "proposed_not_implemented",
                 "Candidate must remain proposed and unimplemented")
        cids = item["control_ids"]
        _require(isinstance(cids, list) and len(cids) >= 2
                 and all(isinstance(cid, str) for cid in cids)
                 and len(set(cids)) == len(cids)
                 and all((oid, cid) in pairs for cid in cids),
                 "Candidate control IDs must be unique proposed links for its own risk")
        _require(all(_text(item[k]) for k in SCENARIO_TEXT),
                 "Missing candidate fixture, expectations, evidence or limitation")
        _require(item["allowed_expectation"] != item["denied_expectation"],
                 "Candidate must distinguish allowed and denied expectations")
    _require(scenario_ids == expected_ids, "Incomplete or reordered validation candidate inventory")
    mapping._validate_text(register)
    mapping.content_sha256(register)


def load():
    pack = mapping.load_mapping(PACK)
    with REGISTER.open("rb") as source:
        register = mapping._read_json(source.read(mapping.MAX_BYTES + 1))
    validate(pack, register)
    return pack, register


def render(pack, register):
    by_risk = defaultdict(list)
    by_candidate = defaultdict(list)
    for item in pack["mappings"]:
        by_risk[item["outcome_id"]].append(item)
    for item in register["validation_candidates"]:
        by_candidate[item["risk_id"]].append(item)
    controls = {m["control_id"] for m in pack["mappings"]}
    native = {x["id"] for x in mapping._load_catalog()["controls"]}
    candidate_controls = {cid for item in register["validation_candidates"]
                          for cid in item["control_ids"]}
    source_rows = {x["id"]: x for x in pack["outcomes"]}
    pin = register["pack"]
    lines = [
        "# OWASP Top 10 for Agentic Applications 2026 · Risk diagnostic (G03)", "",
        "Source: [publisher guide, Version 2026 (December 2025), printed pp. 9–38](" + PDF + ").",
        "See [source attribution and license](SOURCE.md), [draft risk pack](revision-1.json) and [review/candidate register](revision-1-review.json).", "",
        "## Interpretation", "",
        "The ten ASI categories identify agentic risks, not control objectives or regulatory requirements. A native control can contribute to several risks and a risk can require many controls. Each proposed `addresses_risk` relationship has an original rationale and limitation. No relationship establishes actual risk reduction, adequacy, risk rating, control effectiveness, or compliance. All human reviews are pending; no risk has been assessed, accepted or closed. No pack has been activated in the dashboard.", "",
        "The candidate scenarios are **proposed, unimplemented, unrun** local synthetic designs. Neither a candidate ID nor a descriptive reference is a lab manifest, run or assertion ID. The listed evidence is what a future implementation would collect, not observed evidence. A passing future scenario could support a scoped control assertion only, never establish that an entire risk is mitigated.", "",
        "## Summary", "", "| Metric | Count |", "| --- | ---: |",
        f"| Source risk categories | {len(source_rows)} |",
        f"| Risk categories with proposed links | {len(by_risk)} |",
        f"| Draft control/risk relationships | {len(pack['mappings'])} |",
        f"| Distinct native control IDs linked | {len(controls)} of {len(native)} |",
        f"| Risks with explicit residual-gap discussion | {len(register['risk_gaps'])} |",
        f"| Candidate scenario designs | {len(register['validation_candidates'])} |",
        f"| Native controls referenced by candidate designs | {len(candidate_controls)} |",
        "| Human-reviewed/accepted links | 0 |",
        "| Implemented or executed candidate scenarios | 0 |", "",
        "Native controls without a proposed ASI link: " + ", ".join(sorted(native - controls)) + ". This is not a statement that those controls are irrelevant or unnecessary.", "",
        "| Risk | Draft links | Candidate designs |",
        "| --- | ---: | ---: |",
    ]
    for oid, o in source_rows.items():
        lines.append(f"| [{oid}]({o['source_url']}) · {o['title']} | {len(by_risk[oid])} | {len(by_candidate[oid])} |")
    lines += ["", "Counts are not risk weights, ranks or coverage percentages.", "",
              "## Exact pack identity", "",
              "| Object | Revision | Normalized SHA-256 |", "| --- | ---: | --- |",
              f"| OWASP risk pack | {pin['mapping_revision']} | `{pin['sha256']}` |",
              f"| Native catalog {pin['catalog']['schema_version']} | — | `{pin['catalog']['sha256']}` |",
              "", "The publisher edition and hosted guide URL are explicit source references; the normalized digests identify the repository pack and catalog, not a fetched PDF byte hash. Validate further against the pinned publisher guide during authorized review.", "",
              "## Risk-by-risk proposals", ""]
    for item in register["risk_gaps"]:
        oid = item["risk_id"]
        o = source_rows[oid]
        lines += [f"### {oid} — {o['title']}", "",
                  f"[Source: {o['source_locator']}]({o['source_url']}).",
                  "", item["risk_summary"], "",
                  "**Draft native controls:** " + ", ".join(x["control_id"] for x in by_risk[oid]) + ".",
                  "", "**Remaining gaps:** " + item["residual_gap"],
                  "", "**Suggested coordination:** " + item["suggested_ownership"] + ".", "",
                  "#### Candidate validations (not implemented)", ""]
        for candidate in by_candidate[oid]:
            lines += [f"**{candidate['scenario_id']} · {candidate['title']}**", "",
                      "- Proposed controls: " + ", ".join(candidate["control_ids"]) + ".",
                      "- Fixture: " + candidate["fixture_scope"],
                      "- Allowed expectation: " + candidate["allowed_expectation"],
                      "- Denied expectation: " + candidate["denied_expectation"],
                      "- Expected evidence: " + candidate["expected_evidence"],
                      "- Limitations: " + candidate["limitations"], ""]
    lines += ["## How to use the risk pack", "",
              "1. Confirm the specific agent architecture, actors, trust boundaries and applicable risk contexts. Review each proposed link against the published risk, native objective and criteria, and actual enforcement boundary. Record reviewer, date, decision and rationale in a subsequent immutable revision.",
              "2. Assign actual owners and assess residual gaps with the appropriate teams. Source guidance on channel confidentiality, content authenticity, formal memory rollback, cryptographic signing/key custody, human factors and other disciplines may require architecture patterns, additional requirements or organizational coordination. No new canonical control IDs are created by this pack.",
              "3. When selecting a candidate for implementation, create a separate roadmap/lab work item with a validated manifest, disposable synthetic test setup, positive/negative assertions and exact run evidence. Candidate IDs are planning references only. Keep both passing and failing assertion scope and limitations visible; no automated risk closure.",
              "4. Maintain risk views and threat views separately from NIST action/outcome assessment. Never infer a NIST link or MITRE technique from a shared native control; a common control may contribute to multiple independent relationships.", "",
              "## Offline verification", "", "```bash",
              "python -m tools.validate_framework_mapping docs/frameworks/owasp-agentic-top10/2026/revision-1.json",
              "python -m tools.validate_owasp_agentic_top10",
              "python -m unittest tools.test_owasp_agentic_top10 -v",
              "```", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="store_true", help="Regenerate diagnostic report")
    args = parser.parse_args()
    try:
        pack, register = load()
        body = render(pack, register)
        if not SOURCE.is_file():
            raise ValueError("Source attribution document missing")
        if args.render:
            REPORT.write_text(body, encoding="utf-8")
        elif REPORT.read_text(encoding="utf-8") != body:
            raise ValueError("Diagnostic report is stale; use --render")
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"Invalid OWASP ASI revision: {exc}", file=sys.stderr)
        return 1
    print(f"Valid OWASP ASI risk pack: {len(pack['outcomes'])} risks, {len(pack['mappings'])} "
          f"draft links, {len(register['validation_candidates'])} unimplemented validation candidates; human review pending.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
