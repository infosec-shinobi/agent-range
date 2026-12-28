# ADR-062 — Conservative real-model usage reconciliation

**Status:** Accepted (H04.4b3 local implementation). H04.4b implementation
complete; [ADR-063](ADR-063-scoped-real-model-credentials.md) implements local scoped resolver. Secure transport, runtime qualification and independent live usage evidence remain pending.

## Decision

Maintain the immutable committed reservations from
[ADR-061](ADR-061-atomic-real-model-reservations.md) and add a separate
one-row-per-reservation settlement ledger in the same private SQLite
authority. Explicit `RealApprovalStore.upgrade_reconciliation()` migrates
v3 -> v4 transactionally. It preserves every reservation and existing
identity/policy/approval/synthetic budget. Rows without a settlement
remain fully charged. No implicit migration, create, or reset. New
synthetic consumers support v1/v2/v3/v4; older consumers fail closed on
newer schemas. Missing ledger, inconsistent version or downgrade with
ledger present denies. Controlled registered-runtime migration and
Windows private ACLs remain unqualified.

Reconciliation is a host-only call, not an agent/admin endpoint and not
a dispatch grant. The caller supplies the exact private committed
reservation and approved review intent. Verify every persisted field
against the supplied reservation, including generation, approval binding,
agent, request digest and original bounds, in the same write transaction
as settlement; verify corresponding historical approval and real marker.
A retired/revoked generation may settle already committed reservations;
this does not reopen its authority. No inference from a caller-supplied
ID, output text, or generic token claim. The caller cannot submit an
arbitrary plan as a reservation.

A typed `TrustedUsage` from a future reviewed server-side adapter must
bind the exact reservation ID, approval/request digests and both
meter/pricing review digests, plus validated billed input/output tokens
and a conservative reported monetary bound in integer micro-USD.
Strict local type and binding validation is necessary but **not**
provider authenticity or actual billing qualification. H04.4d must
establish actual trustworthy usage semantics and correlate the response
to the one attempt; unsupported/missing/ambiguous data is uncertainty.
Input must be positive integer, output nonnegative integer, charge
nonnegative integer. Recalculate the reviewed tariff using the exact
review and independently rounded categories; take the larger of that
value and the trusted reported cost bound. Never use a reported lower
cost to undercut the reviewed tariff.

State transitions:

- No receipt or uncertain outcome: retain the entire original debit.
  A later exact validated receipt may settle that hold; the request
  always remains charged.
- Verified receipt within all original bounds: settle to validated
  input, output and conservative cost, releasing only unused token and
  cost capacity. The unchanged original reservation stores the
  authorization and upper bounds; the separate settlement determines
  the effective aggregate charge. Identical exact receipts are
  idempotent; uncertainty after confirmed settlement does not undo it.
- Any verified usage exceeding any original bound, or a conflicting
  exact receipt after settlement: permanently record an incident and
  retain the componentwise maximum of the original reservation,
  previous charge and observed charge. No second refund or implicit
  retry. Very large nonnegative integer observations are capped for
  storage (1 billion tokens per category, 3 quadrillion micro-USD),
  recorded as incidents, not as normal settlement. These are technical
  bounds, not approved quotas or a claim of exact oversized cost.
  The bounds allow aggregate arithmetic within SQLite's integer range.
- An incident freezes all future **real-model reservations for that
  scope**, even after generation rotation. Other scopes and explicitly
  separate synthetic inference are not affected. No automatic clear,
  risk acceptance or administrative incident recovery API is introduced;
  a future reviewed recovery workflow is needed. In-flight committed
  work is not recalled. An incident cannot be cleared by a later receipt,
  and larger exact observed charges may be retained.

Aggregate consumption is computed under the same serialized transaction:
count one request per immutable ledger row, use the original bounds
when no settlement is present, otherwise the settlement's charges.
No separate mutable counter. An incident never permits new real
reservations for its scope. Reservation and reconciliation serialize
with one another. No delete or release of a request, no retries.
Commit outcome is confirmed only after successful SQLite commit;
write errors return fixed sanitized unavailable outcomes, with no
assumed refund. Process exit before commit rolls back; after commit,
reopen sees the exact settlement. Privileged host-owner rollback or
database substitution remains outside the trusted local boundary.

## Evidence and validation

Version-1 `real_usage_reconciliation` projection is distinct from
reservation-plan and reservation-commit events. It returns fixed
outcome/budget state, dispatch and qualification not_assessed, and
validated scope/generation/route and charged request/token/cost counts
for confirmed results. No private receipt, ID, agent, review digest,
model, endpoint, credential ref, key or prompt. This is a local authority
result, not independent evidence of provider usage, billing or dispatch.
Inspect protected ledger rows independently in acceptance fixtures.

Local fixtures exercise exact migration/persistence, uncertainty and
late evidence, independent aggregate token and cost capacity release,
permanent request debit, integer tariff floor, malformed/foreign
bindings, historical reconciliation, over-bound/oversized and conflicting
reports, persistent scope hold across rotation, other-scope isolation,
concurrent conflicting receipts, rollback, schema downgrade and process
exit before/after commit. No actual provider, key, native usage,
metering, pricing, egress, registered deployment or runtime qualification.
H04.4c1 scoped secret resolution is implemented in ADR-063; c2 next fixed destination/TLS controls.
H04.4d integrates reviewed protocol-specific adapter and meter/usage
validation; H04.4e independently qualifies controlled/live behavior.

H04.4b2 hosted 52210916642 passed all six required jobs including both
Windows shells. Historical intermittent Windows MCP/context/approval/
retirement failures remain open, without root-cause or waiver; macOS
advisory remains nonblocking until review.

## Joined controlled execution (H04.4d2b1)

[ADR-067](ADR-067-joined-controlled-real-execution.md) adds an ephemeral
joined attempt claim to guard v7 execution settlement. Standalone settlement
cannot reduce or settle a joined reservation; a lost claim retains its debit.
