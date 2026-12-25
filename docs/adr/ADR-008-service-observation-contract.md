# ADR-008 — Service observation contract

**Status** · Accepted for H01. H02 implements the internal probes and handoff. J04 and I06 consume the resulting observations.

## Decision

Keep the dashboard on the host. Use two probe adapters behind one observation contract.

| Method | Source | First use |
| --- | --- | --- |
| `host_http` | Fixed loopback HTTP checks from the host dashboard | Keep the B03 on-demand checks for Keycloak, registry, tool gateway, and OpenBao. The scope is `host-loopback`. A matching endpoint describes the response at that port. |
| `internal_http` | Fixed HTTP readiness or availability checks from an unprivileged collector inside one registered Compose project | Observe OPA and both SPIRE services across the container network. Use native service endpoints. Each sample is tied to that project's registered deployment generation. |

Use the launcher or a reviewed lifecycle operation to register desired deployment state. A separate trusted lifecycle inventory can report observed container state when available. Both inventory collection and health sampling must declare their source and scope. The packaged launcher, local request boundary, and read-only B03 routes remain the starting point. [ADR-003](ADR-003-bounded-service-observations.md) · [ADR-007](ADR-007-host-packaging.md)

## Coverage inventory

The inventory covers the three repository Compose files. H02 checks behavior against the pinned versions and enables an adapter for each service it implements. When project-specific health is needed for a service already checked by B03, use the equivalent native endpoint from the project's network and bind the result to its generation. [Base Compose](../../compose.yaml) · [Identity overlay](../../compose.identity.yaml) · [Secrets overlay](../../compose.secrets.yaml)

| Service ID | Profile and current check | Project-scoped strategy | Interpretation |
| --- | --- | --- | --- |
| `keycloak` | Base, Keycloak 26.0. B03 checks the Lab 01 realm discovery document over loopback. | HTTP GET from the project network to the realm discovery endpoint. Verify the expected issuer and a token endpoint field against the environment's configured identity contract. Display only the normalized result. | Realm discovery is available. Token acquisition and issuer or audience enforcement have separate assertions. |
| `registry` | Base, repository-built. B03 checks `/health` on its loopback port. | HTTP GET `/health` from the project network. Require a successful response with `ok: true` and `mode: registry`. | Registry mode responds to its health check. Registration and lifecycle decisions have separate assertions. |
| `gateway` | Base, repository-built. B03 checks `/health` on its loopback port. | HTTP GET `/health` from the project network. Require a successful response with `ok: true` and `mode: gateway`. | The tool gateway responds to its own health check. Registry and OPA observations are independent. Authorization comes from the runner's assertions. |
| `opa` | Base, OPA 0.70.0. The service is internal and B03 reports `unknown`. | H02 probes the built-in GET `/health` on the project network. Start with the default health contract for the bundled local policy files. Recognize the successful JSON response. Verify outage and recovery against the pinned image. | OPA's built-in health query succeeds. The gateway's policy decisions and fail-closed behavior have separate assertions. |
| `spire-server` | Optional identity, SPIRE 1.11.2. The existing Compose health check runs inside the server against its native socket. B03 reports `unknown`. | H02 enables the native HTTP readiness listener inside the project after D01. Probe its configured readiness route from the collector. Keep the Server API socket inside its existing boundary. | SPIRE reports server readiness. Workload registration and SVID issuance require separate checks. |
| `spire-agent` | Optional identity, SPIRE 1.11.2. B03 reports `unknown`. | H02 enables and probes the agent's native HTTP readiness route inside the project after D01. Verify the behavior before enrollment, after enrollment, and during a dependency outage. Keep the Workload API socket inside its existing boundary. | SPIRE reports agent readiness. An enrolled agent's readiness may differ from live connectivity to the server. Workload identity and SVID issuance require separate checks. |
| `openbao` | Optional secrets, OpenBao 2.2.2. B03 checks `/v1/sys/health` over loopback. | Use the same unauthenticated GET on the project network when project attribution is needed. Preserve default status codes. Check initialized, unsealed, active state and report sealed, standby, or uninitialized as unavailable for this active-node check. | An active node responds. Token issuance, access scope, and revocation have separate assertions. |

The pinned upstream references establish the endpoint candidates. H02 must validate their exact HTTP status and response signatures with the repository profiles. [OPA 0.70.0 health API](https://github.com/open-policy-agent/opa/blob/v0.70.0/docs/content/rest-api.md#health-api) · [SPIRE 1.11.2 server](https://github.com/spiffe/spire/blob/v1.11.2/doc/spire_server.md#health-check-configuration) · [SPIRE 1.11.2 agent](https://github.com/spiffe/spire/blob/v1.11.2/doc/spire_agent.md#health-check-configuration) · [OpenBao 2.2.2 health API](https://github.com/openbao/openbao/blob/v2.2.2/website/content/api-docs/system/health.mdx)

Each new supported service needs a canonical service ID, pinned version or repository build, environment opt-in rules, and a primary method per scope. Record its probe's success and failure criteria and fixtures before enabling it. LiteLLM and Bifrost remain planned. H03/H04 select provider-specific checks after pinning versions, and synthetic model routing tests stay separate from health checks. Planned telemetry components enter the inventory as their deployment definitions land.

## Data and state

Version observations independently of the dashboard release. This example is a planned record for a registered H02 project.

```json
{
  "schema_version": 1,
  "scope_id": "lab-h02-fixture",
  "generation": "813ef7ae69f34423a34560548b0889b2",
  "service_id": "opa",
  "coverage": "implemented",
  "intent": "enabled",
  "deployment": { "state": "unknown", "observed_at": null, "source": null },
  "health": {
    "state": "available",
    "last_known_state": null,
    "checked_at": "2026-12-15T17:00:00Z",
    "method": "internal_http",
    "reason": "expected_response",
    "duration_ms": 12,
    "http_status": 200
  },
  "control_effectiveness": "not_assessed"
}
```

| Field | Contract |
| --- | --- |
| Scope and generation | Resolve an existing server-owned scope ID. Each registered Compose deployment gets an opaque generation changed on recreate, reconfiguration, or ownership change. The fixed host scope `host-loopback` has a null generation and makes no project attribution. Bind cache entries and accepted input to the exact scope, generation, and service ID. |
| Coverage | `implemented` when the scoped service has a verified primary adapter, `pending` for an inventoried service awaiting its adapter. Coverage is an implementation claim backed by tests. |
| Intent | `enabled`, `disabled`, or `unknown`. Resolve it from a trusted, acknowledged deployment plan. Use `unknown` for unmanaged host observations. An unreachable optional service alone leaves intent unknown. |
| Deployment | `running`, `stopped`, `absent`, or `unknown`. Use fresh, scope-bound records from a trusted lifecycle source. Include source and UTC observation time. Missing or expired inventory gives `unknown`. A successful probe leaves deployment unknown when inventory is missing. |
| Health | `available`, `unavailable`, `unknown`, `stale`, or `disabled`. Include the method, capture time, bounded duration in milliseconds, and HTTP status when observed. Missing values are null. Populate `last_known_state` only when stale, using the accepted sample's original state. Expose a fixed reason code suitable for a stable UI label. |
| Control effectiveness | Always `not_assessed`. The runner owns assertion evidence, while Autopilot and Sandbox keep their own observation context. |

Evaluate states in this order for the currently selected scope and generation.

| Condition | Health state | Interpretation |
| --- | --- | --- |
| Acknowledged plan disables the service | `disabled` | Skip its probes. Exclude it from the enabled coverage count. |
| A previous accepted sample exists and its clock has expired | `stale` | Preserve the previous check time and last known result for context. Remove it from current available and unavailable counts. |
| No usable sample, pending adapter, or recent response with the wrong identity or shape | `unknown` | Surface the reason, including missing collector data or a malformed response. |
| Fresh check has reached its expected success criteria | `available` | Name the check that passed. |
| Fresh check conclusively failed its contract | `unavailable` | Distinguish timeout, connection failure, or a recognized non-ready response with a fixed reason code. |

Use fixed reason codes such as `profile_disabled`, `adapter_pending`, `no_sample`, `invalid_response`, `sample_expired`, `expected_response`, `timeout`, `connection_failed`, and `not_ready`. Use the last accepted sample's time to calculate freshness and keep that time visible during collector interruptions.

Expose one primary check per service and scope. If a second perspective is added, show it independently with its own result and timestamp. A different perspective, a run's previous evidence, or an illustrative topology never fills a missing primary observation. Leave the existing `GET /api/v1/services` fields and status union intact. H02 can expose the versioned projection through a separate read-only resource on the same dashboard API. Services, Components, and Free Lab can then share its state labels.

## Internal collector handoff

Use one registered collector per project as a bounded writer to a dedicated host observation directory. The host reads a small versioned snapshot. This keeps internal service listeners unpublished and uses the existing host API as the only browser entry point. Validate the directory handoff and atomic replacement on Linux and Docker Desktop before enabling that platform's collector. [Compose networking](https://docs.docker.com/compose/how-tos/networking/) · [Docker bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)

```mermaid
flowchart TB
  subgraph Lab["Registered Compose project"]
    Services["Internal services"] -->|"Health responses"| Collector["Project collector"]
  end
  Collector -->|"Writes snapshot"| Snapshot["Scoped observation directory"]
  Snapshot -->|"Read and validate"| Dashboard["Host dashboard"]
  Loopback["Loopback service bindings"] -->|"Health responses"| Dashboard
```

1. Resolve service IDs to fixed method, host, port, and path from a reviewed adapter catalog. Use the project's service names on the designated monitoring network, with untrusted workload and experiment containers excluded from that network. Disable redirects and environment proxies. Limit payload parsing to known fields. The collector runs unprivileged with a read-only root filesystem and only its dedicated observation directory mounted for write access. Keep Docker and SPIRE sockets, app data, credentials, evidence, and settings outside its mounts. Validate network segmentation in H02 because network membership gives the collector connectivity to attached services as well as their configured health listeners.
2. Write one size-bounded snapshot per generation and replace it atomically. Include a schema version, exact scope and generation, monotonically increasing snapshot sequence, and UTC capture timestamp for each result. The host resolves the directory from its registered deployment, validates all identifiers, methods, sizes, and timestamps, rejects ambiguous or linked files, and reads the snapshot as untrusted data. Scope registration supplies configured intent. A collector supplies only the observations its catalog authorizes. A compromised collector can misreport its own probes or consume disk space in its output directory. Limit the writer to a single replaceable snapshot and scope the writable mount to the registered project. Treat snapshot contents as observations within that scope.
3. Keep the B03 budgets as initial ceilings of four concurrent requests, three seconds per probe, 64 KiB per HTTP response, and one in-flight refresh per scope. Start internal sampling every 10 seconds with no overlapping batches. Treat an accepted sample as fresh for 30 seconds from capture. A duplicate sequence or reread never extends freshness. Reject older or out-of-generation samples, future timestamps greater than five seconds beyond the host clock, and snapshots over 64 KiB. Use elapsed host time to prevent an accepted sample from becoming fresh again after a wall-clock change.
4. On a collector restart in the same generation, resume sequence numbering from the valid snapshot in the dedicated directory. If a prior sequence cannot be recovered, re-register the writer under a new generation before accepting output. A host restart may read a valid snapshot for a still-registered generation at its original capture time. Missing or invalid registration starts that scope at `unknown`. Apply a new generation before accepting a recreated project's samples.

A loopback TCP success or Docker container state can inform narrower checks but carries less application meaning than a service-owned endpoint. A Docker socket or general-purpose command proxy would expand monitoring into orchestration. The file handoff trades an extra cross-platform check for a smaller host-facing interface and scoped writer permissions.

## H02 acceptance and handoff

| Case | Expected result |
| --- | --- |
| Bring up the registered Lab 01 project and enable its collector | Native OPA health becomes available with an internal perspective. Dashboard startup and previously supported host checks continue to work. |
| Start the SPIRE services after D01 | Native readiness appears separately for server and agent. Verify startup, enrollment, and relevant dependency failure semantics against the pinned image and record exactly what readiness proves. |
| Stop and restore OPA in the dedicated test project | Fresh unavailable and available results appear in order. Gateway health and runner authorization results retain their own meaning. |
| Disable an optional service through the registered plan | The row shows disabled and the collector skips the check. An unmanaged service with no matching sample remains unknown. |
| Stop the collector or interrupt snapshot replacement | A missing producer with no valid sample is unknown. An expired prior sample is stale. Malformed or repeated data cannot advance the check time. |
| Replace a generation or run a second project with the same service names | Samples from the old generation or other project cannot update the selected scope. Host-loopback samples stay unscoped. |
| Offer an unknown scope, unexpected service target, oversized or linked output, or malformed sample | Reject it before it can select a network target or affect accepted observations. |
| Check published ports, write access, and the dashboard response | The dashboard uses its existing listener. OPA and SPIRE readiness stay internal. The collector sees only its own writable output directory and the API returns normalized fields. |

Implement OPA collection first as the H02 integration fixture, then exercise both SPIRE adapters after D01 resolves bootstrap. Record each environment and observed outage/recovery result before closing H02. J04 uses the contract for topology status. I01 and I06 reuse the same scope and generation rules for persistent environments.

Implementation tracking: [H02 five-increment delivery plan](../architecture/h02-internal-monitoring-delivery.md). H02.1 implements the normalized local file handoff only; live adapter, lifecycle, UI and deployment acceptance remain open.

H02.2 adds a fixed OPA probe and opt-in collector/network overlay following the pinned 0.70.0 health signature; [implementation and acceptance instructions](../architecture/h02-internal-monitoring-delivery.md#h022-implementation-boundary). B03 is unchanged. Live Docker and trusted lifecycle remain pending.

H02.3 adds the fixed SPIRE server/agent readiness profile and separate opt-in identity observation network. [Pinned readiness semantics and D01-dependent live qualification](../architecture/h02-internal-monitoring-delivery.md#h023--spire-readiness-adapters). A fresh collector observation may reflect cached native readiness, not new upstream connectivity or identity issuance.

H02.4a implements [trusted host-only registration and read-only scoped API](../architecture/h02-internal-monitoring-delivery.md#h024a--local-registration-and-api). A separate SQLite registry is authoritative for scope/generation and declared intent; only the exact new generation directory is a collector mount. Rotation/revocation require the expected generation, do not orchestrate or erase a writer, and invalidate previous samples. Registry reads and scoped refresh are serialized within the dashboard process, with a post-read registration check. No Docker inspection, filesystem path exposure, mutation route or deployment/effectiveness inference is introduced. Actual deployment inventory (H02.4b), UI/topology (H02.4c) and live isolation qualification remain open.

H02.4b implements [explicit local deployment inventory](../architecture/h02-internal-monitoring-delivery.md#h024b--trusted-deployment-inventory). The terminal-only read-only Docker listing is filtered to the registered project and verifies each generation label, exact daemon binding, unique service and previously observed service container identity. The collector cannot write trusted inventory; the dashboard reads only normalized SQLite metadata, with independent 30-second freshness and unknown on missing, failed or stale inspection. No daemon identity, container ID, raw output or Docker access is exposed by the API; no automatic inspection or lifecycle mutation is added. Labels bind the operator-managed deployment, not workload identity. Actual Linux/Desktop Docker qualification is pending.

H02.4c implements [scope selection and topology](../architecture/h02-internal-monitoring-delivery.md#h024c--dashboard-scope-selection-and-topology) in Services. Default B03 host checks remain independent; registered selection binds the exact generation and normalized seven-service response. Read-only bounded refresh, browser-side conservative expiry and node-only health annotations never access Docker, infer control effectiveness or claim observed edge traffic. Browser/desktop live acceptance remains pending.

H02.5 adds [offline cross-layer and explicit two-project Docker acceptance](../architecture/h02-internal-monitoring-delivery.md#h025--isolation-and-recovery-acceptance) for selective outage, freshness, recovery, replay, generation replacement, revocation and network/mount isolation. Local fixture tests do not establish physical isolation. The parent H02 implementation is Awaiting validation until real Linux/Docker Desktop, D01-dependent SPIRE and desktop checks are recorded. H04.1 may proceed independently.
