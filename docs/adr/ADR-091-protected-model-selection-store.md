# ADR-091 — Protected owner-scoped desired model selection store

- Status: Implemented (H05a2; local POSIX host-only)
- Date: 2026-12-30
- Extends ADR-090 and C07/ADR-009; does not alter H04 authority or H02 observation.

## Decision

A trusted terminal caller supplies a dedicated private root and independently
selected expected scope, never taken from the edit document. Explicit
initialization creates a fresh private directory and exclusive files, one
SQLite database and a completion marker binding exact scope, random store
identity, OS owner and directory device/inode. The current OS owner (real
and effective UID equal) is the local authorization boundary; there is no
browser route or delegated user identity. A same-owner trusted caller is
not an adversary this mechanism claims to withstand. Root ownership and
mode, ancestor links, regular single-link private files, marker bytes and
database binding must match. Copied root or foreign database is denied.
This increment does not enforce global uniqueness of a scope across distinct
owner-provisioned roots; H05a3 must bind the canonical store identity to the
reviewed H04 authority, never resolve by an untrusted root choice.
Windows fails closed until a separate ACL mechanism is reviewed; its pure
contract and unsupported-platform denial remain testable.

Use SQLite rollback journal, full synchronous writes, exact version/schema
and bounded validation of a contiguous append-only selection audit plus
current head. Init writes revision zero (disabled), never observed absence.
Read-only opens never create/repair a database; missing or incomplete roots
are unavailable, not an inferred default. Edits use BEGIN IMMEDIATE and
compare current revision with the strict H05a1 expected revision. Append
audit and advance head in the same transaction; matching no-op is not an
edit, stale no-op is denied. Lock contention, malformed schema/history,
foreign scope and invalid configuration fail closed. Audit entries are
ordered by revision; local wall-clock timestamp is informational. At 4096
effective edits the store fails closed without pruning (8 MiB DB limit);
a future explicitly reviewed migration/export policy may extend this.
No reset/restore operation, silent adoption or rollback of authority.

This is protected owner-owned state, not signed tamper-proof evidence:
a trusted owner can rewrite both files or restore old coherent database
bytes in place. No anti-rollback or trusted-time claim; future applied-state
authority must independently bind reviewed revisions and generation.
Never put this root in an agent/container mount, H04 authority, H02 registry
or shared writable location. Windows ACL, unusual filesystems, power loss
durability and live service qualification are unassessed.

The fixed terminal CLI accepts init/show/edit/history only. Edit reads
bounded JSON from stdin. Output never reflects scope, root, binding,
credentials or raw errors. History is local management information, not
portable effectiveness evidence. No deployment, credential, budget,
approval, real route, Docker or network effects. ADR-088's bundle integrity
gap still blocks managed apply/restart until H05a3.

## Validation

Thirteen new focused tests on Linux Python 3.13.5; combined H05 contract/store
and CLI suite 21/21. Actual independent process CLI reopen, scope conflict,
redaction, private root copy/foreign DB denial, link/mode/sidecar denial,
malformed schema/audit, busy and concurrent CAS, rollback, no-op, history cap,
no socket/process effects and Windows-denial simulation. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on f01928d: 1200/1209 regressions (372 tools, 752 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.

Exact preceding H05a1 CI 52856956275 passed five of six required jobs; PS5.1
retirement adapter failure remains open, PS7 equivalent passed. No required
gate waiver. New exact hosted CI and Windows ACL/live qualification pending;
macOS advisory unscheduled. H05a3 next.

Exact H05a2 hosted run 52872198866 at 2a2e3fc passed all six required jobs.
Both Windows lanes ran 372 tools (75 skips) and 752 backend (127 skips),
zero failures/errors; retirement adapter and unsupported-platform denial
passed both. No historical intermittent root-cause claim or gate waiver;
macOS advisory unscheduled. H05a3a follows in [ADR-092](ADR-092-canonical-model-authority-join.md).
