# ADR-051 — Bifrost local bounded transport and provider-bound authority

**Status:** H04.3b implemented as a controlled local HTTP/SQLite fixture.
No deployed or supported Bifrost runtime, vendor inference authentication,
actual network isolation, image signature/advisory or real-provider claim.

## Decision

Keep the existing LiteLLM constructors and protected staging/deployment gates
LiteLLM-only. Explicit host construction of BifrostApprovalStore,
LocalBifrostTransport and LocalBifrostIngress selects the single synthetic
Bifrost config from ADR-050. No route registration, UI, Compose, automatic
provider choice, secret resolution or real-call consent is added.

Reuse the ADR-043 SQLite transaction, not a parallel ledger. The same schema,
scope/generation primary keys, active-scope CAS and full config fingerprint
(including provider) protect existing data. Provider-specific approval adapters
validate configuration before approval and on each admission/ownership check;
reopening the same generation under another provider cannot reset the budget,
and changing provider requires explicit fresh-generation CAS by the trusted
owner. Old credentials remain bound to the original generation. A separate
root, rollback or malicious host administrator remains outside this trust
boundary. No DB migration or budget replenishment. The default LiteLLM
authority, profile and deployment tool remain closed to Bifrost.

The trusted internal ProviderRequest now necessarily carries the selected
gateway as well as its existing exact scope/generation/route/model fields.
Both the shared synthetic adapter and fixed HTTP transport compare that
gateway to their own config before dispatch. This does not authenticate an
arbitrary prepared object: it remains an internal type, never deserialized
from agent input. The real agent-facing request remains route, prompt and
output limit only. Credential, fresh lifecycle, policy and conservative
reservation checks precede dispatch; cancellation and outage do not refund.

## Protocol

The local Bifrost adapter fixes literal IPv4 loopback and a trusted port, then
POST /v1/chat/completions with exactly openai/<approved alias>, one text user
message, approved output limit and false streaming. No arbitrary provider,
endpoint, API key, forwarding headers, proxy, redirects, tools or retries.
The gateway fixture separately accepts the distinct sk-bf- plus 48 lowercase
hex character credential format. This is an intentionally narrow candidate
based on the pinned vendor's documented example, not a claim that an
inference-only virtual key or any management restriction works in the actual
image. Workload credentials and LiteLLM service keys cannot be substituted;
the gateway's separate upstream credential is never held by ingress.

Reuse the strict common bounded HTTP body/response and absolute deadline
logic. The Bifrost stand-in translates the qualified name to the unqualified
upstream model on a separate loopback HTTP endpoint and returns that exact
unqualified model. Exact deterministic content and byte-unit usage only;
wrong model, content, usage, status, extra fields or unbounded/encoded
response fail closed. Vendor response translation and fields still require
independent live acceptance; do not loosen checks just to make the image work.
The reservation remains charged on failure, no fallback or retries.

Readiness is a separate host-side GET /health, no authorization credential,
inference call or budget transaction. Pinned source documents a 200 status
with JSON status ok, optional component map, and 503 unavailable:
[health path](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/docs/openapi/paths/management/health.yaml),
[health schema](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/docs/openapi/schemas/management/health.yaml),
[virtual keys](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/docs/features/governance/virtual-keys.mdx).
The initial local no-store stand-in accepted absent/empty components;
H04.3c2a2i [ADR-054](ADR-054-bifrost-vendor-config-candidate.md) corrects this
to the pinned source handler's exact status ok and components.db_pings=ok;
empty/disabled/unknown components now fail closed. The probe is
bounded to two seconds/1024 bytes, no proxy/redirect/retry; normalized
scope/generation, capture time, status, duration, state/reason, host_http
and control_effectiveness not_assessed. This is a local fixture observation,
not a deployed service registration, ongoing freshness claim or policy effect.

## Acceptance

Separate actual loopback ingress, stand-in gateway and private upstream
HTTP servers demonstrate translation, credential separation, independent
upstream effects and retained SQLite reservations. Negative tests cover
provider substitution even with matching route/scope/generation/limits,
cross-provider CAS and token reuse, cross-scope identity, expiry, retirement,
revocation, simultaneous reservations, redirects, outage/recovery, malformed
synthetic result, response size/deadline, no credential or inference in health,
and invalid health bodies. No raw credential, prompt or provider error
is returned as evidence. The existing LiteLLM runtime module subset imports
without the Bifrost module. Combined targeted 140/140 on Linux Python
3.13.5 and 3.14.11 (11 new). A separate Linux 3.13.5 loopback check
observed timeout with a single unauthenticated GET and connection failure
against a reserved non-listening port; no model dispatch. Full pinned Linux Python 3.13.5 candidate passed all eight gates, 791/800 regressions (294 tools, 421 backend, 85 frontend; nine skips), packaged smoke passed. No actual Docker or Bifrost runtime.

H04.3c next, split into c1 provider-specific role bundles, c2a private
runtime and c2b registered candidate orchestration, exact image/config and
network controls.
Preserve scope/root/daemon/lease protections and do not allow automatic profile
switch or volume creation. H04.3d actual image/provenance, network, virtual key,
readiness, model response, telemetry and behavior qualification remains open.
