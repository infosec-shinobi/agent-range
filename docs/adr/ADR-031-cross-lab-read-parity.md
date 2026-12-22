# ADR-031 — Exact native Autopilot evidence read parity

**Status:** Accepted (E08.6a; desktop validation queued)

## Context

E08.3–E08.5 validate native pairs through a shared bounded historical reader,
including regular single-link files, identity before/after validation, current
manifest and manager state. Latest-run Autopilot had separately used the
adapter reader. This permitted differing availability of the same native
pair across Autopilot and downstream evidence screens (e.g. a hardlinked
sidecar), and did not pin the manager state throughout a read.

## Decision

For a terminal dashboard-owned native run with accepted evidence, route the
latest-run endpoint through the existing exact pair validator. Pass the
specific manager and a copy of the already-selected run identity/state;
reject if the current run changed before validation. Reuse the post-read
manager and file identity checks. Do not automatically resolve a changed
current run as independent history; composite history routes remain explicit.
Retain the running/no-accepted-evidence gates and the Lab 01 fallback and
archive behavior. No native storage or retention mutation.

## Verification and boundaries

A real six-lab API sequence checks latest/history/export/scenario/coverage
agreement, ordered event replay, process-local cleanup, restart, and Lab 08
trace handoff. All 122 scenario facts use exact lab/run/manifest/assertion
identity and recorded mode. A hardlinked native sidecar is rejected consistently;
a manager transition rejects the stale lookup. Scope remains local structural
validation, not cryptographic provenance. The separate Lab 08 Trace Explorer
continues its existing independent CLI/native/mirror contract; review its
manager/file gates separately in E08.6b rather than silently changing that
contract. The manager's initial acceptance read and process-shutdown/cancel
semantics are also in that follow-up.

Test-only audit omission and shortened deadline exercise the distinction
between a failed assertion with confirmed cleanup and an execution error with
unconfirmed cleanup. The latter keeps the marker, requires independent
operator verification, and never grants native Docker recovery. No new public
cancellation API, cleanup claim, accepted framework alignment or enterprise
control-effectiveness claim.
