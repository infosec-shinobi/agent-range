# ADR-039 — Model gateway provider and upstream contract

**Status** · H03 contract implemented; hosted acceptance pending. H04 and H05
own deployment, actual enforcement, probes and operator workflows; I08 owns
custom agent integration. No provider compatibility or live routing claim.

## Decision

The existing Lab 01 **tool** gateway is unchanged. Model routing is an optional,
separately authorized data-plane operation. Offline core labs run with no model
gateway, credentials, GPU or API calls. The two model gateway choices are
LiteLLM and Bifrost; backend choice is independent of gateway choice.

| Gateway intent | No model | Synthetic fixture upstream | Commercial BYOK | DIY/self-hosted API |
| --- | --- | --- | --- | --- |
| none (default) | Yes | No | No | No |
| litellm | Disable by selecting none | Planned H04 | Planned H04, opt-in | Planned H04, opt-in |
| bifrost | Disable by selecting none | Planned H04 | Planned H04, opt-in | Planned H04, opt-in |

Each cell identifies contract intent, not observed functionality or provider
version support. H04 must review and pin each gateway version, supported
protocol, health signatures, model alias mapping, upstream authentication,
configuration features and any dependency on an additional database before
enabling it. Synthetic is the starting point for both gateway adapters; no
real upstream fallback or provider API call in baseline CI.

## Host-owned configuration v1

[Python contract](../../dashboard/backend/model_gateway_contract.py) accepts
strict bounded UTF-8 JSON bytes from a trusted operator-owned local source.
[Offline example](../../infrastructure/model-gateway/offline.example.json)
and [synthetic example](../../infrastructure/model-gateway/synthetic.example.json)
are validation fixtures, not runnable Compose profiles. There is deliberately
no browser upload, settings persistence, raw key input, secret resolution,
HTTP client or Docker mutation. H05 will define protected storage, revision
and confirmation semantics; do not import these bytes through Free Lab or
general application settings.

- Required top-level fields: schema version 1, server-assigned scope ID,
  32-hex deployment generation, gateway selection and explicit route list.
  The all-zero example generation is illustrative; a deployment must allocate
  its own generation. Up to 32 unique routes; selection none requires zero
  routes. Unknown/duplicate fields, unsupported versions and implicit gateway
  selection are rejected. No configuration means offline_default.
- Route fields: unique route ID, explicit list of 1–64 agent IDs (no wildcards),
  upstream kind, model alias, endpoint, credential reference, real-call consent,
  limits. Model aliases are operator-set, not destinations supplied by agents.
  Agents may only request approved route IDs, never override target, provider,
  model, key, headers or transport settings.
- Synthetic routes use no endpoint, no credential, no consent and zero cost.
  H04 resolves the synthetic fixture as a fixed project-owned service.
- Commercial routes require HTTPS base URL, explicit real-call consent (covers
  egress and paid usage) and a positive cost cap, plus a server-side opaque
  reference such as `secret:model-test` (never the upstream key). Self-hosted
  routes likewise require consent and a preapproved URL; authentication may
  be omitted only when explicitly reviewed. Plain HTTP is restricted in v1 to
  literal loopback for self-hosted APIs. A remote Ollama/OpenAI-compatible
  server needs TLS; a container's loopback is not the host's loopback. H04
  must establish the real destination and isolation in its transport.
- URL validation rejects credentials, query, fragment, encoded and ambiguous
  authority/path forms. It is **syntax only**: it does not establish DNS safety,
  TLS peer identity or an allowed egress destination. No URLs are fetched.
- Limits: 1–120 second total call deadline; 1–131072 input and 1–32768 output
  tokens per call; 1–1000 requests and 2–1000000 total tokens across the
  approved deployment-generation/route window; nonnegative cap up to 100000
  cents (commercial nonzero). These are configurable contract ceilings, not
  provider limits, measured token counts or cost estimates. H04 must reserve
  request and input+output budgets atomically before dispatch and reconcile
  actual usage conservatively; unknown pricing/usage blocks paid calls when a
  safe upper bound cannot be established. Never auto-renew the window or retry
  an ambiguous billable request. A generation change requires fresh approval;
  a restart cannot replenish a consumed budget. Bound request/response bytes
  independently of token limits. No streaming, arbitrary tools or retries are
  implied by v1.

## Trust and enforcement

1. Authenticate the agent using a verified issuer/audience or reviewed workload
   identity. Consult fresh lifecycle state; missing/retired/suspended identity
   or failed authority means deny before dispatch.
2. Resolve the exact owned environment/generation and named route server-side.
   Evaluate independent route authorization for the authenticated agent and
   bind the policy verdict to the same scope, generation, agent and route.
   H03's pure `admit` function compares that binding, active status, configured
   allowlist and trusted per-call token bounds; it neither verifies credentials
   nor obtains real policy decisions. Typed inputs must not be constructed from
   agent-provided JSON. A positive result is necessary, not sufficient.
3. H04 reserves budget, resolves the scoped secret reference exclusively on the
   server and obtains approved destination settings. Do not expose upstream
   keys, admin/master keys or other routes to the agent. Separate agent identity,
   model gateway service credential and upstream credential. Reject missing,
   invalid or revoked references without fallback.
4. Enforce a project-specific outbound destination allowlist with TLS checks,
   DNS/address validation (including private/link-local/metadata exclusion except
   explicitly approved self-hosted targets), no redirects or ambient proxies,
   bounded network/response deadlines and no default Internet egress from the
   experiment network. Verify requests cannot bypass the model boundary or
   reach other project/admin services. H04/I08 own actual negative network tests.
5. Record normalized route decision, outcome category, duration and bounded
   metering only after defining a versioned sanitized evidence contract. Do not
   store prompts, output text, headers, keys, secret reference names, endpoint
   URLs or raw provider errors in evidence/export. The contract uses fixed
   diagnostics and a static capability matrix, not its private config as a
   public projection. Provider health, authorized routing, budget enforcement
   and control effectiveness are distinct.

## Acceptance and dependencies

Run `python -m unittest dashboard.backend.test_model_gateway_contract -v`.
Tests validate both gateways with all upstream kinds, disabled default,
strict schema, consent, credential-reference shape, endpoint syntax, route
and scope binding, token bounds, safe representation and both examples.
Network creation is prohibited in default and matrix tests. No package or
lockfile change. Real authentication, budget state, secret resolution,
egress control, gateway deployment and invocation were explicitly unimplemented
in H03. H04.1 subsequently implements only the offline fixture and durable
synthetic budget reservations in [ADR-041](ADR-041-offline-synthetic-model-provider.md);
[ADR-059](ADR-059-real-route-approval-metering-contract.md) implements a separate real-route approval intent and conservative metering proposal around unchanged H03 v1. Durable real authority, tokenization, secret and transport enforcement remain future work.
See [validation backlog](../validation-todo.md#h03h05--i08--optional-live-model-provider-acceptance)
and [Free Lab isolation](ADR-010-free-lab-environments.md).
