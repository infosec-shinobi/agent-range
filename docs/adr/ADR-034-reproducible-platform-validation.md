# ADR-034 — Reproducible platform validation

**Status:** Accepted (F04 implementation; additional platform validation queued)

## Context

Regression commands and historical platform observations are spread across
the handoff, lab guides, dashboard README and backlog. New native labs and
packaged UI make a single "tests passed" statement insufficient. The next CI
work package needs a shared validation entry point, not diverging shell-specific
test lists or automatic activation of a Docker deployment.

## Decision

Provide `python -m tools.validate_workspace` in the pinned host environment.
The command runs the repository's existing tools and backend discoveries
in separate processes, exact active Python pin checks, pip consistency,
the npm test/build scripts and a packaged ASGI index/asset/health/security
smoke. It uses fixed arguments and working directories, no shell-supplied
commands, no dependency installation, and strips both Docker opt-ins.
Python suites emit a machine-readable unittest count summary; the existing
npm test script selects TAP so its root counts can be checked without
duplicating test file names. Missing, empty, contradictory or failed
summaries cannot become a pass. Builds must actually pass before packaged
smoke; missing prerequisites are explicit. Each process has a timeout and
no automatic retries.

Versioned JSON reports are written to new local files, defaulting to an
ignored directory. Record actual runtime versions, self-declared shell,
Git revision and dirty-state indicators, fixed check IDs, counts, duration,
exit results and explicit manual checks not run. Keep raw logs on the
console only. Do not claim the report verifies content authenticity or
production security. A dirty run can pass its tests but does not establish
clean-commit validation. Manual/browser/Docker checks remain independent;
the packaged ASGI smoke is not an interactive browser or network server
test. Docker and optional MCP SDK skips remain visible.

## Consequences

The same automated command can be run from Bash, PowerShell 5.1/7+ or CI
after documented dependency setup. F05.2f sets Python 3.13 as the minimum; older interpreters are rejected before the validation command runs. See [ADR-040](ADR-040-python313-floor-python314-preferred.md). The platform matrix records actual
results and untouched combinations. Historical Windows acceptance is not
a current-release test. F05 will consume the same entry point, add actual CI
host matrix and release/dependency checks; it must not enable Docker or count
unexecuted manual checks as passing. This change does not resolve the
previously observed Settings concurrency flake or claim Windows/macOS
acceptance before results exist.
