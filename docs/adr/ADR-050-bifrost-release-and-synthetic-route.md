# ADR-050 — Bifrost immutable candidate and private synthetic route

**Status** · H04.3a implemented as a metadata review and local HTTP fixture.
No Bifrost image execution, deployed gateway, signature provenance,
vulnerability scan, ingress authorization or network isolation qualification.

## Release and provider-specific differences

Select OSS HTTP transport [v2.9.2](https://github.com/maximhq/bifrost/releases/tag/transports/v2.9.2)
(2026-12-18), not a moving tag, enterprise image or the separately versioned
core module. The annotated transport tag resolves to source commit
`8dd4e5ce78e8571546a0020561ae66b141cc4ceb`. The
[release inventory](../../infrastructure/model-gateway/bifrost.release.json)
records the Docker Hub OCI index digest, Linux AMD64 and ARM64 child
manifests and image configuration digests. Retrieved with the registry's
public pull token and SHA-256 verified the raw index, both selected manifests
and their configuration bytes. Both configurations declare user 1000:0,
entrypoint /app/docker-entrypoint.sh, command /app/main, working directory
/app, port 8080/TCP, volume /app/data and a /health self-probe. No layers
downloaded or executed. The source tag is separately observed, not a
verified source-to-image attestation; no signature or SBOM provenance
claim. Before launch, establish vendor signature/attestation availability
and verify exact digest provenance or explicitly document an owner-approved
alternative; scan exact base and derived image OS/application dependencies.

Reviewed documentation at that exact source commit:
[transport README](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/transports/README.md),
[runtime contract](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/docs/deployment-guides/runtime-contract.mdx)
and [provider configuration](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/docs/quickstart/gateway/provider-configuration.mdx).

| Boundary | LiteLLM candidate | Bifrost candidate design input |
| --- | --- | --- |
| Model request | Fixed alias | Provider-qualified model, fixed OpenAI provider and unqualified upstream alias |
| Health | /health/readiness | /health; documented 200 ready, 503 on configured store failure; exact response body still unverified |
| Vendor listener | 4000 | 8080; dashboard, API and metrics share listener |
| Data | Static generated config | /app/data and OSS SQLite defaults; prove disabled/ephemeral stores and absence of anonymous volumes |
| Destination | Fixed private synthetic upstream | Explicit network_config base_url and private-network permission; independently test exact path, no metadata/external destinations |
| Credentials | Staged master and upstream credentials | Independently qualify inference virtual-key/authentication semantics; do not assume LiteLLM master-key semantics |

Do not enable Bifrost's automatic routing, fallbacks, retries, tools/MCP,
semantic cache, guardrails with model calls, external discovery, telemetry,
logging/prompt persistence or other upstreams. Review exact config schema
and startup behavior in H04.3b/c. A private-network permission is not a
destination allowlist. All gateway and upstream access must remain on
separate isolated networks as in ADR-046/047; Bifrost's shared HTTP listener
must not be reachable from workloads. Validate no default egress or ambient
provider credentials; unknown settings must fail closed.

## First fixture boundary

The host-only `bifrost_synthetic_route` accepts only an explicitly selected
Bifrost single synthetic route, non-placeholder generation, zero real-call
consent/cost, no endpoint or secret reference, and an unqualified
conservative ASCII model alias. It computes the fixed `openai/<alias>`
gateway name and plain upstream alias. This is a design constraint informed
by vendor documentation; actual stripping/response naming remains
unqualified. No arbitrary provider name or slash/colon alias.

`BifrostSyntheticUpstream` explicitly selects that contract while reusing
the existing narrow synthetic ASGI implementation, separate upstream
bearer, body and response bounds, deterministic byte-unit metering and
independent count. It accepts only the unqualified upstream model; its
private /health/readiness is not the vendor /health. The original
SyntheticUpstream and existing LiteLLM approval/ingress/deployment gates
remain LiteLLM-only. Neither standalone fixture authenticates workloads,
establishes policy, reserves budget or selects a live provider. No route
registration, Compose file or actual external request is added.

Tests run actual separate loopback HTTP with Bifrost config (including
credential, override, path, model-prefix, size, byte usage and independent
effect checks), constructor rejection and offline mapping. The inherited
HTTP suite runs separately for each provider configuration, not a claim
that actual gateways behave identically. Targeted H03–H04 combined suite:
129/129 on Linux Python 3.13.5 and 3.14.11 (12 added). The existing
LiteLLM runtime Dockerfile module subset imports in isolation on 3.14;
no dependency on the new Bifrost-only module. Full pinned Linux Python 3.13.5 candidate passed all eight gates, 780/789 regressions (294 tools, 410 backend, 85 frontend; nine skips), packaged smoke passed. No actual Docker execution.

## Next increments

- H04.3b: provider-specific fixed gateway protocol transport, response
  mapping and health contract with local stand-ins; extend the existing
  approval authority explicitly and prove no provider substitution, budget
  reset, credential crossover, or retry/fallback path.
- H04.3c: extend protected profile staging, registered private runtime and
  orchestrator with fixed provider-specific candidate, separate credentials,
  exact image/config/runtime checks and no launch outside registered workflow.
- H04.3d: independent Bifrost behavioral/image/network acceptance using
  ADR-048/049 methodology; actual Docker, provenance, scans, and vendor
  behavior are separate acceptance gates. H04.4 and H04.5 remain future work.
