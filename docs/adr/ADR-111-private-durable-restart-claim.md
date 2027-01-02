# ADR-111 — Private durable restart claim with retained lease

- Status: Implemented (H05c3b2b1, controlled internal claim; no restart effect)
- Date: 2027-01-01
- Extends ADR-098, ADR-101, ADR-106, ADR-109 and ADR-110.

## Decision and subdivision

Split H05c3b2b into the versioned private durable claim/handoff (b1) and its
held same-generation Docker effect integration (b2). Implement b1 here.
H05c3b2c still owns independent post-restart reconciliation. Do not reuse
first apply's unreserved-lease assumption, clear the existing lease, or infer
that a confirmed record executed. No public restart or standalone claim.

Provide only the explicit trusted-owner metadata upgrade:

```sh
python -m tools.model_restart_claim --registry /private/registry upgrade lab-one
```

Require an exact validated v7 journal, registered scope and protected owner
storage. Atomically add operation_restart_claims and set user_version=8.
Retain all events, witnesses, adoption/recovery history and storage identities.
No implicit upgrade or adoption of existing bytes. Upgrade creates no claim,
changes no lease or authority, and enables no Docker effect. Prior journal
commands and first-apply/adoption/recovery semantics remain supported on v8;
v1–v7 retain their prior contracts. Repeated or unsupported upgrades deny.

## Claim contract

The private _claim_entry accepts only exact scoped operation ID, desired and
journal revisions plus independently resolved roots. Require v8 and a current
confirmed_not_executed restart operation before querying the engine. Reuse
the held ADR-109 context with an exact confirmed target; preserve its pending
review witness across precheck and fresh current-state capture. Verify the
strong ADR-110 witness domain, latest scoped adoption, exact current desired,
approved seal, generation, lease, canonical storage, manifest and resource
IDs/states. Generic legacy confirmations cannot claim, and changed current
state is not silently refreshed. Current approval is mandatory.

Under the same registry flock, read-only registry transaction, desired and
approval contexts, open the journal writer and rejoin the exact retained
history/baseline. Append restart_claimed_uncertain and a private claim row
atomically. Bind its global sequence, latest scoped adoption sequence, exact
generation and retained lease, current private plan commitment, exact
claim event and original strong review witness through restart-claim/v1.
Validate the entire pending history and perform fresh held precommit inventory,
manifest/storage/authority/freshness checks before full-synchronous commit.
The registry stays query-only; no lease or runtime manifest write occurs.

V8 validates a one-to-one claim/event relationship, exact restart confirmation
transition and latest prior scoped adoption, matching desired/provider and
generation/lease, bounded commitments, and the private equality chain to the
review witness. Orphan/missing/substituted rows, invalid phases, downgrade or
malformed histories fail closed. This is private equality evidence, not a
signature or resistance to coherent trusted-owner rewrites.

Both effect_claimed_uncertain and restart_claimed_uncertain enforce the same
registry-wide managed effect exclusion, including other daemons. Neither can
be abandoned. Existing first-apply adoption/empty recovery cannot close a
restart claim. No restart terminal disposition is added yet; ambiguity remains
retained for the separate b2c design. Generic non-effecting bookkeeping remains
separate and cannot bypass the effect gate.

## Commit and held handoff

Track local not_attempted, commit_unknown and committed states without turning
them into authorization. Failures before commit roll back event, head and
private row together. Once commit is attempted, lost acknowledgement reports
restart_claim_commit_unknown; only reopened history determines durability.
Interruption preserves the same distinction. Never retry or assume rollback
from an exception.

After normal commit, reopen and validate the exact durable claim/record and
recheck current state and freshness before yielding the private in-process
handoff. A slow commit, expiry or drift leaves committed uncertainty without
handoff. The handle carries the same engine, plan and query-only registry
connection and a pre-effect revalidation callback. Recheck the durable claim
and current held conditions on each callback; invalidate it at context exit.
All exits retain the claim, including interruption after handoff. There is no
mutation closure or effect in this increment. Private IDs/commitments never
enter public journal summaries or repr; applied revision remains null and
runtime qualification unassessed.

H05c3b2b2 must connect the exact live claimed context to a bounded owned restart
without releasing/reacquiring approval, changing lease or using a fresh start.
Its post-effect resource changes require independent b2c reconciliation rather
than blessing command return or reusing the pre-effect resource witness.

## Limits and controlled validation

Twenty-seven focused tests and 126 combined lifecycle cases cover explicit
upgrade/retained history, both providers, charged budget retention, commit
before handoff, exact query-only handle/lifetime, generic review denial,
stale/foreign/unconfirmed/changed requests, current revocation and state drift,
v8 first apply/adoption and both recovery paths, global cross-daemon exclusion,
restart/first-apply recovery separation, atomic rollback, pre/postcommit expiry
and inventory drift, unknown acknowledgement before/after durability,
interruption, concurrency, claim-row corruption/missing rows and downgrade.

These use controlled engines and actual protected SQLite/filesystem. No actual
Docker, physical crash/power-loss, native Windows ACL, provider, running-image
attestation or control-effectiveness qualification. Offline/no-model defaults,
explicit synthetic-only owner boundary and retained charges/authorization are
unchanged. macOS remains advisory until January–February 2027 review.

Linux x86-64/Bash, Python 3.13.5, Node 24.24.0/npm 11.21.3, reused exact-pinned environment, working-tree candidate based on `ab7a065`: 1513/1522 regressions passed (676 tools, 761 backend, 85 frontend; nine skips, zero failures/errors). All eight automated non-Docker workspace gates passed, including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain; no clean-install or native runtime qualification is claimed.

[ADR-112](ADR-112-held-owner-restart-effect.md) adds the one-shot held effect closure and separate explicit owner restart command. The metadata-only CLI remains unchanged; no standalone claim, lease reset or inferred applied state.
