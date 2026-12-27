"""Offline check of the exact pinned Bifrost schema; no vendor execution."""
import argparse
import hashlib
import json
from pathlib import Path

from jsonschema import Draft201909Validator, FormatChecker

from dashboard.backend.bifrost_gateway_config import _render

SCHEMA_SHA256 = "4524dd4040c52ad5b8b6046b90c38bd726392a073018a8e25653d26a2a73bc23"
MAX_SCHEMA_BYTES = 1_000_000


def check(path: Path) -> bool:
    """Require the exact reviewed source bytes before parsing or validation."""
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_SCHEMA_BYTES + 1)
        if len(raw) > MAX_SCHEMA_BYTES or hashlib.sha256(raw).hexdigest() != SCHEMA_SHA256:
            return False
        schema = json.loads(raw)
        # Reviewed schema uses local references only. No network resolver.
        validator = Draft201909Validator(schema, format_checker=FormatChecker())
        return validator.is_valid(_render("fixture-chat"))
    except (OSError, ValueError, RecursionError):
        return False


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schema", type=Path)
    args = parser.parse_args(argv)
    valid = check(args.schema)
    print(json.dumps({"status": "ok" if valid else "denied",
                      "check": "pinned_bifrost_config_schema"}))
    return 0 if valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
