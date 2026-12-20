# ADR-020 — Fixed dashboard run adapters and native pilot

- Status: accepted for E08.1 and extended in E08.2a–d; desktop validation pending
- Scope: Labs 01, 05–09

## Context and decision

Lab 01 Autopilot owns a persistent execution lock, child subprocess deadline, bounded SSE journal, validated reports and conservative cleanup recovery. Native labs use disposable loopback services and lab-specific report pairs instead of Compose. Treating their HTTP statuses as sufficient evidence, merging their reports into Lab 01 history, or invoking arbitrary manifest actions would weaken the evidence contract and execution boundary.

Use an explicit, immutable backend adapter registry. Each entry defines its lab ID, exact project/run prefix, scenario allowlist, deadline, fixed command construction, evidence reader and projection. Lab 01 keeps the existing Docker context/Engine preflight, 1,000-second deadline, marker and recovery contract. Lab 05 uses a fixed internal module entry point, server-assigned run ID, 120-second deadline, no Docker preflight, and the existing native fixture. The browser supplies only the allowlisted lab ID. The manager uses the existing single-run lock across supported adapters, closes stdin, suppresses raw stdout/stderr, and kills and waits for its child if the deadline is exceeded. The native subprocess writes only its own run files in the server-owned data root; linked or non-directory native output directories and linked or pre-existing files for the new run ID are rejected before launch.

Lab 05's native runner reports actual manifest validation, fixture provisioning/readiness, each completed assertion, cleanup and evidence save via the existing bounded event format. The event receiver validates scenario IDs for the selected adapter. A gap is not evidence of a pass. It checks the current manifest, sidecar consistency, expected/actual HTTP and independently recorded fixture effects, exact run/lab/project identity and exit code before exposing latest-run assertion results. No raw credentials, response bodies, or full sidecar are exposed in the generic projection. Sidecar verification is consistency validation, not a cryptographic attestation. Do not infer production control effectiveness.

Cleanup error, unverified report pair, or timeout retains the marker; only the legacy verified Compose cleanup-error path may offer Docker recovery. The native child is process-local; confirm its exit before manual unlock. Local file permissions and the host administrator remain a prerequisite, not a security boundary against the host owner. Cross-lab archive/export/pin/automatic retention and scorecard projection remain Lab 01-only until separately implemented. Native evidence is persisted and accessible via its existing CLI verifier.

## E08.2a extension: exact approval

Lab 06 reuses the same internal fixed launcher and 120-second deadline, with a separate `ar-approval-local-` run prefix, manifest contract, 16 assertion IDs and native reader. Each case provisions a new isolated fixture; actual provisioning, readiness, assertion and teardown events repeat per case (84 total SSE events for a full successful run including manager acceptance/completion). A failed or interrupted teardown is not converted to success. The native reader checks the Lab 06 preview, approval, response and state/effect report against the HTTP evidence and the selected manifest. The adapter additionally requires `scripted_reviewer` mode for dashboard-owned runs; a valid guided terminal report is not an Autopilot report. The launcher explicitly invokes automated mode. The UI labels the reviewer as scripted, not live human approval. It displays the generic projection and exact local sidecar path, not approval IDs, preview digests or raw response bodies. No approval-management endpoint, browser-submitted credentials or human-factors/production IAM claim. The concurrency case remains an independently executed native regression, not an extra dashboard assertion.

## E08.2b extension: untrusted context

Lab 07 reuses the fixed internal launcher and 120-second deadline with a distinct `ar-context-local-` prefix, 22 assertion IDs, native current-manifest report reader and required `automated` mode. No browser prompt, command, arbitrary URL or model input is accepted. Each scenario provisions new local HTTP/MCP fixtures; 114 ordered SSE events describe 22 actual fixture cycles plus acceptance, manifest, saved evidence and completion, within the existing event bound. A failed setup/cleanup or inconsistent report retains the existing recovery semantics. The native reader verifies the descriptor/protocol/policy scope, subject/task/turn, untrusted context digest, source and deferred lineage, recovery denial and protected resource effect counters. The generic projection does not include private context IDs, digests or raw content. The UI identifies the deterministic proposal stub; this is not actual prompt injection, a model robustness test or an ATLAS efficacy claim. Guided CLI and the Lab 01 archive/retention/scorecard stay separate.

## E08.2c extension: correlated telemetry

Lab 08 uses the same fixed launcher and deadline with `ar-telemetry-local-` identity and eight scoped scenario IDs. It requires both native mode and an explicit false guided flag; even consistent CLI-guided or mirror reports are not acceptable as dashboard-owned runs. The native reader independently reconstructs trace topology/semantics, expected gap states, exporter counters and protected effects; a valid HTTP status alone is insufficient. Each fixture lifecycle emits actual progress (44 events in a complete run). Generic evidence remains bounded and distinct from the existing Trace Explorer projection. Autopilot transfers only the exact saved run ID; Trace Explorer revalidates the native evidence pair, independently of the manager and later runs. The optional Collector mirror, debug-log verification, guided CLI, generalized archive and production-effectiveness claims remain out of scope.

## E08.2d extension: emergency containment

Lab 09 requires exact `ar-containment-local-` identity, native non-guided report pair and 23 scoped scenario IDs. It differs from the per-case fixtures in Labs 06–08: a single live authority and protected resource must persist from baseline through suspension, revocation, recovery and expiry. The runner emits one provisioning/readiness/cleanup cycle and one assertion per actual case (31 total SSE events on success). The existing native reader rechecks state revisions, issued/revoked grants, protected reads, expected authenticated HTTP audit events and propagation arithmetic; no raw credentials, audit records or timing values enter generic results. The sidecar retains observed sequential local timings, including journal/HTTP/audit overhead; no distributed SLA, actual Collector integration, process termination or D06 claim. Startup/cleanup error retains the execution marker; successful cleanup after an assertion mismatch releases it. Guided CLI, Lab 08 Trace Explorer, general archive and scorecard scopes remain distinct.

## Alternatives

- Run lab functions on API worker threads: rejected because bounded shutdown, independent process lifecycle and existing lock semantics matter.
- Infer executables/actions from manifests: rejected because the manifest is descriptive, not an execution allowlist.
- Flatten native sidecars into the existing archive: deferred until per-lab schema, identity, retention/export and visualization contracts are reviewed.
- Build all adapters at once: rejected in favor of the Lab 05 end-to-end pilot and independent future milestones.

## Consequences

The shared manager needs only the adapter contract and lab-aware event vocabulary; each future native lab must explicitly wire its runner, validated evidence pair, scope and cleanup semantics. Native and Compose recovery remain distinct. The UI offers the server-supported labs and generic native timeline; no borrowed Lab 01 topology or fabricated identity event. The Lab 05–09 terminal guided flows remain manual. Historical integration, lab-specific visualizations and cancellation review are intentionally deferred.

[Milestones](../architecture/e08-lab-integration.md) · [Lab 05](../../labs/05-mcp-tool-authorization/README.md) · [Lab 06](../../labs/06-human-approval/README.md) · [Lab 07](../../labs/07-context-trust/README.md) · [Lab 08](../../labs/08-telemetry/README.md) · [Lab 09](../../labs/09-emergency-containment/README.md)
