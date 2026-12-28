# ADR-060 — Shared durable real-model approval authority

**Status:** Accepted (H04.4b1 local implementation only). [ADR-061](ADR-061-atomic-real-model-reservations.md) implements H04.4b2 atomic
reservation; [ADR-062](ADR-062-conservative-real-model-reconciliation.md) implements b3 reconciliation. No real provider, network,
credential resolution, metering implementation or dispatch is enabled.

## Decision

Extend the protected SQLite authority of
[ADR-043](ADR-043-model-workload-admission-authority.md), used by both
LiteLLM and Bifrost synthetic admissions, rather than introducing a second
real-only database or independent activation namespace. The trusted host
must use the same authority directory for a scope across these pathways.
Separate arbitrary databases and privileged host-owner rollback remain
outside the boundary; this increment is not a distributed authority or
a registered real-provider deployment.

`RealApprovalStore(directory).upgrade()` explicitly upgrades an existing
private `model-approvals.sqlite` from schema 1 to 2 in one BEGIN IMMEDIATE
transaction. It validates required legacy table columns and adds
`real_approvals(scope, generation, binding)` with a composite primary key,
then updates the schema version. No implicit migration, missing DB creation,
approval, budget reset, or credential issuance. The operation is idempotent
on v2 and rolls back on SQLite failure. Version 1 with a real marker table,
unknown version, or version 2 without the marker table fails closed.
Existing synthetic consumers in this revision support both versions;
older binaries deny a v2 database. Do not migrate an actively deployed
older version without a controlled lifecycle update. No profile CLI or
registered runtime migration is enabled here. Windows ACL qualification
remains pending.

The existing approvals table and unique active scope index are the single
activation namespace. Real and synthetic commits reuse the same CAS
activation helper, retain all historical rows and require a fresh generation
even after revocation. The real marker records only the domain-separated
exact reviewed intent binding of [ADR-059](ADR-059-real-route-approval-metering-contract.md);
ownership requires both the marker and the exact single active approval.
Synthetic ownership rejects real markers and continues to accept only its
provider-specific synthetic configuration. Rotating across kinds requires
the explicitly supplied exact previous active generation. The same
transaction adds the marker or rolls back the whole activation.
Real approvals never initialize or mutate synthetic usage.

Reuse the scoped credential digest/expiry, independent lifecycle and route
policy tables and transaction helpers. A new real identity begins in draft,
has a one-time opaque credential and bounded TTL, and requires explicit
activation and policy grant. The credential cannot be reissued in a
generation; scope/agent/generation/route and review are revalidated. No
gateway/upstream key is a workload credential. No raw secret, prompt,
endpoint, model, metering/pricing review content or opaque credential
reference is persisted.

Host-only `_plan` parses bounded request bytes and strict bearer syntax,
then within the same transaction verifies exact active review binding,
authenticated identity, expiry, lifecycle, independent route policy and
the reviewed meter proof through ADR-059's planner. It returns the original
plan-only result, not a budget debit, permit, or transferable grant. No
external agent/admin API, CLI, gateway integration or secret lookup is
added. No network; no default or synthetic fallback. The shared helpers
preserve existing synthetic admission/reservation behavior.

## Next steps and acceptance

H04.4b2 must transactionally revalidate the exact raw request, binding,
authenticated identity, policy and meter while creating an independent
durable real request/token/cost record in this same authority. Do not
consume or trust a previously observed plan as a dispatch grant. H04.4b3
must reconcile only validated exact reservation evidence; uncertainty,
cancellation or crash retain conservative bounds and request counters;
over-bound usage is a fail-closed incident. No dispatch before both are
implemented and independently tested with later resolver/protocol controls.

Local tests verify explicit migration, preserved synthetic identity,
policy and exhausted budget, cross-kind rotation and tombstones, concurrent
CAS, marker-write rollback, exact active review, scope isolation, credential
expiry/lifecycle and independent policy, reopen, malformed marker/version,
and no private material or network effect. Actual Windows ACLs, Docker,
credential resolution, provider qualification and real egress remain
unverified. H04.4a exact hosted 52186231632 had five of six required jobs
pass; PS7 context fixture connection abort (WinError 10053) remains open
along with prior intermittent fixtures. macOS advisory remains nonblocking.
