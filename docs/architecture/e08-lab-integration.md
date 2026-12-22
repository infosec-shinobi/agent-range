# E08 — Incremental dashboard lab integration

E08 remains one work package in the roadmap. The following milestones keep implementation and verification reviewable without changing the 79-package denominator. Each extends the preceding contract; later phases may subdivide further, but must not mark desktop validation or control effectiveness as proven by a fixture.

| Milestone | Status | Scope / acceptance |
| --- | --- | --- |
| E08.1 | Implemented; desktop validation queued | Fixed, shared runner adapter; real Lab 05 native pilot; manual guide, automated run, bounded events and latest-run validated evidence; Lab 01 behavior preserved. |
| E08.2 | Implemented; desktop validation queued | E08.2a–e Labs 06–10 implemented. All six native adapters (including E08.1 Lab 05) expose 122 scoped assertions; native HTTP/OTLP and effects, observed events, terminal guides, latest-run evidence and independent Lab 08 Trace Explorer preserved. |
| E08.3 | Implemented; desktop validation queued | E08.3a implemented: bounded multi-lab read-only list/detail and exact pair validation ([ADR-021](../adr/ADR-021-multi-lab-historical-evidence.md)); E08.3b dashboard browse/export implemented; desktop checks queued. E08.3c retention/pinning review and legacy identity hardening implemented; native mutation deferred behind explicit safety gates. Preserve legacy evidence compatibility. |
| E08.4 | Implemented; desktop validation queued | Seven-lab or individual-lab scoped coverage, exact assertion drilldowns, latest attempt and prior conclusive result, explicit unresolved sources, preserved legacy scorecard ([ADR-023](../adr/ADR-023-multi-lab-scoped-coverage.md)). |
| E08.5 | Implemented; desktop validation queued | E08.5a reusable manifest-pinned assertion-aware walkthrough and Lab 05 two-scenario pilot implemented; E08.5b–e expand lab-specific decision/effect visualization and guided walkthroughs. Reuse typed topology renderers; preserve native sidecars and actual versus expected evidence. |
| E08.6 | Implemented; desktop validation queued | E08.6a native cross-lab API, evidence parity, deadline/recovery; E08.6b1 cooperative cancellation and pre-acceptance checks; E08.6b2 shared Trace Explorer gates and active event disconnect/reconnect. Packaged interactive browser and cross-platform smoke checks remain queued. |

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

## E08.2e — Lab 10 retirement and recertification

Lab 10 uses a fixed native non-guided subprocess, exact `ar-retirement-local-` identity, 120-second deadline and one shared fixture for all 42 cases. The actual API run verified 50 ordered manager/runner events, 55 received fixture audit events, the original tombstone, two initially valid residual grants and two orphan entries, explicit revocation and accountable archival/cancellation, exact revision-bound successor review and independent effects (three reads, one job dispatch, no extra denied-case effects). The reader rejects altered inventory, tombstone, approval history, audit and effect counters. Injected audit loss fails a real orphan-trigger denial; interrupted execution preserves partial state and successful cleanup, while unconfirmed startup/cleanup retains the lock. Lab 09 can run subsequently with both pairs preserved. Raw inventory/review/audit details remain in the native sidecar. No real scheduler, production IAM, periodic review, framework projection or generalized archive/scorecard.

E08.1 and E08.2 implementation is now complete with desktop verification queued. Sequential API smoke through one manager passed all 122 native assertions across Labs 05–10 with six successful cleanups and independently validated report pairs after switching; exact Lab 08 audit remained available and Lab 01 history unchanged. This was a native happy-path sequence, not the broader E08.6 failure/cancellation review. Next E08.3: design and implement bounded multi-lab historical discovery, exact lab/run/pair validation and safe exports without changing existing Lab 01 archive, retention or pinning semantics prematurely. Split the milestone into reviewable work as needed; E08.4–E08.6 remain separate.

[ADR-020](../adr/ADR-020-dashboard-native-run-adapters.md) · [Validation queue](../validation-todo.md) · [Roadmap](../../ROADMAP.md)

## E08.3a — Validated multi-lab historical discovery

Implemented the separate read-only list/detail API in [ADR-021](../adr/ADR-021-multi-lab-historical-evidence.md). Uses composite lab/run identity, current native contract validation, sanitized projection, recorded mode, explicit invalid/pending counts, UTC stable ordering and bounded scanning. Both evidence and observation directories are considered, including orphan files. Actual native pass, equal-HTTP audit-loss failure and interrupted guided run are distinguishable after manager restart; Lab 01 history and automatic retention remain unchanged. Do not equate validation of local evidence with signed provenance or control effectiveness. Desktop checks are in the validation queue.

## E08.3b — Multi-lab historical dashboard and exports

Evidence now defaults to **Multi-lab history**, with a distinct **Lab 01 archive & pins** mode retaining the legacy filters, exports, relationship diagram and pin actions. The new view uses the fixed seven-lab list, lab and outcome filters, bounded UTC cursor pages, per-lab counts (valid, invalid, pending), exact composite identity and a separate lookup by lab/run even if a scan is unavailable. Detail and both export formats revalidate the selected pair; invalid, unconfirmed and absent evidence are distinct errors. Recorded mode/guided, manifest hash/match, native-pair versus legacy HTTP scope, independent assertion outcomes and unassessed control effectiveness remain visible. Lab 08 opens the exact independent Trace Explorer audit. No borrowed topology, raw sidecar export, date filter for multi-lab (not supported by this API), native pin or policy change.

The JSON export wraps the existing sanitized evidence fields with the recorded scope/mode/guided metadata; Markdown carries equivalent metadata and assertion table. Filenames include both lab ID and run ID. Historical labels are current catalog context only and not evidence of a historical catalog. Regression tests exercise real native pairs from all six labs, same-ID collisions across labs, audit-loss failure with equal HTTP statuses, guided interruption, orphan and pending pair rejection at download time, and byte-for-byte preservation of existing reports. Browser and desktop interaction validation remains queued, not implied by the production build. See [ADR-021](../adr/ADR-021-multi-lab-historical-evidence.md#e083b--historical-dashboard-and-export) and the [validation queue](../validation-todo.md#e083b--multi-lab-historical-dashboard-and-exports).

## E08.3c — Retention and pinning review

[ADR-022](../adr/ADR-022-native-evidence-retention-boundary.md) records the accepted safety boundary and future implementation gates. Explicitly preserve the legacy Lab 01 policy, pins, activation and storage totals; native pairs are read-only and excluded from both manual and automatic cleanup. The review uncovered an ID collision between latest native runs and legacy archive detail, export, pins, coverage and retention; legacy calls now select their Lab 01 identity and the UI uses a dedicated archive detail route. Automatic cleanup explicitly ignores native completion. Settings identifies this limited scope.

Native writers and independent readers do not yet share an exclusion/commit protocol, and split-file deletion is not transactional. Future coordinated durable bundle publication, migration, composite pins, preview, quarantine/restore and separate purge/activation are gated in ADR-022, not implemented or implied by this review. E08.3 implementation/review closes with desktop checks queued; E08.4 read-only coverage proceeds without new destructive behavior.


## E08.4 — Multi-lab scoped control coverage

Controls defaults to all seven supported labs, with individual lab scopes and a separate legacy Lab 01 scorecard. A shared bounded historical scan supplies validated current-manifest assertions to the new read-only scorecard API. All 71 draft controls remain visible; the current seven manifests map 127 distinct composite scenarios to 32 controls. Latest attempts and last conclusive results retain exact lab/run/scenario identities, manifest digests, recorded modes and validation scopes. A failing latest assertion takes precedence even when HTTP matches; an interrupted attempt or unresolved source prevents a complete passing state. No mapping or attempt is untested, not a failure. Exact drilldown independently revalidates the saved assertion. No framework projection, control acceptance, native retention or production effectiveness is inferred. See [ADR-023](../adr/ADR-023-multi-lab-scoped-coverage.md).

Linux regression covers all six native fixtures, a legacy report, equal-HTTP audit loss, guided interruption, empty/scoped archives, unresolved evidence and read limits. Desktop verification is queued. Next E08.5: lab-specific visualization and guided walkthroughs in reviewable increments.


## E08.5 — Evidence-aware visualization increments

| Increment | Status | Scope |
| --- | --- | --- |
| E08.5a | Implemented; desktop validation queued | Versioned typed, code-owned visualization registry; manifest-pinned scenario-to-flow contract; exact saved assertion beside authored path, reusable selection/renderer; Lab 05 approved-read and restricted-record pilot. |
| E08.5b1 | Implemented; desktop validation queued | All eleven Lab 05 authored paths, bounded exact native decision/effect fact projection, terminal checkpoint order, independent approved/unregistered MCP counter deltas. |
| E08.5b2 | Implemented; desktop validation queued | All sixteen Lab 06 authored paths and exact approval decision/effect facts, recorded review mode, sanitized reference presence and independent three-stage protected-state snapshots. |
| E08.5c | Implemented; desktop validation queued | All 22 Lab 07 authored paths, exact bounded provenance and effect facts, automated/guided modes; deterministic stub distinguished from model evaluation. |
| E08.5d | Implemented; desktop validation queued | All eight Lab 08 authored paths, bounded exact telemetry delivery and independent effect facts, native/mirror and guided metadata, scenario-specific handoff to existing Trace Explorer. |
| E08.5e1 | Implemented; desktop validation queued | All 23 Lab 09 authored paths, exact cumulative state and sanitized audit sequence, independently verified state/audit, transition-specific local denial bounds; J09 scope preserved. |
| E08.5e2 | Implemented; desktop validation queued | All 42 Lab 10 authored paths, exact cumulative state, separate returned reconciliation inventory, independent effects and sanitized audit correlation; no timing SLA or J09 scope expansion. |

### E08.5a — Foundational contract and pilot

[ADR-024](../adr/ADR-024-evidence-aware-lab-visualization.md) defines the separate authored path and recorded assertion model. The explicit registry initially admits only Lab 05's approved-read and restricted-record. The shared SVG topology renderer provides selection, inspection and step playback without a per-lab renderer or new dependency. In exact validated run detail (Autopilot, Multi-lab history and the two relevant scoped Controls drilldowns), expand the scenario walkthrough. The selector pairs the expected logical path and expected effects with that run's exact assertion outcome, actual HTTP, reason, completion and manifest hash. The path is illustrative, never an observed request sequence. The Lab 05 runner checks real fixture counters, but this first projection does not expose numeric per-node or sidecar effects.

The reviewed manifest has explicitly pinned LF and CRLF byte variants to accommodate local checkout line endings without changing the existing raw-digest evidence contract. Unknown manifest versions, different run/lab, duplicate/missing assertions or mismatched mappings/status cannot attach observations. Unsupported labs/scenarios are not silently diagrammed. No new API, execution or native evidence mutation. Legacy Lab 01 and Trace Explorer remain separate.

Linux real Lab 05 happy-path pair: 11/11 passes; selected read actual HTTP 200, one call/read, and restricted record actual HTTP 403, zero calls/reads. Injected a duplicate call to the real local approved backend: actual HTTP 200 still, two calls/reads, assertion ERROR and later NOT_RUN; independent effects preserved the error in the historical API and TypeScript binding. Interrupted guided fixture returned NOT_RUN without an actual status and mismatched run identity was rejected. Full regression and production build passed; desktop/interactive browser validation queued.


### E08.5b1 — Complete MCP walkthrough and exact decision/effect facts

E08.5b is split into MCP and approval increments because the native observation schemas differ. [ADR-025](../adr/ADR-025-native-scenario-fact-projection.md) defines a bounded internal pair-read reuse and explicit read-only scenario facts endpoint. Lab 05 now has an authored expected flow for each of the eleven manifest checkpoints, including pre-dispatch denials, discovery-only paths, descriptor and instance mismatch, unavailability, independent direct-backend authentication and recovery. The renderer is unchanged; the scenario picker and checkpoint ordinal match the terminal guide. Unregistered server remains an expected inactive design node, not an inferred runtime observation.

The endpoint revalidates the same exact bounded native report/sidecar pair, current manifest, manager state and file identity as historical detail. It projects one selected sanitized assertion, exact run/manifest/time/mode, two decision values, verification flags, and five expected/observed counter deltas for approved and unregistered server (expected unregistered zero). Null means no HTTP observation, not zero effects. Client rejects changed identity/digest/outcome/timestamp/mappings/status/reason and inconsistent counters before rendering. Each fact read is no-store, local-origin guarded, canceled when selection changes, and independent of the authored graph. No raw sidecar, fixture capability, trace ID, arbitrary payload, new execution/retention or attested effectiveness.

Real sequential fixture and live HTTP/TypeScript smoke: all eleven assertions passed; approved discovery three backend requests, approved/recovery read four requests and one call/read each, four pre-dispatch rejections zero requests, descriptor drift three discovery requests, identity mismatch and dependency unavailability one each, direct endpoint denial one backend authentication rejection. All unregistered counters zero. Fault injection made an additional real approved read: HTTP 200, five backend requests, two calls/reads, response verified but effects not verified, ERROR preserved; later and interrupted NOT_RUN have null observations. Targeted 24 tests, full regression and production build passed; browser/desktop queued. Next E08.5b2: exact approval visualization and facts.


### E08.5b2 — Exact approval walkthrough and protected-state facts

[ADR-026](../adr/ADR-026-exact-approval-visualization.md) extends ADR-025 without reusing MCP counters for approval. All sixteen manifest-order Lab 06 scenarios have authored expected paths using the shared renderer. Separate actor, gateway, logical proposal state and protected record nodes demonstrate trusted previews, reviewer authorization, subject/action/version binding, expiry, revocation, single use, fail-closed dispatch and fresh approval recovery. Alternate actor handoff edges are logical runner checkpoints, not observed requests or credential transfer.

The exact scenario-facts route now permits Lab 06, uses the existing bounded validated native pair and projects only fixed approval decision labels, response/effect verification, reviewer preview verification, reference presence booleans and expected/actual initial, before and after protected snapshots. No raw approval IDs, preview digests, reviewer identities, trace IDs or proposal-state journal are exposed. Recorded scripted/guided mode is carried from historical/Controls detail; Autopilot uses the dashboard-owned scripted contract. The client matches mode, expected reviewed design, run/manifest/assertion and snapshot verification, rejects mismatches, and clearly separates setup effects from the selected action. Missing observation is null, not zero.

Actual scripted and guided terminal fixture paths (guided input supplied by test harness) each passed all sixteen scenarios. Actual exact HTTP/TypeScript smoke validated both modes, replay before/after writes 1→1, stale preview 1→1 with attempts 1→2, outage attempts 0→1 with writes 0→0, recovery attempts 1→2 and writes 0→1. Each full fixture run has four total writes across isolated scenarios, two setup and two selected authorized writes. Deliberately faulty authority performed an extra real mutation after the original successful result was prepared: HTTP 200, response verified, effects false, version/writes 2 rather than expected 1, FAIL. Later NOT_RUN and reviewer-declined ERROR have null observations; wrong review mode rejected. No enterprise consent or distributed concurrency inference. Next E08.5c context trust and provenance; desktop validation queued.


### E08.5c — Context trust and provenance

All 22 manifest-pinned Lab 07 paths now expose separate authored topology, exact assertion and bounded native context metadata, expected/observed start and after snapshots, response/effects verification and recovery denial reference presence. Source, origin, turn and parent presence distinguish ingestion, recall and fresh recovery without elevating trust. Direct resource denial avoids the gateway in the expected path. No raw contents, markers, task/principal IDs, digests or traces, no assertion of actual LLM resistance or observed graph traversal. Both native modes passed all 22 cases; extra real protected read retained HTTP 200 but failed effects (2 rather than 1); interrupted/later assertions had null observations. [ADR-027](../adr/ADR-027-context-provenance-visualization.md). Next E08.5d telemetry.


### E08.5d — Correlated telemetry and exact delivery/effect facts

[ADR-028](../adr/ADR-028-correlated-telemetry-visualization.md) implements all eight manifest-pinned Lab 08 logical paths in Autopilot, Multi-lab history and Controls. Distinguish policy denial without tool dispatch from tool execution with missing telemetry. The exact bounded facts panel independently compares response, fixture state/effects and trace expectation, names expected/actual missing spans, shows received/full-plan counts and export/receiver counters. A scenario-specific navigation action reopens the existing exact-run Trace Explorer, where received span parentage, timing, events and semantics remain the authoritative detailed audit. No graph overlay or invented export chronology. The native mirror and guided modes are explicit; acknowledgement is not Collector debug verification.

Real native automated, guided-terminal (test input) and loopback mirror-acknowledgement fixture each passed all eight cases, six complete and two expected incomplete traces, 50/52 spans. Successful read with deliberately unexpected actual exporter omission retained HTTP 200 and one read but failed the trace check (6/7 spans). Later/interrupted assertions have null facts. Next E08.5e1 Lab 09 and E08.5e2 Lab 10; separation keeps the 65 remaining paths reviewable.


### E08.5e1 — Emergency containment

[ADR-029](../adr/ADR-029-emergency-containment-visualization.md) adds all 23 Lab 09 manifest-pinned expected paths and exact validated native facts in Autopilot, Multi-lab history and Controls. Distinct agent, responder, reviewer, live authority, gateway A/B and protected resource roles show suspension versus validity, blocked issuance, revocation, expiry, independent review and restoration with a fresh credential. Audit checkpoints are illustrative; received events remain separately projected with fixed labels, revision and correlation/window flags. Expected and recorded previous/final state distinguish cumulative protected reads and the initial absent prior observation. Local commit/acknowledgement-to-denial durations are scoped to verified transition/probe pairs, not an SLA or internal enforcement instant.

Real automated and guided-terminal (test input) runs each passed all 23 cases. Each records four valid transition-to-denial bounds, two per transition, with zero new reads while suspended or revoked. An actual omitted gateway audit event during suspended-a retained HTTP 403 and two cumulative reads, response/state verified but audit mismatch/FAIL; no verified bound for that denied checkpoint. Later and interrupted observations remain null. No runner or retention changes, J09 and D06 scope unchanged. Next E08.5e2 Lab 10.


### E08.5e2 — Agent retirement and successor admission

[ADR-030](../adr/ADR-030-agent-retirement-visualization.md) adds all 42 manifest-pinned Lab 10 expected paths and exact validated facts in Autopilot, Multi-lab history and Controls. Separate original and successor enrollment, operator/reviewer/custodian, explicit job trigger, live authority, gateway, resource and scheduler show retirement vs residual access, accountable archived/cancelled dispositions, independent exact review and distinct successor activation. Expected/recorded cumulative previous and final states include review revisions, grant status and residual list, orphan flags, semantic ownership and independent read/dispatch effects. Returned inventory is projected separately, not substituted for independently sampled state. Received audit flags remain independent of authored graph. Native validation pins the fixed proposal and job/successor record ownership; no raw IDs or payloads. No new latency measurement.

Real automated and guided-terminal (test input) each passed all 42 cases: residual grants 2→1→0, orphan record/job cleared only on disposition, original tombstone retained, final original reads 2, successor reads 1, job dispatches 1. Actual incorrect HTTP 200 inventory hid two residual grants but sampled state retained both, response/inventory mismatch and FAIL. Separate real omitted gateway audit during retirement denial kept HTTP 403 and two original reads but failed audit. Interrupted/later observations null. All 122 native walkthroughs implemented; E08.6 remains, and E08 is not yet complete.

## E08.6 — Cross-lab regression and integration review

| Increment | Status | Acceptance |
| --- | --- | --- |
| E08.6a | Implemented; desktop validation queued | Repeatable real six-lab manager sequence, bounded events and replay, all 122 exact facts, history/export and coverage after restart, Lab 08 trace handoff, legacy isolation, evidence-read parity, real assertion failure and owned-child deadline/recovery. |
| E08.6b1 | Implemented; desktop validation queued | Native-only exact-run cancellation request, portable owned-child pipe and scenario-boundary stop, verified partial report/cleanup, evidence acceptance parity, marker identity and safe late request behavior. |
| E08.6b2 | Implemented; desktop validation queued | Shared Trace Explorer gates, bounded two-directory discovery, SSE response-owned stream slots, active disconnect and exact replay, terminal cursor 204, final event gap detection. |

### E08.6a — Repeatable end-to-end native API matrix

[ADR-031](../adr/ADR-031-cross-lab-read-parity.md) makes the latest native
Autopilot evidence endpoint use the same exact, bounded pair read as history,
export and scenario facts, including file identity before/after validation,
timestamps, manager state and current dashboard execution mode. It pins the
current run at the start of the dispatch so concurrent run switching cannot
turn an Autopilot read into a historical read. Legacy Lab 01 read and archive
semantics are unchanged.

The new cross-lab suite runs all six actual allowlisted subprocesses through a
single manager. The only gate delays launch in the test so the concurrent
request rejection is deterministic. It checks all seven lab IDs are blocked
while each native run owns the marker; ordered events/replay, cleanup, saved
pairs, old latest-run rejection and exact historical reads; then recreates the
manager and validates all 122 scenario-fact bindings and JSON exports,
127 composite scenario coverage references (including a seeded five-assertion
legacy report, not an actual Docker run), and exact Lab 08 trace/export
(50/52 spans). All report files remain byte-identical across reads.

A hardlink regression verifies the same native pair is rejected by Autopilot,
history, export and scenario facts. A manager transition during request setup
is rejected rather than returning a less restricted read. An injected actual
Lab 10 audit-delivery omission retains the expected 403 and fails independently;
confirmed cleanup releases the lock, Lab 05 then succeeds, and the original
failure remains attributable in coverage and history. A test-only zero
deadline launches the real native command and confirms the owned child is
reaped, terminal error and persistent lock, no accepted evidence, and rejection
of subsequent starts/Docker recovery. Following confirmed process exit, manual
marker recovery in an isolated temporary directory permits a new actual run.
No user-triggered cancellation endpoint or force-unlock was added.

Clean pinned Linux Python 3.12: 237 backend and 213 tools tests, five skips
(three opt-in Docker and two optional MCP SDK). All 71 Node tests passed and
the frontend production build passed. Total 516 passing of 521 tests.
The packaged HTTP smoke serves the compiled frontend, JS/CSS assets and local
health endpoint, with security headers and no repository/data file access.
This is not interactive browser validation. The current Chromium wrapper has
no browser binary, and Docker, Windows and macOS remain unavailable here.
E08.6b retains the deeper active cancellation/shutdown and trace-scope review;
do not mark E08 or E01–E07 complete from this result.

### E08.6b1 — Native cooperative cancellation and evidence acceptance

[ADR-032](../adr/ADR-032-native-cooperative-cancellation.md) defines native-only
cancellation. A guarded POST /api/v1/runs/cancel requests a stop for the exact
current running native run ID, never a PID, command or disposable Compose
project. The manager owns a private one-byte stdin pipe; the runner listens
for that byte or parent EOF and checks intent before each scenario. The
in-flight scenario can finish, then normal fixture teardown and report
persistence execute. A confirmed stop produces an error/incomplete report
with an explicit cancellation reason, completed observations and status
preserved, later scenarios not run. A late request can still yield the
original pass/fail result. Deadline and unconfirmed cleanup retain the
recovery marker. Lab 01 does not support this action.

Initial worker acceptance shares the bounded pair reader and checks running
owner/marker identity before and after validation, exact manifest/automated
mode, file identity, timestamps and actual exit code. A hardlinked pair
cannot be accepted or release the lock. The same manager blocks starts if
its active marker disappears; a changed marker prevents automatic unlink.
This is not tamper-proof cross-process ownership.

Seven dedicated regressions passed: one real observed scenario then safe
stop in each of Labs 05–10; actual Lab 06 cancellation and partial pair/event
replay, subsequent Lab 05 pass; actual Lab 06 pipe EOF and reaping;
prelaunch/idempotent/exact-ID guard and no child; Lab 01 refusal and late
natural success; hardlinked pair rejection before unlocking; same-manager
missing marker rejection. Browser client tests reject malformed or stale
acknowledgements. Pinned Linux: 244 backend, 213 tools, 72 frontend tests;
524 of 529 passed (five opt-in/optional skips), production build passed.
Final targeted manager/cancellation suite passed 23 tests. No live browser,
Windows, macOS or Docker verification here.
E08.6b2 retains Trace Explorer manager/file gates and event reconnect review.


### E08.6b2 — Trace gates and event reconnect closeout

[ADR-033](../adr/ADR-033-trace-gates-and-event-reconnect.md) routes Trace
Explorer list, exact detail and revalidated export through the shared native
pair and manager gates. Lab 08 discovery now scans both evidence and
observations, counts invalid and pending pairs separately, and fails closed
on budget or manager-state changes. Current guided/mirror substitutions,
unaccepted or retained pending runs, unsafe files and wrong project are
rejected; actual standalone historical guided and loopback-mirror reports
remain readable with their recorded mode. The trace remains read-only and
independent of Collector queries and Lab 01 archives.

SSE response ownership now releases stream slots even when transport fails
before the first body yield. Reconnect after the terminal cursor returns 204;
a truncated final runner event indicates an observation gap. A real loopback
HTTP test disconnects the accepted launch-gated native operation, confirms
all eight slots are released and no cancellation occurs, then starts the
real Lab 05 child and replays the remaining events through 11 assertions
and terminal PASS. No new run or synthetic assertion is introduced.

Pinned Linux: 250 backend, 213 tools and 72 frontend tests; 530 of 535
passed (three opt-in Docker and two optional MCP SDK skips). Production build
passed, with the existing Vite chunk-size warning. Final targeted event,
cross-lab and cancellation suite (21 tests) and all frontend tests passed
after the final edits. All E08 implementation
milestones are now delivered. E08 is **Awaiting
validation**, not Complete. Interactive packaged browser, Windows PowerShell,
macOS Bash and actual Docker/Collector acceptance remain in the
[validation backlog](../validation-todo.md). Next independent build is F04
cross-platform validation matrix; F05 CI follows that preparation.
