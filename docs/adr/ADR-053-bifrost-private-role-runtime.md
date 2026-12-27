# ADR-053 — Bifrost private role runtime candidate

- Status: Accepted (H04.3c2a1 implementation candidate; no live qualification)
- Date: 2026-12-26
- Related: [ADR-046](ADR-046-private-model-runtime-candidate.md), [ADR-050](ADR-050-bifrost-release-and-synthetic-route.md), [ADR-051](ADR-051-bifrost-local-transport-and-authority.md), [ADR-052](ADR-052-bifrost-protected-role-staging.md)

## Decision and delivery split

Split H04.3c2a into c2a1 (private Python runtime) and c2a2 (exact
Bifrost vendor configuration, startup, isolated Compose and storage
candidate). The former does not create a Compose launch path. Registered
preflight/lease/start/stop remains H04.3c2b; actual independent vendor
qualification remains H04.3d. The formal H04 work package stays Open.

The explicit Bifrost runtime entrypoint uses the same fixed single-project
network slots as ADR-046, not a parallel scope or a second ledger:

| Role | Candidate address | Boundary |
| --- | --- | --- |
| Workload | 172.29.252.3 | No mounts; only fixed ingress |
| Ingress | 172.29.252.2:8000 | Exact workload peer, self-only readiness; gateway side .10 |
| Gateway | 172.29.252.11:8080 | Fixed Bifrost vendor candidate address/port, back side .18 |
| Synthetic upstream | 172.29.252.19:8000 | Exact gateway back peer and separate upstream key |

These are intended private network slots, not a claim of actual
reachability or vendor bind behavior. The existing registered orchestrator
still knows only the LiteLLM candidate. No Docker or default Compose
service, dashboard route, application settings or arbitrary URL selection
is added. The future registration must reject cross-provider slot or lease
collisions and preserve one scope/root authority.

Use the common bounded HTTP and runtime operations with concrete
provider-specific construction. The private Bifrost transport targets
only the literal gateway slot and fixed inference path, uses
openai/<alias> and exact synthetic response validation; the bounded
readiness probe uses the separate fixed /health without credentials or
inference. The ingress requires the Bifrost approval store and existing
identity/lifecycle/policy/atomic reservation. The upstream checks the
exact private peer and accepts only the unqualified model plus the
separate upstream key; the private process-epoch effect file is
independent of the ledger and is not a network endpoint.

Both runtime role loaders verify canonical staged route bytes, exact
role-specific files, bounded key formats/private regular-file storage,
non-root POSIX identity, and approval for ingress. The stricter canonical
check preserves compatibility with existing ModelProfile bundles. The
upstream is never mounted with the authority. The runtime entrypoint
provides fixed local role readiness and controlled workload/effect
commands for a future registered acceptance workflow; it does not
authorize or expose arbitrary commands. The original LiteLLM entrypoint
and image module allowlist remain provider-exclusive.

The separate [Bifrost Python runtime Dockerfile](../../services/bifrost-model-runtime/Dockerfile)
uses the existing immutable Python 3.14 base and exact runtime dependency
lock; it copies only the common and Bifrost modules, runs non-root and
has a fixed Bifrost entrypoint. The image has not been built or run.

## c2a2 vendor design inputs

[ADR-054](ADR-054-bifrost-vendor-config-candidate.md) implements c2a2i
source/schema-reviewed config and health; [ADR-055](ADR-055-bifrost-isolated-startup-candidate.md) implements the c2a2ii wrapper/Compose candidate, awaiting registered orchestration and live acceptance.

Re-read the documentation at pinned source commit
`8dd4e5ce78e8571546a0020561ae66b141cc4ceb`:
[runtime](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/docs/deployment-guides/runtime-contract.mdx),
[storage](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/docs/deployment-guides/config-json/storage.mdx),
[client](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/docs/deployment-guides/config-json/client.mdx),
[providers](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/docs/deployment-guides/config-json/providers.mdx),
[governance](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/docs/deployment-guides/config-json/governance.mdx),
[plugins](https://github.com/maximhq/bifrost/blob/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/docs/deployment-guides/config-json/plugins.mdx).
The vendor documents APP_HOST/APP_PORT/APP_DIR, a shared API/admin/metrics
listener, default SQLite stores if omitted, explicit file-only storage,
environment key references and virtual-key provider/model/key-ID allowlists.
Do not equate empty plugins with disabling built-ins: local Prometheus
telemetry is documented as always present, so c2a2 must isolate the shared
listener and disable external exporters, not claim all telemetry is off.
The source docs distinguish config and logging stores, and inference
auth and admin authentication. The exact pinned schema, file-only
virtual-key enforcement, private-network setting, model discovery,
entrypoint behavior and upstream path composition require separate c2a2
review/validation before rendering the candidate. No wildcard allowlists
or ambient credentials.

## Qualification

159/159 combined targeted tests passed on Linux Python 3.13.5 and
3.14.11 (ten new); both exact runtime module subsets import in isolation
on 3.14.11, including a clean environment with only the nine locked
runtime dependencies and dependency consistency check. A separate process
with just the Bifrost image allowlist and lock reopens an approved profile,
loads both roles and denies the LiteLLM loader. Full pinned Linux Python 3.13.5 passed all eight gates, 810/819 regressions (294 tools, 440 backend, 85 frontend; nine skips), packaged smoke passed. Local regression exercises independent ASGI boundaries and controlled
HTTP stand-in translation with actual authority reservations and upstream
effects, stale/revoked readiness, wrong peer/Host/provider/key, model
prefix and body constraints, no retry/refund after outage, generation
and role storage checks, process-epoch effect evidence and fixed runtime
entrypoint. No real private addresses bound, actual Docker networks
created, Bifrost virtual key provisioned, vendor configuration rendered
or external model called. Vendor listener binding, IPv4 reachability,
inference-only key semantics, configured stores, ephemeral /app/data and
prompt/log/egress behavior all require explicit c2a2 design and c2b/d
qualification. Native Windows ACLs remain unqualified. Offline/no-LLM
default unchanged.
