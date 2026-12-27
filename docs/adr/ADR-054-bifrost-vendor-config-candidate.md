# ADR-054 — Bifrost vendor configuration contract candidate

- Status: Accepted (H04.3c2a2i host-only; no vendor execution)
- Date: 2026-12-26
- Related: [ADR-050](ADR-050-bifrost-release-and-synthetic-route.md), [ADR-051](ADR-051-bifrost-local-transport-and-authority.md), [ADR-052](ADR-052-bifrost-protected-role-staging.md), [ADR-053](ADR-053-bifrost-private-role-runtime.md)

## Source-qualified decisions

Split c2a2 into c2a2i (vendor config and health contract) and c2a2ii
(actual isolated candidate image wrapper and Compose specification).
No supported launch in either until the registered orchestration
increment. The pinned OSS image remains v2.9.2, source commit
`8dd4e5ce78e8571546a0020561ae66b141cc4ceb`. Re-read the actual
[source config schema](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/transports/config.schema.json),
[config loader](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/transports/bifrost-http/lib/config.go),
[health handler](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/transports/bifrost-http/handlers/health.go),
[provider key structure](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/core/schemas/account.go),
[OpenAI provider](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/core/providers/openai/openai.go),
[core dispatch loop](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/core/bifrost.go),
[catalog sync](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/framework/modelcatalog/datasheet/sync.go),
[image build](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/transports/Dockerfile)
and [entrypoint](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/transports/docker-entrypoint.sh).
This is source review, not a source-to-image attestation.

- **Management authentication:** the pinned loader requires a config store
  to apply the configured dashboard/admin authentication. Select an explicit
  SQLite config store at /app/data/config.db, to be confined to fresh private
  bounded tmpfs by c2a2ii (not persistent storage). Do not call this a
  no-store candidate. Logs and vector stores explicitly disabled. The
  independent Agent Range approval and budget authority remains separate,
  durable and writable only by ingress.
- **Keys and route:** the Go Key struct accepts explicit IDs and the pinned
  config loader generates IDs only when absent. Specify one fixed upstream
  key ID and one distinct virtual key ID, one provider, one model and exact
  allowed key ID; no wildcard/all-provider allowance. IDs are labels, not
  secrets or Agent Range scope identities. Each scope/generation still
  uses separate staged credentials. The OpenAI adapter appends /v1/chat/completions
  to the base URL; the literal base is http://172.29.252.19:8000, without /v1.
  Explicit private-network permission is not an egress allowlist. No
  direct-key bypass, configured max_retries=0, no routing rules, cancel on
  disconnect, no raw request/response logging or alternate provider. The
core dispatch loop can grant extra attempts outside max_retries, so the
setting is not proof of zero vendor retries. Qualify actual independent
effects, including failed requests, before enabling the candidate.
- **Health:** exact pinned handler returns status ok with
  components.db_pings=ok after configured store checks. Replace earlier
  stand-in empty-components assumption in both Bifrost transports and
  fixtures; disabled pings, missing/unknown components, malformed or
  duplicate bodies fail closed. Do not infer inference/control effectiveness.
- **Discovery/egress:** pin local file catalog paths and turn off periodic
  live-provider and MCP catalog refresh; no external catalog URLs or
  opt-in plugins. The catalog source supports file URLs; pinned schema
  documents zero for these two periodic refresh intervals. Local catalog
  files and startup behavior still require c2a2ii design and c2b/d
  qualification. Pricing refresh cannot be set to zero under the pinned
  schema; use only the local pricing file. Vendor may perform initial
  model discovery; do not claim zero vendor egress from config alone.
  Built-in local metrics remain; no configured external exporters.

## Host-only renderer

`dashboard/backend/bifrost_gateway_config.py` checks the exact canonical
gateway role descriptor, bounded single unqualified ASCII alias, private
POSIX owner, regular unlinked role files and the provider-specific staged
key shapes. It derives a fixed config and fresh independent runtime-only
admin password, in memory only. The returned process environment is an
allowlist of the three key values and fixed HOME/TMPDIR, not inherited
proxy/credential/database/bootstrap variables. Config has env references
only, not raw secrets; no filesystem writes, CLI output, vendor execution,
or arbitrary destination. The candidate admin credential never enters the
ingress or upstream role. No modifications to the role bundles or ledger.

Offline exact source-schema check: `python -m tools.check_bifrost_vendor_schema PATH`.
Obtain the file from the exact pinned source commit above; the tool reads
bounded bytes, requires SHA-256
`4524dd4040c52ad5b8b6046b90c38bd726392a073018a8e25653d26a2a73bc23`
and validates the fixed synthetic config using its declared 2019-09
JSON Schema dialect and local references (all 505 references reviewed as
local).
It never fetches a schema or prints a model, key or vendor error. The
actual source schema (702012 bytes) was retrieved through the pinned Git
object and the exact hash-verified check passed. Schema validation is
necessary, not evidence of runtime compatibility or enforcement. 169/169
combined targeted tests passed on Linux Python 3.13.5 and 3.14.11
(ten new); the final schema dialect check and new ten tests passed on both.
A separate Python 3.14.11 process reopened a staged maximum-length alias
role, rendered the exact schema-valid config, found no service/admin
secret in config and verified role files unchanged. Full pinned Linux Python 3.13.5 passed all eight gates, 820/829 regressions (294 tools, 450 backend, 85 frontend; nine skips), packaged smoke passed.

## c2a2ii design inputs and remaining qualification

[ADR-055](ADR-055-bifrost-isolated-startup-candidate.md) implements the
launcher and standalone Compose candidate; the following design inputs
remain relevant to actual Docker/vendor qualification.

The pinned vendor image is Alpine (musl/CGO enabled); do not copy its
binary into the existing Debian Python runtime and assume compatibility.
Choose a bounded, audited startup implementation with a compatible
immutable base or a precisely validated host-rendered contract. Before
launch, require fresh private tmpfs over /app/data including the image's
declared volume, fixed local catalog data inputs, fail closed if config
missing/invalid (vendor otherwise defaults), exact secret environment,
non-root UID and separate readiness. Isolate the shared vendor
API/admin/metrics listener; no ports published, no broad mounts, no
external networks or default egress. Qualify management vs inference key
and direct-route denial separately. Verify actual SQLite migrations,
store health, local catalog behavior, absence of prompt persistence and
outbound traffic, exact response shape and budgets in H04.3d. No Docker
available locally, no image build or vendor process started. Offline/no-LLM
default and existing LiteLLM deployment path remain unchanged.
