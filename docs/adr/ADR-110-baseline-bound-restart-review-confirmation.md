# ADR-110 — Baseline-bound restart review and confirmation

- Status: Implemented (H05c3b2a, controlled owner journal workflow; no restart effect)
- Date: 2027-01-01
- Extends ADR-098, ADR-099, ADR-100, ADR-106 and ADR-109.

## Decision and subdivision

Split H05c3b2 into a durable exact restart review/confirmation contract (a),
held restart claim/effect (b), and independent post-effect reconciliation (c).
Implement only (a) here. Existing first-apply and legacy generic restart
review/confirmation semantics remain supported. No new claim or restart
effect phase, lease transition, cleanup, retry or inferred applied state.

```sh
python -m tools.manage_model_restart --registry /private/registry review lab-one \
  --selection /private/desired --desired-revision 1 --expected-revision 4
python -m tools.manage_model_restart --registry /private/registry confirm lab-one \
  OPERATION_ID --selection /private/desired --desired-revision 1 --expected-revision 5
```

Use actual scoped revisions and the opaque operation ID returned by review
(or reopened journal history after an unknown acknowledgement). Each command
performs its own fresh held ADR-109 eligibility join. It accepts no preview,
baseline payload, resource IDs, generation, lease, provider, key, Docker or
Compose arguments. A review is not confirmation; neither is execution.

## Durable equality witness

Use existing v5/v6/v7 journal event and opaque witness storage without a
schema change, migration or rewriting old rows. Append a normal scoped
reviewed_not_confirmed restart event and a private domain-separated
restart-review/v1 witness atomically. Bind journal identity and operation ID,
the exact current restart-plan commitment, the latest scoped adoption event
and private record, and its original first-apply review witness. No raw
private baseline or credentials enter the event or public result.

The new witness uses a distinct domain from generic ADR-099 reviews. New
confirmation requires its exact fresh recomputation; legacy generic restart
reviews cannot be promoted implicitly. Conversely generic ADR-100
confirmation rejects the new witness. A separate future restart effect must
require this stronger contract, not merely action=restart or a public summary.
The journal's existing full history, shape and adoption-commitment validation
still apply. A digest is private equality evidence, not a signature or proof
against coherent trusted-owner rewrites; no new tamper-proof claim.

Confirmation requires the same exact pending restart operation, phase,
desired/provider identity and scoped revision. Capture its private witness
before inventory and compare after reopening the held journal. Recompute
the baseline-bound witness from independently verified current state before
appending confirmed_not_executed. Preserve the review witness and adoption
history; reject stale, foreign, changed, already-confirmed or abandoned
operations. Any state change since review, even an otherwise eligible change
from healthy to unhealthy, requires fresh review rather than silent refresh.
Existing explicit pre-effect abandonment remains available.

## Held context and commit boundary

ADR-109 now supplies a private held restart context. Its public preview
response remains read-only and unchanged. Close only the journal read
transaction before yielding internally; retain the actual registry flock,
read-only registry transaction, canonical desired and current approved seal.
The writer opens BEGIN IMMEDIATE/full synchronous on the existing journal
under that same registry context, checks exact retained history/baseline,
reserves room for later terminal disposition, appends event/witness, and
validates the entire pending journal. No second registry or approval writer
acquisition. The context cannot be reused after exit.

Before commit, perform another independent fixed inventory capture and
recheck resource IDs/states, daemon, pinned manifest, storage identities,
canonical desired, current approved seal and monotonic freshness. Thus the
write path conducts three captures: fresh eligibility, held eligibility
recheck, and precommit recheck. No Docker mutation or model/provider request.
Failure before commit rolls back the event, witness and head together.

Once commit is attempted, caught failure returns restart_review_commit_unknown
or restart_confirmation_commit_unknown. Interruption exits 130 with a fixed
diagnostic. Reopen scoped journal history to determine whether the event
committed; never infer rollback from a failed command or automatically retry.
The result includes only the ordinary closed event summary, fixed
review_kind=exact_adopted_restart, null applied revision and unassessed runtime
qualification. Private paths, witnesses, generation/lease/resource IDs, raw
errors and credentials are not emitted. The opaque operation ID is deliberate
local bookkeeping, not permission.

No approval, credential, desired selection, budget, registry or lease changes.
The current apply path still rejects every restart action, including a new
confirmed restart. H05c3b2b must add an explicit retained restart claim and held
effect contract without reusing the first-start unreserved-lease assumption;
H05c3b2c owns independent reconciliation and retained post-restart history.
Native Docker/Desktop, Windows ACL and crash/power-loss qualification remain
separate; offline defaults, synthetic-only owner scope and advisory macOS
policy remain unchanged.

## Controlled validation

Twenty-six focused cases and 99 combined restart/adoption/recovery cases pass:
both providers, retained nonzero usage, v5/v6/v7 compatibility, legacy-domain
separation in both directions, stale/foreign/replayed and changed requests,
pending-witness substitution, concurrent review/confirmation, abandonment and
fresh IDs, precommit inventory/freshness/append failure rollback, unknown
acknowledgements on both sides of actual durability, CLI interruption before
and after commit, capacity/collision guards, held-context lifetime, closed
diagnostics, absent/unresolved baseline denial and continued effect denial.
These are protected local SQLite and controlled-engine checks, not native
runtime or physical durability qualification.

Linux x86-64/Bash, Python 3.13.5, Node 24.24.0/npm 11.21.3, reused exact-pinned environment, working-tree candidate based on `3d7bb58`: 1486/1495 regressions passed (649 tools, 761 backend, 85 frontend; nine skips, zero failures/errors). All eight automated non-Docker workspace gates passed, including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain; no clean-install or native runtime qualification is claimed.

[ADR-111](ADR-111-private-durable-restart-claim.md) adds explicit v8 storage and the private confirmed restart-claim boundary with retained lease. Existing strong review/confirmation also work on v8 without implicit upgrade; actual effects remain deferred to H05c3b2b2.

[ADR-112](ADR-112-held-owner-restart-effect.md) consumes strong confirmation only through a separate explicit owner attempt and committed v8 claim. Confirmation itself does not execute; independent restart reconciliation remains pending.
