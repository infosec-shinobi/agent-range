"""Internal, allowlisted subprocess entry for dashboard-owned native lab runs."""
import argparse
import os
import sys
import threading
from pathlib import Path
import re

from tools import run_approval_lab, run_containment_lab, run_context_lab, run_mcp_lab, run_retirement_lab, run_telemetry_lab
from tools.operation_events import Emitter

# Only explicitly reviewed native entry points can be launched.
NATIVE_RUNNERS = {
    "lab-05": (run_mcp_lab.run, frozenset(c.scenario for c in run_mcp_lab.CASES)),
    "lab-06": (run_approval_lab.run, frozenset(c.id for c in run_approval_lab.CASES)),
    "lab-07": (run_context_lab.run, frozenset(c.id for c in run_context_lab.CASES)),
    "lab-08": (run_telemetry_lab.run, frozenset(c.id for c in run_telemetry_lab.CASES)),
    "lab-09": (run_containment_lab.run, frozenset(c.id for c in run_containment_lab.CASES)),
    "lab-10": (run_retirement_lab.run, frozenset(c.id for c in run_retirement_lab.CASES)),
}


def watch_parent(cancel, fd):
    # One fixed byte or EOF (parent gone) requests a stop at the next
    # scenario boundary. Avoid a daemon holding Python's stdin buffer lock.
    try:
        if os.read(fd, 1) in (b"C", b""):
            cancel.set()
    except OSError:
        cancel.set()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab-id", choices=sorted(NATIVE_RUNNERS), required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-f0-9]{32}", args.run_id):
        parser.error("Invalid run ID")
    # All paths derive from the dashboard-owned data directory and run ID,
    # not from an HTTP request or a user-configured executable.
    runner, scenarios = NATIVE_RUNNERS[args.lab_id]
    output = args.data_dir / args.lab_id
    events = args.data_dir / ("events-" + args.run_id + ".jsonl")
    cancel = threading.Event()
    threading.Thread(target=watch_parent, args=(cancel, sys.stdin.fileno()), daemon=True).start()
    return runner(guided=False, output=output, run_id=args.run_id, print_results=False,
                  emitter=Emitter(events, scenarios), cancel_requested=cancel.is_set)[0]


if __name__ == "__main__":
    raise SystemExit(main())
