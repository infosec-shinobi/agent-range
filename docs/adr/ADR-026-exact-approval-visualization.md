# ADR-026 — Exact approval visualization and protected-state facts

**Status:** Accepted (E08.5b2); desktop validation queued.

## Context

ADR-024 separates authored expected topology and recorded assertions. ADR-025 projects bounded MCP facts. Lab 06 exercises independent fixture agent/reviewer capabilities, trusted action previews and exact approval, then verifies actual protected resource snapshots. A replay or stale preview can have a legitimate setup mutation before the selected denied action. An approval reference or successful HTTP response does not establish valid authorization or a single protected state change.

## Decision

- Admit all sixteen fixed Lab 06 scenarios in the existing versioned visualization registry, with reviewed LF/CRLF manifest byte pins and scenario mapping/status checks. Reuse SVG renderer for authored expected flows. Represent actor progression as logical checkpoints (not transport or credential transfer); the proposal state node is in-process expected design, not an observed lifecycle journal. No new executable commands or dashboard approval interface.
- Extend the existing exact scenario-facts endpoint with a distinct Lab 06 response schema selected by lab ID, retaining the version-1 envelope and unchanged Lab 05 observation format. Reuse bounded, local-origin, no-store validated native pair, exact manager/file/run/manifest checks, and no scan/latest fallback. Allowlist decision labels, response/effect and reviewer preview verification, preview/approval/reviewer reference presence booleans; never return actual IDs, digests, principal names, traces, payloads or credentials.
- Project expected initial/before/after snapshots from the fixed reviewed runner case, and actual initial/before/after from the validated sidecar. Each snapshot contains nonnegative safe-integer attempts, mutations, rejected authentication and version plus allowlisted status. Distinguish absolute snapshots from selected-action deltas; replay and stale-preview setup writes are not attributed to the denied action. Do not infer a current approval-status transition from reference presence or HTTP equality. No observation means null, not fabricated zero counts.
- Match recorded mode/guided flag to exact historical or scoped Controls detail; for dashboard-owned Lab 06 Autopilot use the existing enforced scripted reviewer contract. Do not attach approval facts when mode is unavailable or changes. Client checks exact assertion/run/manifest and mode, reviewed expected decision/snapshots, observed values and effect-verification consistency; a FAIL with HTTP 200 and verified response remains FAIL. Cancel stale reads on selection/unmount. No graph overlay or inference of actual per-node traversal.
- No change to persisted evidence, original exports, runner, legacy retention or native mutation. Scripted reviewer and terminal participant do not demonstrate enterprise identity proof, signed human consent, distributed concurrency, production control effectiveness or framework acceptance.

## Consequences

The walkthrough demonstrates where the architecture is expected to fail closed and how independent state evidence supports or contradicts that expectation. Tests exercise actual local scripted and guided terminal-mode pairs (test-supplied input), reviewer interruption, and a deliberately fault-injected extra real protected mutation with matching HTTP 200. The numeric snapshots make prior successful setup, expected writes and unexpected effects distinguishable. E08.5c adds Lab 07 context trust and provenance using its own bounded observation schema.
