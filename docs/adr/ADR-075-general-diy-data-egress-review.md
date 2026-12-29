# ADR-075 — Exact general DIY data-egress review authority

- Status: Accepted (local review authority; joined dispatch and live qualification pending)
- Date: 2026-12-28
- Work package: H04.4e1b1
- Extends: [ADR-060](ADR-060-shared-real-model-authority.md),
  [ADR-064](ADR-064-fixed-real-model-destinations.md),
  [ADR-069](ADR-069-source-pinned-vllm-context-meter.md),
  [ADR-070](ADR-070-restricted-private-diy-deployment-authority.md),
  [ADR-073](ADR-073-joined-commercial-canary-execution.md),
  [ADR-074](ADR-074-offline-native-diy-preflight.md)

## Context and decision

Separate H04.4e1b into b1 owner review authority and b2 one-shot joined
effects. A local native fit is not consent to send data. Neither a
deployment review alone nor a request classification alone permits
inference. Preserve the existing loopback and fixed private/commercial
canary paths, offline default, H03 contract, and all required CI gates.
No new formal work-package count; no public/browser/agent endpoint.

Add a distinct immutable GeneralDeploymentReview and GeneralEgressReview
to the existing ADR-074 general preflight profile. Require one explicitly
allowed agent on the approved route. The deployment review binds the
same exact model/source revisions and complete pinned artifact inventories,
a **different** general-deployment-config digest (not the canary-only
digest), independent local tokenizer runtime and deployed model/provenance,
advisory, effects, weights, and credential scope review references.
Require owner-operated zero API fee (not zero infrastructure cost),
permission for reviewed general data, no prompt logging/retention or
unapproved egress. The independent reviewer must establish these facts;
digests, local CA loading and metadata do not attest a running deployment
or prove privacy or provider behavior.

The owner separately reviews the exact request data classification and
authority to disclose it, with independent classification, data-owner and
one-request consent evidence references. Initial allowed classes:
synthetic, public, internal_non_sensitive. Explicit no-sensitive-data
assertion required; personal, regulated, confidential, secrets, unknown,
and other sensitive data are not eligible. This is a trusted owner's
assertion, **not** automated classification, DLP, or prompt-injection
prevention. Arbitrary user-provided classification or provider claims
are not accepted as authorization. The data owner, not the workload,
must independently review the actual text and resulting data handling.

Bind scope/generation via the exact approval, agent, route, credential
reference, destination/CA digest, TLS leaf DER SHA-256, deployment
binding, exact raw request and canonical body SHA-256, complete locally
measured native input ID sequence (private domain-separated SHA-256 over
the complete preflight report), output cap, classification, data owner,
consent and bounded application wire ceiling (at most 16,384 bytes,
strictly larger than canonical body). This ceiling is review metadata
only until b2 enforces the actual HTTP wire, including credential and
headers. The existing ADR-074 prompt/body/render caps and input plus
full output fit still apply. No inferred permission to send arbitrary
prompt data. Consent valid at most one hour, within deployment review
window at most 24 hours, trusted host clock. No renewal, mutation or
resurrection on the same scope/generation/route; one request review per
generation/route; new review and generation for different data or peer.
A consent digest cannot be reused across general scopes or generations,
including after revocation. The single-review boundary prepares for a
one-shot debit and attempt; those do not exist for this profile yet.

## Explicit v11 host-only authority

`GeneralEgressStore.upgrade()` is an explicit additive v10 -> v11
migration; schema/table inventory rejects missing/downgraded state.
Older upgrades remain idempotent and all previous rows, charges and
incident holds remain. Strict `real_general_egress_reviews` binds review,
deployment, peer, exact request/preflight, token counts, classification,
wire ceiling, consent digest and expiry/active state. Never store raw
prompt/body, token IDs, owner evidence contents, credentials, file paths,
CA or endpoint details in this table. Private hashes and classification
are sensitive authority data (hashes are not encryption); never expose
them in evidence.

Trusted host owner calls `GeneralEgressStore.register(intent, destination,
raw, deployment, consent, ca_pem=..., tokenizer_json=...,
tokenizer_config=...)`. Validate reviewed CA without connection, then
recompute actual local preflight from exact pinned artifact bytes, not a
caller-supplied report/count. Require exact report binding even when
another token sequence has the same count. Caller must separately review
local optional dependency provenance and real deployed tokenizer behavior;
a version check does not qualify them. A missing runtime or bad artifact
cannot create review authority. A different raw request is denied even
if it produces identical canonical JSON.

Reuse fixed reviewed numeric peer validation, literal RFC1918/ULA or
loopback HTTPS at /v1 (exact /v1/chat/completions), reject metadata,
public, named, alternate address, plaintext and mixed profiles. Add a
host-only validation helper for this atomic review registration; ordinary
peer/probe routines still refuse the general profile. No socket/DNS or
TLS handshake. TLS CA parsing is not peer qualification. Immediately
before committing, verify current approval/generation, active unexpired
agent and independent route policy, incident hold and both fresh windows
under the shared write transaction. Atomically write destination and
consent; reject pre-existing standalone destination and reused consent.
No separate partial row survives a failed insertion. Serialize conflicting
reviews; allow idempotent exact current review only. Explicit permanent
revocation independent of expiry or credential; historical rows retained.
Current observation also checks active scope, lifecycle/identity expiry,
policy, incident, peer binding, review freshness and structure.

Observe fixed sanitized review_active/review_not_confirmed/
authority_unavailable, with budget/dispatch/qualification not_assessed.
Review_active is not a bearer admission, debit, dispatch grant or
qualification. Exact current review helper can additionally compare
prepared raw/body binding, admitted agent and preflight digest/counts.
No credential provisioning or resolution, ledger reservation, probe,
execution or response release for the general profile, even after
registration. Separate current authorized debit/attempt, revalidation
and historical settlement belong to b2; do not relax ordinary standalone
effect boundaries.

## Validation

Eighteen new tests use actual local SQLite, real CA parsing and controlled
tokenizer/template doubles (not actual native tokenizer/runtime). Test
explicit v11 migration and older migration idempotence, exact owner and
deployment inventory, consent/classification and wire bounds, same-count
ID drift, artifacts/raw/body mismatch, incorrect peer/metadata/CA and
profile, policy/lifecycle/identity expiry, scope and generation replay,
immutable revocation, concurrent review conflict, atomic rollback,
stale peer and schema refusal, retained previous scope incident and
sanitized evidence. Successful review registers exactly one destination
and one review but no debit, key files, credential/peer/dispatch attempts,
DNS or sockets, including forged receipt and meter paths. Actual
vLLM/TinyLlama deployment, tokenizer assets/optional native runtime,
peer, network egress, data-owner review and protection effectiveness remain
unqualified. No actual model calls, external traffic or real credentials.

Clean Linux Python 3.13.5 code candidate 42526d0: 1079/1088 regressions (318 tools, 685 backend, 85 frontend; nine skips, zero failures), all eight automated non-Docker validation gates passed; targeted real-model suite 230/230. Twenty repeated conflicting-registration/rollback checks passed; separate process observed and revoked the review with durable tombstone and zero debit, dispatch or credential files. Local Python 3.14 interpreter and actual native assets/runtime unavailable; required hosted gate retained. Existing Vite chunk-size and Starlette TestClient deprecation warnings remain.

Latest exact H04.4e1a hosted
[52433159355](https://github.com/infosec-shinobi/agent-range/actions/runs/52433159355)
passed five of six required jobs: Linux 3.13/3.14, PS7, isolated API
and dependency audit. PS5.1 tools failed
`test_untrusted_identity_and_body_constraints` in `test_context_lab`
with HTTP ReadError WinError 10054 (318 run, one error, 55 skips);
PS5.1 backend passed (667 run, 73 skips, zero failures/errors). Historical retirement/MCP/context/approval/containment issues
remain open; no required gate waived. macOS advisory unscheduled until
January–February 2027 review.

## Next

H04.4e1b2 was split at the debit boundary: [ADR-076](ADR-076-general-diy-sealed-admission.md) implements e1b2a protected slot and one-shot debit without execution. [ADR-077](ADR-077-general-diy-joined-execution.md) implements e1b2b joined claim and controlled effects. Original combined scope: protect an immutable owner-provisioned scoped credential,
join exact review and recomputed native fit to durable one-shot debit
and claims, revalidate identity/policy/peer/leaf/consent and actual
application wire on the same connection, compare native prompt IDs,
conservatively reconcile usage/retain uncertainty and revalidate before
response release. No fallback/retry, no implicit egress. Continue to
H04.4e2 independent controlled/registered effects, operator documentation
and live acceptance; H04.5 cross-provider, H05 management.
