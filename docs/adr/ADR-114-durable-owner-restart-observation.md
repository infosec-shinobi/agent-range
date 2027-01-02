# ADR-114 — Durable owner restart observation and retained-lease baseline

- Status: Implemented (H05c3b2c2; controlled synthetic lifecycle, native qualification pending)
- Date: 2027-01-02
- Extends ADR-105, ADR-106 and ADR-109 through ADR-113.

## Decision and operator contract

Provide explicit owner adoption of a freshly observed matching ready deployment
for an exact uncertain restart claim. This records a historical baseline, not
proof that the restart ran, replaced containers or retained the old networks.
Use the observational adoption policy for existing v8 claims: keep the lease
bound by the claim and preserve the original adoption/review chain, while
resource/network continuity stays `not_recorded` and effect attribution stays
`not_established`. Do not reconstruct missing pre-restart identifiers or silently
promote an observation into execution attribution.

```sh
python -m tools.reconcile_model_restart --registry /private/registry upgrade lab-one
python -m tools.preview_restart_reconciliation --registry /private/registry \
  --selection /private/desired --scope lab-one \
  --desired-revision 1 --expected-revision 7 OPERATION_ID
python -m tools.reconcile_model_restart --registry /private/registry adopt-observed \
  lab-one OPERATION_ID --selection /private/desired \
  --desired-revision 1 --expected-revision 7
```

Use actual paths, scope, opaque operation ID and scoped revisions. The example
follows original adoption 4, strong restart review 5, confirmation 6 and claim 7;
adoption appends terminal revision 8. Preview is optional and remains read-only;
the adoption command performs its own fresh checks, accepts no imported preview
or observed-state payload and does not rely on the restart command's return.

Explicit v8-to-v9 upgrade adds only the private observation table and phase
contract, preserving every event, witness, adoption, recovery, restart claim and
registry marker. It neither queries Docker nor releases a claim. No automatic
initialization, migration, repair, retry or cleanup occurs. Legacy v1–v8 history
and migration contracts remain readable; ordinary first-apply adoption and
empty/changed-context recovery remain compatible on v9.

## Narrow adoption policy

Require the exact active `restart_claimed_uncertain` operation and both CAS
revisions, claimed generation/lease, strong baseline-bound review, original
first-apply witness and canonical desired-store provenance. Current approved
generation-bound seal and pinned manifest must match. Require complete owned
container/network inventory on the registered daemon, all services running
and Docker-healthy, and the verified pinned manifest. No empty, partial,
unhealthy, missing-manifest, foreign, stale, changed-desired, substituted-seal
or revoked-authority observation closes the claim. This increment supplies no
restart empty-state or changed-context recovery path; those cases remain held
for separately designed explicit owner recovery, never automatic release.

A matching or differing aggregate historical snapshot may be explicitly
adopted. A no-effect claim can match the original snapshot; a network-only
change can differ. Both retain unknown continuity and attribution. Adoption
accepts the exact present matching deployment as the owner's historical
baseline without asserting that the requested restart was fulfilled. Strict
current ownership/isolation and authority checks still apply; this is not
permission to accept foreign resources or changed credentials/approval.

Hold the query-only registry connection/flock, journal `BEGIN IMMEDIATE`
writer with `synchronous=FULL`, desired read transaction and sealed approval
authority through capture and commit. Perform independent repeated daemon
inspection, compare exact resource IDs/states, and recheck storage identities,
entire history/immutable claim bindings, desired token/canonical marker,
manifest/seal and finite nonnegative monotonic freshness. After appending the
terminal event/row, validate the full resulting history and independently
capture resources again immediately before final revalidation and commit.
Event, head and observation row commit atomically; all failures before commit
roll them back without touching registry, manifest, authority or usage.

## Retained history and subsequent restart

Append `owner_adopted_restart_observation` only from the exact restart claim.
The private row binds terminal sequence, claim sequence, generation, retained
lease, current registration/manifest/resource/state digest and closed aggregate
comparison to the exact original claim record in a distinct commitment domain.
Full history validation rejects missing/extra/misbound rows, duplicate claim
dispositions, invalid transitions, corrupted commitments and schema downgrade.
The original first-apply adoption table still forbids duplicate leases; restart
observations use their separate retained-lease table instead of rewriting it.

Ordered `applied_history` includes the new source and closed continuity,
attribution, lease-binding and comparison labels. Successful adoption reports
`recorded_applied_revision` and `applied_state_source`; top-level
`applied_revision` stays null. History does not establish current deployment,
runtime qualification or control effectiveness. No private paths, raw resource,
generation or lease IDs, credentials, digests, sealed bytes or raw errors leave
the owner store. The caller's opaque operation ID remains public correlation.

Only successful explicit terminal adoption removes the uncertain-claim managed
effect exclusion. It neither executes nor retries anything. A later restart
needs a new exact review and separate confirmation, committed claim and explicit
effect. Eligibility compares current identities against the latest adopted
baseline, including restart observations, and follows predecessors back to the
original first-apply witness without resetting authority, credentials or charged
budget. In v9 the retained claim column `adoption_seq` names that latest adopted
baseline (initial adoption or restart observation); v8 rows/encodings stay
unchanged. Each predecessor strictly precedes its claim, preserving ordered
acyclic lineage. Any intervening resource identity replacement denies review;
never fall back to an older baseline. Old operation replay/abandonment denies.

## Durability and validation limits

An exception after attempting commit returns `restart_adoption_commit_unknown`;
interruption returns fixed exit 130. Durable terminal history can exist despite
a failed acknowledgement. Reopen authoritative history before deciding what
happened; do not infer absence from an error or rerun based on an exit code.
CLI syntax errors exit 2 with fixed diagnostics; denial exits 1, successful
metadata upgrade/adoption exits 0. No automatic cleanup or retry.

Controlled tests exercise both gateways, unchanged charged authority, explicit
migration/rollback, original retained history and lease, no-effect/network-only
ambiguity, independent preview, three successive restart/adoption cycles,
noncandidate and drift denial, commit rollback/lost acknowledgement,
interruption on both sides of durability, concurrent owners, strict retained
row validation, independent process reopening, held writer exclusion and v9
first-apply/recovery compatibility. Native Docker/Desktop, actual vendor/model,
Windows ACL and physical crash/power-loss durability remain unqualified.
Pinned render and inventory equality do not attest running images or eliminate
external daemon/host TOCTOU or coherent trusted-owner rewrites. Python 3.13
minimum and 3.14 preferred; offline/no-model defaults remain unchanged.
