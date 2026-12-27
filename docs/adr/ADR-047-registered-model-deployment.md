# ADR-047 — Registered model fixture deployment orchestration

Status: H04.2c2b implementation delivered, actual Docker and pinned
LiteLLM runtime acceptance still H04.2d. No deployment by default.

## Decision

[ADR-056](ADR-056-bifrost-registered-deployment.md) extends this contract
with explicit Bifrost selection, registry v2/legacy compatibility and
provider-bound resource validation; the shared authority and lease remain.

The trusted terminal only CLI `python -m tools.manage_model_deployment`
owns explicit registration, startup, readiness inspection and shutdown.
It is not a dashboard, workload, HTTP or Free Lab API. It requires a
non-root POSIX operator with a local Linux Docker Engine 28+ context and
an explicitly initialized owner-private per-account registry at
`~/.agent-range-model-deployments`. Windows-native execution fails closed.
The existing trusted Docker adapter filters the environment and pins the
local context/daemon. No arbitrary Docker/Compose flags or URLs are
accepted. Direct raw Compose launch is unsupported.

The registry stores one permanent profile root/binding per scope and the
daemon-ID fingerprint, with one durable outstanding deployment lease per
daemon. The scope, root, approval DB binding and project name cannot be
registered twice or overwritten. A project name is derived from the
scope digest, not an agent-provided project name. This is a per-operator
registry: other host/Docker administrators can bypass it, and restoring
old host state cannot be detected against a malicious administrator.
Do not create another registry or use another account to renew a budget.
An explicit initialization refuses an existing directory; no implicit
recreation, registration deletion or root replacement path exists.

Before launch:

1. Verify exact registered root, scope, approved generation and database
   binding, the role files and key pair consistency from ADR-045, and
   private owner UID/GID (non-root). Check the model alias for the narrow
   runtime contract and reject unexpected authority directory files.
2. Confirm the local daemon identity and version. Inventory all local
   daemon networks and all matching project containers. Reject foreign
   project resources, any overlapping IPv4 daemon subnet, malformed
   inventory or existing lease, rather than reusing a network or project.
   Actual host/VPN route overlap and Docker Desktop UID mapping remain
   live acceptance requirements.
3. Render the exact SHA-256-bound checked-in candidate into a private
   registry-local JSON Compose file. Only the scope/generation/lease
   labels, validated role/authority paths, trusted build location and
   host owner UID/GID are substituted; no inherited Compose interpolation,
   host credentials or raw service keys in the file. The default Compose
   stack is unchanged. The Docker 28 internal bridge gateway mode is
   explicitly isolated, IPv6 disabled, IP forwarding off and container
   DNS set to loopback. This is configured intent; actual reachability
   must be proven. [Docker Engine 28 release notes](https://docs.docker.com/engine/release-notes/28/).
4. Persist a random deployment lease before any Docker mutation, hold the
   private per-account registry lock over the operation and run the fixed
   Compose validation command. Recheck inventory, manifest, authority
   binding and daemon before the fixed opt-in `up --detach --build
   --no-recreate` command. Startup or inspection failures leave the
   lease reserved, including when no containers were created. No blind
   retry, implicit lease clear, force recreate or automatic network reuse.

After startup, exact project/service/one-off/scope/generation/lease labels,
container name/ID, private role/authority mounts, non-root user,
capability/read-only/security settings, no published ports, fixed
network endpoints and isolated network options/membership are checked.
Originally the workload slot was not automatically populated; ADR-049 adds one registered idle no-mount controlled probe, not a general agent runtime. A container
with altered ownership, mount or unexpected attached peer is not accepted.

Status is a fresh terminal-only, scoped and generation-bound observation
of deployment and Docker self-readiness, with a capture-start timestamp
and fixed role IDs. Missing service is absent; unknown or unhealthy is
not ready. It never returns raw daemon IDs, logs, paths, credential values
or provider metadata. It does not perform model requests, reauthorize
agents, grant control effectiveness or imply a complete H02 dashboard
integration. The original approval authority remains the only admission
and budget boundary.

Stop checks exact registered generation and daemon and verifies the
owned container/network inventory before any mutation. Stop and remove
only exact matching container IDs, then reinspect and remove only exact
owned empty network IDs. No force, global prune, volume deletion, profile
root removal or automatic revocation. Clear the lease only after verified
absence. Stop still works if approval is revoked or role material becomes
unavailable, as long as the actual owned mount/network identity can be
verified. Ambiguous inventory or unknown peers block cleanup; a trusted
operator must inspect/resolve the conflict, not delete the registry.
Explicit subsequent generation approval and startup use the same
durable authority; neither container restart nor cleanup resets budget.

## Experimental operator workflow

The commands below are provided for H04.2d controlled acceptance and do
not establish supported production use. Docker was absent in the
implementation executor. Stage and approve a fresh exact generation as
in [ADR-045](ADR-045-scoped-model-profile-staging.md); no commercial
upstream, paid call, or actual agent credential is necessary for readiness.

```bash
python -m tools.manage_model_deployment init
python -m tools.manage_model_deployment register lab-one <generation> --root /private/operator/model-lab
python -m tools.manage_model_deployment start lab-one <generation>
python -m tools.manage_model_deployment status lab-one <generation>
python -m tools.manage_model_deployment stop lab-one <generation>
```

Never run the raw candidate directly. If startup is denied after reserving
a lease, invoke status and stop on the exact registered generation before
trying again; stop may refuse if actual ownership or containment differs
from the reviewed contract. Do not use `docker compose down -v` or delete
the staging/registry root as recovery. In H04.2d qualify Docker inspect
field shapes and CLI flag compatibility, actual UID/GID mapping, network
options, no unintended host/external access and model request translation
against the pinned gateway. The gateway master key is privileged, not
an inference-only key. The registered idle workload probe added in ADR-049 is removed by the same exact-ID cleanup; unknown network members are still refused.

## Evidence

Local tests use actual private staged files, SQLite registry/approval
state and a controlled Docker CLI/inventory fixture. They exercise
generation/daemon conflicts, duplicate scope/root, subnet collision,
lease persistence after failed preflight/start, one fixed slot, unexpected
authority files/mounts/network members, normalized readiness, exact-ID
cleanup and budget preservation. The actual Docker daemon, Compose CLI,
container build/runtime, network isolation and vendor image/protocol
are not qualified. macOS CI remains advisory per F05.
