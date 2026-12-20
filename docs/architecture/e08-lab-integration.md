# E08 — Incremental dashboard lab integration

E08 remains one work package in the roadmap. The following milestones keep implementation and verification reviewable without changing the 79-package denominator. Each extends the preceding contract; later phases may subdivide further, but must not mark desktop validation or control effectiveness as proven by a fixture.

| Milestone | Status | Scope / acceptance |
| --- | --- | --- |
| E08.1 | Implemented; desktop validation queued | Fixed, shared runner adapter; real Lab 05 native pilot; manual guide, automated run, bounded events and latest-run validated evidence; Lab 01 behavior preserved. |
| E08.2 | In progress | E08.2a Lab 06 and E08.2b Lab 07 implemented; E08.2c Lab 08 next, followed by Labs 09–10 in small batches. Verify each runner's real HTTP/OTLP and effect contracts, observed events, terminal guide and dashboard execution. Preserve Lab 08 Trace Explorer's independent validated source. |
| E08.3 | Planned | Multi-lab historical evidence and exports; exact lab/run/manifest/sidecar identities and bounded indexing, error states, retention/pinning design; preserve legacy evidence compatibility. |
| E08.4 | Planned | Multi-lab scoped native control coverage, including incomplete and untested states, no framework acceptance or production-effectiveness inference. |
| E08.5 | Planned | Lab-specific decision/effect visualization and richer guided walkthroughs. Reuse typed topology renderers; preserve native sidecars and actual versus expected evidence. |
| E08.6 | Planned | Cross-lab execution, regression, failure/recovery and bounded cancellation review; packaged browser and cross-platform smoke checks. |

## E08.1 pilot boundary

The adapter registry is a code allowlist, not executable metadata from a manifest, browser, or service catalog. The server owns the run ID, directory, subprocess, timeout, event vocabulary, evidence identity and cleanup policy. Native run IDs map to an isolated native report pair; the Lab 01 runner still performs local Docker context and Engine checks and uses its original archive. Only current native dashboard evidence is exposed; restart or execution of another lab drops that latest-run projection, not the persisted report. Verify native reports via their existing CLI verifier.

The pilot exposes Lab 05's manual terminal guide, not a dashboard-operated interactive approval or a new guided execution API. No new arbitrary commands, request parameters, Docker APIs, LLM dependency, evidence migration, framework projection, or automatic native retention. Existing historical Evidence and Controls views remain Lab 01-scoped. The isolation of fixture state is process-local rather than a claim about hardened runtime isolation. The explicit code-owned evidence reader must validate the sidecar's own scope before any future lab is admitted.

## E08.2a — Lab 06 exact approval

The second native adapter uses the existing runner and distinct project prefix, current manifest, and evidence/observation pair. The adapter binds the dashboard run to the scripted reviewer mode. Each scenario has its own fixture lifecycle; timeline cleanup events describe each fixture rather than proving final run completion. The terminal manual remains separate from automated scripted review. The actual API run passed all 16 assertions with verified independent protected state effects, and switching to Lab 05 preserved both report pairs. No approval UI or claim of actual human consent, enterprise IAM, or distributed concurrency. No change to the Lab 01 archive/retention/scorecard. Browser/desktop validation remains queued.

## E08.2b — Lab 07 untrusted context

Lab 07 reuses the fixed native subprocess, separate report scope, exact current-manifest identity and required automated mode. Its 22 cases each use fresh local HTTP/MCP fixtures; the timeline contains 114 observed manager/runner events without raising existing bounds. Actual API run passed 22 assertions: four authorized reads and zero unauthorized reads, protected writes or mock memory promotions. Native validation rejects altered trust labels, task-envelope/lineage metadata, recovery denial evidence and effect counters even if HTTP statuses remain correct. Sequential Lab 06 execution preserves both distinct pairs. The UI explicitly describes the deterministic stub rather than claiming real model/attack evaluation; no archive, scorecard, full sidecar view or framework projection. Desktop/browser checks remain queued.

Next E08.2c: integrate Lab 08 telemetry using its own actual trace and effect validation. Preserve the independent Trace Explorer source; do not treat expected spans as received or force an optional Collector prerequisite for the native path. Keep E08.3–E08.6 separate.

[ADR-020](../adr/ADR-020-dashboard-native-run-adapters.md) · [Validation queue](../validation-todo.md) · [Roadmap](../../ROADMAP.md)
