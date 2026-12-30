# ADR-086 — Controlled cross-real outage and explicit fresh recovery

- Status: Controlled implementation; actual runtime qualification pending
- Date: 2026-12-29
- Extends ADR-078–082, ADR-084 and ADR-085.

## Decision

Use the existing shared v12 authority and independent fixed loopback TLS
peer harness. In two swapped commercial Cohere/general DIY trials, reserve
the other profile in a different authorized scope before the affected
scope begins. Exercise three distinct generations of the affected profile:
actual local connection refusal (bound, non-listening socket), trusted
CA/SAN TLS with wrong reviewed leaf pin, and explicit fresh recovery.
No actual vendor, new provider, schema, runtime or default changes.

Each generation uses separate approval, active workload, exact registered
owner review and sealed key. Deny reservation before registration and
before key provisioning. Independently inspect full private SQLite snapshots
for no drift on denied operations. Both failures consume exactly one
immutable reservation, one credential/peer/dispatch claim, and full
conservative charge, with no application bytes. Refusal has one observed
connection attempt and no accepted connection; wrong leaf has one
observed connection attempt and one accepted TLS peer, but no application
bytes. No implicit retry or fallback is permitted.

Restore listener availability after refusal and reopen reservation/executor
authority. Replaying the original call remains denied without a connection
or debit; no second consumer is started. After each rotation, old bearer,
old committed reservation, and mixed current destination cannot execute
or obtain a new reservation. A fresh generation with its own exact
review/key and debit succeeds, with one independently verified application
request and exact settlement. Reject a comparison spanning generation or
peer counter epoch; compare only before/after on the same generation and
peer. Preserve old full charges and claim/reconciliation rows. The neighbor
has no observed fallback effect and can complete its own authorized
one-shot request while the affected profile is unavailable.

The tests observe native-shaped controlled fixture requests, socket
connection attempts at the exercised Python boundary, accepted peer
connections, exact application bytes via the peer oracle, and read-only
SQLite counts. Commercial peer substitution and DIY tokenizer doubles
are not actual vendor, billing, native runtime, Windows ACL, Docker or
host-wide egress qualification. No raw private history is exported. POSIX/
OpenSSL-only positive fixtures explicitly skip where unavailable.
Actual operator-approved qualification remains in the backlog.

## Validation

- Two focused tests passed locally on Linux Python 3.13.5.
- Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on e096283: 1162/1171 regressions (354 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Backend completed in 331.225s. Three repeat runs (six additional focused executions) passed. Existing Vite chunk-size and Starlette TestClient warnings remain.
- Exact H04.5d1 hosted run 52677244663 passed all six required jobs;
  both Windows shells passed previously intermittent cases. Preserve
  root-cause follow-ups and nonblocking macOS advisory policy.
  Exact H04.5d2 hosted run 52679813347 at 92a62b7 passed all six required jobs. Both Windows tools 354 run/66 skips and backend 732 run/116 skips, zero errors/failures; earlier containment/context/MCP/approval/retirement cases passed. Historical intermittent root cause remains open.

H04.5d controlled implementation complete (2/2); H04.5 4/6.
Next H04.5e credential protection, revocation and evidence sanitization.
