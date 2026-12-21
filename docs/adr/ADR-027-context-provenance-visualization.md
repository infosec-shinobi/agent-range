# ADR-027 — Exact context provenance and effects

**Status:** Accepted (E08.5c implementation; interactive validation queued)

## Decision

Extend the manifest-pinned scenario registry to all 22 Lab 07 checkpoints. The authored logical topology distinguishes context ingestion, document retrieval, MCP context retrieval, task/turn-bound state, action authorization and the independent MCP resource. Include deferred lineage, stale references, recovery, and direct resource authentication. The deterministic proposal stub is not an LLM; no result demonstrates real-world prompt-injection resistance.

Reuse the exact scenario-facts route, validated native pair, file/manager gates, no-store response and client assertion binding. Lab 07 has an explicit mode-specific schema for automated or guided runs. Project only fixed decisions, verification flags, expected and actual initial/final fixture snapshots, and source/origin/trust/turn/parent-presence metadata for selected, prior and recovery contexts. Recovery denial reference presence is a boolean. Do not expose raw context contents, marker, principal/task identities, identifiers, digests or traces. Provenance describes the saved ingestion envelope, not current integrity or authorization. Snapshots span the entire scenario, not individual steps.

## Consequences

A matching HTTP status may still fail independent effects. Unrecorded observations remain null; missing or mismatched report pairs fail closed. The graph stays authored, even for a failed run; no node reachability or edge traversal is inferred. Control effectiveness is not assessed. Guided mode denotes terminal checkpoints, not interactive dashboard execution. No runner, evidence format, control mappings or retention policy changes.

Next: E08.5d correlated telemetry visualization alongside the existing exact-run Trace Explorer.
