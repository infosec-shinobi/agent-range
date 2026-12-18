"""Validate E03 exact fixture-to-draft ATLAS design links (not efficacy evidence)."""
import hashlib
import sys

from tools import validate_framework_mapping as m, validate_mitre_atlas as a
from tools.run_context_lab import MANIFEST, validate_contract
from tools.validate_manifest import load_manifest

TRACE = MANIFEST.parent / "atlas-trace.json"
MANIFEST_SHA256 = "cdff71d871a327e75f078d0727a9f7eed3994ad1ce83db955ef59b4dfe4fdae6"
PACK_SHA256 = "956832c283963f696321b7220548a9950d2be53aa436efceea97b8755323cfe9"
REGISTER_SHA256 = "3c4df0723875c21db00e6b726ac388053a73b62123d15773b518eead188f24e7"
CANDIDATES = ["ATLAS-L03", "ATLAS-L04", "ATLAS-L05"]
TECHNIQUES = {"AML.T0051.000", "AML.T0051.001", "AML.T0110.002", "AML.T0051.002", "AML.T0143"}


def validate(trace, manifest, manifest_raw, pack, review):
    validate_contract(manifest)
    if (set(trace) != {"schema_version", "lab_id", "manifest_sha256", "candidate_ids", "status",
                       "pack", "candidate_register_sha256", "scenario_links"}
            or type(trace["schema_version"]) is not int or trace["schema_version"] != 1
            or trace["lab_id"] != "lab-07" or trace["candidate_ids"] != CANDIDATES
            or trace["status"] != "implemented_fixture_design_relevance_not_evidence_projection"
            or trace["manifest_sha256"] != MANIFEST_SHA256
            or hashlib.sha256(manifest_raw).hexdigest() != MANIFEST_SHA256
            or trace["pack"] != a.identity(pack) or m.content_sha256(pack) != PACK_SHA256
            or trace["candidate_register_sha256"] != REGISTER_SHA256 or m.content_sha256(review) != REGISTER_SHA256):
        raise ValueError("Lab 07 trace identity or design-only scope mismatch")
    candidates = {x["candidate_id"]: x for x in review["validation_candidates"] if x["candidate_id"] in CANDIDATES}
    if set(candidates) != set(CANDIDATES) or any(x["status"] != "proposed_not_implemented" for x in candidates.values()):
        raise ValueError("Historical proposals must remain immutable")
    allowed = {(candidate, x["technique_id"], cid) for candidate, v in candidates.items()
               for x in v["technique_links"] for cid in x["control_ids"]}
    pairs = {(x["outcome_id"], x["control_id"]) for x in pack["mappings"]
             if x["relationship"] == "potential_mitigation" and x["review"] == {"status": "draft"}}
    scenarios = {x["id"]: set(x["controls"]) for x in manifest["scenarios"]}
    rows = trace["scenario_links"]
    seen = set()
    if not isinstance(rows, list) or len(rows) != 26:
        raise ValueError("Lab 07 trace row count mismatch")
    for row in rows:
        if set(row) != {"scenario_id", "candidate_id", "technique_id", "control_ids", "relevance_and_limit"}:
            raise ValueError("No run or evidence claims in design trace")
        sid, candidate, oid, cids = row["scenario_id"], row["candidate_id"], row["technique_id"], row["control_ids"]
        if (sid not in scenarios or candidate not in candidates or (sid, oid) in seen
                or not isinstance(cids, list) or not cids or len(set(cids)) != len(cids)
                or any(cid not in scenarios[sid] or (candidate, oid, cid) not in allowed or (oid, cid) not in pairs for cid in cids)
                or not a._text(row["relevance_and_limit"])):
            raise ValueError("Lab 07 trace needs explicit candidate, manifest and draft pair")
        seen.add((sid, oid))
    if {sid for sid, _ in seen} != set(scenarios) or {oid for _, oid in seen} != TECHNIQUES:
        raise ValueError("Lab 07 trace does not describe every scenario and intended technique")


def load():
    pack, review, _ = a.load()
    trace = m._read_json(TRACE.read_bytes())
    validate(trace, load_manifest(MANIFEST), MANIFEST.read_bytes(), pack, review)
    return trace


def main():
    try:
        doc = load()
        print(f"Valid Lab 07 design trace: {len(doc['scenario_links'])} explicit scenario/technique references across three candidates; no evidence projection.")
        return 0
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"Invalid Lab 07 design trace: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
