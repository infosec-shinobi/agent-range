# Control profile architecture — draft selection design

Generated from [controls.json](controls.json). G08 defines canonical applicability metadata, not an organization profile importer, a live policy engine, or an assessment status. G06 implements organization-specific profile packs, selection UI, scoped exceptions and exports.

1. Always select the Foundational profile. Overlay profile members add selections; duplicates are counted once.
2. A known-present capability independently selects any triggered control even if its overlay was not chosen. Unconditional controls are always selected. Candidate profile membership is not equivalent to applicability.
3. Capability triggers are OR rules. A trigger is satisfied when at least one listed capability is known present. If all listed capabilities are explicitly absent, the condition is not triggered; otherwise unexplored capability is unknown.
4. Retain all controls for review. Unknown scope never implies not applicable; even a not-triggered condition requires documented scope review before N/A. Selection and scope do not imply implementation, test result, exception, compliance or effectiveness.
5. Custom Organizational is an additive extension of Foundational; future pack may refer only to canonical control IDs at the pinned catalog version, add stricter parameters, accountable review and explicit exceptions. It cannot silently remove applicable native controls.

## Profile membership

| Profile | Direct membership | Inherited selection (before capability triggers) |
| --- | ---: | ---: |
| Foundational | 50 | 50 |
| Sensitive Data | 9 | 59 |
| High Autonomy | 13 | 63 |
| Multi-Agent | 13 | 63 |
| Custom Organizational | Defined by organization (future) | 50 |

Direct member IDs (overlay lists may overlap):

- **Foundational:** REG-01, REG-02, REG-03, REG-04, REG-05, REG-06, IAM-01, IAM-02, IAM-03, IAM-04, AUTH-01, AUTH-02, AUTH-03, AUTH-04, AUTH-07, RUN-01, RUN-02, RUN-03, RUN-04, RUN-06, TOOL-01, TOOL-02, TOOL-03, TOOL-04, TOOL-05, TOOL-06, OBS-01, OBS-02, OBS-03, OBS-04, OBS-05, IR-01, IR-02, IR-03, IR-04, LIFE-01, LIFE-02, LIFE-03, LIFE-04, MOD-01, MOD-02, MOD-03, MOD-04, MOD-05, MEM-02, AUTO-01, ASSUR-01, ASSUR-02, ASSUR-03, ASSUR-04
- **Sensitive Data:** IAM-05, IAM-07, AUTH-05, TOOL-07, TOOL-08, OBS-06, MEM-01, MEM-03, MEM-04
- **High Autonomy:** IAM-05, IAM-06, IAM-07, AUTH-05, AUTH-06, RUN-05, TOOL-08, IR-05, LIFE-05, MEM-03, AUTO-02, AUTO-03, AUTO-04
- **Multi-Agent:** IAM-05, IAM-06, IAM-07, AUTH-06, IR-05, LIFE-05, MEM-01, MEM-03, MEM-04, MULTI-01, MULTI-02, MULTI-03, MULTI-04

## Capability vocabulary

| Capability | Meaning |
| --- | --- |
| `protected_actions` | Agent accesses a protected application, API, resource or action. |
| `network_access` | Agent or component communicates across a network boundary. |
| `credential_use` | Agent receives, exchanges, or uses a credential or token. |
| `external_services` | Agent consumes a supplier-operated service or deploys third-party components. |
| `artifact_deployment` | Agent or supporting software artifacts are built, acquired or deployed. |
| `runtime_execution` | Agent workload executes in a managed runtime. |
| `tool_use` | Agent discovers or invokes a tool or service. |
| `mcp` | Agent uses MCP server or tool discovery. |
| `data_access` | Agent reads, writes, retrieves or processes scoped data. |
| `sensitive_data` | Restricted, regulated or confidential data may be processed. |
| `outbound_transfer` | Agent can transmit data to another principal, system or destination. |
| `user_delegation` | Agent acts with or on behalf of an initiating user's authority. |
| `delegation` | A principal delegates task-scoped authority to another. |
| `elevated_access` | Agent needs elevated or temporary privileged access. |
| `model_inference` | Agent consumes an inference service or model. |
| `retrieval` | Agent retrieves or uses externally sourced context. |
| `persistent_memory` | Agent reads persistent or shared memory or indexes. |
| `memory_writes` | Agent creates, updates or promotes persistent task or memory state. |
| `code_execution` | Agent can generate or invoke executable code or commands. |
| `consequential_actions` | Agent can commit material, costly, privileged or irreversible effects. |
| `autonomous_workflow` | Agent can plan or execute more than one action without continuous human direction. |
| `multi_agent` | Multiple agents communicate, delegate or coordinate work. |
| `generated_resources` | Agent creates downstream jobs, accounts, sessions or resources. |
| `telemetry` | Agent produces or exports telemetry or audit records. |
| `multi_hop_delegation` | Agent delegates tasks across more than one handoff or permits subordinate peer delegation. |

## Illustrative architecture profiles

These examples are not complete assessments. Listed capabilities are present; all others are unknown, not absent. Every unselected unknown-scope row remains visible for review. Counts are selected design expectations, not compliance scores.

| Pattern | Selected profiles | Selected IDs incl. triggers | Known-triggered | Unknown scope (all controls) |
| --- | --- | ---: | ---: | ---: |
| Internal RAG assistant | Foundational + Sensitive Data | 60 | 38 | 33 |
| Read-only enterprise tool agent | Foundational | 58 | 53 | 18 |
| Consequential business transaction agent | Foundational + Sensitive Data + High Autonomy | 67 | 57 | 14 |
| Privileged distributed infrastructure agent | Foundational + Sensitive Data + High Autonomy + Multi-Agent | 71 | 64 | 7 |

Exact capabilities used in the illustrative examples:

- **Internal RAG assistant:** model_inference, retrieval, data_access, sensitive_data, telemetry, runtime_execution.
- **Read-only enterprise tool agent:** model_inference, tool_use, mcp, data_access, user_delegation, credential_use, protected_actions, telemetry, runtime_execution.
- **Consequential business transaction agent:** model_inference, tool_use, protected_actions, user_delegation, credential_use, data_access, sensitive_data, consequential_actions, autonomous_workflow, telemetry, runtime_execution.
- **Privileged distributed infrastructure agent:** model_inference, tool_use, credential_use, elevated_access, protected_actions, code_execution, consequential_actions, autonomous_workflow, multi_agent, delegation, multi_hop_delegation, generated_resources, network_access, outbound_transfer, telemetry, runtime_execution, sensitive_data.

Example: a read-only agent acting on behalf of a user selects IAM-05 even without the Sensitive Data or High Autonomy overlay. A multi-agent system without subordinate handoffs must still review MULTI-03; only actual multi-hop delegation triggers that specific scope rule. These previews do not support importing or enforcing profile configurations.
