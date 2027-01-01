# ADR-105 — Independent read-only claim reconciliation preview

- Status: Implemented (H05c2c1; controlled inventory only, actual runtime qualification pending)
- Date: 2026-12-31
- Extends ADR-088, ADR-095, ADR-099, ADR-101, ADR-103 and ADR-104.

## Decision

Split H05c2c into an independent read-only owner preview and a subsequent
explicit durable reconciliation/applied-history increment (H05c2c2).
Use a fresh native inventory, not the previous apply result, imported evidence,
or an agent/dashboard action.

```sh
python -m tools.model_operation_journal --registry /private/registry preview-reconciliation lab-one \
  OPERATION_ID --selection /private/desired --desired-revision 1 --expected-revision 3
```

The example assumes the exact v4 uncertain first-apply claim at scoped journal
revision 3. No schema upgrade, writes, release, cleanup, replay, credential
operations, provider access or applied-history changes occur. The operation,
scope and both revisions must match; later desired revisions fail closed.
Reconstruct the original pre-effect review from the exact registry provenance
(with its prior null lease), current canonical desired store and sealed
approval generation, original empty inventory shape and retained review
commitment. Revalidate private storage, exact held registry and authority,
canonical marker and manifest after fresh read-only Docker inspection; expire
the result at the existing monotonic freshness boundary. The result is a
point-in-time observation, not a token, permission or durable evidence.

- Unreserved/empty: no current lease or resources, not proof of no prior effect.
- Reserved/empty or partial: uncertainty retained; a missing manifest is
  distinguished from one matching the pinned render.
- Reserved/complete, not all running and Docker-healthy: no candidate.
- Reserved/complete, all running and Docker-healthy, verified manifest:
  matching_ready_observation only. No actual health probe or qualification.
- Corrupt/unsafe manifest, conflicting inventory, daemon mismatch, missing
  authority, substituted storage or stale observation: fixed denial, never
  empty inventory. No private paths, IDs (other than the operation ID), raw
  Docker output, credentials or witness material in the result.

## Attribution and integrity limits

The v4 claim intentionally does not record the generated lease. Direct
H04 owner operations remain separate and could create the same registered
generation after a claim (demonstrated in controlled regression). Exact
present matching resources do not establish which operation created them.
Every preview therefore reports lease_attribution=not_recorded and
applied_revision=null. No claim is released; registry-wide managed effect
exclusion remains. H05c2c2 must introduce an explicit durable state decision
with defensible attribution (or clearly separate owner adoption from proof
of execution) and retain prior authorization and budget history. A missing
or changed desired revision is not evidence of failure or rollback.

ADR-088's trusted-host/runtime boundary remains: sealed staged files and
pinned manifest/inventory equality do not attest running image contents or
eliminate host/daemon TOCTOU. No native Windows ACL equivalence, physical
power-loss durability, live Docker/Desktop, actual provider or security
control effectiveness validation is claimed.

## Validation

Controlled regressions cover both gateway profiles, unchanged protected files,
unreserved and interrupted leases, partial/complete/nonhealthy inventory,
missing/corrupt manifest, conflicting ownership, wrong phase/revision,
changed desired intent and witness, expired capture, sanitized failures,
out-of-band start ambiguity and blocked replay. Live operator qualification
remains in the validation backlog.

[ADR-106](ADR-106-explicit-owner-adoption-history.md) implements explicit v5 owner adoption for matching ready observations only. Preview remains read-only and blocked; attribution and runtime qualification are not established.
