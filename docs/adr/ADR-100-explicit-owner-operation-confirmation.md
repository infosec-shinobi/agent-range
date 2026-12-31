# ADR-100 — Explicit owner operation confirmation without effects

- Status: Implemented (H05c1b2b, controlled host-only confirmation)
- Date: 2026-12-31
- Extends ADR-088, ADR-097, ADR-098 and ADR-099.

## Decision

Complete H05c1 by adding a separate trusted terminal confirmation of one
pending reviewed operation. Require the opaque operation ID, actual scope,
canonical desired store, exact desired revision and exact scoped journal
revision. Derive action, provider and witness from the private reviewed
record, not arbitrary client-supplied preview or resource data. Confirmation
is not execution, runtime qualification, an applied state, a deployment
lease or permission to use a provider. No dashboard endpoint is introduced.
The default remains offline/no LLM and only synthetic gateway apply or
same-generation restart can be reviewed or confirmed.

Explicitly upgrade the validated v2 operation journal to schema version 3
using a separate owner command. The phase contract changes, not the table
layout; atomically advance SQLite user_version while preserving all rows,
witnesses, opaque IDs, scope revisions, global head, marker and DB file
identity. V1-to-v2 remains a distinct operation. V1 and v2 history and
abandonment remain supported; v2 review is still possible, confirmation
requires v3. Unknown versions or a confirmed event in v2 deny. An unreviewed
draft cannot be confirmed; abandon it and perform a new fresh review.
No implicit migration, repair, recovery, retention deletion or replay.

Read-only precheck under the registry lock rejects stale journal/desired
revisions, wrong scope/ID, legacy draft, already confirmed and terminal
records, and full history before daemon queries. Capture the exact pending
reviewed event, witness, binding and private registry/journal marker identity.
Release that transaction before the independent fresh lifecycle preview to
avoid lock inversion. The preview holds the registry, desired and current
approval/seal contexts open while the journal write transaction rechecks
the current scoped CAS, pending event, witness and storage identity. Compare
the fresh domain-separated equality commitment to the retained witness with
constant-time digest comparison; check the recorded gateway matches the
actual preview. A changed registration, canonical authority/store, role
seal, desired revision, lease or resource inventory cannot authorize
confirmation. An independent new monotonic capture must remain fresh after
append and before commit; stale/negative/nonfinite age rolls the append back.
The review's historical wall time is informational, not an authorization
TTL; confirmation always uses a new capture and explicit current CAS.

Append exactly one confirmed_not_executed event with immutable operation
fields, incremented global head and scoped revision in the same
full-synchronous journal transaction. Retain the original review witness.
The current active operation is still pending, now confirmed; repeated
confirmation denies even with the newest revision. A confirmed operation
may be explicitly abandoned before any effects; retain all events and the
original witness. Preserve one abandonment slot per unresolved operation;
a confirmation that would consume reserved capacity denies. Strict history
validation requires review -> confirmation -> abandonment or
review -> abandonment; no confirmation of a draft or terminal event.
There is no execution entry, automatic retry, lease/credential/authority/
budget/selection modification, Docker mutation or model request.

Only allowlisted existing summary fields and the new phase are exposed,
with execution blocked, applied revision null and runtime qualification not
assessed. No commitment, seal, path, resource identity, credentials or raw
exception appears. As in ADR-099 the trusted owner can coherently rewrite or
restore their own private stores; the digest is not a signature or proof
against that owner. External Docker changes are not atomic with SQLite
storage, and ambiguity after commit requires inspecting retained history,
not automatically retrying a confirmation.

H05c2 must independently resolve and compare the exact confirmed witness
immediately before effects under one trusted coordinator, preserve the
H04 lease and durable operation claims across interruption, deny replay
and reconcile uncertain state without resetting authority or budget.
Actual Docker/Desktop, native filesystem/power-loss, Windows ACL and
provider qualification are still outstanding.

## Terminal workflow

For an existing owner-initialized v2 journal:

```bash
python -m tools.model_operation_journal --registry /private/registry upgrade-confirmation lab-one
python -m tools.model_operation_journal --registry /private/registry review lab-one --selection /private/desired --action apply --desired-revision 1 --expected-revision 0
python -m tools.model_operation_journal --registry /private/registry confirm lab-one YOUR_OPERATION_ID --selection /private/desired --desired-revision 1 --expected-revision 1
python -m tools.model_operation_journal --registry /private/registry history lab-one
python -m tools.model_operation_journal --registry /private/registry abandon lab-one YOUR_OPERATION_ID --expected-revision 2
```

Use actual private paths and current revisions; if a review already exists
do not create another. For a v1 journal use ADR-099's explicit upgrade first.
For confirmed records, abandon only through the explicit pending operation
command; there is no runtime cleanup implied.

## Controlled acceptance

Twenty focused cases: malformed requests, explicit migration, retained
witness/history, apply and Bifrost restart, no effects or secret output,
resource drift, journal/desired CAS and repeat confirmation, legacy drafts,
foreign scope, shape-valid witness and gateway tampering, revoked approval,
changed desired revision, replaced selection DB, stale/nonfinite age,
interrupted append, concurrency, abandonment or witness modification
between precheck and fresh preview, capacity, corrupt transition/downgrade,
CLI and fresh v3 review, coordinated role key tampering. Local protected
files and SQLite with controlled daemon inventory; no actual runtime
qualification.

H05c2a [ADR-101](ADR-101-private-effect-entry-and-uncertain-claim.md) adds the explicit v4 phase upgrade and a private lock-held fresh witness/uncertain claim context, without effects. H05c2b owns shared H04 mutation and H05c2c independent reconciliation.
