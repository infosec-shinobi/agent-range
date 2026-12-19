# ADR-014 — Local exact-action approval fixture

**Status:** Accepted for E02 lab design; not production security architecture.

## Context

E01 introduced disposable loopback HTTP/MCP services, a strict manifest contract and bounded observations separate from Lab 01 history. E02 needs to illustrate human approval without making an agent's own summary or “approved” field authoritative. ATLAS-L02 motivates trusted structured action previews and exact mutation boundaries.

## Decision

Reuse the native bounded HTTP transport/digest and evidence patterns of E01, without changing its MCP implementation or historic data. Lab 06 uses separate loopback authority and record listeners, separate per-run fixture agent/reviewer/backend capabilities, a server-generated immutable-by-interface preview with digest, an independent approval record with monotonic expiration/revocation, and terminal consume-before-dispatch. The protected service enforces a version compare before mutation. Single-thread local service serialization prevents simultaneous reuse; failure does not restore consumed approval. New previews are bounded and each scenario is fresh.

Guided mode shows independently verified structured fields and requires an explicit terminal approval before scripted reviewer dispatch; automated mode uses the fixture reviewer. Both modes check real HTTP responses, exact decisions, before/after state, counts, cleanup and locally saved paired reports. Preserve exact explicit ATLAS-L02 design links separately from runtime observations.

## Consequences

The fixture needs only the existing Python runner dependencies and no Docker or LLM. This demonstrates enforceable invariants, not production IAM, human-factors effectiveness, MCP mutation protocol, distributed atomicity, durable workflow, signed approvals or accepted ATLAS mitigation. E08.2a integrates automated execution and validated latest-run evidence into the dashboard while preserving the separate guided CLI and scripted-reviewer distinction (see [ADR-020](ADR-020-dashboard-native-run-adapters.md)); multi-lab archive and control coverage remain future E08 milestones; G04/G05/J11 retain evidence versus design distinctions. The desktop checks remain in the validation queue.
