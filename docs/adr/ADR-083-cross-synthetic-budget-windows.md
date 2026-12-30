# ADR-083 — Controlled cross-synthetic budget windows

- Status: Controlled implementation; actual runtime qualification pending
- Date: 2026-12-29
- Extends ADR-041, ADR-079 and ADR-080.

## Decision

Split H04.5c into c1 synthetic byte-unit windows and c2 real native
token/cost windows and settlement. This avoids treating equivalent controls
as equivalent metering systems. Use the existing offline runner and actual
local HTTP ingress/loopback gateway stand-ins; do not change production
runtime, configuration defaults or schemas.

Each gateway direction admits four concurrent calls per scope to two
different scopes sharing one protected SQLite authority. One scope has two
requests and 360 bytes available; the other has eight requests and 120
bytes available. A ten-codepoint multibyte prompt is 20 UTF-8 bytes;
maximum output is 40 (60 total reserved). The fixed response is shorter
than the 40-byte upper bound. Exactly two successful operations per scope
consume 120 units, with two budget denials and no refund. Read-only SQLite
usage and the fixture gateway and independent upstream dispatch counters
must independently agree. Swap providers to demonstrate both distinct
constraints against each gateway. A deliberately held SQLite writer lock
must deny without debit or network work. Reopened ingress and authority
instances use the same owned generation and the same surviving peer
counters; a subsequent minimum-size request denies without new effects.

Apply the same request and byte bounds to the offline fixture across four
runner instances sharing each explicitly provisioned ledger. Observe
independent dispatch counts and durable usage. Reopen and reject attempted
reprovisioning. Tripwire socket/DNS creation. These are byte units, not
native token counts or actual costs. The fixture counters cover local
application effects, not OS-wide traffic; restart here means reopen the
same owned ledger, not process/power-loss qualification or tamper recovery.

## Validation

- Three focused tests pass on Linux Python 3.13.5.
- Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on e7157a0: 1155/1164 regressions (347 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Three repeat runs (nine additional focused executions) passed. Existing Vite chunk-size and Starlette TestClient warnings remain.
- Prior exact hosted run 52661756461: both Linux versions, isolated API
  and audit passed; PS5.1 multi-lab history setup and PS7 context HTTP
  abort failed. Preserve required gates and Windows investigation.
  macOS advisory remains unscheduled. Exact H04.5c1 hosted run 52667156839 at 5150ac7 passed all six required jobs, including both Windows shells. Both Windows logs show 347 tools (61 skips), 732 backend (116 skips); previously intermittent MCP/context/approval/retirement and multi-lab history fixtures passed. Reproduction and root cause remain open.

H04.5c1 is controlled implementation only. Real provider/account and
native metering, Docker gateways, private-host egress and Windows actual
platform qualification remain open. H04.5c2 will independently exercise
real one-shot budget/claim concurrency, native token/cost and settlement.
