# ADR-107 — Explicit empty-state claim recovery

- Status: Implemented (H05c3a1, controlled terminal workflow; actual runtime qualification pending)
- Date: 2027-01-01
- Extends ADR-088, ADR-101, ADR-105 and ADR-106.

## Decision

Split H05c3a into narrow exact current-empty recovery (H05c3a1) and recovery
under changed desired/approval context (H05c3a2). Never infer that an
uncertain operation did not execute from the absence of present resources.
Do not use the recovery workflow as a cleanup or retry operation.

```sh
python -m tools.model_operation_journal --registry /private/registry upgrade-recovery lab-one
python -m tools.model_operation_journal --registry /private/registry preview-reconciliation lab-one \
  OPERATION_ID --selection /private/desired --desired-revision 1 --expected-revision 3
python -m tools.model_operation_journal --registry /private/registry recover-empty lab-one \
  OPERATION_ID --selection /private/desired --desired-revision 1 --expected-revision 3
```

This example assumes a v5 uncertain first-apply claim at scoped journal
revision 3, desired revision 1. Upgrade explicitly and atomically to v6,
preserving prior events, adoption records, and witnesses. The existing
v4/v5 preview and v5 adoption remain compatible; v6 enables recovery.
No caller-supplied observation, generation, lease, provider, Docker
arguments, reason text or credential is accepted. Only exact current
unreserved/empty disposition is supported with the same original reviewed
desired revision, canonical registration, approved sealed authority, scope,
journal CAS and original review witness. Stop or lease cleanup is not part
of this command; a separately authorized native H04 cleanup that leaves
the exact original registration unreserved may precede recovery. Historical
manifest files are not deleted or used as proof of success.

The owner command independently obtains a fixed otherwise-applicable H04
preflight inventory (including project/name collision and network overlap
denial), under the same registration flock, journal write transaction,
desired and approval contexts. A retained lease, partial/healthy inventory,
foreign/conflicting resource, competing daemon reservation, revoked/changed
authority, stale or substituted desired state, missing/corrupt storage, or
unavailable engine never becomes an empty candidate. In v6, read-only
preview exposes recovery_candidate=verified_unreserved_empty only for a
matching current observation. It grants no release.

Append exactly one owner_acknowledged_no_current_deployment terminal event
and its private recovery row (generation, domain-separated identity/empty
inventory digest, commitment bound to binding, terminal event and original
review witness); validate the whole journal and reread exact preflight
inventory under held contexts. Require the second inventory also empty
and the original registration/desired/seal/storage/freshness unchanged
before atomically committing. No Docker mutation, lease clearance, profile
or desired edit, credential/approval change or budget reset. Failure before
commit rolls back both rows; after commit attempt, recovery_commit_unknown
or interruption requires reopening history rather than assuming rollback or
retrying. No automatic cleanup or release on denial.

The terminal record closes only that exact uncertain claim. Past effect
remains unknown, lease attribution is not recorded, applied_revision is
null, and history is separate from applied_history. Later operations
require new review/confirmation/claim with current normal policy; never
reuse the old operation or auto-start. Healthy deployments still require
explicit adoption, not empty-state recovery. The v6 journal enforces
one-to-one recovery records and validates the domain-separated equality
commitment against retained terminal events and review witnesses; coherent
trusted-owner rewrites are outside the integrity boundary.

## Limitations and next increment

H05c3a2 must support a deliberately scoped recovery decision after desired
revision changes or revocation, without relying on live execution approval
or exposing historical credentials, and without weakening current scope
and storage identity. The separate [ADR-108](ADR-108-changed-context-empty-claim-recovery.md) workflow now implements this narrow changed-context decision; the v6 exact-current workflow remains unchanged. Registered
leases must first be resolved by the separate exact H04 owner procedure;
no automatic resource deletion or lease clearance. No historical recovery
or adopted revision proves current applied state, historical execution
causality, runtime qualification, or operation authorization.

ADR-088 staged seal and pinned manifest/inventory checks do not attest
runtime images, prevent coherent trusted-host changes or eliminate external
daemon TOCTOU. Native Linux Docker/Desktop, Windows ACL and interruption/
power-loss qualification remain outstanding. Offline default, explicit
synthetic-only owner workflow and authorization/usage history unchanged.

## Controlled validation

Tests cover legacy upgrade, both gateways, current empty recovery with
nonzero budget, prior H04 start/stop (past effect still unknown), reserved
healthy/empty denial, stale intent/witness and revoked approval, second
inventory drift, stale capture, atomic append failure, missing or modified
history, lost commit acknowledgement, scope isolation, read-only preview,
v6 adoption compatibility and fresh operation review after recovery.
