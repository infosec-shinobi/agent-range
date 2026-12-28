# ADR-067 — Joined controlled real-model execution and settlement

**Status:** Accepted (H04.4d2b1 controlled local execution). No commercial
or non-loopback DIY dispatch, actual tokenizer, registered deployment or
vendor qualification. [ADR-068](ADR-068-closed-reviewed-reference-meter.md) implements closed reference meter selection (H04.4d2b2a); H04.4d2b2b owns independently reviewed actual provider enablement.
[ADR-070](ADR-070-restricted-private-diy-deployment-authority.md) adds the distinct v8 private canary review and exact historical dispatch binding; the v7 boundary described here remains valid for legacy paths.

## Decision

Explicitly migrate the common protected authority from v6 to v7. Add a
strict per-reservation dispatch-attempt table recording only destination
review binding, exact canonical wire-body digest, ephemeral claim digest and
state (claimed, sent, complete). Retain old credential, peer and reservation
rows. Legacy upgrades remain idempotent; unknown, incomplete or mismatched
version/table inventories fail closed. No automatic upgrade or state renewal.

A trusted host-only controlled executor takes an immutable approved intent,
opaque workload authorization, exact raw request, reviewed host MeterReport,
committed reservation and registered destination review. Regenerate the
canonical wire body and validate both raw and body digests against the meter
review, independently replan current identity/lifecycle/policy and verify
the exact persisted reservation. Never infer tokens from bytes or accept an
agent-supplied meter. Only approved literal-loopback self-hosted routes can
reach the execution path; reject external commercial and non-loopback DIY
before any claim, private credential access or connection. This guard is not
proof that every process listening on loopback is a fixture. Real provider
meter, billed overhead, tariff and usage review are still required to enable
other destinations.

Atomically claim credential, peer and joined attempt before connecting,
including on missing credentials. A prior standalone peer probe or credential
claim is never a dispatch grant. One ephemeral random claim stays in process
memory; only its hash is persisted. A crash, duplicate or failed connection
cannot reopen the attempt. Use the shared scoped credential resolver (POSIX
file backend remains fail-closed on Windows) and the ADR-064 verified peer
and TLS context. Recheck active scope/generation, workload lifecycle, route
policy, exact pending reservation, destination review, incident hold and
all joined claims under the authority write lock immediately before one POST.
Hold the lock only through bounded send, not receive. A concurrent revocation
linearizes before the send or after it; it cannot retract transmitted bytes.
A crash after a partial/full write but before commit leaves a consumed claim.
The common route deadline spans lookup, connect, TLS, write and read.

Validate the bounded response using ADR-065/066. Only a valid exact observed
usage on this controlled peer is promoted to the private settlement contract;
it is not evidence of real vendor billing. A joined reservation can settle
only with its exact ephemeral claim and valid state; ordinary reconciliation
cannot refund an in-flight joined reservation. Settlement and marking the
attempt complete share one transaction. Unknown response, outage and partial
send retain full debit; an over-bound observation creates a durable scope
incident and suppresses text. If the authority is unavailable or the process
exits, retain the original debit and never retry. After durable settlement,
revalidate current authority and scope incident state before private text
release; revocation during response withholds text even when usage settled.
Evidence is a fixed sanitized outcome, not provider qualification.

## Consequences and acceptance

Sixteen new deterministic tests include actual loopback HTTP and reviewed TLS
with a disposable scoped bearer, independent request-byte observation,
concurrent duplicate prevention, legacy probe/claim denial, cross-scope and
meter-bound denial, explicit migration/downgrade denial, pre-send revocation,
post-send revocation, over-bound incident, malformed response, lost settlement,
missing credential and simulated process interruption with a reopened executor.
The TLS credential positive fixture skips where POSIX or OpenSSL is unavailable.
No owner key, external network or real model was used. Real process termination,
registered gateway/egress and independent live usage qualification remain
backlogged. Core offline behavior and synthetic adapters are unchanged.

H04.4d2b2 must establish immutable reviewed meter/adapter selection and actual
provider tokenization, overhead, cost and usage semantics before expanding
beyond controlled loopback. Explicitly deny providers for which a conservative
bound cannot be established. H04.4e owns registered deployment/effects and
owner-consented live qualification; no paid call is implied by this ADR.
