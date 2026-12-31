# ADR-098 — Protected operation journal without lifecycle authorization

- Status: Implemented (H05c1b1, controlled host-only journal)
- Date: 2026-12-31
- Extends ADR-009, ADR-091, ADR-092, ADR-096 and ADR-097.

## Decision

Create a fixed private companion directory, management-operations, under the
existing trusted H04 registry. Explicit owner initialization only; no automatic
creation, migration, repair, retention deletion or alternate journal path.
Require the existing nonroot POSIX owner boundary including real/effective UID
match, existing registry lock and validated root/DB/lock paths. Recheck disjoint
registry/profile paths for all registered roots; the journal must not be mounted
with any H04 authority or role files. Windows fails closed pending actual ACL
design and qualification.

Use one separate rollback-journal SQLite database and exclusive completion
marker. Bind the marker to a random journal identity, owner UID, exact registry
root/DB/lock and journal root/DB path/device/inode. Private regular single-link
files, protected directories, bounded marker/DB, no WAL or unexpected schema,
and exact marker bytes are required on each open. Interrupted initialization
remains unavailable; never adopt a partial or copied store. No H04 registry,
desired-selection or approval schema change. All operations take the existing
nonblocking registry lock first, query-only registry transaction, then
read-only or BEGIN IMMEDIATE/full synchronous journal transaction. No engine
access, model invocation, approval, budget, desire or lease changes.

The current registered scope and its authority binding/root are independently
resolved by the trusted host. Create a fresh random opaque operation identifier
for an internal unreviewed apply/restart draft only. Its provider is the
registered provider, not a caller-selected target; proposed desired revision
is bookkeeping, not verified current intent. No rollback draft until applied
history exists. No public draft creation endpoint or CLI; H05c1b2 integrates
the actual trusted fresh preview and separate explicit confirmation. The only
allowed phases in this schema are draft_not_reviewed and abandoned; no
confirmed, executing, applied, failed-recovery or effect transition exists.
Abandon requires the same scope, exact operation ID and expected scoped
journal revision; it performs no resource cleanup or release. One pending
draft per scope. Duplicate ID, stale CAS, wrong scope, terminal replay, lock
contention and malformed history deny without retry.

Persist immutable event rows with global private contiguous sequence plus
per-scope contiguous revision, fixed operation fields and informational local
wall-clock time; update private global head in the same SQLite transaction.
Validate the entire bounded history before every read/write, including exact
draft-to-abandoned transition, retained authority identity for each scope,
duplicate IDs and unresolved drafts. Per-scope revision (not global head)
and only matching scope event summaries are returned. Limit to 4096 events
and 32 MiB DB; authority root strings are bounded to 2048 UTF-8 bytes. Reserve
one remaining event for every unresolved draft, so reaching the event cap
never prevents its abandonment. No silent pruning or reset.

Output includes only opaque operation IDs, fixed phases/actions, provider,
proposed desired revision, scoped journal revision, blocked execution and
null applied revision. No raw paths, scope labels, registry/daemon/lease IDs,
authority binding, keys, commitments or raw errors. The journal is not a
portable evidence or approval authority, nor tamper-proof against the trusted
owner rewriting/restoring coherent files. Native crash/power-loss, filesystem
and Windows ACL qualification remain pending. H05c1b2 must explicitly bind
the exact private fresh canonical preview, seal and resource witness before
confirmation; H05c2 separately revalidates at the effect boundary and owns
applied history and interrupted-operation handling.

## Terminal workflow

```bash
python -m tools.model_operation_journal --registry /private/registry init
python -m tools.model_operation_journal --registry /private/registry history lab-one
python -m tools.model_operation_journal --registry /private/registry abandon lab-one YOUR_OPERATION_ID --expected-revision 1
```

Use the actual privately owned existing registry, scope and scoped journal
revision. Initialization alone changes no gateway selection/deployment. Until
H05c1b2 there is no operator-facing draft or confirm command.

## Controlled acceptance

Twenty-one new cases, 92 combined focused regressions: explicit initialization,
read-only reopen, actual local durable events, both registered providers,
scoped history/CAS, foreign and terminal replay denial, concurrent draft and
abandonment, registry/SQLite contention, exact registry DB/lock and journal
DB/root identity, linked directory, hardlink/mode/WAL denial, interrupted
initialization, atomic failed-append rollback, corrupt schema/phase/history,
history cap/reserved terminal event, ID collision, authority substitution,
overlapping profile path, fixed CLI and unsupported-platform denial.
Actual independent local SQLite and protected files, no Docker/real provider,
no deployment permit and no authorization/budget reset.

Independent OS-process smoke with registered controlled fixture: initialize,
create internal draft, reopen via CLI history, abandon at scoped revision 1,
reopen both retained events at revision 2 and deny repeated abandonment at
the current revision. All outputs report blocked execution.

H05c1b2a [ADR-099](ADR-099-exact-private-operation-review.md) adds the explicit v2 journal upgrade and exact fresh private reviewed witness. This is not confirmation or runtime authorization; H05c1b2b and H05c2 remain separate.

H05c1b2b [ADR-100](ADR-100-explicit-owner-operation-confirmation.md) adds the explicit v3 phase upgrade and fresh exact one-shot owner confirmation. Confirmed records remain non-effecting; H05c2 must revalidate independently at effect entry.
