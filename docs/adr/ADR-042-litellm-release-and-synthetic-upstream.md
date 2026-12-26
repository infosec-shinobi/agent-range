# ADR-042 — LiteLLM release review and private synthetic HTTP upstream

**Status** · H04.2a implemented; private local HTTP fixture qualified.
H04.2 overall remains open. No LiteLLM instance, image execution, gateway
ingress, credential provisioning, Compose deployment or network isolation
claim. Extends [ADR-039](ADR-039-model-gateway-provider-contract.md) and
[ADR-041](ADR-041-offline-synthetic-model-provider.md).

## Pinned candidate

On 2026-12-25 review the vendor's stable
[1.115.1 release notes](https://docs.litellm.ai/release_notes/v1.115.1/v1-115-1)
and [release cycle](https://github.com/BerriAI/litellm-docs/blob/main/docs/proxy/release_cycle.md).
Select 1.115.1, the current stable patch at review, rather than the 1.116 RC,
a moving tag, or the legacy image variants. This is a candidate, not a
claim that the image or all dependencies are safe.

[Release inventory](../../infrastructure/model-gateway/litellm.release.json)
records the immutable GHCR reference, Linux AMD64/ARM64 child manifests,
config digests and declared launch metadata. Fetched the OCI index with
the registry's public pull token, SHA-256 verified the raw index, both
platform manifests and both configs, and compared the config metadata.
Both configs declare UID/GID 65532, entrypoint
`/app/docker-entrypoint.sh`, working directory `/app`, and TCP 3000,
4000, 4001. Inherited OCI base-image labels do not establish application
source provenance. No layers were pulled, image executed, SBOM attestation evaluated, or actual vulnerability scan performed. Docker is unavailable in this environment. [Vendor image-signing guidance](https://github.com/BerriAI/litellm-docs/blob/main/docs/proxy/docker_image_security.md)
describes keyless signing. Retrieved Cosign v3.1.7 into temporary
workspace storage, verified its executable SHA-256 against the immutable
official GitHub release asset digest, then verified the exact candidate
index with the explicit workflow identity and issuer:

```bash
cosign verify \
  --certificate-identity https://github.com/BerriAI/project-releaser/.github/workflows/release.yml@refs/heads/main \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  ghcr.io/berriai/litellm@sha256:77a5829661ef3bcf03ba661ce9e59668ceaab6e1d1dc6dc52b14811209c43110
```

Successful verification returned one signature for the exact digest,
validated claims, the transparency log and trusted signing certificate.
This establishes vendor signature provenance, not image vulnerability
status or runtime compatibility. Repeat verification before deployment,
inspect image/runtime dependencies, and audit the OS/application image.
No shared host install.

Vendor docs indicate OpenAI-compatible routing with a configured base
[URL](https://docs.litellm.ai/docs/completion/developer_role), separate
[readiness/liveness](https://docs.litellm.ai/docs/proxy/deploy/ha/overview)
that do not send model requests, and explicit
[telemetry disabling](https://docs.litellm.ai/docs/proxy/telemetry).
These are design inputs, not observed behavior of the pinned image.
The vendor's full deployment example includes PostgreSQL. Verify whether
a static single-model proxy can run without database, UI, metrics,
control-plane, cache or spend-log dependencies on this exact release;
do not silently enable them. Verify retry/fallback and disabled telemetry
semantics in the actual runtime before making a compatibility claim.

## Private synthetic upstream interface

[ASGI callable](../../dashboard/backend/synthetic_model_upstream.py)
is deliberately not registered in the dashboard, executable as a
standalone CLI, advertised as an agent API, or deployed by default.

- Accept a trusted host-owned H03 LiteLLM config with exactly one
  synthetic route and no upstream key, endpoint, real-call consent or cost.
  This first fixture intentionally supports a single fixed route; expand
  only when scoped routing is tested.
- The host injects a separate high-entropy service bearer credential
  (32–128 URL-safe ASCII bytes). Reject missing/duplicate/incorrect
  authorization before reading the body; constant-time compare, no key in
  responses. A syntactically valid service key is not agent identity,
  independent policy, or budget enforcement. Host generation/allocation
  and protected service-key distribution still need implementation.
- Expose only `GET /health/readiness` (fixed readiness, no model dispatch)
  and authenticated `POST /v1/chat/completions`; reject query strings and
  nonliteral raw paths. No network admin, counters, model inventory,
  streaming, tools, arbitrary roles, destination, endpoint, headers,
  model override or real-provider fallback.
- Strict UTF-8 JSON, duplicate-field rejection, exact model alias, one user
  text message, exactly one output-limit field (`max_tokens` or
  `max_completion_tokens`), and optional explicit false streaming.
  Only bounded JSON content with single valid content length; no chunked,
  compressed or oversized body. Total body read deadline three seconds.
  H04.1 backend enforces per-call input/output bounds before dispatch.
- Use the H04.1 backend to produce fixed/truncated text with synthetic
  byte-unit usage. OpenAI-shaped usage names are compatibility fields,
  **not** actual model tokenization, cost or billing. Response metadata
  uses fresh IDs/time; content is deterministic. No prompt echo, raw
  provider errors, credential or URI in error responses.
- Local trusted inspection of the independent dispatch counter is not
  an HTTP endpoint. An actual deployed profile needs a protected method
  to corroborate upstream effects. Readiness is not authorization or
  demonstrated control effectiveness.
- This downstream fixture is not the authorization enforcement point.
  The future agent-facing ingress must authenticate and read fresh lifecycle
  state, obtain the exact policy decision, reserve the existing durable
  budget, and dispatch a fixed approved alias through the private gateway.
  Isolate both gateway administration and this upstream from agents and
  unrelated projects. Do not give agents either credential. No raw
  credentials in config, evidence, Docker inspection or environment exports.
  There is intentionally no route from a default lab to this callable.

## Acceptance

Run from the root with the existing pinned host dependencies:

```bash
python -m unittest dashboard.backend.test_model_gateway_contract dashboard.backend.test_model_provider dashboard.backend.test_synthetic_model_upstream -v
```

New real loopback Uvicorn tests independently inspect fixture dispatches:
positive deterministic bounded response; alternative output-limit form;
readiness with no dispatch; denial of missing/wrong/duplicate credentials;
unapproved models/streaming/tools/roles/overrides; invalid UTF-8/JSON;
body and content-type bounds; unavailable administration. Separate ASGI
boundary tests cover total body read timeout and chunk overrun; construction
tests reject real, disabled, Bifrost, multi-route and invalid credentials.
No actual LiteLLM client behavior is inferred from these tests.

Next H04.2b: trusted ingress and fixed LiteLLM transport adapter, actual
identity/lifecycle/policy checks and durable budget binding. H04.2c:
digest-pinned opt-in deployment, service credentials, isolated network,
fixed readiness observation and no bypass. H04.2d: actual pinned runtime,
negative isolation and recovery, sanitized evidence and cleanup; verify
signature and advisory/image gates before claiming support. H04.3 through
H04.5 remain unchanged. See the [delivery plan](../architecture/h04-model-gateway-delivery.md)
and [acceptance backlog](../validation-todo.md#h03h05--i08--optional-live-model-provider-acceptance).
