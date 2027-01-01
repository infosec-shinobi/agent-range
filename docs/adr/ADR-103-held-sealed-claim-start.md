# ADR-103 — Held sealed claim start and registry write transition

- Status: Implemented (H05c2b1b, controlled private join only)
- Date: 2026-12-31
- Extends ADR-088, ADR-094, ADR-101 and ADR-102.

## Decision

Join the existing H05c2a one-shot durable uncertain claim to the shared H04
first-start primitive, without adding an operator execution command. The
private context creates a zero-argument in-process start closure only after
the claim has committed. The closure is usable once and only while the
preview context is active; even a failed attempt consumes it. It accepts no
caller-selected provider, generation, scope, daemon, lease, witness or
callback. It is not a transferable credential, public API or authorization
boundary against arbitrary trusted-owner Python.

Split the existing H04 profile verification into a held-transaction check
and the existing self-acquiring wrapper. The H05 preview holds the actual
registry flock and SQLite read snapshot, desired read transaction, and
approval BEGIN IMMEDIATE transaction. The shared revalidator uses those
same connections and never reopens the approval writer. Recheck exact
private registry/lock/DB identity, unchanged desired history and store
identity, canonical enrollment bytes and authority root/DB identity,
current approval, provider role/mount constraints and generation-bound
seal digest. Recheck the committed journal history, active uncertain claim,
journal identity and original witness. The exact registration must match
the preview, allowing only the shared primitive's own reserved lease.
Require a still-fresh original monotonic preview at every pre-effect
checkpoint; empty inventory and network overlap are checked independently
by the shared H04 path. Long preflight/config may consume the window and
deny; no refresh of the confirmed witness, automatic replay or retry.

Only the consumed private closure may transition its exact enrolled
registry connection from query-only open read snapshot to writable context.
First revalidate under the read snapshot, then end only that SQLite
transaction, disable query_only, explicitly set synchronous FULL and
revalidate the exact original row and claim on the fresh registry view
while retaining the same flock, desired and approval transactions. The
shared H04 start uses the held revalidator instead of the legacy
self-acquiring profile check before preflight, lease reservation, manifest
creation and Compose up after config/fresh inventory. The lease CAS remains
in the H04 registry, the manifest remains pinned, and existing post-effect
inventory and reserved row verification remain independent. Restore query_only
on exiting the private start, without clearing a committed lease.

All exits after claim preserve effect_claimed_uncertain, even on a normal
controlled start result; no applied revision, terminal history, readiness
qualification or control effectiveness is inferred. No public execute
command, dashboard action, new schema, restart, rollback, reconciliation
or real-provider execution. H05c2b2 will define the explicit trusted owner
managed apply boundary and its sanitized result/denial contract; H05c2c
independently reconciles retained uncertainty and applied history. Direct
H04 start retains legacy consistency-only checks and independent behavior.

## Controlled acceptance and limits

Actual private SQLite/filesystem with controlled FakeEngine covers both
synthetic gateways, durable claim and lease before Compose, live flock
and approval writer/desired reader contention, no approval reacquisition,
unchanged authority and desired DB bytes, query-only restoration, replay
and out-of-context denial, copied desired DB, row drift after snapshot
release, canonical marker and witness substitution, paired bundle-key
drift before lease and after Compose config, stale preflight before/after
lease, and an uncertain Compose up failure. No test launches Docker,
makes a model call or spends a real budget.

Holding an approval writer across Compose may delay runtime approval
admission until the operator context closes; actual startup/readiness
behavior needs native Docker evidence and is not inferred from fake
inventory. Sampled filesystem identity/role-byte checks do not make
filesystem, SQLite and independent Docker changes atomic; coherent
trusted-owner rewrites, transient replacement and backup restoration
remain outside the guarantee. Native Docker/Desktop, filesystem/power-loss
and Windows ACL qualification remain open, mutation remains non-root
POSIX only. Default no-model operation remains unchanged.

H05c2b2 [ADR-104](ADR-104-explicit-owner-managed-first-apply.md) exposes the held start only through the exact trusted owner apply command. The sanitized result is an attempt, never applied state; H05c2c owns reconciliation.
