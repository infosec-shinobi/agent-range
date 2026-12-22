# ADR-029 — Emergency containment walkthrough and exact state/audit facts

**Status:** Accepted (E08.5e1 implementation; interactive validation queued)

## Decision

Extend the manifest-pinned walkthrough registry to Lab 09's 23 sequential assertions. Show separate agent, responder, reviewer, live authority, two gateway and protected-resource boundaries. The audit checkpoint and actor switches describe logical fixture progression, not actual network flow. Suspension blocks admission and issuance independently of credential validity; revocation, expiry, independent review and fresh issuance remain distinct.

Reuse the exact scenario-facts route, native pair validation and manager/file gates. Project fixed decision labels, expected and actual cumulative state (six fields), previous saved snapshot if present, expected and received audit events (fixed source/status/decision/revision and correlation/window booleans), order/transition checks and independently derived state/audit verification. The initial expected state is code-owned; before the first checkpoint no observed prior snapshot is available. No raw credential, trace ID, timestamp, actor identifier, endpoint or arbitrary payload is exposed. A null observation is unrecorded, not zero. Guided/automated mode is explicit.

Show only native validated transition/denial bounds for the selected suspend/revoke or corresponding gateway denial. Both verified observations must exist. The three elapsed durations are bounded safe-integer nanoseconds, displayed in milliseconds; no clock timestamps or inferred enforcement instant. On a partially executed run the transition may have fewer than two verified denial bounds. A failed audit can coexist with the correct denial and unchanged protected-read count.

## Consequences

The walkthrough is a teaching and exact saved-evidence comparison, not a live kill switch, runtime isolation, distributed SLA, cache invalidation or in-flight cancellation demonstration. No new execution controls, runner changes, evidence mutation, authority credentials or actual infrastructure integration. J09's broader scope and D06 remain open. No production control-effectiveness or framework claim.

Next: E08.5e2 permanent retirement and residual grant reconciliation (Lab 10), then E08.6.
