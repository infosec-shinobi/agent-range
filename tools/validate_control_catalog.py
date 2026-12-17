"""Validate and render the native 0.2 control catalog; no execution or assessment."""
from collections import Counter
import argparse
import json
from jsonschema import Draft202012Validator

from tools.validate_framework_mapping import (
    ROOT, CATALOG, MAX_BYTES, _load_catalog, _read_json, _validate_text, catalog_identity,
)

SCHEMA = ROOT / "schemas/control-catalog.schema.json"
GAP_REGISTER = ROOT / "docs/frameworks/industry-gap-analysis/gap-register.json"
MATRIX = ROOT / "docs/controls/control-matrix.md"
HANDBOOK = ROOT / "docs/controls/control-catalog.md"
PROFILES = ROOT / "docs/controls/profiles.md"
BASELINE_PIN = {
    "schema_version": "0.1",
    "sha256": "141e8e4ba5992aebe8ae6f43eb3f2934d15493560a3f27fc8b8ab2960f7f2899",
}
PROFILE_KEYS = {"F": "foundational", "S": "sensitive_data", "A": "high_autonomy", "M": "multi_agent"}
EXPECTED_DISTRIBUTION = {
    "REG": 6, "IAM": 7, "AUTH": 7, "RUN": 6, "TOOL": 8, "OBS": 6, "IR": 5,
    "LIFE": 5, "MOD": 5, "MEM": 4, "AUTO": 4, "MULTI": 4, "ASSUR": 4,
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_inputs():
    with CATALOG.open("rb") as file:
        catalog = _read_json(file.read(MAX_BYTES + 1))
    baseline = _load_catalog("0.1")
    research = json.loads(GAP_REGISTER.read_text(encoding="utf-8"))
    return catalog, baseline, research


def validate(catalog, baseline, research):
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    error = next(Draft202012Validator(schema).iter_errors(catalog), None)
    if error is not None:
        raise ValueError(f"Invalid catalog schema at {error.json_path}: {error.validator}")
    _validate_text(catalog)
    require(catalog_identity(baseline) == BASELINE_PIN == research["catalog"], "Historical baseline digest mismatch")
    base = {c["id"]: c for c in baseline["controls"]}
    by_id = {c["id"]: c for c in catalog["controls"]}
    require(len(base) == 30 and len(by_id) == len(catalog["controls"]), "Duplicate or missing control IDs")
    require(set(base) <= set(by_id), "Historical canonical IDs must be preserved")
    added = {g["proposed_control_id"]: g for g in research["gaps"] if g["disposition"] == "extend"}
    refined = {cid: g["id"] for g in research["gaps"] if g["disposition"] == "refine" for cid in g["baseline_controls"]}
    require(set(by_id) - set(base) == set(added), "Catalog additions must match approved G08 design scope")
    require(set(catalog["domains"]) == set(EXPECTED_DISTRIBUTION), "Unexpected control domains")
    require(Counter(c["domain"] for c in by_id.values()) == EXPECTED_DISTRIBUTION, "Unexpected control distribution")
    require(catalog["profiles"]["foundational"]["kind"] == "base"
            and catalog["profiles"]["foundational"]["inherits"] == [], "Foundational must be independent")
    for key in ("sensitive_data", "high_autonomy", "multi_agent", "custom_organizational"):
        rule = catalog["profiles"][key]
        expected_kind = "custom" if key == "custom_organizational" else "overlay"
        require(rule["kind"] == expected_kind and rule["inherits"] == ["foundational"], "Invalid profile inheritance")
    for cid, control in by_id.items():
        prefix = cid.split("-")[0]
        require(prefix == control["domain"] and prefix in catalog["domains"], f"Domain mismatch: {cid}")
        applicability = control["applicability"]
        require(set(applicability["any_capability"]) <= set(catalog["capabilities"]), f"Unknown capability: {cid}")
        require(control["tier"] == ("foundational" if "foundational" in applicability["profiles"] else "advanced"),
                f"Tier/profile mismatch: {cid}")
        require(applicability["any_capability"] or control["tier"] == "foundational",
                f"An unconditional control belongs in the base profile: {cid}")
        positive, negative = control["acceptance_criteria"]["positive"], control["acceptance_criteria"]["negative"]
        require(positive != negative, f"Positive and negative criteria must be distinct: {cid}")
        require(control["test"] == f"Positive: {positive} Negative: {negative}", f"Legacy test text drift: {cid}")
        require(control["architecture_patterns"] != [control["enforcement_point"]],
                f"Architecture guidance simply restates enforcement point: {cid}")
        if cid in base:
            previous = base[cid]
            require(control["name"] == previous["name"], f"Historical control name changed: {cid}")
            require(control["lab_status"] == previous["lab_status"], f"Historical lab status changed: {cid}")
            require(control["objective"] != previous["objective"], f"Baseline objective was not refined: {cid}")
            require(control["design_provenance"] == {"gap_id": refined[cid], "change": "refined"},
                    f"Refinement provenance mismatch: {cid}")
            require("foundational" in applicability["profiles"], f"Baseline profile removed: {cid}")
        else:
            gap = added[cid]
            require(control["lab_status"] == "planned", f"New control cannot claim lab coverage: {cid}")
            require(control["name"] == gap["name"], f"G07 proposal name mismatch: {cid}")
            require(control["design_provenance"] == {"gap_id": gap["id"], "change": "added"},
                    f"G07 proposal provenance mismatch: {cid}")
            require(set(applicability["profiles"]) == {PROFILE_KEYS[k] for k in gap["profile_candidates"]},
                    f"G07 profile proposal changed without documented revision: {cid}")
    # Verify UTF-8 and normalized digest independently of schema formatting.
    catalog_identity(catalog)
    return by_id


def profile_preview(catalog, overlays=(), capability_states=None):
    """Offline design preview only, not G06 profile activation or a control assessment.

    Capability keys may be present, absent, or unknown. Omitted keys are unknown.
    A known-present capability independently requires the relevant control even
    without an overlay. Explicit absence of *all* alternative capabilities only
    identifies an untriggered scope condition; it never grants an N/A exception.
    Every control remains visible, including unknown scope outside selection.
    """
    if capability_states is None:
        capability_states = {}
    selected = {"foundational", *overlays}
    require(selected <= {"foundational", "sensitive_data", "high_autonomy", "multi_agent"}, "Unknown overlay")
    require(set(capability_states) <= set(catalog["capabilities"]), "Unknown capability")
    require(all(state in ("present", "absent", "unknown") for state in capability_states.values()),
            "Unknown capability state")
    rows = []
    for control in catalog["controls"]:
        applicable = control["applicability"]
        matched_profiles = [p for p in applicable["profiles"] if p in selected]
        conditions = applicable["any_capability"]
        present = [key for key in conditions if capability_states.get(key) == "present"]
        if not conditions or present:
            scope = "triggered"
        elif all(capability_states.get(key) == "absent" for key in conditions):
            scope = "not_triggered"
        else:
            scope = "unknown"
        rows.append({
            "control_id": control["id"], "selected_by_profiles": matched_profiles,
            "triggered_capabilities": present, "scope_status": scope,
            "selected": bool(matched_profiles) or scope == "triggered",
        })
    return rows


def safe_cell(value):
    return value.replace("|", "\\|")


def matrix(catalog):
    pin = catalog_identity(catalog)
    lines = [
        "# Agent Range control matrix — 0.2 draft", "",
        f"**Catalog digest:** `{pin['sha256']}` · {len(catalog['controls'])} canonical draft controls.", "",
        "Generated from [controls.json](controls.json). For objective, risk, architecture, acceptance criteria and required evidence, "
        "see the [detailed control handbook](control-catalog.md). [Profiles and capability scope](profiles.md) are selection guidance, not assessments.", "",
        "Product names retained from 0.1 are unverified integration candidates, not claims of feature parity. "
        "The expanded catalog uses vendor-neutral technology categories; a control with initial lab coverage has only scoped historical assertions. "
        "All new controls are planned; no control effectiveness has been assessed.", "",
        "| ID | Control | Profiles | Accountable owner | Enforcement point | Evidence kind | Lab status |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for c in catalog["controls"]:
        lines.append("| " + " | ".join(safe_cell(x) for x in (
            c["id"], c["name"], ", ".join(catalog["profiles"][p]["name"] for p in c["applicability"]["profiles"]),
            c["owner"], c["enforcement_point"], c["evidence_kind"], c["lab_status"])) + " |")
    lines.extend(["", "Evidence coverage and control effectiveness are deliberately separate; no reviewed external mapping is loaded.", ""])
    return "\n".join(lines)


def handbook(catalog):
    lines = [
        "# Agent Range canonical control handbook — 0.2 draft", "",
        "Generated from [controls.json](controls.json). See the [matrix](control-matrix.md), [profiles](profiles.md) "
        "and [G07 research register](../frameworks/industry-gap-analysis/README.md).", "",
        "This is proposed vendor-neutral native security architecture guidance. Acceptance criteria are designs to evaluate, "
        "not implemented tests. Required evidence fields describe proposed artifacts; they are not a new evidence schema. "
        "Pair evidence with applicable control ID, environment, timestamp, agent/model/policy versions where known, exact run or review reference, "
        "and scope/limitations. Keep secrets and raw sensitive input out of evidence. Native controls do not assert external compliance.", "",
        "- Technical: direct observation from scoped authorized tests or system records.",
        "- Manual: documented assessment by the accountable reviewer; negative criteria evaluate missing or inadequate review.",
        "- Hybrid: both technical and accountable review evidence may be necessary.",
    ]
    for domain, name in catalog["domains"].items():
        lines.extend(["", f"## {name}", ""])
        for c in catalog["controls"]:
            if c["domain"] != domain:
                continue
            a = c["applicability"]
            criteria = c["acceptance_criteria"]
            lines.extend([
                f"### {c['id']} — {c['name']}", "",
                f"**Objective:** {c['objective']}", "",
                f"**Risk addressed:** {c['risk_addressed']}", "",
                f"**Owner:** {c['owner']}", "",
                f"**Enforcement point:** {c['enforcement_point']}", "",
                f"**Architecture pattern:** {'; '.join(c['architecture_patterns'])}", "",
                f"**Technology options:** {', '.join(c['technology_options'])}.", "",
                f"**Scope:** {a['scope']}", "",
                f"**Profile selection:** {', '.join(catalog['profiles'][p]['name'] for p in a['profiles'])}. "
                f"**Capability trigger (any):** {', '.join(a['any_capability']) or 'unconditional'}.", "",
                "**Acceptance criteria (proposed)**", "",
                f"- Positive: {criteria['positive']}",
                f"- Negative: {criteria['negative']}", "",
                f"**Required evidence ({c['evidence_kind']}):** {', '.join(f'`{e}`' for e in c['evidence'])}.", "",
                f"**Lab status:** {c['lab_status']}. **Design origin:** {c['design_provenance']['gap_id']}.", "",
            ])
    return "\n".join(lines)


EXAMPLES = (
    ("Internal RAG assistant", ("sensitive_data",), ("model_inference","retrieval","data_access","sensitive_data","telemetry","runtime_execution")),
    ("Read-only enterprise tool agent", (), ("model_inference","tool_use","mcp","data_access","user_delegation","credential_use","protected_actions","telemetry","runtime_execution")),
    ("Consequential business transaction agent", ("sensitive_data","high_autonomy"), ("model_inference","tool_use","protected_actions","user_delegation","credential_use","data_access","sensitive_data","consequential_actions","autonomous_workflow","telemetry","runtime_execution")),
    ("Privileged distributed infrastructure agent", ("sensitive_data","high_autonomy","multi_agent"), ("model_inference","tool_use","credential_use","elevated_access","protected_actions","code_execution","consequential_actions","autonomous_workflow","multi_agent","delegation","multi_hop_delegation","generated_resources","network_access","outbound_transfer","telemetry","runtime_execution","sensitive_data")),
)


def profile_document(catalog):
    lines = [
        "# Control profile architecture — draft selection design", "",
        "Generated from [controls.json](controls.json). G08 defines canonical applicability metadata, not an organization profile importer, "
        "a live policy engine, or an assessment status. G06 implements organization-specific profile packs, selection UI, scoped exceptions and exports.", "",
        "1. Always select the Foundational profile. Overlay profile members add selections; duplicates are counted once.",
        "2. A known-present capability independently selects any triggered control even if its overlay was not chosen. "
        "Unconditional controls are always selected. Candidate profile membership is not equivalent to applicability.",
        "3. Capability triggers are OR rules. A trigger is satisfied when at least one listed capability is known present. "
        "If all listed capabilities are explicitly absent, the condition is not triggered; otherwise unexplored capability is unknown.",
        "4. Retain all controls for review. Unknown scope never implies not applicable; even a not-triggered condition requires documented scope "
        "review before N/A. Selection and scope do not imply implementation, test result, exception, compliance or effectiveness.",
        "5. Custom Organizational is an additive extension of Foundational; future pack may refer only to canonical control IDs at the pinned catalog version, "
        "add stricter parameters, accountable review and explicit exceptions. It cannot silently remove applicable native controls.", "",
        "## Profile membership", "",
        "| Profile | Direct membership | Inherited selection (before capability triggers) |",
        "| --- | ---: | ---: |",
    ]
    for p, meta in catalog["profiles"].items():
        direct = {c["id"] for c in catalog["controls"] if p in c["applicability"]["profiles"]}
        inherited = {c["id"] for c in catalog["controls"] if "foundational" in c["applicability"]["profiles"]} | direct
        lines.append(f"| {meta['name']} | {len(direct) if p != 'custom_organizational' else 'Defined by organization (future)'} | {len(inherited)} |")
    lines.extend(["", "Direct member IDs (overlay lists may overlap):", ""])
    for p, meta in catalog["profiles"].items():
        if p == "custom_organizational":
            continue
        ids = [c["id"] for c in catalog["controls"] if p in c["applicability"]["profiles"]]
        lines.extend([f"- **{meta['name']}:** {', '.join(ids)}"])
    lines.extend(["", "## Capability vocabulary", "", "| Capability | Meaning |", "| --- | --- |"])
    for key, meaning in catalog["capabilities"].items():
        lines.append(f"| `{key}` | {safe_cell(meaning)} |")
    lines.extend([
        "", "## Illustrative architecture profiles", "",
        "These examples are not complete assessments. Listed capabilities are present; all others are unknown, not absent. "
        "Every unselected unknown-scope row remains visible for review. Counts are selected design expectations, not compliance scores.", "",
        "| Pattern | Selected profiles | Selected IDs incl. triggers | Known-triggered | Unknown scope (all controls) |",
        "| --- | --- | ---: | ---: | ---: |",
    ])
    for name, overlays, caps in EXAMPLES:
        preview = profile_preview(catalog, overlays, dict.fromkeys(caps, "present"))
        selected = sum(r["selected"] for r in preview)
        triggered = sum(r["scope_status"] == "triggered" for r in preview)
        unknown = sum(r["scope_status"] == "unknown" for r in preview)
        profile_list = " + ".join(catalog["profiles"][p]["name"] for p in ("foundational", *overlays))
        lines.append(f"| {name} | {profile_list} | {selected} | {triggered} | {unknown} |")
    lines.extend(["", "Exact capabilities used in the illustrative examples:", ""])
    for name, _, caps in EXAMPLES:
        lines.append(f"- **{name}:** {', '.join(caps)}.")
    lines.extend(["", "Example: a read-only agent acting on behalf of a user selects IAM-05 even without the Sensitive Data or High Autonomy overlay. "
                  "A multi-agent system without subordinate handoffs must still review MULTI-03; only actual multi-hop delegation triggers that specific scope rule. "
                  "These previews do not support importing or enforcing profile configurations.", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="store_true", help="Regenerate derived Markdown from the validated catalog")
    args = parser.parse_args()
    try:
        catalog, baseline, research = read_inputs()
        validate(catalog, baseline, research)
        for path, content in ((MATRIX, matrix(catalog)), (HANDBOOK, handbook(catalog)), (PROFILES, profile_document(catalog))):
            if args.render:
                path.write_text(content, encoding="utf-8")
            else:
                require(path.exists() and path.read_text(encoding="utf-8") == content,
                        f"Generated documentation stale: {path.name}; run with --render")
        print(f"VALID: {catalog['schema_version']} · {len(catalog['controls'])} draft native controls")
        print(f"Catalog SHA-256: {catalog_identity(catalog)['sha256']}")
        print("Historical 0.1 identity preserved. Structural validation is not assessment or framework alignment.")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Catalog validation failed: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
