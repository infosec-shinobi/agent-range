# E08 — Incremental dashboard lab integration

E08 remains one work package in the roadmap. The following milestones keep implementation and verification reviewable without changing the 79-package denominator. Each extends the preceding contract; later phases may subdivide further, but must not mark desktop validation or control effectiveness as proven by a fixture.

| Milestone | Status | Scope / acceptance |
| --- | --- | --- |
| E08.1 | Implemented; desktop validation queued | Fixed, shared runner adapter; real Lab 05 native pilot; manual guide, automated run, bounded events and latest-run validated evidence; Lab 01 behavior preserved. |
| E08.2 | Next | Add the remaining native adapters (Lab 06 first, then Labs 07–10 in small batches). Verify each runner's real HTTP/OTLP and effect contracts, observed events, terminal guide and dashboard execution. Preserve Lab 08 Trace Explorer's independent validated source. |
| E08.3 | Planned | Multi-lab historical evidence and exports; exact lab/run/manifest/sidecar identities and bounded indexing, error states, retention/pinning design; preserve legacy evidence compatibility. |
| E08.4 | Planned | Multi-lab scoped native control coverage, including incomplete and untested states, no framework acceptance or production-effectiveness inference. |
| E08.5 | Planned | Lab-specific decision/effect visualization and richer guided walkthroughs. Reuse typed topology renderers; preserve native sidecars and actual versus expected evidence. |
| E08.6 | Planned | Cross-lab execution, regression, failure/recovery and bounded cancellation review; packaged browser and cross-platform smoke checks. |

## E08.1 pilot boundary

The adapter registry is a code allowlist, not executable metadata from a manifest, browser, or service catalog. The server owns the run ID, directory, subprocess, timeout, event vocabulary, evidence identity and cleanup policy. Native run IDs map to an isolated native report pair; the Lab 01 runner still performs local Docker context and Engine checks and uses its original archive. Only current native dashboard evidence is exposed; restart or execution of another lab drops that latest-run projection, not the persisted report. Verify native reports via their existing CLI verifier.

The pilot exposes Lab 05's manual terminal guide, not a dashboard-operated interactive approval or a new guided execution API. No new arbitrary commands, request parameters, Docker APIs, LLM dependency, evidence migration, framework projection, or automatic native retention. Existing historical Evidence and Controls views remain Lab 01-scoped. The isolation of fixture state is process-local rather than a claim about hardened runtime isolation. The explicit code-owned evidence reader must validate the sidecar's own scope before any future lab is admitted.

[ADR-020](../adr/ADR-020-dashboard-native-run-adapters.md) · [Validation queue](../validation-todo.md) · [Roadmap](../../ROADMAP.md)
