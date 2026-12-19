# ADR-020 — Fixed dashboard run adapters and native pilot

- Status: accepted for E08.1 implementation; desktop validation pending
- Scope: Lab 01 and Lab 05 only

## Context and decision

Lab 01 Autopilot owns a persistent execution lock, child subprocess deadline, bounded SSE journal, validated reports and conservative cleanup recovery. Native labs use disposable loopback services and lab-specific report pairs instead of Compose. Treating their HTTP statuses as sufficient evidence, merging their reports into Lab 01 history, or invoking arbitrary manifest actions would weaken the evidence contract and execution boundary.

Use an explicit, immutable backend adapter registry. Each entry defines its lab ID, exact project/run prefix, scenario allowlist, deadline, fixed command construction, evidence reader and projection. Lab 01 keeps the existing Docker context/Engine preflight, 1,000-second deadline, marker and recovery contract. Lab 05 uses a fixed internal module entry point, server-assigned run ID, 120-second deadline, no Docker preflight, and the existing native fixture. The browser supplies only the allowlisted lab ID. The manager uses the existing single-run lock across both, closes stdin, suppresses raw stdout/stderr, and kills and waits for its child if the deadline is exceeded. The native subprocess writes only its own run files in the server-owned data root; linked or non-directory native output directories and linked or pre-existing files for the new run ID are rejected before launch.

Lab 05's native runner reports actual manifest validation, fixture provisioning/readiness, each completed assertion, cleanup and evidence save via the existing bounded event format. The event receiver validates scenario IDs for the selected adapter. A gap is not evidence of a pass. It checks the current manifest, sidecar consistency, expected/actual HTTP and independently recorded fixture effects, exact run/lab/project identity and exit code before exposing latest-run assertion results. No raw credentials, response bodies, or full sidecar are exposed in the generic projection. Sidecar verification is consistency validation, not a cryptographic attestation. Do not infer production control effectiveness.

Cleanup error, unverified report pair, or timeout retains the marker; only the legacy verified Compose cleanup-error path may offer Docker recovery. The native child is process-local; confirm its exit before manual unlock. Local file permissions and the host administrator remain a prerequisite, not a security boundary against the host owner. Cross-lab archive/export/pin/automatic retention and scorecard projection remain Lab 01-only until separately implemented. Native evidence is persisted and accessible via its existing CLI verifier.

## Alternatives

- Run lab functions on API worker threads: rejected because bounded shutdown, independent process lifecycle and existing lock semantics matter.
- Infer executables/actions from manifests: rejected because the manifest is descriptive, not an execution allowlist.
- Flatten native sidecars into the existing archive: deferred until per-lab schema, identity, retention/export and visualization contracts are reviewed.
- Build all adapters at once: rejected in favor of the Lab 05 end-to-end pilot and independent future milestones.

## Consequences

The shared manager needs only the adapter contract and lab-aware event vocabulary; each future native lab must explicitly wire its runner, validated evidence pair, scope and cleanup semantics. Native and Compose recovery remain distinct. The UI offers the server-supported pilot and generic native timeline; no borrowed Lab 01 topology or fabricated identity event. The existing Lab 05 terminal guided flow remains manual. Historical integration, lab-specific visualizations and cancellation review are intentionally deferred.

[Milestones](../architecture/e08-lab-integration.md) · [Lab 05](../../labs/05-mcp-tool-authorization/README.md)
