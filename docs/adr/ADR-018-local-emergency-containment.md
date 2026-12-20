# ADR-018 — Native emergency containment and observable enforcement

**Status:** Implemented native fixture; desktop validation pending (E06).

## Context

E06 depends on D06 and E04. D06's integrated SPIRE/OpenBao lifecycle is still
open. E04 supplies a validated local correlation pattern. We need to show a
previously valid credential, agent suspension and credential revocation as
separate controls without claiming production identity integration.

## Decision

Use an ephemeral local HTTP authority with fixed synthetic subject, enrollment,
responder, reviewer and gateway capabilities. Store opaque randomly issued
credentials in memory with monotonic expiration and explicit revocation.
Suspension changes lifecycle without invalidating an existing grant. Issuance
and gateway admission both check lifecycle; decision evaluates credential
validity first so explicit revocation/expiry is 401, suspension of a valid
credential is 403, and an unavailable authority is 503.

Two independent live gateway listeners check the same authority on every
request; a separate protected resource verifies a private gateway capability,
with an independent read counter. No cached positive authorization, arbitrary
targets, arbitrary commands or agent-selected operations. A resource request
already dispatched is outside scope; this is not a distributed transaction.
No actual host or process kill switch is implemented.

Recovery requires suspension, all issued grants revoked, independent fixture
reviewer approval, and a subsequent responder action. Reactivation consumes
approval and keeps revoked grants revoked. A new grant may then be issued.
This is a synthetic prerequisite gate, not evidence of remediation or human
approval. Literal lifetime options are bounded; the original token is retained
only in process memory for reuse checks.

Reuse Lab 05 local server safeguards and Lab 08 W3C trace context/helpers.
A bounded, source-authenticated local HTTP audit receiver observes events
rather than inferring them from expected flows. This is not the Lab 08 OTLP
pipeline or a general collector. Audit loss is independently asserted and does
not authorize a denied operation. Direct authentication failures and transport
failures without a known authority revision are explicitly not authenticated
audit events. Exact status, decision, lifecycle/credential counts and reads
are independently checked. Persist versioned manifest-bound report pairs
under data/lab-09; retain historical Lab 01 and Lab 08 behavior.

Measure local commit-to-first-observed-denial at both enforcement points,
including acknowledgement/probe offsets. These are sequential observed upper
bounds, not distributed cache convergence or an SLA. Guided transition probes
have no intervening user input.

## Consequences and alternatives

The fixture supports isolated, deterministic exercises without Docker or
provider dependencies. It demonstrates the architectural separation of agent
admission, issuance, credential authentication, authorization and resource
access; it cannot prove runtime isolation, distributed revocation, cache
invalidation, JWT/SVID behavior or in-flight cancellation. D06 remains open.
E07 may use this local contract with its limitations. E08 and J09 retain
dashboard integration and typed visualizations; G03/G09 human review and
G04–G06 projection/profiles remain separate.

Considered extending Lab 01's existing services or waiting for D06. Those would
provide more realistic identity technology but leave E06 blocked or imply an
unverified integration. A positive authorization cache was deliberately omitted:
the baseline favors a live decision and fail-closed behavior, so the measured
time describes local observations rather than synthetic cache lag.

ATLAS-L07 technique links are versioned design relevance, not observed attack
execution, accepted framework alignment or mitigation efficacy.

E08.2d follow-up: the fixed dashboard-owned subprocess executes the complete
single-fixture sequence with non-guided mode and exact run identity. It retains
the same report contract, verifies propagation and audit evidence before
acceptance and emits bounded lifecycle/assertion events. Dashboard journal I/O
adds local scheduling overhead to the sequential commit-to-denial bounds.
Full audit and timing detail remains in the local sidecar; J09 and E08.3–E08.6
retain their visualization and multi-lab integration scopes. See
[ADR-020](ADR-020-dashboard-native-run-adapters.md).
