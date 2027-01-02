# ADR-115 — Read-only rollback source assessment

- Status: Implemented (H05c3c1a; source only, no target plan or effect)
- Date: 2027-01-02
- Extends ADR-105, ADR-109 and ADR-114.

## Decision

Implement rollback source assessment before fresh target planning (H05c3c1b),
separate strong review/confirmed effects and independent terminal disposition.
A prior desired revision or registered generation alone is never a target.
Never restore revoked approval, retired credentials or spent budgets.

```sh
python -m tools.preview_model_rollback --registry /private/registry --selection /private/desired --scope lab-one --desired-revision 1 --expected-revision 4
```

Use actual scoped revisions. Accept no target IDs, imported previews, credentials
or Docker arguments. Reuse ADR-109/114's private held source context, not a public
restart summary. Require latest initial/restart-adopted history and original
first-apply lineage, exact current canonical desired revision, approved seal,
registered generation/lease, pinned manifest and twice-inspected owned inventory.
Revalidate storage, authority and monotonic freshness under held contexts.
Uncertainty anywhere in the registry, pending scoped operations, stale revisions,
changed/partial/foreign resources, corrupt/missing manifest and revoked or
substituted authority deny. Complete stopped/unhealthy sources retain separate
readiness labels. This is not recovery for a missing or broken source.

No writes, migration, target selection, staging, approval, review, confirmation,
lease/manifest change, cleanup, provider request or usage reset occurs.
The generic rollback path remains blocked; this is not a complete rollback plan.

## Output and next boundary

Report source_reviewable_target_required with current gateway/revisions and
historical source, complete inventory and separate health. Target is not_selected,
target generation fresh_generation_required, target approval new_approval_required
and target plan not_recorded. Applied revision is null, execution blocked,
operation not recorded, attribution not established and runtime/control
qualification unassessed. No paths, generation/lease/resource/operation IDs,
keys, digests or raw errors leave the command. Fixed CLI exits: success 0,
denial 1, syntax 2, interruption 130.

H05c3c1b must resolve protected fresh target configuration/generation provenance,
new approval and desired revision bound to source, and specify authority,
enrollment and lease ordering. No target is accepted or approved by this result.
Later review, confirmation, uncertain effects and reconciliation must freshly
revalidate both sides. Never treat this result as a reusable token or turn
rollback into same-generation restart. Preserve offline defaults, Python 3.13
minimum/3.14 preferred and synthetic-only owner management. Native Docker/Desktop,
provider, Windows ACL, physical durability and external daemon TOCTOU limits
remain unchanged.

## Validation

Twelve controlled tests cover both providers, initial and restart-adopted source,
stopped readiness, uncertainty, stale/changed desired, revocation, corrupt
manifest, expiry, error/argument redaction and read-only storage/commands.
Shared ADR-109/114 regressions remain independent coverage. Native qualification
is separate; Windows intermittents remain open and macOS advisory until the
January–February review.
