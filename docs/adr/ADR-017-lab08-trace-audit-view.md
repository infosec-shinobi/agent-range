# ADR-017 — Lab 08 read-only trace audit view

- Status: Implemented; desktop/browser and Collector validation pending
- Work package: E05
- Depends on: E04 / ADR-016

## Context

Lab 08 already persists a bounded native receiver report alongside ordinary lab
evidence. A security architect needs to distinguish an expected denial with no
tool invocation from a completed action with an incomplete trace, and audit
decision, approval, context and observed effect independently of an assertion's
pass/fail result.

## Decision

Add a scoped Trace Explorer to the existing React/FastAPI dashboard instead of
requiring Grafana, Tempo, Docker or another persistent service. The native
runner continues to own execution and storage. E08 will own multi-lab execution,
archive and retention integration.

Three read-only routes beneath `/api/v1/telemetry/lab-08/runs` list validated
evidence-anchored pairs, get one projection by exact nonzero lowercase
32-hex-digit run ID, and download the same projection via `/{run_id}/export`.
All use the existing local-origin boundary, no-store responses and bounded
native report-pair reader. Discovery examines at most 100 directory entries;
at the limit, the user can open an exact ID. Invalid/stale/missing pairs are
excluded from discovery and rejected upon direct access or export. An
observation-only orphan is not a completed pair. Directory and file symbolic
links are rejected; reads are capped at 256 KB per file. This is a trusted local
filesystem model, not a defense against a hostile concurrent local writer or
a remote multi-tenant authorization boundary.

The projection discards unneeded arbitrary evidence diagnostics/project
strings. It includes fixed case expectations, actual normalized allowlisted
receiver spans and state, explicit verification flags and counts, manifest and
scope identity. It does not scan Collector logs or export raw stored files.
Each request revalidates both files, including export. No persistence changes
are made by the API. A structurally consistent failed/partial run is still
inspectable, but unexecuted scenarios have no observation.

The dashboard uses a responsive expected parent tree with a recorded span
waterfall, a separate span inspector, scenario filters, and side-by-side
expected/observed effect counters. Missing spans have no fabricated timing;
duplicate/unexpected spans and invalid parent/semantic/time checks are
surfaced separately. The plan denominator includes unexecuted scenarios.
Recorded nanosecond timestamps remain strings; relative duration calculation
uses BigInt before conversion to milliseconds. An incomplete trace can be a
passing assertion when loss was deliberately expected.

## Consequences

- Local evidence remains portable and no new runtime dependency is required.
- JSON exports are structural audit projections, not signed or tamper-evident
  forensic packages. A coherent local rewrite cannot be ruled out.
- A mirror acknowledgement does not verify Collector debug delivery; neither
  completeness nor a passing fixture proves enterprise effectiveness or ATLAS
  mitigation. No control scoring or external mapping is modified.
- Native CLI, dashboard API and frontend tests validate the contract; actual
  browser interactions/themes/visual layout, Windows/macOS and real Collector
  runtime remain in the validation queue.

E08.2c follow-up: Autopilot now supports native Lab 08 and hands off the exact saved run ID to the existing independent explorer. The read-only audit still accepts structurally valid native CLI pairs including guided or mirror mode, revalidates on export, and remains separate from dashboard execution status, Lab 01 history and control scoring. See [ADR-020](ADR-020-dashboard-native-run-adapters.md).
