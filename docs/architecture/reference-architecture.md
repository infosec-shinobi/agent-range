# Reference architecture

The architecture separates **governance/lifecycle**, **identity/trust** and
**policy/authorization** control-plane responsibilities from **agent execution
and enforcement** in the data plane, with cross-cutting observability and
response. These are logical responsibilities, not prescribed products or
network locations.

See [plane responsibilities](control-plane-vs-data-plane.md),
[lifecycle](agent-lifecycle.md), and the [F06 implementation review and control
backlog](current-implementation-review.md).

## Current Lab 01 deployment contract

The following diagram is the implemented Docker Compose design, not a live
deployment observation. The synthetic record response is served by the gateway;
there is no independent enterprise resource server in Lab 01.

```mermaid
flowchart LR
  subgraph HOST["Host — local client"]
    RUN["Lab 01 runner"]
  end
  subgraph CP["Compose control services"]
    KC["Keycloak"]
    REG["Registry API / SQLite"]
    OPA["OPA PDP"]
  end
  subgraph DP["Compose enforcement"]
    GW["Gateway PEP / synthetic record response"]
  end
  RUN -->|client credentials| KC
  RUN -->|register and transition| REG
  RUN -->|bearer request| GW
  GW -->|JWKS verification| KC
  GW -->|registry state| REG
  GW -->|policy decision| OPA
  GW -->|allow or deny| RUN
```

The gateway, registry and Keycloak bind published ports to loopback; OPA
is internal to Compose. Lab 01 tests real HTTP lifecycle decisions when
Docker is running. Historical acceptance and the current release gate
are documented [separately](../release-checklist.md); this diagram does
not certify the current built images.

## Current native learning and assessment paths

```mermaid
flowchart TB
  subgraph UI["Host-local dashboard"]
    M["Manual"]
    A["Autopilot"]
    S["Sandbox"]
    F["Free Lab"]
    R["Read-only evidence / scoped control coverage"]
  end
  subgraph N["Disposable native fixtures — selected lab per run"]
    MCP["05 MCP authorization"]
    AP["06 Exact approval"]
    CT["07 Context trust"]
    OT["08 Correlated OTLP"]
    IR["09 Containment"]
    RT["10 Retirement"]
  end
  A --> MCP
  A --> AP
  A --> CT
  A --> OT
  A --> IR
  A --> RT
  MCP --> R
  AP --> R
  CT --> R
  OT --> R
  IR --> R
  RT --> R
  A --> L1["Separate Lab 01 Docker adapter"]
  L1 --> R
  S --> ISO["Isolated synthetic comparison"]
  F --> OWN["Owned persistent Compose environment"]
  M -. "guided instructions" .-> N
```

The native labs are independent, bounded exercises, not six deployed
services in one production system. Sandbox projections are not observed
enforcement; Free Lab activity is not automated assertion evidence.
Manual human input is not implied by scripted Autopilot. Live optional
Collector, SPIRE, OpenBao and experiment-container acceptance is separate.

## Target enterprise reference pattern (proposed)

```mermaid
flowchart TB
  subgraph C["CONTROL PLANE — target capabilities"]
    G["Registry / governance / approvals"]
    I["Workload and user identity / credential broker"]
    P["Policy decisions: action, context, resource, delegation"]
    L["Lifecycle and response orchestration"]
    G --> I
    G --> P
    G --> L
  end
  subgraph D["DATA PLANE — target capabilities"]
    A["Isolated agent runtime"]
    T["Tool / MCP enforcement point"]
    M["Optional model gateway"]
    R["Protected API / independent resource enforcement"]
    A --> T --> R
    A --> M
  end
  I -. "identity and scoped trust" .-> T
  P -. "policy decision" .-> T
  L -. "suspend or contain" .-> A
  L -. "deny / revoke" .-> T
  O["CROSS-CUTTING — telemetry, alerting, investigation, assurance"]
  A --> O
  T --> O
  M --> O
  G --> O
  O -. "response signal" .-> L
```

This target diagram is not the installed Agent Range topology. SPIRE
and OpenBao are standalone scaffolds/experiments pending Docker acceptance
and their integrated lifecycle; OpenFGA, LiteLLM/Bifrost, centralized
telemetry backends, independently enforced enterprise resources and
Kubernetes extensions are potential future integrations, not deployed
or assessed features.

### Important deployment details

- The gateway and protected API should reject direct bypass traffic.
- Policy decisions should bind authenticated workload, action and resource.
- Registry approval is necessary but not sufficient for access.
- Revocation is not assumed instantaneous; measure scoped time-to-denial
  and residual risks from outstanding credentials, cached decisions and
  pending actions.
- All existing example data is synthetic; real credentials, customer data
  and production endpoints are outside current lab acceptance.
