# ADR-009 — Safe service provisioning

**Status** · Accepted for C07. This decision defines the boundary for I01–I04. I03 implements the host helper and the first environment lifecycle. I09 adds explicitly confirmed destructive operations.

## Decision

Keep Free Lab provisioning on the host. The localhost dashboard accepts reviewed, typed requests. A fixed host helper validates the request again and executes a small set of operations through Docker Compose on the verified local Docker Engine. Use the existing dispatcher pattern from Autopilot and the packaged dashboard's local request checks. The helper runs as the launching user and uses that user's existing Docker access. The Docker socket stays with the host tooling, outside all dashboard-facing APIs and lab containers. [ADR-004](ADR-004-trusted-runner-execution.md) · [ADR-007](ADR-007-host-packaging.md) · [Docker Engine security](https://docs.docker.com/engine/security/#docker-daemon-attack-surface)

```mermaid
flowchart TB
  UI["Free Lab UI"] -->|"Typed operation"| Dashboard["Local dashboard"]
  Dashboard -->|"Fixed host invocation"| Helper["Provisioning helper"]
  Helper -->|"Scoped Compose operation"| Docker["Verified local Docker Engine"]
  Helper -->|"Operation record and inventory"| State["Host lifecycle store"]
```

### Trust boundary

- The host user, local Docker configuration, and installed Agent Range code are trusted. Running the helper as a child process defines validation and execution boundaries within that trust model. Both processes have the launching user's host privileges.
- Keep one loopback dashboard listener. Require the existing exact allowed Host, Origin, JSON content type, and custom action header for browser mutations. Origin checks protect against cross-origin browser requests. Broader deployments require a separate authentication and authorization design. [Local request checks](../../dashboard/backend/local_requests.py)
- Pass a bounded, versioned request to a fixed executable under the installed project. Derive commands, engine selection, paths, arguments, and timeouts from trusted host configuration and the catalog. Spawn a fixed argument vector with shell interpretation disabled. Support structured outcomes and allowlisted reason codes. The browser receives those fields and scoped IDs. Keep environment credentials in host-managed inputs, outside plan previews, configuration exports, and operation logs.
- Use declared native interfaces and a dedicated experiment runtime for user code. Keep the Docker socket, host namespaces, privileged container settings, arbitrary bind mounts, and general command execution outside the selectable catalog. A reviewed adapter can declare its own fixed, isolated mounts and capabilities. Experimental manual Compose files require their own eligibility review before their services enter Free Lab.

## Operations

A versioned catalog resolves service IDs and their dependencies to a deterministic plan. The browser can choose validated service IDs and approved options. A plan preview shows the resolved services, added dependencies, data volumes, and loopback bindings before Apply. On mutation, the helper re-resolves the plan from the approved catalog revision and compares its digest to the acknowledged preview. Changes to the plan require a new preview. [I02–I04 roadmap](../../ROADMAP.md#i--free-lab-and-custom-experimentation)

| Operation | Inputs and gate | Result |
| --- | --- | --- |
| Plan | Catalog service IDs and typed settings | Resolve dependencies, report conflicts, and return a plan digest. Planning generates no Docker mutations. |
| Create environment | Acknowledged plan, expected revision, and request ID | Reserve a host-generated environment ID and record the desired plan. Engine resources are created by Apply. |
| Apply | Environment ID, expected revision, plan digest, and request ID | Provision the first approved plan into a verified empty project namespace. Persist expected ownership before the first mutation and attest actual resources afterward. |
| Stop | Environment ID, expected revision, and request ID | Stop the verified containers for the applied plan. Keep containers, volumes, and environment metadata so the environment can resume. |
| Resume | Environment ID, expected revision, and request ID | Start the existing verified stopped containers for that applied plan, after rechecking ports. Missing or changed resources require reconciliation. |
| Inspect | Environment ID | Report scoped lifecycle and operation status. Reconciliation compares recorded ownership with current inventory and can establish a safe state without retrying a mutation. |
| Reset or delete | I09 will define a separate review and confirmation tied to the exact environment revision and resources | Restrict deletion to verified owned resources under a separate operation. Ordinary Stop preserves data. |

Apply, Stop, and Resume target the complete approved service set. Individual service buttons and in-place topology changes require a reviewed adapter contract for dependencies, recreation, and data preservation. The first I03 implementation supports first Apply and resuming the exact stopped deployment. I04 can expose that contract and edit plans before first Apply.

The local API validates request shape and generates an operation ID before dispatch. Reject unknown fields, revisions, and unsupported actions before Docker is invoked. Return the outcome of a duplicate request ID with identical normalized input. A request ID reused with changed input is a conflict. Record a pending operation durably under the same coordinator as its target revision before starting the helper. A browser timeout or disconnect leaves that record available for status checks.

## Compose and resource ownership

1. **Resolve on the host.** The catalog selects audited, versioned Compose templates, reviewed image references or trusted repository builds, and typed variables. Use explicit project, Compose file, working directory, and environment file values under host control. Construct a minimal environment for platform and Docker configuration. Exclude ambient overrides for project names, profiles, Compose files, and interpolation. Resolve includes, mounts, entrypoints, image and build sources, privileges, and published bindings against catalog policy before use. On Windows and Linux, test the minimum supported Compose version against the same effective model. [Compose CLI](https://docs.docker.com/reference/cli/docker/compose/) · [Compose environment controls](https://docs.docker.com/compose/how-tos/environment-variables/envvars/)
2. **Bind to the local Engine and project.** Inspect the host-selected local context, pin the context for the operation, and compare the Engine identity with the environment's saved ownership record. Reject remote contexts and explicit remote host overrides. Derive an opaque project name with an Agent Range Free Lab prefix that is distinct from the disposable Autopilot prefix and the default manual project. Never use a browser-supplied Docker object selector. The initial Apply requires the expected namespace, names, and bindings to be free.
3. **Record and recheck ownership.** Use project-local networks and named volumes. Use exact project and Agent Range ownership metadata together with the durable host record, approved service set, and observed object identities. Record container and network IDs and verify volume names and ownership metadata on the pinned Engine. An unexpected object, identity mismatch, or conflicting label halts the operation for reconciliation. Protect the host plan, ledger, and generated files against path substitution and linked files. Only the expected project and approved service list reach mutating commands. Compose scopes resources by project and adds labels that support verification. [Compose application model](https://docs.docker.com/compose/intro/compose-application-model/) · [Compose named volumes](https://docs.docker.com/reference/compose-file/volumes/)
4. **Protect ports and existing resources.** Resolve bindings from catalog-defined loopback choices and reserve them for the environment in durable state. Check reservations and actual port availability before Apply and Resume, under the operation lock. Compose enforces the actual binding. Confirm that it bound only the approved addresses and ports after the operation. Occupied ports and conflicting ownership block the operation without stopping other projects. Keep reservations with the stopped environment so its approved plan can resume. I01 defines allocation ranges and how managed environments avoid the existing dashboard, manual lab, and Autopilot bindings.
5. **Preserve data.** Use the fixed Compose lifecycle actions for the verified object set. Stop leaves the verified containers in place. Resume starts those same containers. I03 preserves the named volumes and records their identity across restarts. A catalog revision, context switch, or missing container cannot silently recreate or adopt a project. [Compose Stop](https://docs.docker.com/reference/cli/docker/compose/stop/) · [Compose Start](https://docs.docker.com/reference/cli/docker/compose/start/)

## Coordination and recovery

- Extend the existing dashboard operation coordinator at I03 so Autopilot, Free Lab lifecycle mutations, and evidence maintenance serialize through the same durable host marker. Use a typed operation identity and an owner check before release. The marker protects dashboard operations across processes sharing the state directory. Persistent port reservations and ownership records continue after that marker is released. Independent Docker activity remains outside this coordinator, so the helper rechecks real engine and port state before mutations.
- Store desired configuration, approved plan revision, applied generation, trusted inventory observations, and operation phase separately. Capture the operation ID, fixed action, scope, catalog revision, phase, timestamps, and normalized result in a local audit record. Keep the provisioning store separate from assertion evidence and from the collector's writable snapshot directory.
- On startup, reconcile interrupted operations against the pinned Engine and the recorded project. Keep uncertain operations blocked when a helper, descendant, or Docker operation may still be active. A command timeout, daemon disconnect, or ambiguous ownership does not trigger automatic retries or cleanup. Release a blocking operation only after the operator or trusted reconciler confirms termination and the recorded resource state. The original Autopilot lock-clearing action stays scoped to its own run.
- Feed the approved plan and the host lifecycle inventory into ADR-008. Rotate the observation generation for a recreated or reconfigured deployment before it can publish results. Resuming the same verified deployment preserves its data and identity. Discard observations captured before the latest lifecycle transition when displaying current health. Scope all health to its source and generation, separate from Autopilot assertion evidence. [ADR-008](ADR-008-service-observation-contract.md)

## Alternatives

| Approach | Decision |
| --- | --- |
| Host CLI only | Useful for initial validation and local recovery. Free Lab's reviewed preview and status UI need a consistent dispatcher and durable operation record. |
| Fixed host helper invoked by the existing dashboard | Selected for the local MVP. Reuses the trusted host and local Engine while keeping the list of operations narrow. |
| Separate daemon or broker for a containerized dashboard | Revisit if packaging requirements change. It would need its own authenticated channel, authorization model, and lifecycle management. |
| Docker socket passthrough, generic command service, or a proxy that filters only HTTP verbs | Exclude from the design. These approaches grant capabilities beyond the catalog and the approved project lifecycle. |

## Implementation acceptance

| Test | Expected result |
| --- | --- |
| Request an unknown service, extra field, remote Engine, custom Compose path, or executable setting | Reject before any Docker mutation. |
| Offer a stale plan revision, altered template, occupied binding, or name collision | Leave existing projects intact and report the conflict. |
| Create, Apply, Stop, restart the dashboard, and Resume | Recover the environment state and keep the same approved volumes and existing containers. Report health independently. |
| Interrupt Apply or switch Engine contexts midway | Reconcile against the recorded project on the original Engine. Keep the marker and ambiguous resources protected while verification is incomplete. |
| Replay an accepted request or race Apply with Autopilot | Return the original operation or a conflict. Only one conflicting operation reaches Docker. |
| Verify isolation with a second project and existing Autopilot evidence | Keep the other project's networks, bindings, volumes, settings, and evidence outside the operation. |

I01 defines environment lifecycle and boundaries. I02 supplies the versioned catalog and plan resolution. I03 implements the helper, operation coordination, and lifecycle storage. I04 presents the approved controls in the dashboard. H02 and I06 consume the scoped observations. The C07 deliverable is this decision and its acceptance criteria.
