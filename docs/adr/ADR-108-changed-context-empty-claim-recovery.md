# ADR-108 — Changed-context empty claim recovery

- Status: Implemented (H05c3a2, controlled workflow; actual runtime qualification pending)
- Date: 2027-01-01
- Extends ADR-088, ADR-101, ADR-106 and ADR-107.

## Decision

An owner can acknowledge current absence even if the desired selection
has moved on or the reviewed synthetic approval has been revoked. This is
a non-effecting terminal decision, not an exemption to approval or a
historical conclusion. Provide a separate command and an explicit atomic
v6-to-v7 history upgrade; existing v6 recovery and v5 adoption remain
available on v7.

```sh
python -m tools.model_operation_journal --registry /private/registry upgrade-changed-recovery lab-one
python -m tools.model_operation_journal --registry /private/registry recover-changed-empty lab-one \
  OPERATION_ID --selection /private/desired --desired-revision 1 \
  --current-desired-revision 2 --expected-revision 3
```

The example assumes the original claim was reviewed at desired revision 1
and journal revision 3, and current desired revision is 2. A revoked
approval alone can use equal original/current desired revisions. Unchanged
context is denied; use ADR-107 instead. There is no separate imported or
cached preview; the decision performs its own complete fresh inspection.

Require the exact scoped original claim/review witness, original historical
synthetic desire in the same validated store, explicit current desired and
journal revision CAS, same canonical registry/root/binding, provider,
generation, daemon/project, and exact original sealed bundle. The protected
historical approval row must still match the original configuration and
must be active or revoked; a real approval, missing row, unsealed/corrupt
bundle, substituted registration or generation change is not recoverable
by this command. The historical checker is not used by any effect or
ingress path. Current approval continues to be required wherever effects
are permitted.

A reserved lease is denied before engine access. Under the same registry
lock, journal write transaction, desired and profile authority contexts,
perform two strict fixed H04 unreserved preflight inspections, with
freshness and held-state revalidation. Foreign, overlapping, competing
reserved or ambiguous resources deny. No mutation to Docker, lease,
manifest, intent, authority, identity, credentials or usage is allowed.
Record one owner_acknowledged_changed_context_empty event and one private
domain-separated commitment joining terminal event, original review
witness, generation, current desired revision, approval state and exact
empty inventory digest. Validate the entire journal before commit; retain
prior recovery and adoption history. History returns sanitized old/current
revisions and active/revoked disposition, never private IDs or digests.
Past effect remains unknown, applied revision null, no automatic retry,
and any next effect requires new normal review and confirmation. A lost
commit acknowledgement requires reopening history, not guessing rollback.

## Limits and next increment

This is controlled synthetic-only POSIX owner workflow implementation,
not native Docker, Windows ACL, provider, or runtime qualification. The
trusted-host and coordinated storage rewrite limits of ADR-088 still apply;
no signature or immutable external attestation is introduced. Native
qualification and intermittent Windows fixture investigation remain in the
validation backlog. H05c3a is complete; split H05c3b restart into small
increments: b1 read-only exact restart eligibility with historical adopted
baseline and current approval/seal/lease, b2 explicit reviewed and confirmed
restart effect and independent post-effect reconciliation. No restart
effects are enabled by this ADR.

[ADR-109](ADR-109-exact-read-only-restart-eligibility.md) implements H05c3b1
read-only exact adopted-baseline/current-state eligibility. H05c3b2 reviewed
and confirmed restart effects remain next; no automatic lifecycle action
follows from recovery history or an eligibility result.
