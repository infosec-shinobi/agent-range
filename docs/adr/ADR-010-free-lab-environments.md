# ADR-010 — Free Lab environments and isolation

**Status** · Accepted for I01. I02 defines the catalog and planner. I03 implements the first persistent lifecycle. I05 adds the optional experiment runtime and reviewed API relay.

## Decision

A Free Lab environment is a persistent set of catalog-selected services owned by one Agent Range installation on one verified local Docker Engine. The host dashboard uses the provisioning helper from ADR-009, and scoped observations follow ADR-008. The environment keeps its approved configuration, reserved ports, and project-owned data when stopped. Autopilot uses its own disposable projects and writes assertion evidence under its run IDs. Sandbox continues to report isolated experiment results. [Host provisioning](ADR-009-safe-service-provisioning.md) · [Service observations](ADR-008-service-observation-contract.md) · [Autopilot runner](ADR-004-trusted-runner-execution.md) · [Sandbox semantics](../architecture/sandbox-switch-semantics.md)

## Identity, ownership, and storage

| Record | Rule |
| --- | --- |
| Environment identity | Generate an immutable UUID on the host and store its lowercase hex form as `environment_id`. Use `eas-free-<environment_id>` as the Compose project name and `free-lab-<environment_id>` as the ADR-008 scope ID. A user-editable display name has no effect on project identity, paths, or connectivity. |
| Owner and Engine | Persist a separate installation ID with the host state store. Bind an environment to the inspected local Engine identity and context before the first Apply can mutate resources. Verify the stored owner, Engine, exact project and expected resources before a mutation. A different checkout or a changed Engine cannot adopt a project by name. |
| Approved configuration | Store the selected service IDs and typed options, dependencies resolved by I02, catalog version, immutable plan digest, environment revision, and approved bindings. An operation records the exact revision it reviewed. Upgrading the repository does not refresh an applied plan implicitly. |
| Applied resources | Store the deployment generation plus the expected service set, container and network IDs, and exact named volumes with their ownership metadata. Add Agent Range owner and environment labels to resources alongside Compose's project labels. Stable volume ownership survives Stop and Resume. Use the original generation while resuming the same verified deployment. |
| Lifecycle store | Keep the environment records, port reservations, and operation journal in host-owned SQLite state under `data/free-lab/`. Commit changes to the approved plan and its reservations together. Keep assertion evidence, settings, and the collector's writable directory outside this store. Credentials stay in host-managed inputs and out of plans, exports, and operation logs. |

Each project owns its networks and named volumes. Apply creates resources only in a verified empty project namespace. The helper checks managed labels alongside recorded resource identities and the approved plan. Unknown resources or conflicting identities require reconciliation. A project name, loopback response, or collector snapshot alone cannot establish ownership. [Compose project scoping](https://docs.docker.com/compose/intro/compose-application-model/) · [Compose named volumes](https://docs.docker.com/reference/compose-file/volumes/)

## Network and workload boundary

Keep the dashboard, lifecycle store, and Compose helper on the trusted host. Put each environment's services on its own project networks. Attach the collector to the approved health-check network and give it the dedicated output directory from ADR-008. The experiment runtime in I05 joins an environment-specific workload network. Only catalog-declared interfaces for the experiment may be reachable from there. Keep administrative service surfaces, monitoring paths, and other environments off that network. If a service shares data and admin listeners, require an approved narrower access path before attaching it. A project network gives its members connectivity to one another, so the resolved attachment set is part of the plan review. [Compose networking](https://docs.docker.com/compose/how-tos/networking/) · [Internal collector handoff](ADR-008-service-observation-contract.md#internal-collector-handoff)

```mermaid
flowchart TB
  Dashboard["Local dashboard and host helper"]
  subgraph Env["One Free Lab Compose project"]
    Experiment["Experiment runtime"] -->|"Fixed read-only routes"| Relay["Experiment API relay"]
    Relay -->|"Approved workload interfaces"| Services["Catalog-selected services"]
    Collector["Scoped collector"] -->|"Health checks"| Services
  end
  Dashboard -->|"Approved lifecycle operations"| Services
  Collector -->|"Scoped snapshot"| Dashboard
```

The default experiment network is internal-only, with Internet egress and external providers available only through a future reviewed provider configuration. User scripts run in the dedicated unprivileged I05 runtime or the user's terminal. Keep the Docker socket, host PID and network namespaces, privileged mode, host credentials, and arbitrary host mounts outside the experiment contract. For initial work, use synthetic data and audited repository fixtures. Enable SPIRE, OpenBao, or an optional model gateway only after its Free Lab adapter and exposure are reviewed. [Optional identity profile](../../compose.identity.yaml) · [Optional secrets profile](../../compose.secrets.yaml) · [Gateway roadmap](../../ROADMAP.md#h--full-infrastructure-observability-and-pluggable-model-gateways)

I05 implements that narrower path with a catalog-managed relay. The experiment attaches only to a separate IPv4 bridge in isolated gateway mode, with a named volume at `/workspace`. The relay attaches to the experiment and control networks and disables IP forwarding. It uses fixed destinations for readiness, public realm discovery, and a bearer-authenticated synthetic record read evaluated by the gateway. It forwards only the bearer header on that read. Neither container publishes a port. Both run unprivileged, with a read-only root filesystem and all Linux capabilities dropped. Require Docker Engine 28 or newer when an experiment is selected. [Experiment quickstart](../labs/free-lab-experiment.md) · [Docker gateway modes](https://docs.docker.com/engine/network/port-publishing/#gateway-modes)

For a service that needs a native host interface, the I02 catalog declares its allowed bind policy, the I03 helper verifies the actual binding, and I06 lists the verified endpoint in the environment directory. Bind each approved interface explicitly to IPv4 loopback. Verify both the binding and service identity before presenting a link. Admin interfaces require a reviewed session and credential boundary because multiple environments may share a loopback hostname. Use separate deliberate navigation to native interfaces. Internal health listeners and handoff files stay within their respective scope. [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/)

## Port policy

| Range or port | Owner and decision |
| --- | --- |
| TCP `5173`, `8090` | Vite and packaged dashboard. Excluded from Free Lab allocation. |
| TCP `8000`, `8001`, `8081`, `8200` | Existing Lab 01 and OpenBao host bindings. Excluded from Free Lab allocation. |
| TCP `18080–18179` | Initial Free Lab candidate pool for approved IPv4 loopback bindings. Internal endpoints take no host reservation. Fail with a capacity or conflict result when the approved plan cannot be placed. |

For each approved published endpoint, choose the lowest free eligible port in stable catalog endpoint order. Enforce unique protocol, host address, and port tuples across the installation's reservations. Preview proposes assignments. Create records them under the shared operation marker and rechecks the plan digest, reservations, and current host port availability. Reject a stale assignment with a fresh preview. Apply and Resume recheck availability and Engine ownership. After Compose returns, verify the actual addresses and ports match the approved plan. Preserve reservations for stopped and partially applied environments. An acknowledged edit to a verified unapplied plan may replace its reservations in one transaction. Release applied reservations on confirmed removal of the owning environment. Never evict another process or silently fall back to a new port. [Existing base bindings](../../compose.yaml) · [OpenBao binding](../../compose.secrets.yaml) · [Vite binding](../../dashboard/frontend/vite.config.ts) · [Packaged launcher](../../dashboard/launch.py)

The pool scopes intended assignments within the local installation. Other repositories or host processes can still bind a port, so apply-time verification remains authoritative. For adapters with published ports, qualify the loopback behavior on the supported platform before enabling them. Use Docker Engine 28 or newer as the initial baseline for published adapters because earlier releases have a documented loopback exposure limitation. Keep internal-only plans eligible where their own isolation checks pass. Verify mixed-mode and cross-project operation before enabling it in the dashboard. [Docker loopback publishing behavior](https://docs.docker.com/engine/network/port-publishing/)

## Lifecycle and recovery

Keep the desired plan, observed deployment state, and operation phase separately. A successfully saved plan says what should exist. The pinned Engine inventory says what exists. The operation journal records how Agent Range attempted to transition between them. ADR-008 supplies per-service health independently.

| Action | Transition and result |
| --- | --- |
| Preview | Resolve the draft through the catalog. Show exact dependencies, endpoints, reservations, and volume intent. Keep selection and preview read-only until explicitly acknowledged. |
| Create | Save the reviewed plan and reservations in one host transaction. The environment is unapplied. Engine inventory remains unknown until inspected. |
| Apply | Under the shared marker, verify the plan revision, empty scope, and approved bindings. Persist a pending operation before mutating the Engine. Record observed resources and a new deployment generation on verified success. |
| Stop | Verify the saved object set, then stop the owned containers. Keep the containers, named volumes, approved plan, and reservations. The environment is stopped only when inspection confirms it. |
| Resume | Verify the same stopped project and reserved bindings. Start its existing containers and reuse its generation and volumes. Check endpoint ownership and await new scoped observations. |
| Reconcile | On dashboard startup and explicit status review, compare expected ownership with inventory on the original Engine. If the Engine is unavailable, display unknown and preserve prior records. Missing or extra resources in an applied scope require review before mutation. |
| Reset or delete | I09 introduces a separate confirmed operation with a preview of the exact affected resources. An applied plan remains recoverable through Stop and Resume in I03. |

Autopilot, Free Lab provisioning, and evidence maintenance share the C07 mutation coordinator in I03. A process interruption, ambiguous Engine state, or uncertain Compose result retains the operation and its reservations for review. Read-only inventory can recover known facts while the marker is held. A trusted recovery action may release the marker after verifying helper termination and resource state. Browser reloads, retries, and dashboard restarts cannot implicitly recreate a project, adopt foreign resources, or remove data. Preserve the applied record even when a later inspection fails. [Operation coordination](ADR-009-safe-service-provisioning.md#coordination-and-recovery)

Register the collector's exact scope and generation only for the applied deployment. Rotate the generation on recreation, reconfiguration, or ownership change. On Stop and Resume, invalidate any health observations older than the verified lifecycle transition. Keep disabled, stale, unavailable, and unknown distinct. Services and Components can use the resulting health without implying that Free Lab activity satisfies security assertions.

## Validation handoff

| Package | Evidence required to close |
| --- | --- |
| I02 catalog and planner | Identical normalized selections give the same plan. Dependencies resolve deterministically. Ineligible adapters, unsupported options, duplicate or conflicting endpoints, and exhausted pools produce actionable errors before Docker mutation. |
| I03 persistent lifecycle | Apply a fixture plan on a verified local Engine, persist test data, Stop, restart the dashboard, and Resume with the same volume and endpoint. Verify collision handling against another process and project, recovery after interruption or Engine change, and isolation from Autopilot's projects and evidence. |
| I04–I06 UI, workload, and observations | Confirm the preview matches actual state, ports stay qualified for loopback, the experiment runtime can reach approved interfaces without access to admin or host control surfaces, and observations cannot cross scopes or generations. |
| I09 destructive operations | Bind the confirmation to the selected environment revision and current resource inventory. Verify cleanup stays inside that exact scope and retains other environments and evidence. |

Implement the first validated fixture through I02 and I03, then expose its controls in I04. The I01 deliverable is this design, its port policy, and the verification criteria.
