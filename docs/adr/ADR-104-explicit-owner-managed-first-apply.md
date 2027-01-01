# ADR-104 — Explicit owner-managed first apply

- Status: Implemented (H05c2b2, controlled terminal workflow; actual runtime qualification pending)
- Date: 2026-12-31
- Extends ADR-088, ADR-097, ADR-100, ADR-101 and ADR-103.

## Decision

Enable the explicit trusted local owner operation, not a dashboard API,
agent tool, default launch or automatic deployment. Extend the existing
operation journal CLI:

```sh
python -m tools.model_operation_journal --registry /private/registry apply lab-one \
  OPERATION_ID --selection /private/desired --desired-revision 1 --expected-revision 2
```

The example assumes a v4 journal, canonical enrolled desired store and
approved sealed synthetic registration, prior exact review and separate
owner confirmation, with desired revision 1 and scoped journal revision 2.
Use the actual opaque operation ID and revisions from that scope's review
and confirmation. The command is not the review or confirmation step. It
accepts no provider, generation, daemon, lease, manifest, raw observation,
credential, arbitrary Compose arguments or real upstream. No journal
initialization/upgrade, selection change, approval, restart or rollback
occurs implicitly. No standalone claim command.

The owner call uses the existing private effect-entry coordinator exactly
once, checks the committed claim and exact held entry, then invokes the
zero-argument private start. The H04 registry/desired/approval transactions,
current sealed role checks, explicit registry write transition, durable lease
CAS, pinned Compose path and pre/post-inventory checks remain those of
ADR-103. No second deployment implementation or retry. The underlying
trusted Engine discards Compose stdout/stderr and bounds command runtimes.
No raw H04 observation or exception is returned by this command.

## Closed result and interruption contract

The attempt envelope has fixed schema version 1, kind
model_gateway_managed_apply; it reports only status, outcome, reason,
claim_state, opaque operation ID, gateway, desired/journal revisions and
phase (the latter five are populated only after locally confirmed claim
commit). applied_revision is always null; runtime_qualification and
control_effectiveness are always not_assessed. The envelope is not the
journal, an imported witness, a reconciliation decision or a permit.
Claim state describes this invocation, not global absence/presence of a claim:

| Claim state | Status | Outcome | Exit |
| --- | --- | --- | --- |
| not_attempted | denied | denied | 1 |
| commit_unknown | reconciliation_required | claim_commit_unknown | 1 |
| committed | reconciliation_required | start_uncertain | 1 |
| committed | reconciliation_required | start_returned | 0 |
| any of the above | denied or reconciliation_required, based on claim state | interrupted | 130 |

The local attempt tracker is set to commit_unknown immediately before
leaving the claim write transaction, and only a normal transaction context
exit advances it to committed. Earlier failure deliberately does not imply
global absence of a prior claim. A failed or interrupted commit
acknowledgement cannot prove rollback; report unknown (no asserted phase
or revision), perform no effect and do not retry. Reopen trusted history and
inspect independently. A known committed claim remains effect_claimed_uncertain
even when the capture expires before the private handoff, the start fails,
or context exit is interrupted. No automatic claim/lease cleanup, abandoned
claim, inferred deployment success or applied revision.

A normal start return means the existing H04 path returned its bounded
post-effect inventory, not independently confirmed readiness, actual
runtime qualification or successful application of managed desired state.
Exit 0 denotes only this invocation returned normally; every known or
possible claim requires reconciliation. Do not rerun the apply command or
use exit 0 as a readiness or control-effectiveness gate. H05c2c owns
independent reconciliation and retained applied history, H05c3 restart and
rollback. Direct H04 owner commands remain separate.

The public apply boundary allowlists known fixed denial reasons, maps all
other exceptions to a fixed unavailable reason, and intercepts keyboard
interruption with a fixed result. Journal CLI argument errors use fixed
diagnostics rather than echoing malformed values; normal syntax errors
exit 2. No raw path, generation, lease, role key, daemon, witness, SQL error,
subprocess arguments, traceback or provider text is included in an apply
result. A process kill or power loss cannot guarantee an output; the
durable protected journal and registry are authoritative, not stdout.

## Controlled acceptance and limitations

Actual protected SQLite/filesystem and fake Docker engine exercise the
public Python/CLI for both synthetic providers, a retained nonzero LiteLLM
budget and unchanged authority bytes, same-scope replay and concurrent
entry, malformed/stale/foreign/unconfirmed/restart/disabled requests,
unsupported platforms, pre- and post-commit freshness expiry, actual
commit with lost acknowledgement, rollback with unknown acknowledgement,
Compose config/up failures, interrupt after an effect, closed redaction and
fixed argument diagnostics. No Docker or external model call is made.
The previous exact sealed integration regressions still apply.

Native Docker/Desktop startup/readiness under held approval, actual
filesystem/process/power-loss interruption, external daemon drift,
Windows ACL support and real provider qualification remain open. Protected
mutation remains non-root POSIX only. Default no-model offline operation,
authorization and budget history, and explicit opt-in policies remain
unchanged.

H05c2c1 adds the independent read-only preview in [ADR-105](ADR-105-read-only-claim-reconciliation-preview.md). A matching ready observation does not establish claim-to-lease attribution or release the claim.
