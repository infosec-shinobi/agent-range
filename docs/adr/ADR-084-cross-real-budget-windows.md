# ADR-084 — Controlled cross-real budget, claim and settlement windows

- Status: Controlled implementation; actual runtime qualification pending
- Date: 2026-12-29
- Extends ADR-061, ADR-062, ADR-073, ADR-076–078 and ADR-083.

## Decision

Exercise the actual shared v12 authority with existing commercial Cohere
and general DIY vLLM controlled owner reviews, protected POSIX key slots,
fixed local TLS fixture and native tokenizer double. No runtime, schema or
configuration default changes. Compare enforcement, not raw meter units.

Two scopes simultaneously race four admissions per profile; exactly one
immutable reservation and review link per scope may commit. Commercial
reserves full 128000 context tokens plus 512 requested output and 5960
integer microUSD under the synthetic reviewed tariff. A 5959-microUSD
owner ceiling is rejected before registration; an exact 5960 ceiling is
approved. DIY reserves 2048 context plus 7 output at zero API fee, not
the fixture's three prompt tokens. Both profiles use one-shot reviews;
this does not assert arbitrary multi-call native provider quotas or zero
infrastructure costs. Existing generic real reservation tests separately
exercise aggregate request/token/cost window bounds.

Reopen the reservation authority and executor before dispatch; repeated
admissions must not issue another debit. Two concurrent callers then
attempt the same committed reservation. Hold the independently validated
TLS application response until the duplicate claimant has denied. Observe
one actual connection/application request, one credential/peer/dispatch
claim, full pending debit and no settlement while the winning call is
in flight. Release response and observe exact durable settlement or
conservative overage incident, withholding text for the incident.
Swap which profile reports overage; the other scope must still settle.
Reopen, deny replay/new debit, and rotate the incident scope to the other
profile. Fresh review/debit must remain denied; all historical observations
must be retained. Independently race both profiles with a missing sealed
key and require a single consumed claim, zero connection/application
effects, full retained conservative charge and durable denial after reopen.

Read-only SQLite snapshots and one-shot peer counters are independent of
executor success reporting. Private row content is never portable evidence.
Peer substitution is limited to controlled fixtures and socket/DNS guards;
not host-wide network isolation, native production billing, native tokenizer
qualification, Docker acceptance, actual account approval, or Windows ACL
qualification. POSIX/OpenSSL-only positive tests explicitly skip elsewhere.

## Validation

- Three focused tests passed locally on Python 3.13.5.
- Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on 5150ac7: 1158/1167 regressions (350 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Three repeat runs (nine additional focused executions) passed. Existing Vite chunk-size and Starlette TestClient warnings remain.
- Exact H04.5c1 hosted run 52667156839 passed all six required jobs;
  Windows historical transient investigations remain open. macOS advisory
  unscheduled. Exact H04.5c2 hosted run 52673861605 at 0b4f300 passed five required jobs (Linux 3.13/3.14, PS7, isolated API and audit). PS5.1 tools 350 run/64 skips, one containment lifecycle fixture HTTP abort WinError 10053 at line 68; backend 732 run/116 skips passed. No gate waiver or assumed common root cause.

H04.5c is complete as controlled implementation (2/2). H04.5 3/6.
Next H04.5d independently compares outage/recovery and transport rejection.
Live operator-approved qualification remains outstanding.
