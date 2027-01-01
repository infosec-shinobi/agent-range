# ADR-106 — Explicit owner adoption and historical applied baseline

- Status: Implemented (H05c2c2, controlled terminal workflow; actual runtime qualification pending)
- Date: 2027-01-01
- Extends ADR-088, ADR-098, ADR-101, ADR-104 and ADR-105.

## Decision

Use explicit trusted-local-owner adoption rather than inventing causality for
v4 uncertain claims. A v4 claim does not bind the generated H04 lease, so even
a matching healthy deployment may originate from a separate H04 start.
The owner may deliberately adopt the exact verified current deployment as a
historical applied baseline, not certify the claimed operation executed it.

```sh
python -m tools.model_operation_journal --registry /private/registry upgrade-reconciliation lab-one
python -m tools.model_operation_journal --registry /private/registry preview-reconciliation lab-one \
  OPERATION_ID --selection /private/desired --desired-revision 1 --expected-revision 3
python -m tools.model_operation_journal --registry /private/registry adopt-observed lab-one \
  OPERATION_ID --selection /private/desired --desired-revision 1 --expected-revision 3
```

The example assumes the exact v4 uncertain claim, desired revision 1 and
scoped journal revision 3. Upgrading explicitly and atomically adds v5
adoption storage; no event, witness, lease or authorization changes occur.
Preview stays read-only on v4/v5; adoption requires v5. Existing v1–v4
read/review/confirm/apply semantics and explicit migrations remain supported.
The adoption command takes no imported preview, observed-state payload,
generation, lease, provider, credentials or Docker arguments. It conducts
its own complete independent reconciliation, checks exact current claim,
both revisions, original review witness, canonical desired/sealed authority
and pinned manifest. Only a reserved, complete, all Docker-healthy matching
inventory qualifies. No failed, missing, stale, corrupt, foreign, partial,
unreserved or nonhealthy observation closes the claim.

Under the same registry flock, journal write transaction and held desired
and approval contexts, append one terminal owner_adopted_observation event
plus its private adoption row. Record exact generation and lease, a
domain-separated digest of registration/manifest/resource IDs/service
states, and a commitment joining the terminal event and original review
witness. Reject duplicate leases, missing/extra/mismatched adoption rows
and invalid phase transitions on full retained history validation. Reinspect
the exact fixed Docker inventory and compare digest, revalidate storage,
authority, manifest and monotonic freshness immediately before commit.
Commit the event and adoption record atomically under the held contexts.
No deployment, removal, lease clearance, provider request, desired edit,
approval change or budget reset. Only this explicit terminal state removes
the uncertain-claim managed exclusion; ordinary replay/abandonment is denied.
No restart or rollback effects are enabled.

A successful response reports recorded_applied_revision and
applied_state_source=owner_adopted_observation, lease_attribution=not_recorded.
Scoped v5 history exposes ordered applied_history and last_adopted_revision
with the same historical source, not private IDs/digests. Top-level
applied_revision remains null: neither history nor adoption proves the
currently running configuration or actual security control effectiveness.
Any denied/interrupted attempt leaves the caller responsible for reopening
history: commit acknowledgement can be lost. A caught failure after commit
attempt reports adoption_commit_unknown; interruption exit 130 also requires
history inspection, never implicit retry. The journal remains authoritative.

## Boundaries and next implementation

Only matching observations can be adopted; a claim with no current ready
matching deployment remains unresolved even when no lease/resources exist.
H05c3 must design explicit no-current-deployment recovery separately before
allowing retry, and use freshly joined historical adoption evidence for
restart/rollback eligibility. No historical baseline is itself permission
for effects. No automatic recovery, cleanup or release occurs on ambiguous
observations. A changed desired revision, approval or generation may strand
an uncertain claim; deliberate operator recovery policy remains future work.

ADR-088/105 limits remain: pinned render, sealed staged role bytes and
repeated inventory equality cannot attest running images, prove historical
causality, prevent coherent trusted-host rewrites or eliminate external
Docker TOCTOU. Native Windows ACL, real Docker/Desktop and crash/power-loss
qualification remain open. All checks are explicit opt-in synthetic-only;
offline operation without an LLM stays the default.

## Controlled validation

Tests exercise explicit v4-to-v5 upgrade with retained uncertainty and
witness, both gateways, independent out-of-band start adoption, nonzero
approval/usage retention, v5 read-only preview, stale/foreign/changed desired
and noncandidate denial, atomic record rollback, inventory drift, lost
commit acknowledgement, malformed history, replay denial and restart
review without execution. Native acceptance remains in the validation backlog.

[ADR-107](ADR-107-explicit-empty-state-claim-recovery.md) implements v6 explicit exact current-empty recovery; the adoption history is preserved and no historical absence/causality is inferred. Changed desired/approval recovery remains separate.
