"""Render and validate the G07 research register and draft profile design offline."""
from collections import Counter
from pathlib import Path
import argparse
import json

from tools.validate_framework_mapping import ROOT, _load_catalog, catalog_identity

REGISTER = ROOT / "docs/frameworks/industry-gap-analysis/gap-register.json"
REPORT = REGISTER.with_name("README.md")
DOMAINS = {
    "REG": ("Registry & governance", 6),
    "IAM": ("Identity & trust", 7),
    "AUTH": ("Authorization", 7),
    "RUN": ("Runtime & supply chain", 6),
    "TOOL": ("Tool & data security", 8),
    "OBS": ("Observability", 6),
    "IR": ("Incident response", 5),
    "LIFE": ("Lifecycle management", 5),
    "MOD": ("Model security", 5),
    "MEM": ("Memory & context security", 4),
    "AUTO": ("Autonomy & human oversight", 4),
    "MULTI": ("Multi-agent security", 4),
    "ASSUR": ("Security assurance", 4),
}
KINDS = {
    "RMF": "risk_management_outcomes", "GEN": "suggested_risk_management_actions",
    "OWASP": "risk_taxonomy", "SP53": "control_catalog", "ATLAS": "threat_taxonomy",
}
PROFILES = {"F", "S", "A", "M", "C"}
DISPOSITIONS = {"extend", "refine", "coordinate", "defer"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(data, catalog, rmf):
    require(data["catalog"] == catalog_identity(catalog), "Baseline catalog digest mismatch")
    require(data["status"] == "draft_design_review", "Gap register is a draft research artifact")
    base = {c["id"] for c in catalog["controls"]}
    expected_rmf = {o["id"] for o in rmf["outcomes"]}
    require({k: v["kind"] for k, v in data["sources"].items()} == KINDS,
            "Missing or misclassified research sources")
    for key, source in data["sources"].items():
        require(all(source.get(field) for field in ("name", "version", "url", "scope")),
                f"Missing source provenance: {key}")
        require(source["url"].startswith("https://"), f"Invalid URL: {key}")
    require(set(data["profiles"]) == PROFILES, "Unexpected profile set")
    require(data["profiles"]["F"]["type"] == "base" and
            all(data["profiles"][p]["type"] == "overlay" for p in "SAM") and
            data["profiles"]["C"]["type"] == "custom", "Unexpected profile hierarchy")
    gaps = data["gaps"]
    ids = [g["id"] for g in gaps]
    require(len(set(ids)) == len(ids), "Duplicate gap IDs")
    proposed_list = [g["proposed_control_id"] for g in gaps if g["disposition"] == "extend"]
    proposed = set(proposed_list)
    require(len(proposed) == len(proposed_list) and not proposed & base,
            "Duplicate or existing proposed control ID")
    require(all(g["disposition"] in DISPOSITIONS for g in gaps), "Unknown disposition")
    refined = []
    owasp = set()
    source_hits = set()
    for g in gaps:
        require(all(g.get(k) for k in ("name", "rationale", "acceptance_sketch",
                                        "baseline_controls", "references")),
                f"Incomplete research detail in {g['id']}")
        require(g["priority"] in (1, 2), f"Unknown priority in {g['id']}")
        require(set(g["baseline_controls"]) <= base, f"Unknown baseline ID in {g['id']}")
        require(set(g["related_proposals"]) <= proposed, f"Unknown proposal in {g['id']}")
        if g["disposition"] == "extend":
            require(g["id"] == "GAP-" + g["proposed_control_id"], "Proposal ID mismatch")
            require(set(g["profile_candidates"]) <= PROFILES - {"C"} and
                    bool(g["profile_candidates"]), f"Invalid profile suggestions for {g['id']}")
        else:
            require("proposed_control_id" not in g and "profile_candidates" not in g,
                    f"Non-extension must not introduce a control or profile: {g['id']}")
        if g["disposition"] == "refine":
            refined.extend(g["baseline_controls"])
        for r in g["references"]:
            key, locator = r["source"], r["locator"]
            require(key in KINDS and bool(locator), f"Unknown/empty source in {g['id']}")
            source_hits.add(key)
            if key == "RMF":
                require(locator in expected_rmf, f"Unknown RMF outcome {locator}")
            if key == "OWASP":
                owasp.add(locator)
    require(len(refined) == len(set(refined)) and set(refined) == base,
            "Every original control should have exactly one refinement group")
    require(source_hits == set(KINDS), "Missing research source")
    require(owasp == {f"ASI{i:02}" for i in range(1,11)}, "Incomplete OWASP risk inventory")
    counts = Counter(x.split("-")[0] for x in base | proposed)
    require(dict(counts) == {k: n for k, (_, n) in DOMAINS.items()}, "Candidate distribution changed")
    return Counter(g["disposition"] for g in gaps)


def read_inputs():
    data = json.loads(REGISTER.read_text(encoding="utf-8"))
    # G08 must preserve a historical baseline catalog snapshot before changing controls.json.
    catalog = _load_catalog()
    rmf = json.loads((ROOT / "docs/frameworks/nist-ai-rmf/1.0/revision-1.json").read_text(encoding="utf-8"))
    return data, catalog, rmf


def cite(g):
    return "; ".join(f"{r['source']} {r['locator']}" for r in g["references"])


def render(data, catalog, rmf):
    counts = validate(data, catalog, rmf)
    base = Counter(c["id"].split("-")[0] for c in catalog["controls"])
    proposed = [g for g in data["gaps"] if g["disposition"] == "extend"]
    lines = [
        "# Industry framework gap analysis (G07)",
        "",
        "**Status: draft design recommendations, not accepted mappings or implemented controls.**",
        "",
        "Generated from [gap-register.json](gap-register.json). Update the JSON and run "
        "`python -m tools.render_industry_gap_register` to refresh this report. "
        "G08 may accept, merge, rename or reject proposals after overlap review; proposed IDs are not canonical until then.",
        "",
        "## Purpose and method",
        "",
        "Agent Range has three complementary deliverables: **Framework** (what to secure), "
        "**Architecture** (where and how to enforce it), and **Range** (how to exercise and validate it). "
        "G07 compares the 30 native controls and the [G02 NIST AI RMF diagnostic](../nist-ai-rmf/1.0/gap-analysis.md) "
        "with complementary published sources. Each row identifies the nearest existing controls, the missing or ambiguous "
        "security behavior, why it warrants a separate objective or refinement, a proposed validation criterion, and research locators. "
        "Priority 1 addresses a direct trust/enforcement or containment gap; priority 2 addresses sustained assurance or enterprise coordination. "
        "Priority is design sequencing, not severity or applicability. No risk or threat row is a control-compliance relationship.",
        "",
        "## Source register",
        "",
        "| Key | Source/version | Type | Scope and limitations |",
        "| --- | --- | --- | --- |",
    ]
    for key, source in data["sources"].items():
        lines.append(f"| {key} | [{source['name']}]({source['url']}) — {source['version']} | "
                     f"{source['kind'].replace('_', ' ')} | {source['scope']} |")
    lines.extend([
        "",
        "Research checked December 16, 2026. SP53 release information: "
        "[NIST's 5.2.0 release notice](https://csrc.nist.gov/news/2025/nist-releases-revision-to-sp-800-53-controls). "
        "ATLAS newer content release: [v2026.11](https://github.com/mitre-atlas/atlas-data/releases/tag/v2026.11). "
        "The exact cited editions remain pinned even as the sources evolve. This is a selected comparative analysis, "
        "not exhaustive inventories of AI 600-1, SP 800-53 or ATLAS. G02 supplies the complete RMF outcome inventory.",
        "",
        "## Proposed distribution",
        "",
        "| Domain | Existing | Proposed additions | Target |",
        "| --- | ---: | ---: | ---: |",
    ])
    for key,(label,target) in DOMAINS.items():
        lines.append(f"| {label} | {base[key]} | {target-base[key]} | {target} |")
    lines.extend([
        f"| **Total** | **{sum(base.values())}** | **{counts['extend']}** | **{sum(base.values())+counts['extend']}** |",
        "",
        f"{counts['extend']} extensions, {counts['refine']} grouped refinements (covering all 30 IDs), "
        f"{counts['coordinate']} enterprise coordination areas and {counts['defer']} explicit deferrals. "
        "The target of 71 is a planning estimate, not a minimum or a claim about industry coverage. "
        "No original IDs, manifests, evidence or catalog digests have changed.",
        "",
        "## Candidate controls",
        "",
        "Profile codes: F foundational, S sensitive data, A high autonomy, M multi-agent. "
        "These are initial applicability suggestions, not a validated profile pack. "
        "Custom profiles select canonical IDs only after the catalog is versioned.",
    ])
    for prefix,(label,_) in DOMAINS.items():
        lines.extend(["", f"### {label}", "",
                      "| Proposed ID / control | Priority / profile | Nearest baseline / related proposals | Gap and distinct boundary | Acceptance sketch | Research locators |",
                      "| --- | --- | --- | --- | --- | --- |"])
        for g in proposed:
            if not g["proposed_control_id"].startswith(prefix+"-"):
                continue
            related = ", ".join(g["baseline_controls"])
            if g["related_proposals"]:
                related += "; proposed: " + ", ".join(g["related_proposals"])
            lines.append(f"| {g['proposed_control_id']} — {g['name']} | {g['priority']} / {', '.join(g['profile_candidates'])} | "
                         f"{related} | {g['rationale']} | {g['acceptance_sketch']} | {cite(g)} |")
    for disposition, title in (("refine","Refinement of existing controls"),("coordinate","Enterprise coordination"),
                               ("defer","Explicit deferrals")):
        lines.extend(["", f"## {title}", "",
                      "| Gap | Existing IDs | Priority | Rationale and action | Acceptance / handoff | Research locators |",
                      "| --- | --- | --- | --- | --- | --- |"])
        for g in data["gaps"]:
            if g["disposition"] == disposition:
                lines.append(f"| {g['id']} — {g['name']} | {', '.join(g['baseline_controls'])} | {g['priority']} | "
                             f"{g['rationale']} | {g['acceptance_sketch']} | {cite(g)} |")
    lines.extend(["", "## Draft control profile design", "",
                  "Profiles are additive selection policies over the same catalog, not separate frameworks or maturity levels. "
                  "The original 30 controls retain their current foundational labels until G08 reviews and versions them. "
                  "A control selection does not imply implementation, applicable scope, evidence, maturity or effectiveness. "
                  "Overlay profiles inherit the foundational selection and can be combined; custom organizational profiles inherit "
                  "foundational requirements and may add controls, stricter parameters or documented exceptions. No silent exemption by omission.",
                  "",
                  "| Profile | Trigger | Proposed additions (before G08 review) |",
                  "| --- | --- | --- |"])
    for p,meta in data["profiles"].items():
        ids = [g["proposed_control_id"] for g in proposed if p in g["profile_candidates"]]
        listed = ", ".join(ids) if ids else "Organization selects versioned canonical IDs; no new IDs"
        lines.append(f"| {meta['name']} ({p}) | {meta['trigger']} | {listed} |")
    lines.extend([
        "",
        "Do not equate these profile lists with complete scope decisions. A user-delegated agent requires IAM-05 regardless of data or autonomy profile. "
        "Shared or persisted memory requires MEM-01/03/04 when relevant even for a non-sensitive single agent. "
        "Consequential actions, generated code, external destinations or resource creation trigger their respective controls regardless of profile label. "
        "G08 should define capability-based applicability; G06 will implement selection, explicit not-applicable rationale and reviewed exceptions.",
        "",
        "Example: a helpdesk agent that retrieves confidential tickets and can make consequential account changes "
        "selects Foundational + Sensitive Data + High Autonomy. If it delegates work to a second agent, add Multi-Agent. "
        "A custom profile can additionally require an enterprise-approved review cadence or tighter transaction limit. "
        "A failure, missing evaluation or exception stays visible and is never recorded as a pass.",
        "",
        "## Handoff to G08 and G09",
        "",
        "1. Review every proposed ID for overlap and scope. Preserve the 30 original IDs; retain the exact 0.1 catalog snapshot and digest. "
        "Separate model-specific evaluation from whole-agent adversarial testing; task goals from individual authorization; single-agent versus inter-agent failure containment; transaction approval from supervision.",
        "2. Refine baseline objectives and tests, then expand the catalog using owner, enforcement point, concrete positive and negative acceptance criteria, evidence kind and applicability. "
        "Maintain distinct architecture, control definition and lab status. New proposals are planned, not tested.",
        "3. G09 pins new mapping revisions to the expanded catalog, preserves old catalog/mapping resolution and historical run compatibility, and records actual review decisions. "
        "No G07 research locator is a reviewed crosswalk; G03 builds independent typed packs and G04 projects only compatible evidence.",
        "4. G06 implements profile schemas, validation, import/export, exception handling and profile-filtered assessment reporting. "
        "Review the proposed profile selection against concrete RAG, read-only tools, transaction and privileged autonomy architecture patterns.",
        "",
        "## Offline checks",
        "",
        "```bash",
        "python -m tools.render_industry_gap_register --check",
        "python -m unittest tools.test_industry_gap_register -v",
        "```",
        "",
        "These checks verify consistency, baseline pin, references to native IDs and the G02 RMF inventory, and the proposed distribution. "
        "They do not verify the live external source text, approve the research relationships or prove control effectiveness.",
        "",
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        report = render(*read_inputs())
        if args.check:
            require(REPORT.exists() and REPORT.read_text(encoding="utf-8") == report,
                    "Report is stale; regenerate with python -m tools.render_industry_gap_register")
            print("G07 gap register and report are consistent.")
        else:
            REPORT.write_text(report, encoding="utf-8")
            print("Rendered G07 industry gap report.")
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Gap register error: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
