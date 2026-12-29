# ADR-076: General DIY sealed credential and one-shot admission

- Status: Implemented (controlled local admission only; execution and live qualification pending)
- Date: 2026-12-29
- Work package: H04.4e1b2a
- Builds on [ADR-075](ADR-075-general-diy-data-egress-review.md),
  [ADR-074](ADR-074-offline-native-diy-preflight.md) and
  [ADR-073](ADR-073-joined-commercial-canary-execution.md).

## Decision

Split H04.4e1b2 at the durable debit boundary. An owner may explicitly
provision a sealed scoped bearer and an authorized workload may debit
one approved general request; neither operation grants network access.
H04.4e1b2b owns the joined peer/credential claim, execution and settlement.

- Explicit host-only `GeneralEgressStore.upgrade_admission()` upgrades
  v11 to v12, preserving earlier authority and independent provider
  profiles. Strict schema inventory now includes a single immutable key
  marker per review and a unique reservation-to-review/key link. The
  migration creates no approval, review, secret, debit or claim.
- `RealCredentialStore.provision_general` independently verifies current
  approval and active unexpired exact owner review, agent lifecycle and
  policy, and the reviewed TLS bearer profile. The secret lives in an
  owner-only POSIX file root separate from authority, published
  exclusively from a complete fsynced temporary file. A domain-separated
  prefix and random 32-byte private nonce seal the slot; this is **not
  encryption**. Only root/slot digests and review-bound marker enter
  SQLite. Ordinary provisioning and standalone resolution remain denied.
  No overwrite, regeneration or implicit key search. An interrupted
  publication may leave an unusable orphan; do not retry or repair it
  into authority. A missing, replaced or corrupt file cannot justify a
  future claim. A new generation requires fresh owner review.
- `RealApprovalStore.reserve_general` requires exact raw request, current
  workload bearer, owner review binding and pinned tokenizer/config
  bytes. It recomputes native template and IDs locally, then checks
  the current approval, scope, agent, policy, scope incident, immutable
  owner review, body, destination, report and sealed marker under one
  transaction. It reserves the full 2,048 input context plus the
  requested output, at the reviewed owner-operated zero API fee (not
  proof of zero infrastructure cost). The shared route request/token/cost
  caps remain authoritative. The unique review link and debit commit
  atomically; a losing concurrent admission cannot consume another debit.
- Admission never reads the credential file. A valid marker with a
  subsequently missing or damaged file may still result in a single
  conservative debit, **not** dispatch permission or a refund. The
  future joined claim must verify the protected root and actual sealed
  bytes as well as all current authority and exact preflight.
- The private reservation reader matches the actual persisted debit,
  exact review, key marker, peer, payload and native report. It is not a
  claim, identity check or permission to transmit. Reconciliation of this
  profile is denied until the joined claim exists; retained immutable
  charges survive revocation or uncertainty. Neither ordinary inference,
  generic meter/credential/peer APIs, the dashboard nor a gateway can
  invoke general DIY dispatch from this increment.

## Verification and qualification boundary

Fifteen new regression tests cover explicit schema migration/inventory,
malformed review/key, protected exclusive publication, orphan rollback,
scope root isolation, marker corruption, exact raw/artifacts/native IDs,
concurrent debit, historical route cap, atomic rollback, current policy,
expiry, revocation, private joined-reader matching, retained authority,
sanitized evidence and zero credential/peer/dispatch/reconciliation
effects or DNS/socket use. Actual local SQLite/file effects and local
CA parsing; controlled tokenizer/template doubles. No real credentials,
native inference, network, deployed provider, bill or owner data handling
qualified. Protected file backend is POSIX-only; Windows ACL qualification
remains a separate backlog item.

Clean Linux Python 3.13.5 code candidate 2a6dba0: 1094/1103 regressions (318 tools, 700 backend, 85 frontend; nine skips, zero failures), all eight automated non-Docker gates and packaged ASGI smoke passed; targeted real-model suite 245/245. Thirty repeated concurrency/rollback/orphan checks passed; an independent OS process observed the exact durable debit, one unique review link and zero dispatch; second admission denied. Local Python 3.14 and actual native assets/runtime unavailable; hosted gate retained. Existing Vite large-chunk and Starlette TestClient deprecation warnings remain.

Previous exact H04.4e1b1 hosted
[52436801155](https://github.com/infosec-shinobi/agent-range/actions/runs/52436801155):
all six required jobs passed (Linux Python 3.13/3.14, Windows PowerShell
5.1/7, isolated control API and dependency audit). Historical intermittent
Windows MCP/context/approval/retirement/containment fixtures remain open;
no waiver or root-cause claim. macOS manual/advisory until the
January–February 2027 review.

## Next

[ADR-077](ADR-077-general-diy-joined-execution.md) implements H04.4e1b2b joined controlled effects. Original next scope: revalidate current authorization, exact native report,
root/slot bytes, binding and consent at a durable one-shot claim; verify
CA, SAN and exact certificate leaf on the same socket, cap total
application wire before send, independently reconcile native IDs and
usage, retain uncertainty and incidents, and revalidate before releasing
the response. Prove the negative and recovery cases with controlled TLS
and independently counted effects, then H04.4e2 registered/provider
acceptance. No retry, fallback, implicit egress or real-provider call in
baseline validation.
