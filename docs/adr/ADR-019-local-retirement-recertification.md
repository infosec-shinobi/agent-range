# ADR-019 — Permanent retirement, owned-resource disposition and successor review

**Status:** Implemented native fixture; desktop validation pending (E07).

## Context

E06 demonstrates reversible suspension, explicit grant revocation and
controlled recovery at local enforcement points. E07 needs to distinguish
irreversible retirement from suspension, account for residual grants and
owned resource/job records, and prevent stale authority from crossing into a
reviewed successor. D06's full SPIRE/OpenBao lifecycle is not implemented.

## Decision

Keep E06 unchanged. Add a separate native HTTP fixture with a registry and
opaque grant authority, a gateway, protected record service, explicit job
trigger service and source-authenticated audit receiver. Reuse existing
loopback/Host/Origin/body/trace safeguards and isolated report contracts.

The original generation is active initially and the successor pending; a
retirement transition writes a retained original tombstone. No reactivation
transition exists. Distinct per-generation enrollment capabilities cannot
obtain grants unless their own generation is active. Original primary and
deferred grants are independently issued and enumerated with non-secret labels.
Credential validity and registry decision are separate, so valid retired grants
produce 403; revoked grants produce 401. Successor enrollment cannot restore
or transfer an original grant. Fixed record scope is independently checked by
both authority/gateway and protected resource handler.

Registry inventory joins stable generation IDs from separate source objects
within one process: registry, grant, resource ownership and job records.
Retirement makes still-valid original grants explicit residuals and an
unarchived record/uncancelled job orphaned by owner state. Missing active
owner binding denies new access. The operator may explicitly revoke each
grant while partial reconciliation retains unresolved entries; mere expiry
does not satisfy explicit revocation. A distinct custodian archives the old
record and takes accountable synthetic ownership without deletion, and cancels
the old job while retaining its historical record. The job service uses an
independent live check before dispatch with its fixed deferred grant, and
cancelled triggers do not dispatch even after successor activation.

A reviewer may approve only an exact successor proposal (generation, owner,
purpose, record) after tombstoning, archive, cancellation and revocation of
all original grants. The approval records the registry revision. A distinct
operator must activate that exact proposal and revision, consuming approval.
No reuse, implicit reactivation or inherited original job or record access. Retain the exact consumed proposal
and review revision in activation history.
The separately seeded successor record is inaccessible until activation.
This is explicit synthetic change review and fresh enrollment, not periodic
recertification (LIFE-02), a human review process or deployment attestation.

Audit events are actual bounded HTTP deliveries with source-key authentication
and trace IDs. Compare actual response, operator inventory, source snapshots,
resource reads, job dispatches and received events with a fixed expected
sequence independent of the implementation. Source timestamps are local
monotonic observations, not a distributed SLA. Auth rejection without a
trusted source event is explicitly expected; missing required events fail
the lab independently of enforcement. Store paired v1 evidence and an exact
manifest-bound sidecar scoped to Lab 10. Preserve earlier evidence and
framework packs.

## Consequences and alternatives

This narrowly shows permanent identity retirement and a new reviewed
incarnation as different from reversible suspension/recovery. It also shows
why changing registry state alone is not enough to account for deferred work
and residual grants. A real platform needs authoritative inventories,
durable tombstones, real identity and permission revocation, scheduler
cancellation/lease handling, accountable disposition and independent review.
This fixture uses pre-seeded records and explicit trigger requests, not actual
external jobs, resources, runtime/network isolation or distributed
transactions. In-flight operations and concurrent races are outside scope.

Considered adding retirement to Lab 09 or waiting for D06. A separate fixture
keeps existing contracts/historical evidence stable, demonstrates generation
boundaries without pretending integrated production identity functionality,
and leaves D06 open. E08 owns multi-lab dashboard execution/history and J09
typed diagrams; G03/G09 review and G04–G06 evidence projection remain separate.
ATLAS-L08 scenario links remain pinned design relevance only.

E08.2e follow-up: the dashboard-owned native subprocess preserves the shared
fixture and exact non-guided report contract, with bounded lifecycle and
assertion events. Latest-run evidence is projected only after native pair
validation; raw inventory, review and audit details remain in the local sidecar.
Generalized history/retention, coverage and specialized typed views remain
E08.3–E08.6 and J09. See [ADR-020](ADR-020-dashboard-native-run-adapters.md).
