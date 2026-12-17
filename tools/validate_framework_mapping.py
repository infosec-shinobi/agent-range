"""Offline validation for declarative framework mapping packs (G01).

Use the repository-owned catalog and local schema. This module never retrieves
a source URL, runs a lab, modifies evidence, or installs a mapping pack.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 2 * 1024 * 1024
CATALOG = ROOT / "docs/controls/controls.json"
HISTORICAL_CATALOGS = {
    "0.1": (ROOT / "docs/controls/history/0.1.json",
            "141e8e4ba5992aebe8ae6f43eb3f2934d15493560a3f27fc8b8ab2960f7f2899"),
}
SCHEMA = ROOT / "schemas/framework-mapping.schema.json"

RELATIONSHIPS = {
    "control_framework": {"supports", "partially_supports"},
    "risk_taxonomy": {"addresses_risk"},
    "threat_taxonomy": {"potential_mitigation"},
}


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key")
        result[key] = value
    return result


def _reject_constant(_value):
    raise ValueError("Non-standard JSON number")


def _read_json(raw: bytes):
    if len(raw) > MAX_BYTES:
        raise ValueError("Mapping document exceeds size limit")
    try:
        return json.loads(
            raw.decode("utf-8"), object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
    except (UnicodeError, RecursionError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid UTF-8 JSON document") from exc


def content_sha256(data) -> str:
    """Stable digest of normalized JSON; insensitive to formatting/key order."""
    try:
        normalized = json.dumps(
            data, ensure_ascii=False, allow_nan=False, sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    except (ValueError, TypeError, UnicodeError, RecursionError) as exc:
        raise ValueError("Cannot normalize JSON content") from exc
    return hashlib.sha256(normalized).hexdigest()


def catalog_identity(catalog: dict) -> dict:
    return {"schema_version": catalog["schema_version"], "sha256": content_sha256(catalog)}


def _load_catalog(version: str | None = None) -> dict:
    # Only the explicit, repository-owned historical snapshot paths are supported.
    if version is None:
        path = CATALOG
    else:
        known = HISTORICAL_CATALOGS.get(version)
        if known is None:
            raise ValueError("Unknown historical catalog version")
        path, expected_digest = known
    with path.open("rb") as source:
        catalog = _read_json(source.read(MAX_BYTES + 1))
    if not isinstance(catalog, dict) or not isinstance(catalog.get("schema_version"), str):
        raise ValueError("Invalid canonical control catalog")
    controls = catalog.get("controls")
    if not isinstance(controls, list) or not controls or any(
        not isinstance(control, dict) or not isinstance(control.get("id"), str)
        or re.fullmatch(r"[A-Z]+-[0-9]{2}", control["id"]) is None
        for control in controls
    ):
        raise ValueError("Invalid canonical control catalog")
    if len({control["id"] for control in controls}) != len(controls):
        raise ValueError("Duplicate canonical control ID")
    if version is not None and (catalog["schema_version"] != version or content_sha256(catalog) != expected_digest):
        raise ValueError("Historical catalog version or digest mismatch")
    return catalog


def _validate_source_url(value: str):
    # URLs are inert reference metadata, never request targets. Reject obvious
    # malformed URLs, credentials, non-HTTPS schemes and ambiguous escapes.
    try:
        url = urlsplit(value)
        if (not value.startswith("https://") or not url.hostname
                or url.username is not None or url.password is not None
                or "\\" in value or "%" in url.netloc
                or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value)
                or (url.port is not None and url.port != 443)):
            raise ValueError
    except ValueError:
        raise ValueError("Source URL must be an absolute HTTPS reference without credentials or a nonstandard port") from None


def _validate_text(data):
    # JSON Schema patterns have differing end-of-line semantics across
    # validators. Reject control characters uniformly in every string/key.
    if isinstance(data, str):
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in data):
            raise ValueError("Control character in mapping document")
    elif isinstance(data, dict):
        for key, value in data.items():
            _validate_text(key)
            _validate_text(value)
    elif isinstance(data, list):
        for value in data:
            _validate_text(value)


def validate(data: dict, *, historical: bool = False) -> None:
    """Check the local schema, catalog pin and cross-object integrity.

    A valid pack is structurally usable, not necessarily factually correct or
    reviewed. External source accuracy and reviewer authority need human review.
    """
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    error = next(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(data), None)
    if error is not None:
        # Avoid echoing imported text, URLs or complete documents in diagnostics.
        raise ValueError(f"Invalid mapping schema at {error.json_path}: {error.validator}")
    if type(data["schema_version"]) is not int or type(data["mapping_revision"]) is not int:
        raise ValueError("Schema version and mapping revision must be integers")
    _validate_text(data)
    catalog = _load_catalog(data["catalog"]["schema_version"]) if historical else _load_catalog()
    if data["catalog"] != catalog_identity(catalog):
        scope = "historical catalog snapshot" if historical else "current canonical catalog"
        raise ValueError(f"Mapping catalog version or digest does not match the {scope}")
    known_controls = {control["id"] for control in catalog["controls"]}
    if "url" in data["framework"]["source"]:
        _validate_source_url(data["framework"]["source"]["url"])
    outcomes = set()
    for outcome in data["outcomes"]:
        if outcome["id"] in outcomes:
            raise ValueError("Duplicate outcome ID")
        outcomes.add(outcome["id"])
        if "source_url" in outcome:
            _validate_source_url(outcome["source_url"])

    pairs = set()
    allowed = RELATIONSHIPS[data["framework"]["kind"]]
    for mapping in data["mappings"]:
        pair = (mapping["control_id"], mapping["outcome_id"])
        if pair[0] not in known_controls:
            raise ValueError("Unknown canonical control ID")
        if pair[1] not in outcomes:
            raise ValueError("Unknown framework outcome ID")
        if pair in pairs:
            raise ValueError("Duplicate control/outcome pair")
        pairs.add(pair)
        if mapping["relationship"] not in allowed:
            raise ValueError("Relationship does not match framework kind")

    # Reject non-UTF-8 scalar values (e.g. escaped lone surrogates).
    content_sha256(data)


def parse_mapping(raw: bytes, *, historical: bool = False) -> dict:
    data = _read_json(raw)
    validate(data, historical=historical)
    return data


def load_mapping(path: Path, *, historical: bool = False) -> dict:
    with path.open("rb") as source:
        return parse_mapping(source.read(MAX_BYTES + 1), historical=historical)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mapping", type=Path)
    parser.add_argument("--historical", action="store_true",
                        help="Inspect an exact repository-owned historical catalog snapshot (not current alignment)")
    args = parser.parse_args()
    try:
        pack = load_mapping(args.mapping, historical=args.historical)
    except (ValueError, OSError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    print(f"VALID: {pack['pack_id']} revision {pack['mapping_revision']}")
    print("Catalog mode: historical snapshot (not current alignment)" if args.historical else "Catalog mode: current")
    print(f"Mapping SHA-256: {content_sha256(pack)}")
    print("Structure and references validated; source accuracy, review and compliance are not verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
