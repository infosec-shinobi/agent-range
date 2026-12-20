# ADR-022 — Native evidence retention boundary and recovery design

Status: accepted for E08.3c (review and current-scope hardening). Native pinning,
migration and deletion are **not implemented**; implementation gates below
must be satisfied before exposing them. E08.4 read-only coverage does not
depend on destructive evidence maintenance.

## Context

F07–F09 operate on the single Lab 01 report in `data/evidence/<run-id>.json`.
The existing settings/pins database and activation revision have this scope.
E08.3a–b add history for native Labs 05–10, whose report and observation
sidecar are saved independently under `data/<lab-id>/{evidence,observations}/`.
The pair may be incomplete during CLI execution, replay or a crash; each file
is individually replaceable and two independent filesystem renames/unlinks
are not a transaction. A validated report pair is local structural evidence,
not immutable storage, a signature, or production assurance.

The dashboard cross-process marker serializes Autopilot, Free Lab operations
and legacy retention. Direct native CLI runners and the independent Trace
Explorer do not all participate in that protocol. A marker check alone cannot
prove that a native run is not being written. A current-manifest mismatch
also makes an old native pair unavailable to the current native reader; it
does not make the evidence garbage. Reusing F08's single-file unlink or
counting native files as independent runs is therefore unsafe.

## Decision now

- Keep legacy settings, activation revision, pins, preview, cleanup, audit and
  storage counts scoped to Lab 01. No automatic migration or new policy
  default; legacy pins still mean the corresponding Lab 01 run only.
- Use composite `(lab_id, run_id)` for all multi-lab read decisions. In
  particular legacy list/coverage and archive detail/export/pin must never
  confuse a native latest run with a historic Lab 01 run of the same ID.
  The new legacy detail route `GET /api/v1/evidence/{run_id}/detail` explicitly
  selects Lab 01; Autopilot remains latest-run oriented and checks the expected
  lab before rendering. Global operation blocking remains conservative even
  when a different lab is active.
- Settings explicitly labels legacy scope and native data excluded from both
  manual and automatic cleanup. No native pin, policy edit, activation,
  quarantine, purge, raw download or delete endpoint exists.
- Do not let native completion trigger legacy automatic cleanup. Legacy
  automatic cleanup still runs only after accepted Lab 01 completion.
  No native pair is deleted under existing settings even if IDs collide.

## Future design (implementation gated)

### Identity, units and policy

Keep a versioned native policy namespace, initially disabled and explicitly
opted in **per lab**, separate from legacy revision/activation. Do not copy
existing policy values or activation; preserve F07–F09 v1 reads and writes.
Use a separate metadata table keyed by the allowlisted lab ID and exact
nonzero lowercase 32-hex run ID, with unique composite key. Native pin
changes must validate the pair on creation, be revisioned/serialized with
maintenance, and be independent of Lab 01 pins. A pin identifies a logical
run, not either filename. Keep orphaned pin records visible for reconciliation;
do not silently discard protections after failed cleanup.

Rank whole validated run pairs per explicitly selected lab by UTC finish
time and run ID, count one run and the bytes of both files. Keep independent
failed/error and pinned protection, and always protect unconfirmed completion,
uncertain cleanup, linked files/directories, active runs and retained recovery
markers, incomplete/orphan/stale-manifest pairs and other unverifiable data.
Count protected pairs in totals even when ineligible; failures, stale data,
quarantine and invalid entries must not be conflated with available validated
history. No cross-lab quota or eviction in first implementation.

### Storage and mutation protocol

Prefer a versioned committed run bundle (one owned directory per composite
identity, containing report and sidecar plus a small versioned state record).
Publish a complete bundle by same-filesystem atomic directory rename after
writing and validating both files; stage privately with exclusive names.
Require durable commit metadata, file flush and directory sync where supported;
document tested filesystem/OS guarantees, fail closed where unsupported.
Do not overwrite an existing identity. Existing split pairs stay readable,
not eligible for automated deletion until explicitly migrated by the reviewed
tool. Migration is opt-in, idempotent, verifies both files and manifest under
writer exclusion, fingerprints bytes, stages a bundle, compares exact
contents, commits alias/index state, and only then considers retiring original
copies via the same reviewed quarantine protocol. Unknown/changed/invalid
pairs remain untouched. Do not lose historical identity or silently update
manifest/report bytes. Old readers that do not support bundles are a version
compatibility risk; make downgrade/migration implications explicit before
activation.

Require a cooperating writer exclusion protocol spanning dashboard-managed and
all native CLI writers, migration, pin/storage transactions, readers including
the independent Trace Explorer, and maintenance. Lock acquisition order is
documented and tested; do not acquire settings DB while waiting for the
dashboard marker. The dashboard must pass ownership to its native child
without the child reacquiring an exclusive parent lock. Readers must either
hold a compatible lease or use a durable committed-state check; never render
a partially staged, quarantined or recovering bundle. No destructive
maintenance against uncoordinated writers or arbitrary CLI output paths.
The local trusted-host assumption remains; do not promise adversarial
filesystem protection or remote/distributed locking.

### Preview, quarantine, and recovery

Use fixed lab roots, no caller paths. Preview is read only and bounded; no
partial successful plan after entry, candidate, byte, or journal budgets
are exceeded. Fingerprint the bundle and each file (owning directory and
file identity, regular single-link files, digest, size and current manifest
contract). Bind the exact policy revision, lab scope, composite pins, source
fingerprints, eligible IDs, protections and operation state to the preview
token. Reject stale confirmation with 409. Use separate activation for each
policy revision. Preview also reports staged/quarantined/recovery counts and
bytes, not only active history.

Manual confirmation must recheck ownership, lock, pins, policy, source
identities/digests, current native validation and the exact candidate list
before each mutation. Initially support manual **quarantine**, not immediate
permanent deletion: write a durable intent with composite ID, operation ID,
source/destination state and fingerprints; move the whole committed bundle to
a fixed same-filesystem quarantine root by atomic rename; verify existence
and identity; durably record quarantine acknowledgement. Source and destination
must not already conflict. Do not use a pair of independent unlink calls.
Quarantine is explicitly non-history but recoverable, with byte totals and
pending states; retention is not disk-space reclamation until purge. Restore
requires a separate reviewed confirmation with identity and destination
absence checks; never overwrite. Permanent purge is later, separate explicit
review after the quarantine window, and must be bounded, scoped, audited,
and recoverable as an interrupted purge. Automatic native quarantine is later
still, only following accepted completion and current opt-in revision.

| Durable state | On restart |
| --- | --- |
| Intent, original intact; quarantine absent | Retry only after revalidation and fresh review, or abandon intent without mutation. |
| Intent, matching quarantine exists; original absent | Reconcile quarantine acknowledgement; do not recreate or delete files automatically. |
| Both exist, neither exists unexpectedly, mismatch, or inaccessible | Mark recovery required, block mutations, preserve available data and request inspection. |
| Quarantine acknowledged | Exclude from active history/coverage; show restore/purge eligibility separately. |
| Purge intent with incomplete terminal audit | Report explicit uncertainty and verify file state; never claim removal based only on the intent. |

Persist sanitized mutation events (composite identity, policy revision,
operation ID, state/outcome, UTC timestamp, bounded reason); do not log raw
report data or user filesystem paths. Store intent before mutation, durable
acknowledgement after, retain an incomplete journal or marker on ambiguous
failure. Do not reuse F08's unconditional marker release for uncertain
multi-file work. Recovery does not remove a lock simply because a process
died. Expired pins must not be inferred from missing files.

### Implementation gates (future backlog, not counted new work packages)

1. **Coordinated publication/reads and migration design proof:** fixed roots,
   exclusive writer ownership and committed-bundle contract across six
   runners, CLI and dashboard, Trace Explorer, readers and tests. Fault
   injection between every staging/commit step; same-ID cross-lab collision,
   stale contract, symlinks/junctions/hardlinks, altered identity/digest,
   missing sidecar, concurrent writers, restart. Test on Linux, Windows and
   macOS on supported local filesystems; unsupported storage remains read-only.
2. **Read-only native policy preview and composite pins:** no cleanup;
   prove existing settings/activation and legacy pins unchanged after
   upgrade/restart/downgrade. Validate per-lab count, both-file byte totals,
   invalid/uncertain protection, stale token, locks, API scope and UI labels.
3. **Manual pair quarantine and restore, recovery first:** disposable fixtures,
   interruption before/after intent, move/acknowledgement, audit/storage
   failure, existing destination, concurrent reads/downloads, active runner,
   stale previews, interrupted rollback and repeated recovery. Verify both
   bytes and identity, exact audit state and no false success after restart.
4. **Opt-in purge and only then automatic enforcement:** explicit destructive
   confirmation, quarantine age, partial purge/recovery and byte reclamation
   checks; automatic activation revision, disabled default, no native
   participation from existing legacy settings. Independent browser and
   cross-platform verification before enablement.

The implementation path is deferred beyond the E08 historical integration
review; it may be scheduled as separate maintenance increments after the
read-only coverage and lab visualization work. No claim of transactional
pair deletion or production-grade durability is made by this ADR.
