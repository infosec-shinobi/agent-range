# ADR-077: General DIY one-shot joined execution and settlement

- Status: Implemented (controlled local effects; actual deployment qualification pending)
- Date: 2026-12-29
- Work package: H04.4e1b2b
- Extends [ADR-076](ADR-076-general-diy-sealed-admission.md),
  [ADR-075](ADR-075-general-diy-data-egress-review.md),
  [ADR-074](ADR-074-offline-native-diy-preflight.md) and
  [ADR-073](ADR-073-joined-commercial-canary-execution.md).

## Decision

Complete the separate explicit v12 general DIY consent path at the
trusted-host boundary. Reuse the bounded transport, immutable debit,
transactional identity/policy, and joined-effect reconciliation; do not
enable general DIY in the legacy meter, standalone key/peer or generic
executor API. No dashboard/gateway registration or new dependency.
No schema migration: v12 already contains the immutable review/key/debit
link and existing joined attempt tables.

- `ControlledRealModelExecutor.execute_general` takes an actual committed
  reservation, exact raw request, current workload bearer, reviewed numeric
  destination and CA bytes, and pinned local tokenizer/config bytes.
  Recompute exact native template/IDs and fit, not a caller-supplied report
  or token count. Under the authority transaction reconstruct the same
  full-context reservation plan from current scope/approval/identity/policy,
  check the complete debit, incident hold, exact preflight, current owner
  review, destination, and sealed key marker. Read only the matching protected
  root/slot bytes, verify prefix, nonce-bearing slot digest and bearer shape.
- Commit credential, peer and dispatch claims all together before any
  connection. The ephemeral random claim digest also binds the complete
  immutable review fields (except the revocation flag), key marker and
  reservation ID. This resists inconsistent historical review/link
  substitution; the protected SQLite and POSIX roots are still trusted
  owner boundaries, not tamper-proof attestation. Missing or invalid
  credential consumes the claim and retains the complete debit. A failed
  claim transaction commits none of the claims and makes no connection.
- Connect once to the reviewed literal private or loopback address using
  the exact reviewed CA, ordinary TLS address/SAN verification and numeric
  connected-peer check; no DNS, proxy, fallback or second connection.
  Check the exact reviewed leaf DER on that socket. Recompute native fit
  from the pinned local bytes again at dispatch, and compare the complete
  report. Enforce the reviewed complete application-request-wire ceiling
  (including headers/credential, no greater than 16 KiB), fixed native
  `POST /v1/chat/completions`, one text-only nonstreaming request, bounded
  response/header parsing and one absolute route deadline.
- Under the write lock immediately before the send, revalidate current
  identity, policy, scope, consent, exact report and claim rows, destination,
  body and marker, then independently reread the actual protected slot
  and match the claimed bytes. Wrong leaf, expired review, revoked policy,
  missing/changed slot, wire overflow or tokenizer drift yields zero
  application bytes. No lock during response read. Revocation after the
  send cannot undo bytes already transmitted; same-UID owner file changes
  are not a substitute for current approval/review revocation.
- Match exact ordered prompt token IDs with the independently recomputed
  local report, corroborate output IDs/count and response usage, enforce
  model/strict text-only schema and context bound. In-bound mismatch,
  malformed response or uncertain transport retains the full 2048 + requested
  output reservation. A valid over-reservation usage report triggers a
  durable scope incident, including across generation rotation; never
  refund requests or clear incidents on retry. ID/usage correlation is
  cross-field corroboration plus local input verification, **not** independent
  proof of remote model weights, actual generated output IDs, data retention,
  provider cost, or truthful usage. Zero reviewed API fee is not zero
  infrastructure cost.
- Settle only through the exact ephemeral claim and linked historical
  review/key/debit/peer/body/credential/dispatch rows. A valid in-bound
  receipt requires the exact reviewed input count and a committed send;
  a malformed/missing receipt retains the full charge. Revoked, expired
  or rotated historical review may settle its exact already-claimed
  attempt, but cannot reauthorize effects. Claim completion and settlement
  commit together. A process exit after claim or simulated send before
  state commit leaves the original immutable debit and permanent claim,
  not authorization to replay. After durable settlement recheck current
  authorization and review plus exact completed dispatch and settled
  charge before releasing text; revoke/expire/rotate after send withholds
  the result. No unjoined receipt or later claim reuse.
- Preserve offline default, no real-provider calls or secrets in baseline,
  and sanitized execution evidence (no raw prompts, response, IDs,
  destination address, key, review/claim digests or private receipt).
  General credential files remain owner-only POSIX, not a Windows ACL
  backend or managed encrypted vault.

## Verification

Thirty-two new tests: controlled native-artifact/template doubles with
actual protected SQLite and key-file effects, pre-v12/unreserved/generic
denials, exact request/identity/preflight/key/peer binding, concurrent claims
and atomic rollback, missing/changed slot and wrong root, exact wire cap,
native same-count ID drift, output/usage mismatch and scope hold after
rotation, outage/redirect/no retry, before-send revocation and after-send
historical settlement with withheld response, historical digest tamper
denial and completed-claim replay denial. Two actual child processes exit
after claim and after recording a simulated send before state commit;
independent state remains fully charged and unreusable. Three actual
loopback TLS tests use dynamically bound literal loopback IP and port,
temporary disposable CA/key, and no network substitution. Correct leaf/SAN
observes exact canonical application wire and settles 3 input/2 output
at zero reviewed API fee against 2048 input/7 output. Wrong leaf and
wrong IP SAN observe no application bytes. No external traffic, actual
native runtime, private network deployment, owner production data, commercial
key or vendor billing checked. POSIX/OpenSSL required for actual TLS trials;
Windows credential isolation remains unqualified.

Clean Linux Python 3.13.5 code candidate 6bcee11: 1126/1135 regressions (318 tools, 732 backend, 85 frontend; nine skips, zero failures), all eight automated non-Docker gates and packaged ASGI smoke passed; targeted real-model suite 277/277. Twenty-five repeated concurrency/atomic rollback/actual TLS positive and negative checks passed; two actual subprocess interruptions retained debit and prevented replay. Local Python 3.14 and actual native assets/runtime unavailable; hosted gate retained. Existing Vite large-chunk and Starlette TestClient deprecation warnings remain.

Previous exact H04.4e1b2a hosted
[52455205559](https://github.com/infosec-shinobi/agent-range/actions/runs/52455205559):
all six required jobs passed (Linux Python 3.13/3.14, Windows PowerShell
5.1/7, isolated control API and dependency audit). Historical intermittent
Windows MCP/context/approval/retirement/containment fixtures remain open;
no root-cause claim or waiver. macOS remains advisory until the
January–February 2027 review.

## Next

H04.4e1 implementation complete; H04.4e2 independently validate registered
and controlled local effects and document the operator procedure, including
owner-provided current deployment/account review, key provisioning,
registration, budget, outage/recovery, revocation and retained evidence.
Actual native artifacts and runtime, private-network peer, real commercial
account, billing, data handling and platform isolation remain separate
live acceptance requirements. Follow H04.5 cross-provider qualification
and H05 management. Do not infer a successful live qualification from a
controlled test.
