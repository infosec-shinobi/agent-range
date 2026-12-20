# ADR-015 — Local deterministic context trust fixture

**Status:** Accepted for E03 lab design; not production security architecture.

## Context

Lab 05 isolates MCP tool admission and authorization; Lab 06 demonstrates exact human approval. E03 must isolate context provenance and independent action authorization across untrusted direct, retrieved, tool and deferred data, without making a claim about model blocking or actual injection success.

## Decision

Reuse E01's bounded local HTTP transport, narrow MCP protocol, digest and separate report pattern. Use two disposable loopback services: an authority/gateway and a synthetic source/protected MCP service. A fixed finite marker vocabulary feeds a deterministic model stub that can propose unapproved but syntactically valid operations; the gateway authenticates independent per-run agent capabilities, assigns source class itself, stores bounded subject/task/turn-bound untrusted context with a digest, and authorizes only the trusted task's exact read. The separate private resource backend has real synthetic read/write/memory effects with counters that confirm containment. A fixed two-turn deferred reference retains origin and untrusted class and does not confer persistent memory permission.

Compare trusted descriptor and context checksums, response schema, explicit status/decision, lineage and actual resource effects; fail closed when source or action dependency is invalid/unavailable. Preserve manifest/pack/register-pinned ATLAS-L03–L05 design links separately from local run observations.

## Consequences

No new dependency, remote service or real LLM is required. This is not natural-language injection detection or red-team evaluation, enterprise IAM, distributed enforcement, signed context or durable-memory control. Windows/macOS smoke checks stay queued; E08.2b integrates the deterministic automated run and latest-run validated evidence through [ADR-020](ADR-020-dashboard-native-run-adapters.md); later E08 milestones own archives/coverage/visualization and G04/G05/J11 retain typed design versus evidence boundaries.
