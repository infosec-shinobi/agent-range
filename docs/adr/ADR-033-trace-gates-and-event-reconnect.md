# ADR-033 — Trace evidence gates and event reconnect

**Status:** Accepted (E08.6b2; desktop validation queued)

## Context

Trace Explorer previously used its own output root and pair reader. A current
dashboard run could be rejected by Autopilot for an incompatible recorded mode
but still be rendered/exported as a trace. Its list also examined only one of
the two report directories. Separately, streaming event slots were released
inside the body generator, which need not run if an ASGI disconnect occurs
while starting the response.

## Decision

Use the shared native pair validation for Lab 08 trace detail and export,
including exact composite identity, current manifest, bounded regular
single-link files and file identity, timestamps, manager/marker state,
accepted current dashboard mode, project and exit code. The trace still
projects only its allowlisted local audit fields, not raw report files or
arbitrary diagnostics. Historical CLI pairs remain readable with their
recorded native, guided, or mirror mode; this does not attest their provenance.
A run's current/retained completion gate still applies even if both files
already exist. Discard stale reads if manager state changes during validation.

Discovery scans both Lab 08 directories with a shared 200-entry, 100-candidate,
16 MB budget; it counts invalid and pending pairs separately, including
orphan sidecars. Exceeding the budget returns an empty bounded-discovery
result, not a misleading partial list. Exact ID lookup remains available.
Detail/export: 400 invalid ID, 404 absent pair, 409 unconfirmed completion,
422 inconsistent evidence, 503 unsafe/unavailable directory or state.
Revalidate every export. Keep the Lab 01 archive, native retention boundary,
scope and non-attestation semantics unchanged.

Own the SSE semaphore slot across the entire ASGI response, acquire at response
start, and release in a finally block even if headers or body cannot be sent.
The existing eight-stream cap returns 429 when exhausted. A terminal cursor
already caught up receives 204, instructing EventSource to stop reconnecting.
Other valid cursors replay only later events for the same in-memory operation;
invalid cursors and unknown runs remain rejected. Disconnecting a stream
does not cancel the run or affect its marker. After the runner exits or is
killed and reaped at its deadline, a truncated final event line marks an
observation gap rather than inventing a completed assertion. Evidence acceptance
remains independent of event transport completeness.

## Consequences and limits

Real loopback HTTP regression disconnects an accepted, launch-gated Lab 05
operation, verifies reusable slots and unchanged execution ownership, then
allows the real native child to run and reconnects by cursor. All 11 assertions
and the terminal event replay in order exactly once; terminal reconnect is 204.
ASGI send-failure tests exercise release both before the first yield and
mid-body. Trace tests cover current/retained pending, incompatible current
mode, absent, orphan, unsafe link/project, manager transitions and scan limits,
plus actual native, guided and loopback-mirror reports.

This is single-worker in-memory replay, not a durable message broker or
historical event archive. Live browser navigation, Windows/macOS and actual
Docker/Collector integration remain in the validation backlog.
