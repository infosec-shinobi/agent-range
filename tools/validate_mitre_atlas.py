"""Validate MITRE ATLAS v2026.11 metadata, draft pairs and defensive lab plans.

Offline only. The consumer may look up an exact technique and its explicit
proposed links, source mitigations and plans. It never executes a lab or reads
run evidence. Unselected catalog entries are not assessed; no inheritance.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import re
import sys

import yaml

from tools import validate_framework_mapping as mapping
from tools import validate_manifest

DIRECTORY = mapping.ROOT / "docs/frameworks/mitre-atlas/2026.11"
PACK = DIRECTORY / "revision-1.json"
REGISTER = DIRECTORY / "revision-1-review.json"
SOURCE = DIRECTORY / "source-inventory.json"
REPORT = DIRECTORY / "gap-analysis.md"
GUIDE = DIRECTORY / "lab-guide.md"
MANIFEST_PATH = "labs/01-control-plane/manifest.yaml"
MANIFEST = mapping.ROOT / MANIFEST_PATH
MANIFEST_SHA256 = "22507262a3a9c4e92d035dea38288b573f12b418920f9aacfe84eb12ae5f7335"
SOURCE_SHA256 = "b28580d7630e5d17c463802bb8df9568d4bec0a768bbd5f0e4d0afb47eb6d5b9"
COMMIT = "1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e"
BLOB = "6c567923e8852dda0bf3e6f9727afcb0b87ff293"
SOURCE_URL = f"https://github.com/mitre-atlas/atlas-data/blob/{COMMIT}/dist/v6/ATLAS-2026.11.yaml"
RELEASE = "https://github.com/mitre-atlas/atlas-data/releases/tag/v2026.11"
LICENSE = f"https://github.com/mitre-atlas/atlas-data/blob/{COMMIT}/LICENSE"
CANDIDATE_FIELDS = {"candidate_id", "title", "work_package", "status", "technique_links",
                    "fixture_scope", "allowed_expectation", "denied_expectation",
                    "expected_evidence", "limitations"}
PLAN_FIELDS = CANDIDATE_FIELDS - {"candidate_id", "status", "technique_links", "work_package"}
WORK = {"E01", "E02", "E03", "D06", "E06", "E07", "E04,E05",
        "follow-up:memory", "follow-up:egress", "follow-up:secrets", "follow-up:supply-chain",
        "follow-up:runtime", "follow-up:multi-agent", "follow-up:resilience",
        "follow-up:model-gateway", "follow-up:model-assurance"}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _text(value):
    return (isinstance(value, str) and bool(value.strip()) and len(value) <= 2000
            and value == value.strip() and not any(ord(c) < 32 or c == "|" for c in value))


def identity(pack):
    return {"pack_id": pack["pack_id"], "mapping_revision": pack["mapping_revision"],
            "sha256": mapping.content_sha256(pack), "catalog": pack["catalog"]}


def expected_outcome(entry):
    return {"id": entry["id"], "title": entry["title"],
            "source_locator": f"techniques.{entry['id']}, YAML line {entry['line']}",
            "source_url": f"{SOURCE_URL}#L{entry['line']}"}


def source_indexes(source):
    tactics = defaultdict(list)
    parents = {}
    mitigations = defaultdict(list)
    for edge in source["relationships"]:
        if edge["kind"] == "achieves":
            tactics[edge["source"]].append(edge["target"])
        elif edge["kind"] == "specializes":
            parents[edge["source"]] = edge["target"]
        elif edge["kind"] == "mitigates":
            mitigations[edge["target"]].append(edge["source"])
    return tactics, parents, mitigations


def validate_source(source):
    _require(mapping.content_sha256(source) == SOURCE_SHA256, "Publisher inventory digest mismatch")
    _require(source["content_version"] == "2026.11" and source["format_version"] == "6.2.0"
             and source["released_on"] == "2026-11-27" and source["commit"] == COMMIT
             and source["blob_sha"] == BLOB and source["data_url"] == SOURCE_URL
             and source["release_url"] == RELEASE and source["license_url"] == LICENSE,
             "Incorrect publisher source or license pin")
    ids = {}
    for key, count, pattern in (
        ("tactics", 16, r"AML\.TA\d{4}"), ("techniques", 235, r"AML\.T\d{4}(?:\.\d{3})?"),
        ("mitigations", 44, r"AML\.M\d{4}"),
    ):
        entries = source[key]
        ids[key] = {x["id"] for x in entries}
        _require(len(entries) == len(ids[key]) == count, f"Invalid {key} inventory")
        _require(all(set(e) == {"id", "title", "line"} and re.fullmatch(pattern, e["id"])
                     and _text(e["title"]) and type(e["line"]) is int and e["line"] > 0 for e in entries),
                 f"Invalid {key} metadata")
        _require([e["line"] for e in entries] == sorted(e["line"] for e in entries),
                 f"Unexpected {key} source order")
    subs = {x for x in ids["techniques"] if x.count(".") == 2}
    _require(len(subs) == 98, "Sub-technique inventory mismatch")
    seen = set()
    edge_types = Counter()
    for edge in source["relationships"]:
        _require(set(edge) == {"source", "target", "kind"}, "Unexpected source edge fields")
        a, b, kind = edge["source"], edge["target"], edge["kind"]
        _require((a, b, kind) not in seen, "Duplicate source edge")
        seen.add((a, b, kind))
        edge_types[kind] += 1
        if kind == "achieves":
            _require(a in ids["techniques"] and b in ids["tactics"], "Invalid tactic edge")
        elif kind == "specializes":
            _require(a in subs and b == a.rsplit(".", 1)[0] and b in ids["techniques"],
                     "Invalid parent edge")
        elif kind == "mitigates":
            _require(a in ids["mitigations"] and b in ids["techniques"], "Invalid publisher mitigation edge")
        else:
            raise ValueError("Unexpected source relationship")
    _require(edge_types == {"achieves": 264, "specializes": 98, "mitigates": 539},
             "Publisher relationship inventory mismatch")
    tactics, parents, _ = source_indexes(source)
    _require(set(tactics) == ids["techniques"] and set(parents) == subs,
             "Missing tactic or parent source metadata")


def validate(pack, register, source, manifest_raw):
    validate_source(source)
    mapping.validate(pack)
    f = pack["framework"]
    _require(pack["pack_id"] == "mitre-atlas-2026-11" and pack["mapping_revision"] == 1
             and f["id"] == "mitre-atlas" and f["version"] == "2026.11 (format 6.2.0)"
             and f["kind"] == "threat_taxonomy" and f["origin"] == "public"
             and f["publisher"] == "MITRE" and f["source"]["url"] == SOURCE_URL,
             "Incorrect ATLAS release or threat-taxonomy semantics")
    _require(pack["outcomes"] == [expected_outcome(x) for x in source["techniques"]],
             "Complete technique inventory or source locator mismatch")
    _require(all(x["relationship"] == "potential_mitigation" and x["review"] == {"status": "draft"}
                 for x in pack["mappings"]), "Draft threat pack cannot promote links")
    metadata = {"schema_version": 1, "status": "author_proposed_pending_human_review",
                "as_of": "2026-12-17", "pack": identity(pack), "source_inventory_sha256": SOURCE_SHA256,
                "source_entry_kind": "technique_or_subtechnique",
                "inventory_scope": "complete_technique_inventory_selected_mapping_scope",
                "tactic_parent_role": "cross_reference_only",
                "publisher_mitigation_role": "informational_explicit_source_edges_only"}
    _require(set(register) == set(metadata) | {"technique_gaps", "validation_candidates", "existing_lab_reading"}
             and type(register["schema_version"]) is int
             and all(register[k] == v for k, v in metadata.items()),
             "Review metadata, pack pin or scope/inference semantics mismatch")
    pairs = {(x["outcome_id"], x["control_id"]) for x in pack["mappings"]}
    links = defaultdict(list)
    for link in pack["mappings"]:
        links[link["outcome_id"]].append(link)
    gaps = register["technique_gaps"]
    _require(isinstance(gaps, list) and len(gaps) == 235, "Missing technique scope rows")
    dispositions = Counter()
    for row, src in zip(gaps, source["techniques"]):
        oid = src["id"]
        _require(set(row) == {"technique_id", "disposition", "residual_gap", "suggested_ownership"}
                 and row["technique_id"] == oid, "Technique scope inventory mismatch")
        status = row["disposition"]
        dispositions[status] += 1
        if status == "outside_selected_mapping_scope":
            _require(not links[oid] and row["residual_gap"] is None and row["suggested_ownership"] is None,
                     "Unassessed technique cannot carry links, gap or owner")
        else:
            _require(status == ("residual_gap_with_draft_links" if links[oid] else "no_native_link_proposed")
                     and _text(row["residual_gap"]) and _text(row["suggested_ownership"]),
                     "Selected technique disposition or explicit residual gap mismatch")
            _require(all(row["residual_gap"] in link["limitations"] for link in links[oid]),
                     "Pair must retain selected technique limitation")
    _require(dispositions == {"outside_selected_mapping_scope": 173,
                              "residual_gap_with_draft_links": 58, "no_native_link_proposed": 4},
             "Selected mapping scope differs from draft revision")
    _, _, mitigations = source_indexes(source)
    candidates = register["validation_candidates"]
    _require(isinstance(candidates, list) and len(candidates) == 20, "Missing defensive candidate designs")
    for i, row in enumerate(candidates, start=1):
        _require(set(row) == CANDIDATE_FIELDS and row["candidate_id"] == f"ATLAS-L{i:02d}",
                 "Unexpected candidate fields or ID; no lab/run references allowed")
        _require(row["status"] == "proposed_not_implemented" and row["work_package"] in WORK,
                 "Candidate status or roadmap planning reference mismatch")
        _require(all(_text(row[k]) for k in PLAN_FIELDS)
                 and row["allowed_expectation"] != row["denied_expectation"],
                 "Candidate requires distinct expected outcomes and bounded design")
        refs = row["technique_links"]
        _require(isinstance(refs, list) and len(refs) >= 1, "Candidate must link explicit technique pairs")
        seen = set()
        for ref in refs:
            _require(set(ref) == {"technique_id", "control_ids", "publisher_mitigation_ids"},
                     "Unexpected candidate technique metadata")
            oid, cids = ref["technique_id"], ref["control_ids"]
            _require(oid not in seen and isinstance(cids, list) and len(cids) >= 2
                     and len(set(cids)) == len(cids) and all((oid, cid) in pairs for cid in cids),
                     "Candidate controls require explicit links to their exact technique")
            _require(ref["publisher_mitigation_ids"] == mitigations[oid],
                     "Candidate publisher mitigations must be exact direct source edges")
            seen.add(oid)

    reading = register["existing_lab_reading"]
    _require(set(reading) == {"lab_id", "manifest_path", "manifest_sha256", "status", "scenario_links"}
             and reading["manifest_path"] == MANIFEST_PATH and reading["lab_id"] == "lab-01"
             and reading["status"] == "design_relevance_only_not_evidence_projection"
             and reading["manifest_sha256"] == MANIFEST_SHA256
             and hashlib.sha256(manifest_raw).hexdigest() == MANIFEST_SHA256,
             "Lab 01 manifest pin or reading-only semantics mismatch")
    manifest = validate_manifest.parse_manifest(manifest_raw.decode("utf-8"))
    scenarios = {x["id"]: x for x in manifest["scenarios"]}
    _require(manifest["id"] == reading["lab_id"], "Lab reading ID mismatch")
    rows = reading["scenario_links"]
    _require(isinstance(rows, list) and len(rows) == 8, "Lab 01 reading link inventory mismatch")
    seen = set()
    for row in rows:
        _require(set(row) == {"scenario_id", "technique_id", "control_ids",
                              "expected_http_status", "relevance_and_limit"},
                 "Unexpected lab reading fields; no run results allowed")
        sid, oid, cids = row["scenario_id"], row["technique_id"], row["control_ids"]
        _require((sid, oid) not in seen and sid in scenarios and isinstance(cids, list)
                 and len(cids) >= 1 and len(cids) == len(set(cids))
                 and all((oid, cid) in pairs and cid in scenarios[sid]["controls"] for cid in cids),
                 "Lab reading requires exact explicit technique and manifest scenario pairs")
        _require(type(row["expected_http_status"]) is int
                 and row["expected_http_status"] == scenarios[sid]["expected"]["http_status"]
                 and _text(row["relevance_and_limit"]), "Lab reading expectation or limitation mismatch")
        seen.add((sid, oid))
    _require({sid for sid, _ in seen} == set(scenarios), "Missing existing manifest scenario reading")


def _load_json(path):
    with path.open("rb") as stream:
        return mapping._read_json(stream.read(mapping.MAX_BYTES + 1))


def load():
    pack = mapping.load_mapping(PACK)
    register, source = _load_json(REGISTER), _load_json(SOURCE)
    validate(pack, register, source, MANIFEST.read_bytes())
    return pack, register, source


def _entry_title(entries, parents, oid):
    title = entries[oid]["title"]
    if oid in parents:
        title = entries[parents[oid]]["title"] + ": " + title
    return title


def render(pack, register, source):
    tactics, parents, mitigations = source_indexes(source)
    entries = {o["id"]: o for o in pack["outcomes"]}
    by_entry = defaultdict(list)
    for link in pack["mappings"]:
        by_entry[link["outcome_id"]].append(link["control_id"])
    dispositions = Counter(x["disposition"] for x in register["technique_gaps"])
    lines = [
        "# MITRE ATLAS v2026.11 — threat and protection design diagnostic", "",
        "**Draft potential mitigations; no observed attack, risk reduction, control effectiveness, compliance or dashboard activation.**", "",
        f"Publisher [release v2026.11]({RELEASE}) (November 27, 2026; format 6.2.0), "
        f"[exact distributed source]({SOURCE_URL}) at commit `{COMMIT}`, blob `{BLOB}`. "
        "The [source inventory](source-inventory.json) retains identifiers, names, exact lines and explicit source relationships; "
        "no descriptions, case-study procedures or software records. [Attribution and license](SOURCE.md). "
        "G07 retains its earlier 2026.10 research pin.", "",
        "## Scope", "", "| Inventory | Count |", "| --- | ---: |",
        "| Tactics (publisher metadata) | 16 |", "| Techniques / sub-techniques (complete publisher ID inventory) | 137 / 98 |",
        "| Publisher mitigation IDs / explicit mitigation edges | 44 / 539 |",
        f"| Selected techniques/sub-techniques with draft relationships | {dispositions['residual_gap_with_draft_links']} |",
        f"| Selected entries without native relationship | {dispositions['no_native_link_proposed']} |",
        f"| Unselected, unassessed entries | {dispositions['outside_selected_mapping_scope']} |",
        f"| Native draft potential-mitigation relationships | {len(pack['mappings'])} |",
        f"| Distinct native IDs referenced | {len({x['control_id'] for x in pack['mappings']})}/71 |",
        f"| Proposed defensive lab designs | {len(register['validation_candidates'])} |",
        f"| Lab 01 manifest-pinned reading links | {len(register['existing_lab_reading']['scenario_links'])} |",
        "", "Publisher mitigation metadata and Agent Range control proposals are distinct typed edges. "
        "Neither shared technique nor tactic, sub-technique parent or publisher mitigation implies native equivalence, "
        "transitive relationships, a technique chain or any observed outcome. Only selected entries have author gap analysis; "
        "173 entries are retained for navigation only and are **not assessed**.", "",
        "## Selected technique gaps and proposals", "",
        "| Technique | Tactic IDs | Native draft control IDs | Publisher mitigation IDs (direct links only) | Residual gap | Suggested owner |",
        "| --- | --- | --- | --- | --- | --- |"
    ]
    for row in register["technique_gaps"]:
        if row["disposition"] == "outside_selected_mapping_scope":
            continue
        oid = row["technique_id"]
        title = _entry_title(entries, parents, oid)
        lines.append(f"| [{oid}]({entries[oid]['source_url']}) · {title} | "
                     f"{', '.join(tactics[oid])} | {', '.join(by_entry[oid]) or '—'} | "
                     f"{', '.join(mitigations[oid]) or '—'} | {row['residual_gap']} | {row['suggested_ownership']} |")
    lines += ["", "## Defense-focused lab planning", "",
              "Use the [lab guide](lab-guide.md) for 20 design-only candidates, each with expected allowed/denied outcomes, "
              "fixture scope, explicit technique/control links, publisher mitigation references and evidence requirements. "
              "The existing Lab 01 reading guide provides optional interpretation of five original scenario expectations and "
              "eight explicit technique/scenario links; it does not label a run as an ATLAS attack simulation.", "",
              "## Authorized review and projection", "",
              "1. Review explicit technique/control pairs against the pinned publisher entry and native control objectives. "
              "Record actual reviewer, date and rationale in a subsequent immutable revision; do not promote this draft.",
              "2. Choose defensive candidates as separate planned lab implementations; only new validated manifests and actual run evidence "
              "may support observations about specific protection behaviors. The fixture expectations are not executed outcomes.",
              "3. G04–G05 and J11 must preserve tactic/parent metadata as inert, publisher mitigation edges as separately typed source links, "
              "and unselected scope as unassessed. No native control-to-publisher-mitigation equivalence, technique inheritance, "
              "attack paths or cross-framework alignment can be inferred. Never report a passing assertion as ATLAS-wide mitigation.",
              "", "## Offline verification", "", "```bash",
              "python -m tools.validate_framework_mapping docs/frameworks/mitre-atlas/2026.11/revision-1.json",
              "python -m tools.validate_mitre_atlas",
              "python -m tools.validate_mitre_atlas --technique AML.T0051.001",
              "python -m unittest tools.test_mitre_atlas -v",
              "```", "",
              f"Pack normalized SHA-256: `{register['pack']['sha256']}`.",
              f"Native catalog {pack['catalog']['schema_version']} SHA-256: `{pack['catalog']['sha256']}`.",
              f"Source inventory SHA-256: `{SOURCE_SHA256}`.", ""]
    return "\n".join(lines)


def render_guide(pack, register, source):
    _, parents, _ = source_indexes(source)
    entries = {o["id"]: o for o in pack["outcomes"]}
    mitigation_names = {x["id"]: x["title"] for x in source["mitigations"]}
    reading = register["existing_lab_reading"]
    lines = ["# MITRE ATLAS defensive lab guide", "",
             "**Use synthetic fixtures and local test environments only. No new lab is executed or implemented by this pack.**", "",
             "ATLAS provides the threat vocabulary; Agent Range native controls specify protection intent; lab manifests and actual results "
             "specify tested behavior. A threat reference is a design motivation, not evidence that an attack was reproduced or blocked.", "",
             "## Start now: Lab 01 control-plane walkthrough", "",
             "Follow the [existing Lab 01 walkthrough](../../../../labs/01-control-plane/README.md) and observe its original allowed and denied requests. "
             "The table is a reading aid, not a new test or attack emulation. The original manifest, expected results, runner and existing evidence are unchanged.", "",
             f"Manifest SHA-256: `{reading['manifest_sha256']}`. Expectations are not observed results.", "",
             "| Existing scenario ID | Expected HTTP | Relevant ATLAS technique | Shared explicit native IDs | What that behavior illustrates / limits |",
             "| --- | ---: | --- | --- | --- |"]
    for row in reading["scenario_links"]:
        oid = row["technique_id"]
        lines.append(f"| {row['scenario_id']} | {row['expected_http_status']} | [{oid}]({entries[oid]['source_url']}) · "
                     f"{_entry_title(entries, parents, oid)} | {', '.join(row['control_ids'])} | {row['relevance_and_limit']} |")
    lines += ["", "These are explicit, authored educational links to manifest scenario expectations, not accepted evidence projection. "
              "An actual run's scoped evidence must retain its exact run and manifest identity. Do not label the gateway delete test as tool-invocation emulation.",
              "", "## Proposed lab build sequence", "",
              "Start with E01 MCP tool inventory/authorization, E02 exact human approval and E03 prompt-injection boundary. "
              "D06, E06, E07 and E04/E05 candidates align with existing identity, lifecycle and observability work. "
              "The follow-up labels identify potential new scope, not new scheduled roadmap work packages. "
              "Select each candidate separately, review prerequisites and acceptance criteria, and preserve synthetic/local-only boundaries.", "",
              "| Candidate | Existing roadmap / follow-up | Defensive behavior | Technique IDs |",
              "| --- | --- | --- | --- |"]
    for row in register["validation_candidates"]:
        lines.append(f"| {row['candidate_id']} | {row['work_package']} | {row['title']} | "
                     f"{', '.join(x['technique_id'] for x in row['technique_links'])} |")
    lines += ["", "## Candidate designs — proposed, not implemented", ""]
    for row in register["validation_candidates"]:
        lines += [f"### {row['candidate_id']} — {row['title']}", "",
                  f"Planning reference: {row['work_package']}. Status: proposed, not implemented.", "",
                  "| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |",
                  "| --- | --- | --- |"]
        for ref in row["technique_links"]:
            oid = ref["technique_id"]
            mids = ", ".join(f"{mid} · {mitigation_names[mid]}" for mid in ref["publisher_mitigation_ids"]) or "—"
            lines.append(f"| [{oid}]({entries[oid]['source_url']}) · {_entry_title(entries, parents, oid)} | "
                         f"{', '.join(ref['control_ids'])} | {mids} |")
        lines += ["", f"- **Fixture scope:** {row['fixture_scope']}",
                  f"- **Expected allowed:** {row['allowed_expectation']}",
                  f"- **Expected denied / contained:** {row['denied_expectation']}",
                  f"- **Prospective evidence:** {row['expected_evidence']}",
                  f"- **Limitations:** {row['limitations']}", ""]
    lines += ["## Implementation guardrails", "",
              "- No live targets, external receivers, actual credentials, destructive payloads, malicious coordination or exploit procedures.",
              "- Implement only bounded local fixtures with positive and negative assertions and expected/actual distinction; "
              "do not convert these planning IDs into actual manifest, assertion or run IDs.",
              "- Keep source-release identity, reviewed relationships and actual manifest/run evidence separate. "
              "The dashboard can later show the threat motivation and evidence of a specific protection, not imply attack emulation or coverage.",
              "", "Lookup from the repository root: `python -m tools.validate_mitre_atlas --technique AML.T0053`.", ""]
    return "\n".join(lines)


def lookup(oid, pack, register, source):
    entries = {o["id"]: o for o in pack["outcomes"]}
    _require(oid in entries, "Unknown technique ID; use an exact AML.T identifier from the pinned inventory")
    tactics, parents, mitigations = source_indexes(source)
    mnames = {x["id"]: x["title"] for x in source["mitigations"]}
    tnames = {x["id"]: x["title"] for x in source["tactics"]}
    gap = next(x for x in register["technique_gaps"] if x["technique_id"] == oid)
    lines = [f"{oid} · {_entry_title(entries, parents, oid)}",
             f"Source: {entries[oid]['source_url']}",
             "Tactics (source metadata): " + ", ".join(f"{x} {tnames[x]}" for x in tactics[oid]),
             "Scope: " + gap["disposition"].replace("_", " "),
             "Publisher mitigation references (not native equivalents):"]
    lines += [f"  {x} {mnames[x]}" for x in mitigations[oid]] or ["  None explicitly listed for this entry"]
    lines += ["Native potential mitigations (draft only):"]
    lines += [f"  {x['control_id']}: {x['rationale']}" for x in pack["mappings"] if x["outcome_id"] == oid] or ["  No proposed link"]
    if gap["residual_gap"]:
        lines += [f"Residual gap: {gap['residual_gap']}", f"Suggested owner: {gap['suggested_ownership']}"]
    lines += ["Proposed defensive lab candidates:"]
    lines += [f"  {r['candidate_id']} {r['title']} ({r['work_package']}; proposed, not implemented)"
              for r in register["validation_candidates"] if any(x["technique_id"] == oid for x in r["technique_links"])] or ["  None selected"]
    lines += ["Existing Lab 01 reading relevance (expected, not observed):"]
    lines += [f"  {r['scenario_id']} HTTP {r['expected_http_status']} expected: {r['relevance_and_limit']}"
              for r in register["existing_lab_reading"]["scenario_links"] if r["technique_id"] == oid] or ["  None selected"]
    lines += ["No inferred parent/tactic relationships, evidence projection or prevention claim."]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--render", action="store_true", help="Regenerate both diagnostic and lab guide")
    group.add_argument("--technique", help="Read-only lookup of an exact pinned ATLAS technique ID")
    args = parser.parse_args()
    try:
        pack, register, source = load()
        for path, body in ((REPORT, render(pack, register, source)), (GUIDE, render_guide(pack, register, source))):
            if args.render:
                path.write_text(body, encoding="utf-8")
            elif path.read_text(encoding="utf-8") != body:
                raise ValueError("Generated report is stale; use --render")
        if args.technique:
            print(lookup(args.technique, pack, register, source))
            return 0
    except (ValueError, OSError, KeyError, TypeError, yaml.YAMLError) as exc:
        print(f"Invalid ATLAS revision or lookup: {exc}", file=sys.stderr)
        return 1
    print(f"Valid ATLAS v2026.11: {len(pack['outcomes'])} entries, {len(pack['mappings'])} draft links, "
          f"{len(register['validation_candidates'])} defensive lab designs; human review pending.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
