# Agent Range control matrix — 0.2 draft

**Catalog digest:** `5ea3714b1d6a62c130abd5b23d4b72859d6f94c9e627a38efe8b663ce6d105a6` · 71 canonical draft controls.

Generated from [controls.json](controls.json). For objective, risk, architecture, acceptance criteria and required evidence, see the [detailed control handbook](control-catalog.md). [Profiles and capability scope](profiles.md) are selection guidance, not assessments.

Product names retained from 0.1 are unverified integration candidates, not claims of feature parity. The expanded catalog uses vendor-neutral technology categories; a control with initial lab coverage has only scoped historical assertions. All new controls are planned; no control effectiveness has been assessed.

| ID | Control | Profiles | Accountable owner | Enforcement point | Evidence kind | Lab status |
| --- | --- | --- | --- | --- | --- | --- |
| REG-01 | Agent inventory | Foundational | AI governance / platform registry owner | Registry system of record and admission gateway | hybrid | initial lab coverage |
| REG-02 | Accountable ownership | Foundational | AI governance / business service owner | Registry metadata and owner-review workflow | manual | planned |
| REG-03 | Risk classification | Foundational | AI risk / security architecture | Risk assessment and registry approval workflow | manual | planned |
| REG-04 | Approval gate | Foundational | AI governance / service owner | Registry admission transition and deployment gate | hybrid | initial lab coverage |
| REG-05 | Agent use-case and trust-boundary registration | Foundational | AI governance / security architecture | Use-case metadata and risk-based admission review | manual | planned |
| REG-06 | Supplier and service approval | Foundational | Procurement / AI governance / security architecture | Supplier approval record integrated with admission | hybrid | planned |
| IAM-01 | Unique workload identity | Foundational | IAM / workload identity owner | Identity provider and workload enrollment | technical | planned |
| IAM-02 | Verified authentication | Foundational | IAM / application security | Identity verification at gateway and protected service | technical | initial lab coverage |
| IAM-03 | Credential expiry and rotation | Foundational | IAM / secrets platform | Credential issuer, broker and consumer | technical | planned |
| IAM-04 | Identity revocation | Foundational | IAM / identity operations | Identity issuer, revocation policy and protected-service verifier | technical | planned |
| IAM-05 | User on-behalf-of identity | Sensitive Data, High Autonomy, Multi-Agent | IAM / application security | Trusted user-agent identity exchange and API verification | technical | planned |
| IAM-06 | Scoped delegation credentials | High Autonomy, Multi-Agent | IAM / workload credential owner | Token exchange and verifier with delegator, audience and task binding | technical | planned |
| IAM-07 | Just-in-time credential issuance | Sensitive Data, High Autonomy, Multi-Agent | IAM / secrets platform | Just-in-time issuance after independent task policy decision | technical | planned |
| AUTH-01 | Least privilege | Foundational | IAM / application owner | Grant provisioning and entitlement policy | hybrid | planned |
| AUTH-02 | Tool/action authorization | Foundational | Application security / protected API owner | Tool gateway or protected API policy enforcement point | technical | initial lab coverage |
| AUTH-03 | Resource-scoped authorization | Foundational | Application security / data owner | API service and resource/tenant policy filter | technical | planned |
| AUTH-04 | Default-deny enforcement | Foundational | Security architecture / protected service owner | Fail-closed policy enforcement point | technical | initial lab coverage |
| AUTH-05 | Contextual authorization | High Autonomy, Sensitive Data | Application security / policy owner | Policy decision point supplied with trusted runtime attributes | technical | planned |
| AUTH-06 | Delegation ceiling and authority attenuation | High Autonomy, Multi-Agent | IAM / application authorization | Delegation-aware policy decision point at each hop | technical | planned |
| AUTH-07 | Policy integrity and bypass resistance | Foundational | Platform security / application security | Signed or authenticated policy delivery and non-bypassable enforcement | technical | planned |
| RUN-01 | Artifact provenance | Foundational | Platform security / build owner | Build provenance verification and deployment admission | technical | planned |
| RUN-02 | Runtime isolation | Foundational | Platform security / runtime owner | Container or workload security boundary | technical | planned |
| RUN-03 | Network segmentation | Foundational | Network security / platform owner | Segmentation and network policy at workload boundary | technical | planned |
| RUN-04 | Component inventory and dependency integrity | Foundational | Platform security / supply chain owner | Dependency manifest and build/admission validation | hybrid | planned |
| RUN-05 | Generated code and command confinement | High Autonomy | Platform security / application security | Task execution sandbox with allowlisted operations | technical | planned |
| RUN-06 | Bounded dependency failure and safe fallback | Foundational | Platform reliability / security architecture | Bounded retry and approved fallback coordinator | technical | planned |
| TOOL-01 | Tool inventory | Foundational | Application security / tool owner | Tool registry and gateway allowlist | technical | planned |
| TOOL-02 | Input/schema validation | Foundational | Application security / tool owner | Gateway and service-side validation boundary | technical | planned |
| TOOL-03 | Data access restrictions | Foundational | Data owner / application security | Application and data-access enforcement point | technical | planned |
| TOOL-04 | High-impact approval | Foundational | Business action owner / application security | Independent approval service and commit gate | technical | planned |
| TOOL-05 | MCP server and tool endpoint trust | Foundational | Application security / tool platform | Authenticated tool connection and server allowlist | technical | planned |
| TOOL-06 | Tool definition and response integrity | Foundational | Application security / tool owner | Versioned tool descriptor comparison and response trust boundary | technical | planned |
| TOOL-07 | Sensitive data minimization and redaction | Sensitive Data | Data protection / data owner | Field filtering, redaction and purpose-based disclosure boundary | technical | planned |
| TOOL-08 | Destination-aware outbound data enforcement | Sensitive Data, High Autonomy | Data protection / network security | Destination-aware egress proxy or service gateway | technical | planned |
| OBS-01 | Correlated traces | Foundational | Observability / platform owner | Trace propagation and collection pipeline | technical | planned |
| OBS-02 | Tamper-aware audit records | Foundational | Security operations / audit store owner | Protected append-only or tamper-evident audit store | technical | initial lab coverage |
| OBS-03 | Security alerting | Foundational | Security operations | Detection rules and alert routing pipeline | technical | planned |
| OBS-04 | Evidence retention | Foundational | Records owner / security operations | Audit retention and evidence archive | hybrid | planned |
| OBS-05 | Agent behavioral and scope-drift detection | Foundational | Security operations / agent owner | Behavioral telemetry and scope-drift monitoring | technical | planned |
| OBS-06 | Sensitive telemetry protection | Sensitive Data | Security operations / data protection | Telemetry minimization pipeline and scoped audit store access | technical | planned |
| IR-01 | Emergency suspension | Foundational | Incident response / platform owner | Independent registry/control-plane suspend switch and enforcement points | technical | initial lab coverage |
| IR-02 | Credential and runtime containment | Foundational | Incident response / IAM / runtime owner | Credential broker and runtime containment orchestrator | technical | planned |
| IR-03 | Recovery verification | Foundational | Incident response / service owner | Independent recovery approval and deployment gate | hybrid | planned |
| IR-04 | Agent incident investigation and evidence capture | Foundational | Incident response / security operations | Incident triage and protected evidence collection workflow | hybrid | planned |
| IR-05 | Downstream action reconciliation and remediation | High Autonomy, Multi-Agent | Incident response / business action owner | Side-effect ledger and accountable reconciliation workflow | hybrid | planned |
| LIFE-01 | Version/change governance | Foundational | AI governance / change owner | Versioned change pipeline and activation gate | hybrid | planned |
| LIFE-02 | Periodic recertification | Foundational | AI governance / IAM | Recertification workflow and registry enforcement | manual | planned |
| LIFE-03 | Retirement workflow | Foundational | AI governance / IAM / service owner | Registry retirement workflow and identity revocation | hybrid | planned |
| LIFE-04 | Orphan detection | Foundational | AI governance / IAM / platform | Periodic reconciliation of authoritative inventory sources | hybrid | planned |
| LIFE-05 | Agent-created resource lifecycle | High Autonomy, Multi-Agent | Platform operations / resource owner | Resource attribution tags and lifecycle reconciliation | hybrid | planned |
| MOD-01 | Approved model inventory and use constraints | Foundational | AI governance / model platform owner | Approved model registry integrated with inference routing | hybrid | planned |
| MOD-02 | Model gateway route enforcement | Foundational | AI platform security / network owner | Model gateway and controlled inference egress | technical | planned |
| MOD-03 | Model version and configuration governance | Foundational | AI platform / model governance | Model change registry and approval gate | hybrid | planned |
| MOD-04 | Model output trust and validation | Foundational | Application security / AI platform | Output validation and consuming-component trust boundary | technical | planned |
| MOD-05 | Model-specific security evaluation | Foundational | Model security / security assurance | Versioned model security evaluation suite and review gate | hybrid | planned |
| MEM-01 | Memory and retrieval isolation | Sensitive Data, Multi-Agent | Data security / retrieval platform | Retrieval authorization and storage isolation | technical | planned |
| MEM-02 | Context provenance and instruction separation | Foundational | AI application security | Context assembly with trust labels and deterministic action policy | technical | planned |
| MEM-03 | Memory-write authorization and integrity | Sensitive Data, High Autonomy, Multi-Agent | Data security / memory platform | Memory write gate and integrity metadata | technical | planned |
| MEM-04 | Memory retention and deletion | Sensitive Data, Multi-Agent | Data lifecycle owner / privacy | Memory retention and scoped deletion/reconciliation workflow | hybrid | planned |
| AUTO-01 | Goal and task-boundary integrity | Foundational | Agent service owner / security architecture | Independently approved task envelope enforced at action boundary | technical | planned |
| AUTO-02 | Transaction and side-effect limits | High Autonomy | Business action owner / application security | Pre-commit policy and cumulative effect ledger | technical | planned |
| AUTO-03 | Execution, iteration and resource budgets | High Autonomy | AI platform / service owner | Task scheduler and model/tool quota enforcement | technical | planned |
| AUTO-04 | Human supervision and intervention | High Autonomy | Business process owner / operations | Human-supervision console and task pause/resume boundary | hybrid | planned |
| MULTI-01 | Peer agent authentication and trust policy | Multi-Agent | IAM / distributed platform | Peer identity verification plus task-level trust policy | technical | planned |
| MULTI-02 | Authenticated, integrity-bound inter-agent messages | Multi-Agent | Distributed platform security | Authenticated message envelope and freshness/replay validation | technical | planned |
| MULTI-03 | Inter-agent delegation chain and handoff | Multi-Agent | IAM / orchestration platform | Task delegation graph and parent lifecycle checks | technical | planned |
| MULTI-04 | Distributed failure containment | Multi-Agent | Distributed platform / incident response | Workflow fan-out limits and scoped branch circuit breaker | technical | planned |
| ASSUR-01 | Agent threat modeling and control selection | Foundational | Security architecture / risk owner | Threat model review linked to use-case approval | manual | planned |
| ASSUR-02 | Adversarial system testing | Foundational | Security assurance / application security | Scoped adversarial evaluation harness and approved review | hybrid | planned |
| ASSUR-03 | Continuous control validation and evidence freshness | Foundational | Security assurance / control owner | Evidence freshness and regression review mechanism | hybrid | planned |
| ASSUR-04 | Security exception and remediation governance | Foundational | Control owner / enterprise risk authority | Exception register and independent accountable approval workflow | manual | planned |

Evidence coverage and control effectiveness are deliberately separate; no reviewed external mapping is loaded.
