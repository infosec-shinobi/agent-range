# ADR-099 — Exact private operation review before confirmation

- Status: Implemented (H05c1b2a, controlled host-only review)
- Date: 2026-12-31
- Extends ADR-088, ADR-093, ADR-094, ADR-097 and ADR-098.

## Decision

Split H05c1b2 into exact fresh durable review (a) and separate owner
confirmation (b). Review is not confirmation, a runtime lease or an effect
permit. The trusted local terminal selects an existing canonical scope and
explicitly supplies an action and both desired and journal revisions. It cannot
supply a serialized preview, witness, operation ID, arbitrary target,
credential or resource identifiers. Only first apply and same-generation
restart are supported; rollback still denies without retained applied history.

Resolve the existing H05c1a preview afresh, holding the registry lock and
query-only transaction through inventory, then the exact desired store and
current approval/role seal checks. Keep these contexts open during the
companion journal transaction, using the same registry connection rather than
reacquiring its lock. Same fixed private companion directory and marker as
ADR-098. No H04 registry, authority, desired configuration or budget writes.
Check monotonic inventory age again after writing but before journal commit;
a stale/negative/nonfinite reading or failed witness write rolls back both
event and witness. This does not lock the Docker daemon against external
mutation, or make separate filesystem/SQLite systems atomic.

The journal has an explicit owner-invoked atomic v1-to-v2 upgrade. Validate
the entire existing event history and schema first; preserve every event,
opaque operation ID, revision, head, marker and journal file identity. The
marker version remains its separate storage-binding format, not the SQLite
schema version. No implicit migration, repair, pruning or adoption. V1
history and abandonment remain available. Legacy unreviewed drafts cannot
be promoted implicitly: abandon the pending draft before creating a new
review. V2 appends a new reviewed_not_confirmed event and exactly one private
witness row in one full-synchronous SQLite transaction. Keep one pending
operation per scope, scoped CAS, collision denial, global bounded history
and a reserved terminal abandonment event. Abandonment retains the witness.

The witness is a domain-separated SHA-256 equality commitment over journal
binding, operation ID, action, intended revision/transition/provider, exact
registry/daemon/project/generation/lease provenance, selection store identity
including DB identity/revision, canonical enrollment bytes (including
authority DB identity), exact current verified role bundle seal commitment,
and exact inspected container/network IDs and service states. Exclude the
monotonic capture tick so an independently fresh identical review can be
compared later. This is not a signature, portable token or trust assertion;
coherent trusted-owner rewrites or backup rollback remain outside the
protection boundary. Missing, extra, malformed or wrong-phase witness rows
fail closed; a shape-valid altered commitment is not independently verifiable
from retained metadata and must fail on fresh equality comparison at
confirmation. No witness, raw seal, paths, credential, scope or resource
identity is included in public JSON, repr or error output.

H05c1b2b must re-resolve a fresh exact preview and compare the private witness
under the same lock ordering, requiring explicit operation ID and current
scoped CAS; deny stale, foreign, substituted, changed and replayed operations
without effects. H05c2 will independently revalidate at effect entry and
handle interrupted effects and applied state. Actual Docker, host power-loss,
filesystem and Windows ACL qualification are outstanding. Existing native
nonroot POSIX owner boundary remains unchanged. No claim of runtime
qualification or real provider use is made.

## Terminal workflow

```bash
python -m tools.model_operation_journal --registry /private/registry init
python -m tools.model_operation_journal --registry /private/registry upgrade lab-one
python -m tools.model_operation_journal --registry /private/registry review lab-one --selection /private/desired --action apply --desired-revision 1 --expected-revision 0
python -m tools.model_operation_journal --registry /private/registry history lab-one
python -m tools.model_operation_journal --registry /private/registry abandon lab-one YOUR_OPERATION_ID --expected-revision 1
```

Use actual canonical owner paths and scoped revisions; do not repeat init or
upgrade on a previously initialized/upgraded journal. Review performs fixed
read-only daemon inventory; no start, stop, restart, model request or lease
change. Public execution remains blocked, applied revision null, and runtime
qualification not assessed. Confirmation is not implemented yet.

## Controlled acceptance

Twelve focused cases: explicit migration and legacy retention; both gateways
and apply/restart; closed output/read-only daemon; private witness exactness,
scope and operation separation, capture-clock independence; stale and
interrupted writes roll back; scoped CAS, pending and terminal replay;
malformed/missing/orphan witness denial; unsealed/mismatched revision;
explicit CLI; corrupt v1 migration denial; concurrent review one winner;
capacity reserves abandonment. Protected local SQLite/profile files and
controlled daemon inventory, not actual runtime qualification.

H05c1b2b [ADR-100](ADR-100-explicit-owner-operation-confirmation.md) adds the explicit v3 phase upgrade and fresh exact one-shot owner confirmation. Confirmed records remain non-effecting; H05c2 must revalidate independently at effect entry.

H05c2a [ADR-101](ADR-101-private-effect-entry-and-uncertain-claim.md) adds the explicit v4 phase upgrade and a private lock-held fresh witness/uncertain claim context, without effects. H05c2b owns shared H04 mutation and H05c2c independent reconciliation.
