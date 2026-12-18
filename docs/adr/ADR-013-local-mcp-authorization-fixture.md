# ADR-013 — Local MCP authorization fixture

Status: Accepted for E01's educational scope; native Linux tests passed, Windows/macOS validation pending.

## Context

ATLAS-L01 calls for a real tool discovery and invocation boundary without exposing a live enterprise service. The original Lab 01 gateway, dashboard execution manager and evidence reader are scoped to Lab 01. We need a small, deterministic MCP exercise that runs on a developer laptop without Docker, remote dependencies or a model and prepares E02/E03 without silently changing those contracts.

## Decision

Use a disposable runner-owned gateway and two minimal synthetic MCP HTTP endpoints bound to automatically allocated IPv4 loopback ports. The MCP fixture implements a JSON-response subset pinned to 2025-11-25 (initialize, initialized notification, tools/list, tools/call), not the later stateless lifecycle. The gateway uses fixed trusted local endpoint configuration, separate per-run front-door and backend capabilities, expected server metadata and instance binding, an approved descriptor digest and exact operation, argument and resource checks. Endpoint IDs are not URLs. Reject browser origins, incorrect Host, malformed/oversized requests and unauthorized calls. The unregistered endpoint has the same tool names but no configured route; its counters must stay zero. No actual attack, production identity, OAuth, TLS, OPA, supply-chain signature, arbitrary proxy, service provisioning or external network.

The gateway is intentionally an independent deterministic policy enforcement fixture, not a general MCP server/proxy; MCP tool invocations go through real JSON-RPC transport, not just mocked statuses. A successful result requires expected HTTP, fixed policy decision and content, expected backend counter deltas, and absence of unregistered-endpoint effects. For dependency failure, distinguish 503 from explicit 403 and authentication 401. Test the legacy protocol with the optional installed MCP SDK 1.29.0 without adding a runtime dependency; current 2026 protocol support and real enterprise trust mechanisms are separate future design decisions.

Keep the original G03 candidate and draft ATLAS mapping immutable; the new manifest-pinned trace joins explicit candidate and native scenario pairs as design relevance only. Use the existing run-evidence schema plus a local observation sidecar. Legacy dashboard archive and APIs remain Lab 01-scoped. Store Lab 05 artifacts separately in ignored `data/lab-05`; E08 must add a compatible multi-lab execution/archive contract before ingestion. G04/G05/J11 must retain exact source/manifests/review scope and never transform passing protection assertions into ATLAS prevention.

## Consequences

Native Python setup and teardown are small and repeatable; no ports or volumes reserved. The fixture does not exercise network isolation between Docker workloads or trusted remote identity. All listeners share the runner process, local capabilities are educational trust, and model behavior is out of scope. A separate fixture will implement consequential approval (E02) and untrusted tool-response handling (E03) without changing this lab's historical manifest/evidence. If a shared fixture is introduced, retain the exact Lab 05 behavior and regression checks; version any changed manifest and design trace rather than silently re-attributing saved runs.
