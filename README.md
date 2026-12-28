# Agent Range

![Agent Range — a hands-on lab for AI agent security](docs/branding/assets/agent-range-github-banner.png)

An open-source, vendor-neutral framework for securing AI agents across their entire lifecycle, with practical portable security labs (Docker-based and native local fixtures).

Labs 01 and 05–10 are available in dashboard Autopilot. [Lab 05 MCP tool authorization](labs/05-mcp-tool-authorization/README.md) runs natively from the CLI or dashboard Autopilot and demonstrates eleven real loopback HTTP/MCP protection assertions with synthetic data. [Lab 06 exact human approval](labs/06-human-approval/README.md) runs 16 synthetic HTTP assertions demonstrating transaction-bound, one-time approvals and protected mutation state from the CLI or dashboard Autopilot (scripted reviewer; guided human participation is terminal-only). [Lab 07 context trust](labs/07-context-trust/README.md) runs 22 deterministic HTTP/MCP assertions comparing trusted task policy against untrusted user, retrieved, tool and deferred context, from the CLI or dashboard Autopilot (not an actual prompt-injection or model robustness assessment). [Lab 08 telemetry](labs/08-telemetry/README.md) runs eight correlated HTTP/OTLP assertions from the CLI or Autopilot with an exact-run handoff to Trace Explorer; the optional standalone OpenTelemetry Collector mirror remains CLI-only. [Lab 09 emergency containment](labs/09-emergency-containment/README.md) runs 23 verified assertions from the CLI or Autopilot demonstrating separate suspension, issuance blocking, revocation, expiry and constrained restoration at two live fixture gateways. [Lab 10 retirement](labs/10-retirement/README.md) runs 42 verified assertions from the CLI or Autopilot demonstrating permanent retirement, residual grant and orphan reconciliation, accountable disposition, cancelled-job denial and constrained admission of a distinct successor. All six native lab adapters in E08.1–E08.2 are implemented (122 scoped assertions); desktop smoke checks remain pending. E08.5a adds a [manifest-pinned evidence-aware walkthrough contract](docs/adr/ADR-024-evidence-aware-lab-visualization.md). E08.5b1 extends it to all eleven Lab 05 scenarios with [exact decision/effect facts](docs/adr/ADR-025-native-scenario-fact-projection.md); the authored path remains distinct from actual recorded assertion and counters. E08.5b2 adds [all sixteen Lab 06 exact human approval walkthroughs and protected-state facts](docs/adr/ADR-026-exact-approval-visualization.md), including recorded review mode and setup-versus-selected effects. E08.5c adds [all 22 Lab 07 context trust/provenance walkthroughs](docs/adr/ADR-027-context-provenance-visualization.md) and exact saved source, lineage and effect facts. E08.5d adds [all eight Lab 08 correlated telemetry walkthroughs](docs/adr/ADR-028-correlated-telemetry-visualization.md), exact delivery/effect comparisons and a selected-scenario handoff to Trace Explorer. E08.5e1 adds [all 23 Lab 09 emergency containment walkthroughs](docs/adr/ADR-029-emergency-containment-visualization.md), exact cumulative state/audit facts and bounded local denial timing. E08.5e2 adds [all 42 Lab 10 agent retirement walkthroughs](docs/adr/ADR-030-agent-retirement-visualization.md), exact state/reconciliation and audit facts; all 122 native scenarios now have authored walkthroughs. E08.3a–b add [bounded multi-lab history and safe exports](docs/adr/ADR-021-multi-lab-historical-evidence.md) that validate saved native report pairs independently of the latest Autopilot run. Open Evidence → Multi-lab history to browse, filter, look up and export exact runs; the Lab 01 archive and pins retain their original behavior. E08.4 adds [multi-lab scoped control coverage](docs/adr/ADR-023-multi-lab-scoped-coverage.md): 71 controls, 127 mapped scenarios across seven supported labs, exact assertion links and explicit incomplete/untested states. The legacy Lab 01 archive/export, retention and scorecard remain separate; native data is not subject to legacy retention. Assertion coverage is not assessed control effectiveness. Live Collector validation is pending. E08.6a adds a repeatable cross-lab API regression covering all 122 native scenario facts after restart, exact history/export/coverage agreement and bounded deadline recovery; latest native Autopilot evidence shares the exact pair read gates ([ADR-031](docs/adr/ADR-031-cross-lab-read-parity.md)). E08.6b1 adds [native-only cooperative cancellation and pre-acceptance evidence checks](docs/adr/ADR-032-native-cooperative-cancellation.md): safe scenario boundaries, preserved partial evidence and verified cleanup; no force unlock or Docker cancel. E08.6b2 aligns Trace Explorer with the shared validated native pair and manager gates and hardens SSE disconnect/replay ([ADR-033](docs/adr/ADR-033-trace-gates-and-event-reconnect.md)). All E08 implementation milestones are delivered; interactive desktop and cross-platform acceptance remain pending. See the [E08 integration plan](docs/architecture/e08-lab-integration.md).

## Learning modes

![Agent Range learning modes. Manual provides guided exercises, Autopilot runs assertions, Sandbox explores policy behavior, and Free Lab manages persistent local environments.](docs/branding/assets/agent-range-learning-modes.svg)

[Start the dashboard](dashboard/README.md#b07--packaged-host-startup) · [Follow the Lab 01 walkthrough](dashboard/README.md#j05--guided-lab-01-walkthrough) · [Open the Free Lab guide](dashboard/README.md#free-lab-workspace) · [View the roadmap](ROADMAP.md) · [Development handoff](docs/development-handoff.md)

**[System requirements and deployment sizing](docs/system-requirements.md)** — minimum and recommended CPU, RAM, storage and software by profile; hardware figures are planning estimates. No LLM, API key or GPU is needed for the core labs.

**Host runtime:** Python 3.13 minimum; Python 3.14 preferred. The required CI baseline targets Linux/Windows 3.13, with a dedicated Linux 3.14 lane; macOS is temporarily manual/advisory (review January–February 2027); verify actual results in the [platform matrix](docs/platform-validation.md). Recreate virtual environments made with Python 3.12 or older before upgrading.

All labs follow the [cross-platform standard](docs/labs/cross-platform-standard.md). Run the [cross-platform validation baseline](docs/platform-validation.md) with `python -m tools.validate_workspace` in a pinned environment to generate a local platform-specific JSON report without enabling Docker integration. See the [CI and release checklist](docs/release-checklist.md) for the hosted platform matrix and independent host, control API and npm dependency audit; a regression pass does not clear the release security gate. For optional real Lab 01 Docker lifecycle, OPA outage/recovery and exact-image advisory review, follow the [separate container acceptance guide](docs/release-checklist.md#f052d--hosted-review-and-opt-in-container-acceptance).

## Optional internal monitoring

[H02.2/H02.3 OPA and SPIRE collector](docs/architecture/h02-internal-monitoring-delivery.md#h022-implementation-boundary) implements a restricted, opt-in Compose overlay for fixed internal OPA health and optional SPIRE server/agent readiness endpoints. SPIRE live qualification depends on D01. Scoped atomic observations are separate from host-loopback health, deployment inventory and control assertions. Default deployment is unchanged. [H02.4a trusted local registration and read-only scoped API](docs/architecture/h02-internal-monitoring-delivery.md#h024a--local-registration-and-api) provide explicit scope/generation lifecycle via the terminal, with no browser mutation or Docker access. [H02.4b trusted terminal-only deployment inventory](docs/architecture/h02-internal-monitoring-delivery.md#h024b--trusted-deployment-inventory) adds explicit project/generation-bound Docker inspection with separate freshness; dashboard requests never access Docker. [H02.4c Services scope selection and interactive logical topology](docs/architecture/h02-internal-monitoring-delivery.md#h024c--dashboard-scope-selection-and-topology) display intent, deployment, health/freshness and coverage independently; host loopback remains default. Live Docker/Desktop acceptance remains pending.

## Optional model gateways

[H03 provider contract](docs/adr/ADR-039-model-gateway-provider-contract.md) defines gateway selection (none, LiteLLM, Bifrost) independently of upstream choice (synthetic, commercial BYOK or DIY/self-hosted API). The default is no model and offline operation. The contract, offline examples and [H04.1 local synthetic provider](docs/adr/ADR-041-offline-synthetic-model-provider.md) are implemented. The opt-in in-process fixture has deterministic output, strict route admission and durable synthetic request/byte-unit budget reservations; it has no LLM or network. H04.2a adds the [pinned LiteLLM candidate and private synthetic HTTP upstream](docs/adr/ADR-042-litellm-release-and-synthetic-upstream.md), not an enabled gateway. H04.2b1 adds a [scoped local workload admission authority](docs/adr/ADR-043-model-workload-admission-authority.md) with actual opaque credential/lifecycle/policy and transactional synthetic budget enforcement; no deployed identity/OPA qualification. H04.2b2 adds [bounded local model ingress and fixed gateway-shaped HTTP transport](docs/adr/ADR-044-local-model-http-ingress.md), exercised against a loopback synthetic stand-in only; the callable is not started by default. H04.2c1 implements [trusted scoped model profile staging](docs/adr/ADR-045-scoped-model-profile-staging.md) with role-specific service keys and one durable approval authority; native Windows staging is fail-closed until ACL qualification, and no Compose profile is started. H04.2c2a adds the [private runtime and isolated Compose candidate](docs/adr/ADR-046-private-model-runtime-candidate.md), with [H04.2c2b registered host-only launch/stop orchestration](docs/adr/ADR-047-registered-model-deployment.md); no raw Compose launch, actual Docker and vendor runtime qualification remain pending. [H04.2d1 read-only candidate acceptance inventory](docs/adr/ADR-048-model-acceptance-inventory.md) adds scoped preflight/running/cleanup observations and a separate signature/advisory procedure; phase success is not runtime qualification. [H04.2d2 controlled synthetic workload acceptance](docs/adr/ADR-049-synthetic-workload-acceptance.md) adds a dedicated no-mount workload slot, independent upstream effect counter and explicit one-time budget-consuming trial; H04.2 implementation complete, live qualification pending. H04.3a records a [pinned Bifrost candidate and separate private synthetic route](docs/adr/ADR-050-bifrost-release-and-synthetic-route.md); H04.3b adds [provider-bound local approval, bounded transport and readiness](docs/adr/ADR-051-bifrost-local-transport-and-authority.md), exercised with a separate loopback gateway/upstream stand-in. H04.3c1 adds [explicit Bifrost role staging](docs/adr/ADR-052-bifrost-protected-role-staging.md) on the shared scope-bound authority, with candidate role credentials, protected storage and generation CAS. H04.3c2a1 adds the [private Bifrost role runtime candidate](docs/adr/ADR-053-bifrost-private-role-runtime.md), fixed addresses, provider-bound readiness/admission, independent effects and a separate pinned Python image specification; no vendor config or Compose launch path. H04.3c2a2i adds the [source-schema-reviewed host-only Bifrost vendor configuration](docs/adr/ADR-054-bifrost-vendor-config-candidate.md), one scoped virtual key, intended ephemeral config storage, independent admin authentication and corrected exact health shape. H04.3c2a2ii adds the [pinned native startup and isolated Compose candidate](docs/adr/ADR-055-bifrost-isolated-startup-candidate.md) with private bounded tmpfs and local synthetic catalogs. H04.3c2b adds [explicit registered provider-bound deployment](docs/adr/ADR-056-bifrost-registered-deployment.md) on the same lease and authority, including a compatible explicit legacy registry upgrade. H04.3d1 adds [independent Bifrost read-only acceptance inventory](docs/adr/ADR-057-bifrost-acceptance-inventory.md), including reviewed vendor and Python image metadata and explicit provider-bound phases. [H04.3d2 controlled Bifrost workload/effects trial](docs/adr/ADR-058-bifrost-workload-acceptance.md) adds provider-specific native denial/storage observations, independent upstream attempt/dispatch counts, durable budget and guarded outage/recovery. H04.3 implementation complete (9/9), no live Bifrost or Docker qualification; H04.4a implements a [private real-route approval intent and metering contract](docs/adr/ADR-059-real-route-approval-metering-contract.md), with exact review/generation binding, trusted request-bound input upper bounds and integer cost proposals; no live keys, tokenization, reservation or dispatch. H04.4b–d implement private shared authority, durable reservations/reconciliation, scoped credential and peer boundary, joined protocol execution and immutable reviewed meters; [ADR-069](docs/adr/ADR-069-source-pinned-vllm-context-meter.md) pins the local vLLM/TinyLlama candidate and [ADR-070](docs/adr/ADR-070-restricted-private-diy-deployment-authority.md) adds an explicit, distinct private deployment review for a bounded synthetic canary only. [ADR-071](docs/adr/ADR-071-commercial-cohere-native-planning.md) adds a closed native Cohere Chat V2 fixed-canary planning candidate with full-context and conservative public tariff/usage review; [ADR-072](docs/adr/ADR-072-commercial-account-review-authority.md) adds a distinct explicit v9 immutable owner account/upper tariff review and atomic native destination registration; paid reservation, credential and network effects remain disabled pending joined one-shot execution. No default network or credential use. Actual registered deployment, live provider qualification, general DIY prompt preflight, commercial BYOK and UI selection remain future work (H04/H05/I08).

## Two views of agent security

1. **Lifecycle view:** Discover and register → assess and approve → provision identity → authorize and deploy → execute → observe and respond → review → retire.
2. **Architecture view:** The **control plane** governs and coordinates trust and policy; the **data plane** executes agent work and enforces decisions at runtime boundaries.

See [Control plane vs. data plane](docs/architecture/control-plane-vs-data-plane.md), [Lifecycle](docs/architecture/agent-lifecycle.md), and [Reference architecture](docs/architecture/reference-architecture.md).

## Architecture at a glance

```mermaid
flowchart LR
  subgraph HOST["Host-local Agent Range"]
    UI["Dashboard / CLI"]
    EV["Evidence and scoped control coverage"]
  end
  UI --> L1["Lab 01 Docker design: Keycloak, SQLite registry, OPA, gateway"]
  UI --> N["Labs 05–10: separate native security fixtures"]
  UI --> S["Sandbox: isolated comparison"]
  UI --> F["Free Lab: persistent owned environments"]
  L1 --> EV
  N --> EV
  T["Target enterprise capabilities — not deployed as one stack"]
  T -. "future integration" .-> L1
  T -. "bounded demonstrations" .-> N
```

The [reference architecture](docs/architecture/reference-architecture.md)
distinguishes the implemented Lab 01 Compose design, native learning paths
and proposed enterprise target. The [F06 architecture and catalog review](docs/architecture/current-implementation-review.md)
lists exact manifest design coverage and advanced control gaps. No diagram
is an observation of a live deployment or enterprise control effectiveness.

## Intended audiences

- **Architects:** understand trust boundaries and enterprise integration patterns.
- **Engineers:** run reproducible labs and implement controls.
- **Governance:** map controls to objectives, ownership, and evidence.
- **Leadership:** see which controls have actually been tested.

## Project structure

- `docs/branding/` — [brand guide, logo variants, and sharing assets](docs/branding/README.md)
- `docs/architecture/` — lifecycle, planes, trust boundaries, diagrams
- `docs/controls/` — [71-control native draft framework](docs/controls/README.md), handbook, profile applicability, archived baseline and [versioned framework mapping contract](docs/adr/ADR-011-versioned-framework-mapping.md)
- `docs/frameworks/` — [external framework packs and gap analysis](docs/frameworks/README.md); NIST AI RMF 1.0 baseline diagnostic and [industry gap analysis](docs/frameworks/industry-gap-analysis/README.md), including the proposed canonical expansion and profile design; not accepted alignment or compliance
- `docs/labs/` — lab progression and validation requirements
- `labs/` — Lab 01 user-validated on Windows; [Lab 02 SPIRE](labs/02-spiffe-spire/README.md) experimental scaffold; [Lab 03 OpenBao](labs/03-openbao/README.md) Docker validation pending; [Lab 05 MCP governance](labs/05-mcp-tool-authorization/README.md), [Lab 06 exact approval](labs/06-human-approval/README.md), [Lab 07 context trust](labs/07-context-trust/README.md), [Lab 08 telemetry](labs/08-telemetry/README.md), [Lab 09 containment](labs/09-emergency-containment/README.md) and [Lab 10 retirement](labs/10-retirement/README.md) native fixtures
- `infrastructure/` — Docker Compose configuration and lab integrations
- `dashboard/` — [Agent Range dashboard and startup instructions](dashboard/README.md); Lab 01 and native Autopilot execution, control scorecard, and multi-lab historical evidence downloads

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
