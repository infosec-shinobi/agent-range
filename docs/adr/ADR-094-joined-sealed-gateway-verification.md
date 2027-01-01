# ADR-094 — Canonical joined sealed gateway verification

- Status: Implemented (H05a3c; controlled host-only verification and rotation)
- Date: 2026-12-30
- Extends ADR-088, ADR-092 and ADR-093.

## Decision

Complete H05a by integrating the versioned generation-bound seal into the
existing canonical local registry/desired/authority join. Preserve the fixed
H04 registry, desired-store identity, exclusive enrollment record and single
H04 approval database. No automatic enrollment/repair, provider switch, Docker,
model request, approval change, runtime inventory or lifecycle operation.

Acquire the existing registry lock, desired read transaction, then H04
`BEGIN IMMEDIATE` approval transaction. Within that last transaction check the
private profile root/scope marker, exact DB authority binding, read the precise
registered generation's role bytes once (canonical provider layout and
credentials plus versioned seal), verify the current approved configuration
and synthetic adapter, then check mount layout and canonical management record
identity. Keep all three locks/transactions until the joined result is
constructed. The legacy H04 profile helper shares the transaction-bound
layout/current approval checks but deliberately retains consistency-only
semantics. No H04 or H05 storage schema changes; only the closed local join
projection advances to schema version 2.

An absent seal table/row can only yield an unsealed observation. A present
invalid, incomplete, foreign, wrong-version or mismatched seal denies even
inspection, rather than falling back to legacy. The explicit `verify` action
requires an exact bounded expected desired revision and valid current seal,
with an existing canonical enrollment. Missing seal denies strict verification,
including deleted seal records. Disabled selection, provider mismatch, stale
registered generation, revoked approval, copied root/DB and mismatched
authority all deny. A revision is not a generation; this operation resolves
the current generation from trusted registry metadata, never from caller
input. The revision precondition is not a deployment CAS or reusable permit.

The local closed summary reports `bundle_integrity=verified` or `unsealed`,
`managed_apply=blocked_lifecycle` or `blocked_unsealed`, lease reservation,
gateway, desired revision and runtime qualification not_assessed. No private
path, scope ID, generation, role material, seal commitment, daemon, lease ID or
authorization/budget history leaves this output. Verified is a point-in-time
host-side integrity/current approval observation only; it does not mean
running, ready, authorized to apply or actually qualified. Existing enrolled
legacy roots can be inspected but cannot strictly verify a legacy bundle.
No implicit adoption. Keep prior H04 operator commands independent.

## Controlled acceptance and limitations

Test both sealed providers with privately sampled unchanged DB and files,
no socket/process calls, strict expected revision/CLI result, paired replacement
of either key role, same-generation foreign bundle, missing/invalid seal and
legacy denial. Exercise both directions of cross-provider rotation using the
same protected authority and canonical record, explicit fresh staging, owner
approval CAS, desired edit, registered-generation reconciliation with existing
H04 FakeEngine start/stop, old and current workload authorization denial after
rotation/revocation, nonzero retained admission debits in both generations,
retained identity/policy/seal rows and unchanged canonical record. Controlled
admission is not a live gateway dispatch. Observe actual SQLite/fcntl lock
contention at the canonical record read; no retries, bypass or deletion.

No guarantee against coherent trusted-owner/root changes, backup restoration
or role-file replacement after verification returns. Future H05c must bind
operations to exact desired revision and provider/generation, current
approval/seal and ownership under appropriately held locks, independently
inspect daemon and resource identity, and handle interrupted effects without
deleting retained state. Do not rely on a prior inspect/verify success for
effects. Actual POSIX filesystem power-loss, Windows ACL, Docker/Desktop and
vendor runtime/credential/network isolation remain pending. H05a implementation
complete; H05b1 independent deployment/inventory projection next.

## Validation

Six new focused joined verification tests; 67 combined profile, seal,
management and H04 deployment regressions passed on Linux Python 3.13.5.
Full workspace and hosted CI recorded in session log and validation backlog.


H05b1 [ADR-095](ADR-095-independent-gateway-deployment-inventory.md) adds a
separate read-only registered-resource capture independent of desired state and
approval; it is not a canonical verification result. H05b2 must compare current
private provenance before joining; no lifecycle authorization.

H05b2 now composes this boundary in [ADR-096](ADR-096-joined-model-management-state.md); the joined report is not a lifecycle permit.

H05c1a [ADR-097](ADR-097-owner-lifecycle-preview.md) separately revalidates
this strict profile/approval boundary and current immutable review inputs
alongside the trusted daemon inventory before presenting a non-authorizing
preview. Durable confirmation and effect-boundary revalidation remain open.

H05c2b1b [ADR-103](ADR-103-held-sealed-claim-start.md) reuses the held profile/approval transaction for exact pre-effect verification inside a one-shot uncertain claim. No public apply or applied state is introduced.
