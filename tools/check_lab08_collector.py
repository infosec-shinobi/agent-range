"""Check a local Collector detailed debug log against an acknowledged Lab 08 mirror run.

This is a bounded debug-output cross-check, not authenticated or durable evidence.
"""
import argparse
from pathlib import Path
import re
from jsonschema import ValidationError

from tools.run_telemetry_lab import read_saved_run

# Documented detailed debug exporter layout, captured without Compose prefixes.
BLOCK = re.compile(
    r"^[ \t]*Trace ID[ \t]*:[ \t]*([0-9a-fA-F]{32})[ \t]*\r?\n"
    r"^[ \t]*Parent ID[ \t]*:[ \t]*([0-9a-fA-F]{16})?[ \t]*\r?\n"
    r"^[ \t]*ID[ \t]*:[ \t]*([0-9a-fA-F]{16})[ \t]*\r?\n"
    r"^[ \t]*Name[ \t]*:[ \t]*([A-Za-z0-9_.-]{1,80})[ \t]*\r?$", re.MULTILINE)
MAX_LOG = 12 * 1024 * 1024


def compare(report, raw):
    expected = {(s["trace_id"], s["span_id"]): (s["parent_span_id"], s["name"])
                for row in report["observations"] for s in row["spans"]}
    traces = {key[0] for key in expected}
    seen = set()
    matched = duplicate = unexpected = mismatch = 0
    for match in BLOCK.finditer(raw):
        trace, parent, ident, name = match.groups()
        trace, ident = trace.lower(), ident.lower()
        if trace not in traces:
            continue
        parent = parent.lower() if parent and parent != "0"*16 else None
        key = trace, ident
        if key in seen:
            duplicate += 1
            continue
        seen.add(key)
        if key not in expected:
            unexpected += 1
        elif (parent, name) != expected[key]:
            mismatch += 1
        else:
            matched += 1
    return {"expected": len(expected), "matched": matched, "missing": len(expected)-len(set(expected)&seen),
            "unexpected": unexpected, "mismatched": mismatch, "duplicates": duplicate}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("log_path", type=Path)
    args = parser.parse_args()
    try:
        run, report = read_saved_run(args.run_id)
        if run["exit_code"] != 0 or report["mode"] != "native_with_collector_mirror":
            raise ValueError("A passing mirror run is required")
        if args.log_path.is_symlink() or not args.log_path.is_file() or args.log_path.stat().st_size > MAX_LOG:
            raise ValueError("Invalid or oversized local log")
        with args.log_path.open("rb") as stream:
            raw = stream.read(MAX_LOG+1)
        if len(raw) > MAX_LOG:
            raise ValueError("Oversized log")
        result = compare(report, raw.decode("utf-8-sig"))
    except (OSError, ValueError, TypeError, KeyError, ValidationError):
        print("ERROR: invalid mirror run or bounded local Collector log")
        return 2
    print("Collector debug comparison: "+" | ".join(f"{k} {v}" for k, v in result.items()))
    return 0 if result["expected"] == result["matched"] and not any(result[k] for k in ("missing", "unexpected", "mismatched", "duplicates")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
