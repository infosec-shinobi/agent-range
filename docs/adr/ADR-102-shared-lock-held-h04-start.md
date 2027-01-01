# ADR-102 — Shared lock-held H04 start primitive

- Status: Implemented (H05c2b1a, controlled direct H04 path only)
- Date: 2026-12-31
- Extends ADR-088, ADR-094 and ADR-101.

## Decision

Split H05c2b1 into two independently verified increments. H05c2b1a extracts
the existing first-start effect path from the self-locking Registry.start
wrapper; H05c2b1b will join the sealed, held approval context and explicitly
transition the exact read-only registry connection after the durable H05
claim. H05c2b2 will expose the explicit managed apply operation. No managed
effect command or read-only-to-write transition is implemented here.

Private Registry._start_locked requires a connection enrolled by the
active Registry.locked context, not an arbitrary SQLite connection, a
previously closed connection, another registry, or a read-only/open
transaction. Enrollment lasts only during the exclusive flock and binds
the exact registry path plus device/inode of the private directory, lock
and database. Verify actual lock descriptor identity and private file and
sidecar constraints at entry and effect checkpoints; remove enrollment
before closing the connection. A separate Registry object for the exact
same path may reuse that connection without reacquiring flock. Existing
public start delegates through this same primitive. Registry schema v1
LiteLLM and v2 provider semantics remain unchanged.

Validate the exact registered scope, daemon, provider/generation, profile
binding, pinned manifest and empty inventory. Recheck the registry identity
before an explicit immediate lease transaction; compare the original row
and schema version, require exactly one unleased row update and retain the
global live-slot unique index. Commit the lease before writing the exclusive
private manifest or invoking Compose. After Compose config and fresh Docker
inventory, recheck the held registry context, exact leased row, pinned
manifest and legacy profile binding before Compose up. Recheck the registry
and leased row before returning independent inventory; readiness is not
control effectiveness. No failure clears a lease or retries an effect.

The direct H04 CLI retains its existing arguments, profile checks, Compose
flags, daemon binding and cleanup commands. H05's sealed verification is
stronger than direct H04 legacy profile checks: this increment must not be
treated as a substitute for the sealed witness or a bypass of the
effect-entry coordinator. Do not call the shared primitive from the
query-only H05 preview/claim until H05c2b1b implements an exact held
revalidation and authorized write transition without reopening the approval
writer lock. No public managed apply, restart, rollback, reconciliation,
real-provider execution or automatic retry is introduced. Default offline
operation and retained authority/budget history are unchanged.

## Qualification and limitations

Controlled tests exercise actual private filesystem and SQLite operations,
the existing fake Docker engine and direct legacy start/stop paths. Focused
cases verify same-lock use during Compose config/up, rejection of raw,
foreign and expired connections, read-only and outstanding transactions,
lock replacement after config and row drift after config. A post-reservation
failure retains the lease and issues no Compose up.

The in-process connection enrollment is not an isolation boundary against
arbitrary trusted-owner Python, descriptor manipulation or a hostile local
administrator. Path identities detect persistent substitution at sampled
checkpoints; they are not proof against arbitrary transient replacement or
a malicious owner restoring coherent state. Direct legacy approval and
bundle integrity limitations in ADR-088 remain; no atomicity with external
Docker actions is implied. Actual Docker/Desktop, native process/power
interruption, filesystem behavior and Windows ACL qualification remain
open; protected mutation remains non-root POSIX only.

H05c2b1b [ADR-103](ADR-103-held-sealed-claim-start.md) now joins the private claimed start to this primitive with same-connection transition and held sealed revalidation rather than reacquiring approval. The direct H04 wrapper remains separate and compatibility-only.
