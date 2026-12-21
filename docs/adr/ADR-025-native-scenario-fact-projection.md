# ADR-025 — Allowlisted native scenario decision/effect facts

**Status:** Accepted (E08.5b1 MCP); Lab 06 extension implemented in [ADR-026](ADR-026-exact-approval-visualization.md); desktop validation queued.

## Context

ADR-024 defines manifest-pinned authored topology and separate validated assertion display. Native Lab 05 already records independent fixture counters and decisions, but these values are not available in generic result projections. A matched HTTP status does not prove effect verification. Raw native sidecars contain lab-specific details and are not a public dashboard API.

## Decision

- Split E08.5b by native schema. First admit only Lab 05; Lab 06 needs its own explicit projection and validation criteria, not a reinterpretation of MCP counters.
- Reuse the exact existing multi-lab pair reader and its no-store, local-origin, bounded file checks, current manifest/runner validation, manager current/restart gate and post-read identity checks. Keep the validated raw observations in memory internally alongside the existing sanitized historical detail. Existing list/detail/export/coverage contracts continue to discard raw observations. No second unvalidated read, scan, latest-run fallback or arbitrary path.
- Expose read-only GET `/api/v1/evidence/multi-lab/lab-05/{run_id}/scenario-facts/{scenario_id}`, only for fixed allowlisted scenarios. Version 1 binds the exact run, assertion, manifest, completion time, run outcome, validation scope and recorded mode. Project only known decision labels, response/effect verification flags, and five nonnegative safe-integer counter deltas (requests after auth, calls, reads, inspections, rejected authentication) for expected/actual approved server and actual unregistered server. Expected unregistered deltas remain zero by fixture contract. Omit raw sidecars, traces, descriptor digests, payloads, endpoints, project IDs and credentials. No evidence file or export format change.
- If no HTTP observation was recorded, return null observation with the validated assertion rather than fabricated zeros. Unsupported, pending, missing, linked, oversized, stale, contradictory or otherwise invalid pairs do not return facts. Local report validation is not cryptographic attestation or a coordinated filesystem snapshot (ADR-022).
- The TypeScript client matches exact lab/run, manifest, run finish/outcome, scope/mode, assertion ID/control mapping/outcome/status/reason/time and reviewed design expectation; checks counter/verification consistency and safe integers. A valid assertion may report ERROR with matching HTTP and verified response if effects differ. Cancel stale requests on selection/unmount; never use a fact response to rewrite the assertion, animate actual traffic or infer node/edge reachability.
- Author eleven distinct expected checkpoint flows in manifest order using the existing SVG renderer; direct-backend denial bypasses gateway in the authored path, while descriptor/instance/dependency cases reach discovery but not protected read. The expected unregistered node is not an observed status. The terminal guide remains manual, not a dashboard-operated request launcher.

## Consequences

The MCP facts panel provides actual validated decision/effect evidence without exposing unrelated sidecar data or confusing expected topology with observed traces. For example, the real duplicate-read injection returns HTTP 200 but records two calls and reads versus one expected, with response verified and effects not verified. A valid NOT_RUN shows no observed facts. E08.5b2 adds the independent Lab 06 approval schema; later increments preserve lab-specific facts and their provenance. No production effectiveness, native retention or framework projection is implied.
