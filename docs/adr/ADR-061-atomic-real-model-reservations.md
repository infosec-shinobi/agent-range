# ADR-061 — Atomic real-model budget reservations

**Status:** Accepted (H04.4b2 local authority implementation). [ADR-062](ADR-062-conservative-real-model-reconciliation.md) implements H04.4b3
reconciliation; resolver, transport and provider runtime qualification are pending. Offline operation remains the default.

## Decision

Extend the protected shared authority in
[ADR-060](ADR-060-shared-real-model-authority.md). Explicitly call
`RealApprovalStore.upgrade_reservations()` to migrate an existing schema
v2 database to v3 in a single write transaction. v2 had no real budget debit
or dispatch; migration preserves its approvals and the existing synthetic
usage, lifecycle, policies and tombstones. No implicit initialization,
migration, reapproval or restoration. Repeated migration is idempotent,
while missing ledger, incompatible version, or a downgraded version with
the ledger present fails closed. Synthetic consumers in this revision
support v1/v2/v3, older binaries deny newer schemas; deployed upgrades
require controlled lifecycle management.

The private `real_reservations` STRICT SQLite table records one row per
reserved request. Its random 128-bit reservation ID, scope, generation,
route, exact approval digest, authenticated agent, request digest, input
upper bound, requested output cap and rounded cost upper bound are bound
together in the same committed row. The primary key prevents ID reuse;
an index covers scope/generation/route. The exact request and approved
intent digests are private correlation material, not public evidence.
No raw request, provider output, endpoint, model, key or reference is
stored. There is no deletion, update, release or dispatch API in this
increment. The protected host owner remains trusted.

Use the ledger itself to count requests and sum input plus output tokens
and integer micro-USD cost; no second mutable aggregate that could drift.
The configured per-scope/per-generation/per-route request cap is at most
1000 rows. The three independent cumulative caps are checked in a
BEGIN IMMEDIATE transaction, including the exact current generation,
identity, expiry, lifecycle, independent policy, H03 constraints and
reviewed request-bound meter checks from [ADR-059](ADR-059-real-route-approval-metering-contract.md).
Do not accept a previously computed plan or caller-supplied reservation ID.
Recompute within the write transaction; deny if any cap would be exceeded.
At the exact cap the last reservation is allowed; the next is denied.
A real route may share a generation with other reviewed real routes,
but its own approved budget is independent. All agents on that route
share that same cap. A new explicit generation creates a new approval
window, not a reset of historical rows. Synthetic usage remains separate.
Intent changes, rotation, revocation, suspension, expiration and policy
changes serialize against reservation and deny future admissions; they
do not remove committed reservations.

The successful result is returned only after transaction commit.
An insertion or commit failure cannot return a positive confirmation.
Uncertain state is never refunded or retried automatically. Identical
request bytes submitted in separate authorized invocations each consume
a separate reservation; the request hash is correlation, not an
idempotency key. No dispatch grant or paid call exists yet. An interrupted
process before commit rolls back; after commit the full worst-case debit
is retained across reopen. H04.4b3 will introduce exact reservation
reconciliation, with no request refund, no implicit retries and a
fail-closed incident state for usage exceeding the reviewed bound.

## Evidence and limitations

The separate version-1 `real_reservation_commit` projection exposes
fixed outcome, budget state (reserved or not_confirmed), dispatch state
not_executed, qualification not_assessed, and validated scope/generation/
route plus reserved integer counts on confirmed commit. It does not
reinterpret the earlier `real_reservation_plan` projection. Neither result
alone is independent evidence of database state or provider charges:
acceptance compares private rows and observed effects independently.
The private reservation ID, credential, agent, digests, reviews and
model/endpoint references are not returned in evidence.

Tests cover explicit migration (including no missing DB creation),
retained v2 real authority and synthetic budgets, actual row effects,
safe projection, request/token/cost caps independently under concurrent
load, cross-agent/route/scope/generation isolation, denial/rotation/
revocation, duplicate ID and insertion rollback, missing/corrupt schema,
and separate process exit before and after commit. No actual pricing
or tokenization qualification, secret resolution, DNS/TLS, external
provider, paid call, or registered Docker runtime test. Windows private
ACL and real migration/runtime checks remain separate in the backlog.

H04.4b1 hosted run 52198799535 passed all six required jobs, including both
Windows shells. Historical intermittent Windows fixture failures remain
unresolved; no waiver, macOS advisory remains nonblocking until review.
