# ADR-056 — Bifrost registered deployment orchestration

- Status: Accepted (H04.3c2b local orchestration implementation; live qualification pending)
- Date: 2026-12-27
- Related: [ADR-047](ADR-047-registered-model-deployment.md), [ADR-052](ADR-052-bifrost-protected-role-staging.md), [ADR-055](ADR-055-bifrost-isolated-startup-candidate.md)

## One authority and one deployment slot

Extend the trusted terminal-only manager rather than create a separate Bifrost
registry, authority, or Docker lease. The existing CLI defaults to LiteLLM
for backward compatibility; Bifrost requires explicit `--provider bifrost`
for register, start, status and stop. None of these operations are available
to the dashboard or a workload. No default Compose service or model fallback.

New registries use schema version 2, with a constrained provider column on
the existing deployment row. Version 1 registries remain usable for
LiteLLM, including existing active leases and cleanup. Before using Bifrost
with a v1 registry, execute the explicit, non-Docker `upgrade` operation.
Under the existing exclusive file lock, one SQLite transaction adds the
provider column (legacy rows are necessarily LiteLLM) and updates the version.
The migration is one-way with this CLI; older versions of the manager
refuse v2. No automatic migration during status/acceptance, no replacement registry,
no root/binding/generation/daemon/project/lease/authority changes. A second
upgrade is denied. Invalid schema/unknown provider fail closed.

Registration and preflight use the explicit provider's protected profile
loader, alias contract and current approval authority; they do not infer
provider from a filename or workload input. The same root/scope binding and
daemon fingerprint checks, fixed private network slots, unique per-daemon
outstanding lease, no recreation and lease-before-mutation semantics from
ADR-047 apply across providers. Switching requires no outstanding lease
and an explicitly staged and approved different generation at the same
registered root. Persist the selected provider, generation and lease together
in the same transaction before any Docker mutation; same-generation provider
switch is denied. Status and stop require exact provider/generation/daemon.
Emergency revocation or missing role files do not prevent exact-ID cleanup
of owned resources. No cleanup removes or renews budget or authority.

## Provider-qualified render and inspection

The manager selects only the fixed candidate path, SHA-256 and Compose
profile associated with the chosen provider. Bifrost spec digest:
`b62c6916de7194db00b159c07b2c0a57c02a63b24a9e3c1a854e345698b22705`.
Bind substitutions are limited to the existing trusted host paths, labels,
UID/GID and Bifrost gateway's exact /app/data tmpfs option string. No
unresolved interpolation or key in the rendered private manifest. Recheck
exact manifest, scope binding, approval and daemon before fixed Compose up.

Bifrost adds mandatory `io.agentrange.model.provider=bifrost` on both
containers and networks. Existing LiteLLM resources retain the exact legacy
label contract (provider marker absent). The shared inspection verifies
scope, generation, lease, project, service and network ownership; Bifrost
additionally checks exact native gateway versus Python runtime entrypoint,
role command and health probe, and exact /app/data tmpfs flags, size, UID/GID
only on gateway. Duplicate or unexpected mount destinations, anonymous or
persistent data volume, broad mounts, mismatched provider or foreign
network members deny status/cleanup. The host tmpfs options are configured
intent, not proof of the actual bound filesystem; the native launcher
independently requires the actual fresh private tmpfs. Actual Docker
inspect shapes and image/layer relationships remain separate H04.3d checks.
Status returns only normalized provider/scope/generation, deployment and
self-readiness; no provider model calls or evidence of control effectiveness.

LiteLLM-specific acceptance inventory, destructive trial and retained
authority observation explicitly deny Bifrost rows even when no resources
exist. H04.3d will add independent provider-specific qualification rather
than implicitly reuse LiteLLM success.

## Experimental operator workflow

Use an existing private registry; initialize only if none exists. For an
existing v1 registry run `python -m tools.manage_model_deployment upgrade`
once, before opting into Bifrost. Stage and approve a
Bifrost generation using ADR-052, then:

    python -m tools.manage_model_deployment register lab-one <generation> --root /private/operator/model-lab --provider bifrost
    python -m tools.manage_model_deployment start lab-one <generation> --provider bifrost
    python -m tools.manage_model_deployment status lab-one <generation> --provider bifrost
    python -m tools.manage_model_deployment stop lab-one <generation> --provider bifrost

For a scope already registered, do not re-register or replace the root.
Stop the exact prior provider/generation, stage and approve a new generation
at the same root, then explicitly start with the new provider. After a failed
start, keep the lease; status/stop the exact reserved provider/generation.
Do not use raw Compose, global prune, or delete the registry/authority.
Actual Linux Docker 28+ and Docker Desktop qualification, image scans,
runtime readiness, private UID/GID and mount semantics, routing, independent
effects and cost/egress boundaries remain explicitly pending.

## Validation

Controlled Docker CLI/inventory fixture and real private SQLite/profile
storage, not actual container execution. Tests exercise exact manifest,
provider labels, tmpfs and entrypoint checks, cross-provider empty-daemon
lease collision in both directions, v1 LiteLLM active-lease migration,
role tampering, revoked approval and cleanup, rotation in both directions
with retained prior usage, wrong provider and legacy acceptance denial.

Final targeted Linux Python 3.13.5 and 3.14.11: 183/183 each (nine new).
Separate CLI processes initialized a new registry, explicitly upgraded a
legacy schema and denied a repeated upgrade, without Docker. No new
third-party dependency or runtime requirement.

Full pinned Linux Python 3.13.5 passed all eight gates, 834/843 regressions (303 tools, 455 backend, 85 frontend; nine skips), packaged smoke passed. Existing Vite large-chunk and Starlette/Uvicorn
deprecation warnings remain. No Docker executable in the local environment.

H04.3d1 now implements the explicit [Bifrost read-only acceptance inventory](ADR-057-bifrost-acceptance-inventory.md) on these boundaries; [ADR-058](ADR-058-bifrost-workload-acceptance.md) implements H04.3d2, and live qualification remains open.
