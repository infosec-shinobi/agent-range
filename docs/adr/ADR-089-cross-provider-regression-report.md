# ADR-089 — Controlled cross-provider regression report

- Status: Implemented (H04.5f; controlled regression reporting only)
- Date: 2026-12-30
- Extends ADR-079, ADR-080–088; preserves ADR-039 and ADR-041.

## Decision

Expose an explicit trusted-host [report command](../../tools/model_security_report.py)
over the existing independently observed regressions. A fixed 13-group,
35-test selection covers the disabled default, offline reference, both
gateway candidates and both real-upstream controlled profiles. Group
boundaries distinguish offline ledger and byte units, loopback HTTP
scope/rotation/recovery, POSIX role files and direct service limitations,
controlled TLS/native bounds and owner-review authority, and portable
projection contracts. Opposite-direction and neighbor checks stay grouped;
a report row is a regression witness, not a new per-operation measurement
or an inferred pass for every assertion.

Run each fixed group in a separate local child process, verify exact test
IDs, distinguish pass/failure/skip/import/unavailable, and rebuild the
output from closed identifiers and states only. Reject malformed, duplicate,
incomplete or extra child result fields and nonzero/timeout outcomes as
unavailable. Raw test output, exception text, identifiers from private
fixture state, credentials and prompt/response content are omitted. A
group passes only when all selected tests pass. An actual failure takes
precedence over unavailability; skips and expected failures never pass.
CLI exit success indicates regression execution only, never qualification.
No arbitrary report import or execution target, no vendor fallback.

Join the existing capability catalog and profile-specific qualification
backlog without converting applicability, configuration observations,
neighbor success or an earlier test result into runtime qualification.
Every actual runtime check remains not assessed; no health/readiness score.
Use local HEAD and dirty flag before/after as limited revision provenance,
suppress positive witnesses when unavailable or changed. This is not
signed evidence, an immutable dirty tree hash or proof against a trusted
host changing code. Use a clean reviewed checkout for stronger attribution.

Report output is exclusive, POSIX 0600 (no Windows ACL claim), or stdout.
No schema/storage/authority change or new runtime opt-in. See the
[operator instructions](../architecture/h04-cross-provider-regression-report.md).

## Validation

- Eight focused report tests: exact named selection, actual disabled
  subprocess, failure/skip/expected failure/subtest distinction, malformed
  result and timeout rejection, scoped coverage, revision invalidation,
  candidate and live qualification distinction, explicit CLI and exclusive output.
- Two explicit controlled report executions passed all 35 selected tests in 13 groups, all six profiles represented and all actual qualification fields not_assessed; final candidate HEAD bc8f76b with dirty flag true, no source attestation.
- Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on bc8f76b: 1179/1188 regressions (371 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- Prior H04.5e2 exact hosted run 52780697079: six required jobs passed.
  Both Windows tools 363 run/74 skips and backend 732 run/116 skips,
  zero failures/errors. Historical MCP/context/approval/retirement/containment
  groups each shell 75 passed/two skipped; no root cause claimed or waiver.
  macOS advisory unscheduled.

H04.5 implementation 6/6; parent H04 implementation delivered, awaiting actual
qualification. Proceed to H05 configuration/management without closing
H02 or outstanding runtime acceptance.

Exact H04.5f hosted run 52814745928 at 1ad9907 passed all six required jobs;
both Windows tools 371 run/74 skips, backend 732 run/116 skips, zero
failures/errors. Context untrusted-body, approval invalid-payload, containment lifecycle and
retirement audit-loss cases passed both; historical fixture
root causes remain open, macOS advisory unscheduled. H05a1 follows in
[ADR-090](ADR-090-scoped-model-management-intent.md).
