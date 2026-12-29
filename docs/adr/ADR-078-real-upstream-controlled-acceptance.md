# ADR-078: Independent registered real-upstream controlled acceptance

- Status: Implemented (controlled fixture; actual qualification pending)
- Date: 2026-12-29
- Work package: H04.4e2
- Extends [ADR-073](ADR-073-joined-commercial-canary-execution.md) and
  [ADR-077](ADR-077-general-diy-joined-execution.md).

## Decision

Close the H04.4 implementation track with one explicit host-only independent
acceptance tool and [operator acceptance procedure](../architecture/h04-real-upstream-operator-acceptance.md).
Do not add a new provider, dependency, schema, dashboard path, gateway
integration, arbitrary endpoint, live switch, or credential-input interface.
H04.5 owns cross-provider validation; H05 owns configuration and management.

- Use a disposable owner-only POSIX directory, actual v1–v12 authority
  migrations, a shared SQLite authority, distinct scopes and generations,
  actual registered owner reviews, destination records, sealed slots,
  active workload credentials and explicit route policy. No existing
  deployment registry, real account, customer data, or live credential.
- Use independently written native request/response fixtures and actual
  loopback TLS, with byte-exact path, host, authorization and canonical body
  checks. The commercial test substitutes the precise validated public
  numeric peer/port with a local TLS peer only at the test boundary; SAN,
  trust and leaf checks still execute. DIY uses an actual literal loopback
  socket, but pinned tokenizer artifacts and native runtime are controlled
  doubles. The Python connection and DNS guard is a fixture tripwire,
  not an operating-system egress control.
- Independently query the actual ledger using read-only SQLite connections
  and inspect protected slot metadata. Each profile runs authorized,
  wrong-leaf, outage, fresh recovery, revoked before send, revoked after send,
  missing-key and usage-incident scenarios, with pre-review/key, foreign
  scope, policy, standalone effect, additional debit and replay denials.
  Observe application bytes independently from connections and claims.
  Preserve historical debits/settlements across generation rotation and
  opposite-profile activity; scope-wide usage incident denies a new review.
- Report normalized status/counts and integer budget/charge quantities only,
  never raw bodies, response text, addresses, keys, review IDs, paths or
  exceptions. Exclusive optional JSON report, nonzero exit on failure or
  unavailable platform, always `qualification: not_assessed`. All actual
  live checks remain explicitly not assessed. No credentials supplied by the
  operator or external service are used. Temporary state is discarded.

## Validation and consequences

Six targeted regression tests passed on Linux Python 3.13.5, including an
independent wrong-request oracle that fails the commercial trial without
preventing the separate DIY trial. Both positive controlled profiles verify
16 total reviews, reservations, credential/peer/dispatch claims and
settlements, and 14 protected slots after two deliberate removals. Full clean Linux x86-64 Python 3.13.5 candidate b77a86a: 1132/1141 regressions (324 tools, 732 backend, 85 frontend; nine skips, zero failures), all eight non-Docker workspace gates and packaged ASGI smoke passed. Three additional independent CLI trials passed. Local Python 3.14 unavailable; hosted gate retained. Existing Vite large-chunk and Starlette TestClient warnings remain.

No Docker/vendor, actual native runtime, paid account/pricing, production
credential ACL or real private-network/egress qualification. In particular,
POSIX fixture metadata is not proof of Windows ACL protection. Keep all
actual acceptance in the validation backlog; do not enable a live route from
this result.
