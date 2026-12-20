# E08 — Incremental dashboard lab integration

E08 remains one work package in the roadmap. The following milestones keep implementation and verification reviewable without changing the 79-package denominator. Each extends the preceding contract; later phases may subdivide further, but must not mark desktop validation or control effectiveness as proven by a fixture.

| Milestone | Status | Scope / acceptance |
| --- | --- | --- |
| E08.1 | Implemented; desktop validation queued | Fixed, shared runner adapter; real Lab 05 native pilot; manual guide, automated run, bounded events and latest-run validated evidence; Lab 01 behavior preserved. |
| E08.2 | In progress | E08.2a–d Labs 06–09 implemented; E08.2e Lab 10 next. Verify each runner's real HTTP/OTLP and effect contracts, observed events, terminal guide and dashboard execution. Preserve Lab 08 Trace Explorer's independent validated source. |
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

## E08.2c — Lab 08 correlated telemetry

The fixed native subprocess uses the separate `ar-telemetry-local-` project prefix and requires native, non-guided, current-manifest evidence. The optional Collector mirror is CLI-only. The actual dashboard API run passed eight assertions with 44 ordered events, six complete traces and two expected gaps (50 of 52 spans), three reads and one write. The adapter rejects inconsistent trace topology, expected completeness, effect counters and CLI execution modes. Generic latest-run results remain bounded; the button hands the exact saved run ID to Trace Explorer, which independently revalidates its existing data source and export. The regression switches to Lab 07 and verifies the same Lab 08 audit is still available. Neither a deliberate gap nor a passing fixture alone establishes production control effectiveness. No new archive/scorecard integration; browser/desktop checks remain queued.

## E08.2d — Lab 09 emergency containment

Lab 09 uses a fixed native non-guided subprocess, exact `ar-containment-local-` identity, 120-second deadline and one shared fixture across its 23 sequential cases. A real Autopilot API run passed all assertions with 31 ordered manager/runner events, 38 authenticated received fixture audit events and four authorized reads (no new denied-case effects). Both live gateways denied the still-valid original credential while suspended, then denied it as revoked; separate recovery prerequisites, new issuance, outage and expiry were observed. The reader rejects inconsistent revisions, reads, audits, recovery approval state and propagation arithmetic. Received events and measurements are retained in the local sidecar, not borrowed from Lab 08 or exposed raw in the generic view. Measured delay includes journal overhead and sequential probes, not distributed convergence. Injected audit loss produces a failed assertion even on a real 403 with no additional read; unconfirmed startup/cleanup retains the lock. Lab 08 still runs independently after Lab 09 and both pairs persist. Browser/desktop checks queued; no D06 integration, production kill mechanism, archive/scorecard or J09 visualizations.

Next E08.2e: integrate Lab 10 retirement and recertification with its shared fixture, tombstone, residual grant/orphan disposition, exact successor review, independent effects and audit contract. Keep E08.3–E08.6 separate.

[ADR-020](../adr/ADR-020-dashboard-native-run-adapters.md) · [Validation queue](../validation-todo.md) · [Roadmap](../../ROADMAP.md)
