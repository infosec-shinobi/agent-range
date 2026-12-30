# ADR-085 — Controlled cross-gateway outage and recovery

- Status: Controlled implementation; actual runtime qualification pending
- Date: 2026-12-29
- Extends ADR-079, ADR-080 and ADR-083.

## Decision

Split H04.5d into d1 gateway HTTP/transport failures with same-generation
recovery and d2 real one-shot execution with explicit fresh review recovery.
Reuse the existing actual loopback LiteLLM and Bifrost HTTP stand-ins and
shared protected SQLite authority, with no production runtime/schema/default
changes. Two independent scopes each have six requests and separate
counters. Swap affected and healthy providers across both trials.

For each affected gateway, observe ordinary authorization, gateway service
error (LiteLLM 500/Bifrost 503), redirect, absolute response deadline, and
malformed upstream usage after successful work. In each failure exactly
one gateway HTTP invocation and one 15-byte-unit reservation occurs. The
first three failures have zero upstream dispatch; invalid usage has one
actual successful upstream dispatch yet the response is withheld. Do not
equate a denied response with zero work. Compare actual service-error and
recovery deltas with the existing common comparison contract; do not
mislabel the other failures as zero-work outages.

Read-only SQLite observations bind the precise scope, route and generation;
all unrelated approvals, identities, policies and usage remain unchanged.
The healthy neighbor executes between failures and after explicit recovery;
no additional invocation or dispatch occurs in the other scope. Restore
the affected gateway's normal mode, reopen the store and ingress for the
same generation, and retain the surviving independent fixture counters.
One final successful operation consumes the remaining budget; further
requests deny before gateway invocation. Final usage is six requests and
90 byte units in each scope, with six gateway invocations and three upstream
dispatches in the affected scope versus six and six in the healthy scope.

These are controlled application-level gateway HTTP attempt counts,
not all socket connection attempts, OS-wide egress, actual gateway process
restart, vendor health, native billing or production Docker qualification.
No offline transport outage is inferred. Real fixture TLS rejection and
connection-level refusal/recovery belong to d2. No extra external service,
credential, retry, fallback or provider is enabled. Actual qualification
remains in the operator backlog.

## Validation

- Two focused tests passed on Linux Python 3.13.5.
- Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on 0b4f300: 1160/1169 regressions (352 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Three repeat runs (six additional focused executions) passed. Existing Vite chunk-size and Starlette TestClient warnings remain.
- Exact previous H04.5c2 hosted run 52673861605: five required jobs passed;
  PS5.1 tools containment HTTP WinError 10053 (one error); backend passed.
  Retain required gates and historical Windows investigation, keep macOS
  advisory unscheduled. Exact H04.5d1 hosted run 52677244663 at e096283 passed all six required jobs. Both Windows tools 352 run/64 skips and backend 732 run/116 skips, zero failures/errors; prior containment/context/MCP/approval/retirement fixtures passed. Historical intermittent investigation remains open.

H04.5d1 controlled implementation complete; H04.5d 1/2 and H04.5 3/6.
Next H04.5d2 real-upstream refusal and explicit fresh recovery.
