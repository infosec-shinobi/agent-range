# Agent Range

![Agent Range — a hands-on lab for AI agent security](docs/branding/assets/agent-range-github-banner.png)

An open-source, vendor-neutral framework for securing AI agents across their entire lifecycle, with practical Docker-based security labs.

> **Status:** Early foundation / architecture draft. No production-readiness claims. Labs use synthetic data and isolated environments.

## Development roadmap

Agent Range is evolving into an interactive workspace with topology diagrams and an evidence scorecard. Four learning modes define the target experience:

- **Manual:** guided cross-platform exercises.
- **Autopilot:** real automated security assertions with disposable environments and evidence.
- **Sandbox:** controlled security experiments and failure scenarios (planned).
- **Free Lab:** persistent, independently configurable infrastructure for custom agents, tools, policies and open-ended experiments (planned; Phase I).

 See the [incremental development roadmap](ROADMAP.md) for small work packages, dependencies, acceptance criteria and the next recommended task. All labs follow the [cross-platform standard](docs/labs/cross-platform-standard.md).

## Two views of agent security

1. **Lifecycle view:** Discover and register → assess and approve → provision identity → authorize and deploy → execute → observe and respond → review → retire.
2. **Architecture view:** The **control plane** governs and coordinates trust and policy; the **data plane** executes agent work and enforces decisions at runtime boundaries.

See [Control plane vs. data plane](docs/architecture/control-plane-vs-data-plane.md), [Lifecycle](docs/architecture/agent-lifecycle.md), and [Reference architecture](docs/architecture/reference-architecture.md).

## Architecture at a glance

```mermaid
flowchart TB
  subgraph CP["Security control plane"]
    REG["Governance & lifecycle: registry, approvals, state"]
    ID["Identity & trust: Keycloak, SPIRE"]
    POL["Policy & authorization: OPA, OpenFGA"]
    RESP["Response orchestration: suspension, revocation"]
    REG --> ID
    REG --> POL
    REG --> RESP
  end
  subgraph DP["Execution / data plane"]
    AG["Agent runtime"]
    TOOL["Tool / MCP enforcement gateway"]
    MODEL["Model gateway: optional LiteLLM / Bifrost (planned)"]
    API["Mock enterprise APIs & data"]
    AG --> TOOL --> API
    AG --> MODEL
  end
  ID -. "identity verification" .-> TOOL
  POL -. "policy decisions" .-> TOOL
  RESP -. "containment" .-> AG
  RESP -. "deny/revoke" .-> TOOL
  TOOL --> OBS["Telemetry: OpenTelemetry, Loki, Tempo, Grafana"]
  AG --> OBS
  MODEL --> OBS
```

**Important:** The diagram separates *logical responsibility* from deployment location. The gateway is in the data plane but acts as a **policy enforcement point (PEP)**. OPA provides decisions, not enforcement by itself. Observability spans both planes. The model gateway is not a substitute for tool-level authorization.

## Intended audiences

- **Architects:** understand trust boundaries and enterprise integration patterns.
- **Engineers:** run reproducible labs and implement controls.
- **Governance:** map controls to objectives, ownership, and evidence.
- **Leadership:** see which controls have actually been tested.

## Project structure

- `docs/branding/` — [brand guide, logo variants, and sharing assets](docs/branding/README.md)
- `docs/architecture/` — lifecycle, planes, trust boundaries, diagrams
- `docs/controls/` — foundational and advanced control catalog design
- `docs/labs/` — lab progression and validation requirements
- `labs/` — Lab 01 user-validated on Windows; [Lab 02 SPIRE](labs/02-spiffe-spire/README.md) experimental scaffold; [Lab 03 OpenBao](labs/03-openbao/README.md) unverified exercise
- `infrastructure/` — Docker Compose configuration and lab integrations
- `dashboard/` — [Agent Range dashboard and startup instructions](dashboard/README.md); Lab 01 execution validated; detailed evidence scorecard and Free Lab planned

## First milestone

Demonstrate **register → approve → authenticate → authorize → act → observe → suspend** with a synthetic customer-record API. Test unregistered, unapproved, unauthorized, suspended, and fail-closed scenarios. The initial build will use Docker Compose, Keycloak, OPA, a registry API, a tool enforcement proxy, and OpenTelemetry. SPIRE and OpenBao have separate experimental Compose overlays; their integration with the Lab 01 gateway remains future work.

## Principles

- **Deny by default** at protected action boundaries.
- **Separate identity, authorization, and lifecycle state.**
- **Never trust an agent's own instructions to enforce permissions.**
- **Suspension must deny actions even while previously issued credentials remain valid.**
- **Evidence is not effectiveness:** tests must verify control behavior.
- **No real secrets, customers, or production integrations in labs.**

## Contributing

Architecture and control definitions are being established. Contributions and issue reports are welcome; please do not submit real credentials, customer data, or unredacted security logs.
