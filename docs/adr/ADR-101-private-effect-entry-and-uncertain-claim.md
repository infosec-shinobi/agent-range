# ADR-101 — Private effect-entry and retained uncertain claim

- Status: Implemented (H05c2a, controlled internal coordinator only)
- Date: 2026-12-31
- Extends ADR-009, ADR-088, ADR-097, ADR-099 and ADR-100.

## Decision

H05c2a establishes a private effect-entry context, not an execution command.
The trusted owner supplies the scope, opaque confirmed operation ID, canonical
desired store, exact desired revision and scoped journal revision. Only
synthetic first apply is eligible for this context; restart remains
confirmable but not effect-eligible until H05c3. Rollback and real providers
remain outside this path. Default offline operation stays unchanged.

Explicit owner upgrade of a validated v3 journal to v4 changes only its
phase contract (SQLite user_version); retain all events, witnesses, IDs,
revisions, head and storage identities. Neither implicit upgrade nor a
standalone claim CLI is provided. V1–v3 history and prior transitions remain
supported within their respective phase contracts. V4 retains v3 review and
confirmation behavior.

Read-only precheck verifies the exact confirmed_not_executed event and
original review witness, desired and journal CAS, private marker/storage
identity, scope and capacity. Any unresolved effect_claimed_uncertain event
blocks all subsequent managed effect entries in this registry, even when the
H04 lease is still absent. This conservative registry-wide exclusion avoids
accidental overlap with a potentially interrupted claim on a shared daemon.
Other non-effecting review, confirmation and abandonment remain available
for unrelated operations. Separate registries and the pre-existing direct
H04 operator workflow are not globally coordinated by this companion journal.

Release the precheck lock before a fresh trusted lifecycle preview; retain
the registry lock, query-only connection, exact desired and approval/seal
contexts during the journal write transaction and handoff. Rejoin the same
confirmed event, original review, journal identity, private witness and
scoped revision; compare the fresh exact private digest in constant time.
No caller-supplied plan, witness, engine target, resource IDs or generation
is accepted from public CLI. The engine factory is an internal test seam.
The new private in-process context passes the actual engine used in preview,
the already locked registry connection, private fresh preview and committed
claim; it holds those contexts until exit. The connection is still read-only
at this increment, closes at exit and cannot be reused. This private object
is not a portable credential, externally usable permit or security boundary
against arbitrary trusted-owner code.

Append one effect_claimed_uncertain event with unchanged operation fields,
global head and scoped CAS; full-synchronous journal commit before any
handoff. Reserve one event for eventual reconciliation per active operation.
Reject stale/negative/nonfinite monotonic inventory age before commit by
rolling back the transaction; recheck after commit before handoff. Expiry
or interruption after commit leaves uncertainty without handoff or retry.
A normal context return does not imply an effect or success. All post-commit
exits retain uncertainty, including interruption, with no automatic cleanup,
abandonment, resume, replay or terminal applied state. Corrupt histories,
out-of-order claims, multiple unresolved claims, abandoned claims or claims
in older versions deny. No public claim or reconciliation operation is
implemented. Existing summaries expose only the allowlisted phase and
execution blocked; applied revision null and runtime qualification not
assessed. No secret or raw witness is emitted.

H05c2b1a [ADR-102](ADR-102-shared-lock-held-h04-start.md) now extracts the
private H04 start path using the same active registry lock and connection.
H05c2b1b must join this path to the held sealed witness rather than call
the public self-locking Registry.start.
Its registry write transaction must be explicitly transitioned from the
read-only preview connection only inside the trusted coordinator, not by
releasing the lock or opening a competing acquisition. Preserve the held
desired and approval/role-seal boundary without reacquiring the approval
writer lock; revalidate before mutation and lease/manifest/Compose effects,
keep the durable claim and H04 lease on uncertainty. Existing H04 direct
workflow compatibility is required. H05c2c must independently observe and
reconcile uncertain outcomes, preserve audit/budget/authority and never
automatically retry. H05c2a does not yet implement that H04 locked mutation
path, lease mutation, Compose, provider calls or application state.

The filesystem/SQLite commit is not atomic with independent Docker daemon
changes. Coherent trusted-owner rewrites and backup restoration are not
cryptographically prevented. Actual Docker/Desktop, process/power-loss,
native filesystem and Windows ACL qualification remain open. No runtime
qualification is inherited from controlled tests.

## Operator workflow

For an existing v3 journal, the only new public command is:

```bash
python -m tools.model_operation_journal --registry /private/registry upgrade-effect-entry lab-one
```

This is an explicit metadata-only schema upgrade, not a claim. Existing
review/confirm/history/abandon commands retain their boundaries; a claimed
operation cannot be abandoned and must await reconciliation. The private
context is only exercised through controlled fixtures in this increment.

## Controlled acceptance

Sixteen focused cases: malformed requests, explicit v4 upgrade preserving
history, commit-before-handoff and exact engine/registry/approval locks,
read-only engine observations and no authority or registry writes, retained
interruption and replay/abandonment denial, cross-scope uncertainty exclusion,
unsupported restart/unconfirmed/stale requests, shape-valid tampered witness,
revocation and desired drift, expiry before and after commit, interrupted
append, concurrent claims, interposed abandonment, capacity reservation,
invalid phase history/downgrade and no CLI claim. Actual protected local
SQLite and controlled inventory, not runtime qualification.

H05c2b1b [ADR-103](ADR-103-held-sealed-claim-start.md) implements the private one-shot start closure after commit, exact held revalidation and same-connection write transition. H05c2b2 still owns the public explicit managed apply boundary, H05c2c independent reconciliation.

H05c2b2 [ADR-104](ADR-104-explicit-owner-managed-first-apply.md) adds explicit owner first apply and a local attempt classifier for denial, ambiguous commit, known claimed uncertainty and normal start return. No standalone claim or terminal applied event.
