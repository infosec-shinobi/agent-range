# ADR-032 — Native cooperative cancellation and pre-acceptance evidence

**Status:** Accepted (E08.6b1; desktop validation queued)

## Context

The existing Autopilot deadline kills and reaps the directly owned child,
but cannot verify fixture teardown or evidence after a hard interruption.
E08.6a left initial native acceptance on a separate adapter validation path
from latest/history/exports/scenario facts.

## Decision

Implement native-only **Request cancellation** with the existing local JSON
origin/action guard and exact current run ID. A 202 acknowledges intent only;
repeated requests are idempotent for the same active run. Reject stale,
terminal, unsupported and Docker Lab 01 runs. The UI displays intent while
waiting, not completed cancellation. No arbitrary process ID, command or
host signal API.

Only the manager worker writes one fixed byte to the private native child
stdin pipe. The child watches that byte or EOF via a daemon thread and
unbuffered OS read, not platform-specific console signals. At the next safe
scenario boundary it stops before subsequent work, leaves future assertions
not run, and follows normal fixture cleanup and paired evidence write.
In-flight side effects are not rolled back. A prelaunch request can stop
without a child. If the final scenario finished first, the original outcome
wins. On cooperative stop, exit 2 and the fixed reason distinguish incomplete
execution from a failed assertion. No evidence schema migration.

Cancellation does not extend the original deadline. If it expires, kill/reap
the owned process as before and retain the marker, not an unverified cleanup
claim. Parent EOF requests a cooperative stop but a vanished dashboard cannot
attest completion or remove its marker. No force-unlock, Docker cancellation
or process-tree guarantee; native fixtures are process-local.

Use the same bounded exact pair validation at worker acceptance as downstream:
current owner and marker, expected automated mode, exact run/project and exit
code, file identity before/after, manifest, assertion projection and time.
Invalid evidence prevents acceptance and retains recovery state. The same
manager blocks another start even when the marker disappears, and does not
automatically unlink a changed marker. Trusted local administrators still own
the filesystem; this is not a distributed lock or cryptographic attestation.

## Consequences

The operator can stop new scoped assertions without fabricating results or
interrupting a live request. Observed effects remain recorded. Verified
cleanup permits another run; a missing report, timeout or unconfirmed
cleanup remains a recovery condition. Legacy Lab 01 recovery and archives
retain their distinct semantics.

Linux regressions exercise all six actual fixtures at a deterministic
boundary, real active child/partial pair/replay, parent EOF, prelaunch and
duplicate/stale requests, natural completion racing a request, unsafe evidence
and missing marker. Test-only faults use isolated directories. Windows/macOS
pipe and marker behavior, browser interaction and independent trace gates
remain pending.
