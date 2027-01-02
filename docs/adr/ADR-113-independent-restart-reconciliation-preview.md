# ADR-113 — Independent read-only restart reconciliation preview

- Status: Implemented (H05c3b2c1; controlled observation, native qualification pending)
- Date: 2027-01-02
- Extends ADR-095, ADR-105, ADR-106 and ADR-109 through ADR-112.

## Decision and evidence limits

Split H05c3b2c into c1 independent read-only preview and c2 explicit durable
disposition with retained-lease history. Provide a separate trusted-local-owner
command; neither the effect result nor an imported observation is accepted:

```sh
python -m tools.preview_restart_reconciliation --registry /private/registry \
  --selection /private/desired --scope lab-one \
  --desired-revision 1 --expected-revision 7 OPERATION_ID
```

Use actual scoped revisions and the exact v8 `restart_claimed_uncertain`
operation. The example follows adoption 4, review 5, confirmation 6 and claim 7.
No schema upgrade, journal/registry write, claim release, retry, cleanup,
manifest repair, history adoption or provider/model request occurs. Existing
offline defaults and synthetic-only management boundaries remain unchanged.

The v8 claim retains generation, lease, original adoption and aggregate
plan/review commitments. It does **not** retain separate pre-restart container
and network identifiers. The original adoption also retains an aggregate
inventory commitment. The command verifies the strong review against the
persisted plan commitment; it cannot reconstruct the old resource identifiers.
A changed aggregate comparison cannot establish which resources changed.
Even an unchanged comparison cannot establish that Compose was invoked.

Consequently every successful preview reports `resource_continuity` and
`network_continuity` as `not_recorded`, `effect_attribution` as
`not_established`, `lease_binding` as `recorded_in_claim`, `execution` as
`blocked` and `applied_revision` as null. Command return, claim durability,
current health and historical comparison are distinct observations. None
establishes runtime qualification, control effectiveness or an applied permit.

## Independent capture and retained authority

Under the held query-only registry and journal read transactions, require exact
scope, operation, desired/scoped-journal CAS and v8 restart claim. Join the
claimed generation/lease to the registered identity and original adoption,
strong restart review/confirmation, original first-apply witness, current
canonical desired-store provenance, approved generation-bound seal and pinned
render. Deny changed desired or revoked/seal-substituted authority; preview
cannot reauthorize or reset usage. Another leased scope on the daemon denies.

Independently verify the registered Linux Docker daemon and strict owned
container/network inventory twice. Recheck private paths/inodes/bindings,
complete journal history/claim, canonical desired token/marker, sealed approval
and manifest across captures. Require exact inventory equality and finite,
nonnegative elapsed monotonic time below the existing freshness bound. No
build, pull, Compose/config execution or mutation command is called.

Report current inventory as empty, partial or complete; Docker health is a
separate field. Distinguish an absent manifest from a verified pinned manifest;
corrupt or unsafe bytes deny. A complete, running, healthy inventory and verified
manifest yield only `matching_ready_observation`. This label describes current
matching ownership/authority/readiness; it does not assert that any container
was recreated or any network retained. Empty, partial, unhealthy or missing
manifest observations retain the lease and uncertain claim.

For complete inventory with verified manifest, compare the aggregate adopted
identity snapshot using current resource identifiers and the mandatory
historical running/healthy service shape. This normalization keeps current
health in the separate readiness field. Report `matches_adopted_snapshot`,
`differs_from_adopted_snapshot` or `not_comparable`, without deriving per-resource
continuity or causality. Public output contains only closed labels, the caller's
opaque operation ID, gateway and revisions; no paths, IDs, keys, hashes, sealed
bytes, raw errors or provider text. Syntax errors exit 2 with fixed diagnostics,
denial exits 1, interruption exits 130, and successful read-only preview exits 0.

## Follow-on disposition

H05c3b2c2 must define a versioned terminal observation policy and separate
retained-lease history before releasing uncertainty. First-apply adoption
forbids duplicate leases and pins its original resources; it must not be reused
unchanged to close restart claims. Preserve the original review/adoption chain,
revocation and charged budget. Existing v8 evidence cannot silently acquire
unrecorded resource continuity. If stronger continuity is required, design
prospective durable evidence and an explicit compatibility/disposition policy
for existing claims. No automatic migration, release, cleanup or replay.

## Validation

Controlled engines and actual protected SQLite/filesystem cover both gateways,
exact read-only reopening, no-effect and network-only changes, empty/partial/
unhealthy inventory, manifest absence/corruption, revoked or substituted seal,
foreign desired store/lease/daemon/ownership, stale and drifting state, inode
replacement, malformed claims, charged authority preservation, interruption,
redaction, peer-scope history and continued replay/release denial. These tests
do not qualify actual Docker/Desktop, vendor/provider execution, native Windows
ACLs or physical durability. Historical Windows intermittents remain open;
macOS remains advisory until the January–February 2027 review.

[ADR-114](ADR-114-durable-owner-restart-observation.md) implements the separate explicit v9 owner adoption and retained-lease historical baseline. This preview remains read-only on v8/v9; continuity and attribution limits persist.
