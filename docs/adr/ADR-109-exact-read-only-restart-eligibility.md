# ADR-109 — Exact read-only same-generation restart eligibility

- Status: Implemented (H05c3b1, controlled owner preview; actual runtime qualification pending)
- Date: 2027-01-01
- Extends ADR-088, ADR-097, ADR-098, ADR-106 and ADR-108.

## Decision

Provide a separate trusted-local-owner command for exact historical/current
restart eligibility. Accept an existing registry, canonical desired store,
scope, desired revision and scoped journal revision; no imported preview,
operation ID, generation, lease, resource IDs, credentials or Docker arguments.

```sh
python -m tools.preview_model_restart --registry /private/registry \
  --selection /private/desired --scope lab-one \
  --desired-revision 1 --expected-revision 4
```

The example assumes the latest scoped adoption at desired revision 1 and
journal revision 4. Read v5/v6/v7 journals without upgrades or writes. Missing
adoption, legacy journals, wrong revision or a pending scoped operation deny
before engine access. An unresolved effect claim anywhere in this registry
also denies, including one on another daemon. Other scopes' non-effecting
drafts remain intact and do not change this scope's revision.

Use the latest scoped owner_adopted_observation event and its validated
private adoption record, not a raw generation or public history summary.
Require its desired revision, provider, generation and lease to match the
current request/registration. Changes away from and back to the same provider
still change desired revision and are not eligible under this narrow workflow.

After the initial read-only history check, obtain a fresh ADR-097 restart
preview and retain its registry lock and current canonical desired/approved
sealed-authority contexts. Reopen the protected journal read-only on that same
locked registry connection; compare identity, retained events, adoption and
original review witness to the precheck. Require the exact lease's protected
manifest to match the pinned render. Reconstruct the original empty first-apply
review from current registration with null lease, canonical desired identity
and approved seal, then match the original private review commitment. Current
approval remains mandatory: revoked, missing, unsealed or substituted
authorities fail closed. No old approval is restored.

## Historical resources and current state

Reuse ADR-106's unchanged v1 adoption-inventory digest encoding; v5/v6/v7
storage, commitments and history remain compatible. Adoption always required
every fixed service running and Docker-healthy. Reconstruct that fixed
historical state shape solely to compare the adoption digest against the
current exact container/network IDs, generation, lease, registration and
pinned manifest. This does not assert current resources are healthy;
independently observed current states remain separate in the result.

Complete owned resources with known running/stopped states may be eligible,
including unhealthy running services. Missing, partial, foreign or unknown
inventory denies. Replaced resources deny even when all are Docker-healthy;
matching names or configuration cannot implicitly adopt replacements.
Inspect the fixed inventory again on the same independently verified daemon;
require exact resource IDs and current state agreement. Recheck journal and
storage identity, manifest, canonical desired, approved seal and monotonic
freshness before returning. Drift, negative/nonfinite/expired age, storage
substitution, contention and raw engine/storage errors yield fixed denials.

## Output and effect boundary

The closed summary reports reviewable_not_authorized, historical adopted
revision/source, current desired and scoped journal revisions, provider,
complete inventory and separate Docker-health metadata. Applied revision is
null, execution blocked, operation record not recorded, qualification and
control effectiveness not assessed, and claim-to-lease attribution not recorded.
No private paths, scope/operation/generation/lease/resource IDs, keys,
commitments, raw inventory, exceptions or caller values are returned. Syntax
errors use fixed diagnostics; interruption exits 130 without effects.

No journal, registry, desired, authority, budget, lease or manifest is changed.
No Compose, cleanup, provider request, retry, review or confirmation occurs.
The earlier generic lifecycle preview and journal review/confirmation retain
their behavior; none authorizes restart. H05c3b2 must freshly revalidate these
relationships inside its future explicit reviewed/confirmed held effect
boundary. Neither this result nor history is a reusable permission or proof
of the currently applied configuration.

ADR-088 trusted-host limits remain: no running-image attestation, historical
causality, coherent-backup-rewrite protection or elimination of external daemon
TOCTOU. Offline/no-model defaults and synthetic-only owner boundaries remain.
Native Windows ACL, Docker/Desktop, provider and process/power-loss
qualification remain separate; macOS stays advisory until the January–February
2027 review.

## Controlled validation

Twenty-five focused cases exercise both providers, retained nonzero charges,
legacy digest compatibility, v5/v6/v7 reads, absent/adopted and out-of-band
histories, scoped revisions and unresolved neighbor claims, changed desired,
generation or lease, stopped/unhealthy and replaced resources, corrupt or
missing manifest, foreign/partial/unknown inventory, second-capture drift,
freshness, revocation/seal substitution, canonical-store and identical-journal
substitution, precheck/history races, fixed CLI/error redaction and continued
restart-effect denial. Existing adoption/recovery suites remain independent
regression coverage; native acceptance is not inferred.

Linux x86-64/Bash, Python 3.13.5, Node 24.24.0/npm 11.21.3, reused exact-pinned environment, working-tree candidate based on `1b18f70`: 1460/1469 regressions passed (623 tools, 761 backend, 85 frontend; nine skips, zero failures/errors). All eight automated non-Docker workspace gates passed, including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain; no clean-install or native runtime qualification is claimed.

[ADR-110](ADR-110-baseline-bound-restart-review-confirmation.md) factors the private held context for separate explicit baseline-bound review/confirmation. The public eligibility response remains read-only and unchanged; restart claims and effects remain deferred.

[ADR-111](ADR-111-private-durable-restart-claim.md) extends validated compatibility to v8 and blocks both restart and first-apply uncertainty. The public preview remains read-only; private confirmed-target context use is separate from preview permission.
