# ADR-073: One-shot joined commercial account canary execution

- Status: Accepted (controlled local effects; actual provider/account qualification pending)
- Date: 2026-12-28
- Work package: H04.4d2b2b3b2
- Extends: [ADR-061](ADR-061-atomic-real-model-reservations.md),
  [ADR-062](ADR-062-conservative-real-model-reconciliation.md),
  [ADR-063](ADR-063-scoped-real-model-credentials.md),
  [ADR-064](ADR-064-fixed-real-model-destinations.md),
  [ADR-067](ADR-067-joined-controlled-real-execution.md),
  [ADR-071](ADR-071-commercial-cohere-native-planning.md),
  [ADR-072](ADR-072-commercial-account-review-authority.md)

## Context

The closed native Cohere Chat V2 account profile and immutable v9 review
are necessary but not sufficient for inference execution. They are deliberately
separate from the public-list planning profile. Preserve explicit opt-in,
one reviewed synthetic canary, exact account consent, current identity and
route policy, private credential isolation, bounded peer/wire, no fallback,
and durable worst-case reservations. No actual owner account, commercial
key, invoice or paid network call is available in baseline. This increment
implements the joined boundary, not validation of the real provider, price
or account controls. H04.4e/H04.5 retain owner-approved live acceptance.

## Decision

- Add explicit v9-to-v10 migration (`CommercialAccountStore.upgrade_execution`)
  with immutable commercial key marker and reservation-review tables. Preserve
  all previous versions and state; no auto-migration or default paid route.
  The earlier list-price planning profile, unreviewed commercial routes,
  v9-only review, and ordinary standalone credential/destination probe
  remain denied for native commercial dispatch.
- The trusted local owner explicitly invokes `RealCredentialStore.provision_commercial`
  for the exact current review binding and configured credential reference.
  The owner independently verifies that the actual key belongs to the reviewed
  account and has the reviewed scope. A fresh private random nonce is stored
  with the key in an exclusive mode-0600 sealed slot under the existing
  protected, separate POSIX root. Only domain-separated review/slot/root
  digests are in the authority; no raw key, path, account ID, prompt or
  token is persisted there. The nonce prevents an unsalted key hash in the
  database; this is integrity binding, **not encryption or a managed vault**.
  Wrong root, replaced/truncated/linked slot or absent marker cannot resolve.
  Never overwrite, replace or renew an existing slot; interruption after
  exclusive file publication but before database commit leaves an unusable
  orphan. Use a fresh generation and owner review; no automatic repair.
  Windows remains fail-closed for this POSIX file backend.
- Atomically debit the full account upper bound under the shared scope,
  generation, independent route policy, identity, current account review,
  exact raw/canonical request, approved one-agent/one-route ceiling and
  registered key marker. Link exactly one reservation per immutable owner
  review to the review and key binding in the same write transaction.
  An absent key marker denies before debit; after debit, a missing or invalid
  key file retains the complete reservation. One request remains charged
  even after successful token/cost reconciliation. No retry or refund of
  request count.
- At claim linearization, revalidate current review/meter/identity/policy,
  exact persisted reservation, key marker, destination and request; resolve
  only the matching sealed scoped key. Commit credential, peer and dispatch
  attempt rows together before any connect. Even an unavailable key consumes
  the attempt. No standalone secret return, standalone peer probe, arbitrary
  host, gateway fallback or dashboard ingress. A process exit after claim,
  after an uncertain send, or after send before state commit does not make the
  reservation or claim reusable. A protected operator must revoke review or
  generation to withdraw authority; deleting the key slot alone cannot
  revoke bytes already read by a committed in-flight claim.
- Canonical HTTPS host `api.cohere.ai:443`, numeric public address,
  `POST /v2/chat`, exact CA bundle and ordinary CA/SAN verification; verify
  exact reviewed leaf DER on the same connected socket prior to **any**
  application bytes. Fixed synthetic Hello body, 512-byte canonical body
  cap, 8192-byte complete request cap and 16 KiB native response body cap,
  bounded unique headers, exact length, no redirects/chunking/compression,
  no proxy or DNS during connection, one absolute I/O deadline. Recheck
  freshness/revocation, exact review/key/destination/body/claim/identity and
  policy under the write lock immediately before send. No lock held while
  receiving the response. A wrong pin/SAN/peer or pre-send revocation
  produces zero application bytes; retained debit remains conservative.
- The native codec accepts only known text-only Chat V2 shape; count the
  conservative per-dimension max of billed/total tokens at the reviewed
  all-in integer upper tariff with no discounts. Reject unknown/unpriced
  dimensions or uncertain receipt, retain full debit and withhold text.
  Incident on valid reported over-bound usage, hold scope across generation
  rotation. A reviewed response candidate can promote only after exact
  joined claim and completed send; verify historical review/key,
  reservation and destination/body/credential/peer claim correlation.
  Historical settlement after revoke/expire/rotate is permitted on the
  exact original claim, no later independent receipt or claim reuse.
  Settlement durable before release; current authority and review checked
  again; revocation/expiry/rotation after send withholds text. The provider
  does not echo the actual model and usage is provider-reported, not an
  independently authenticated invoice or tokenization result.
- Review observation now projects budget and dispatch as **not assessed**
  because a current owner review can exist even after a completed attempt.
  Sanitize execution/credential/reservation/evidence projections; no secret,
  account, peer address, actual text or review/request digest in execution
  evidence. Offline/no-model operation and the other adapters remain the
  default and unchanged. No new runtime dependency.

## Controlled validation

Twenty-six new tests cover explicit migration, no key/no debit, old/public-list
profile and unsupported-platform denial; immutable owner-provisioned key,
orphan slot rollback/denial, root/slot tampering, exact raw/identity/peer and
linked reservation, actual one-shot concurrent ledger and dispatch claims,
native frame and independent observed send, arithmetic, withheld/retained
usage on unknown/malformed/oversized/redirect/outage, scope incident,
revocation before/after send, expiry and rotation, actual child-process exit
after claim and after simulated send before state commit. The latter records
only an independent fixture effect, not the wire or key. Separate actual
loopback TLS tests use temporary disposable credentials and certificate,
native host SAN, same context/leaf and request, with explicitly asserted
test-only numeric public-peer-to-loopback substitution. Correct leaf/SAN
observes exact native body and fixture authorization; wrong leaf and wrong
SAN observe zero application bytes. No actual public socket, live DNS or
vendor request is performed. Test file credential backend is POSIX; native
TLS trial requires OpenSSL, Windows unsupported backend remains fail-closed.

A successful fixture reports 71 input / 3 output and local upper charge
120 micro-USD against a reserved 128,000 input / 512 output and 5,960
micro-USD (illustrative account tariff only), one request permanently
charged. It is not proof of actual vendor cost, availability or identity.

Clean Linux Python 3.13.5 code candidate 149b780: 1049/1058 regressions (318 tools, 655 backend, 85 frontend; nine skips, zero failures), all eight automated non-Docker validation gates passed; targeted real-model suite 200/200 on Python 3.13.5 and 3.14.11. Existing Vite chunk-size and Starlette TestClient deprecation warnings remain.

Previous exact hosted [52385757449](https://github.com/infosec-shinobi/agent-range/actions/runs/52385757449)
passed all six required jobs (Linux 3.13/3.14, Windows PowerShell 5.1/7,
isolated control API and dependency audit). The prior concurrent-cap fixture
failure did not recur on that run; no root-cause or permanent resolution
claim. Historical intermittent Windows MCP/context/approval/retirement/
containment fixtures remain tracked; macOS advisory unscheduled.

## Next

H04.4d adapter implementation complete; H04.4e remains open. Divide H04.4e
into e1 independently reviewed exact local preflight fit and bounded general
DIY prompt/data egress consent, then e2 independent registered/local
acceptance and operator procedure, including explicit owner account/key
review, live public peer and invoice/usage reconciliation where available.
H04.5 cross-provider acceptance and H05 management are subsequent.
Never infer live qualification from fixture success or authorize paid
network traffic without explicit owner-provided account, key, upper tariff,
cost/data/destination consent and fresh review.

## H04.5e1 credential parity follow-up (ADR-087)

[ADR-087](ADR-087-cross-real-credential-boundary.md) reproduced a local
pre-send gap: a commercial sealed slot deleted after claim but before
application send previously allowed the originally claimed bytes to be
sent. The joined commercial path now independently rereads the precise
sealed slot/root and compares it to the claimed bytes at the same
pre-send write-locked boundary as general DIY. Deletion or mismatch denies
application send and retains the original charge/claim. This is not
remote account revocation, filesystem atomicity against a trusted same-UID
owner, encryption, or a way to undo a prior send. Explicit review/approval
revocation remains authoritative.
