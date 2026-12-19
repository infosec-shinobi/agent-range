"""Validate E06 explicit fixture-to-draft ATLAS design traceability offline."""
import hashlib
import sys
from tools import validate_framework_mapping as m, validate_mitre_atlas as a
from tools.run_containment_lab import MANIFEST, validate_contract
from tools.validate_manifest import load_manifest

TRACE = MANIFEST.parent/"atlas-trace.json"
MANIFEST_SHA256 = "df44f59859c46281860bc3530f8d7c8e6b1301935effe64e34a0f85d67092cbe"
PACK_SHA256 = "956832c283963f696321b7220548a9950d2be53aa436efceea97b8755323cfe9"
REGISTER_SHA256 = "3c4df0723875c21db00e6b726ac388053a73b62123d15773b518eead188f24e7"


def validate(trace, manifest, manifest_raw, pack, review):
    validate_contract(manifest)
    if (set(trace) != {"schema_version", "lab_id", "manifest_sha256", "candidate_id", "status",
                       "pack", "candidate_register_sha256", "scenario_links"}
            or type(trace["schema_version"]) is not int or trace["schema_version"] != 1
            or trace["lab_id"] != "lab-09" or trace["candidate_id"] != "ATLAS-L07"
            or trace["status"] != "implemented_fixture_design_relevance_not_evidence_projection"
            or trace["manifest_sha256"] != MANIFEST_SHA256
            or hashlib.sha256(manifest_raw).hexdigest() != MANIFEST_SHA256
            or trace["pack"] != a.identity(pack) or m.content_sha256(pack) != PACK_SHA256
            or trace["candidate_register_sha256"] != REGISTER_SHA256
            or m.content_sha256(review) != REGISTER_SHA256):
        raise ValueError("Lab 09 trace identity or design-only scope mismatch")
    candidate = next(x for x in review["validation_candidates"] if x["candidate_id"] == "ATLAS-L07")
    if candidate["status"] != "proposed_not_implemented":
        raise ValueError("Historical proposal must remain immutable")
    allowed = {(x["technique_id"], cid) for x in candidate["technique_links"] for cid in x["control_ids"]}
    pairs = {(x["outcome_id"], x["control_id"]) for x in pack["mappings"]
             if x["relationship"] == "potential_mitigation" and x["review"] == {"status": "draft"}}
    scenarios = {x["id"]: set(x["controls"]) for x in manifest["scenarios"]}
    rows = trace["scenario_links"]
    seen = set()
    if not isinstance(rows, list) or len(rows) != 14:
        raise ValueError("Lab 09 trace row count mismatch")
    for row in rows:
        if set(row) != {"scenario_id", "technique_id", "control_ids", "relevance_and_limit"}:
            raise ValueError("No run or evidence claims in design trace")
        sid, oid, cids = row["scenario_id"], row["technique_id"], row["control_ids"]
        if (sid not in scenarios or (sid, oid) in seen or not isinstance(cids, list) or not cids
                or len(set(cids)) != len(cids)
                or any(cid not in scenarios[sid] or (oid, cid) not in allowed or (oid, cid) not in pairs for cid in cids)
                or not a._text(row["relevance_and_limit"])):
            raise ValueError("Lab 09 trace needs explicit candidate, manifest and draft pair")
        seen.add((sid, oid))
    if ({sid for sid, _ in seen} != {"baseline-a", "baseline-b", "unauthorized-suspend", "suspend", "suspended-a", "suspended-b", "still-valid", "issuance-blocked", "premature-recovery", "revoked-a", "revoked-b", "recover", "old-after-recovery", "fresh-read"}
            or {oid for _, oid in seen} != {"AML.T0012", "AML.T0103"}):
        raise ValueError("Lab 09 trace does not preserve the selected explicit scenario references")


def load():
    pack, review, _ = a.load()
    trace = m._read_json(TRACE.read_bytes())
    validate(trace, load_manifest(MANIFEST), MANIFEST.read_bytes(), pack, review)
    return trace


def main():
    try:
        doc = load()
        print(f"Valid Lab 09 design trace: {len(doc['scenario_links'])} explicit scenario/technique references; no evidence projection.")
        return 0
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"Invalid Lab 09 design trace: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
