# MITRE ATLAS defensive lab guide

**Use synthetic fixtures and local test environments only. No new lab is executed or implemented by this pack.**

ATLAS provides the threat vocabulary; Agent Range native controls specify protection intent; lab manifests and actual results specify tested behavior. A threat reference is a design motivation, not evidence that an attack was reproduced or blocked.

## Start now: Lab 01 control-plane walkthrough

Follow the [existing Lab 01 walkthrough](../../../../labs/01-control-plane/README.md) and observe its original allowed and denied requests. The table is a reading aid, not a new test or attack emulation. The original manifest, expected results, runner and existing evidence are unchanged.

Manifest SHA-256: `22507262a3a9c4e92d035dea38288b573f12b418920f9aacfe84eb12ae5f7335`. Expectations are not observed results.

| Existing scenario ID | Expected HTTP | Relevant ATLAS technique | Shared explicit native IDs | What that behavior illustrates / limits |
| --- | ---: | --- | --- | --- |
| unregistered-read | 403 | [AML.T0103](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L5285) · Deploy AI Agent | REG-01 | An unregistered fixture identity cannot perform protected read; no malicious deployment is performed. |
| unregistered-read | 403 | [AML.T0012](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L1605) · Valid Accounts | REG-01, AUTH-04 | Valid-looking identity is not sufficient for registry admission; no stolen credentials are used. |
| draft-read | 403 | [AML.T0012](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L1605) · Valid Accounts | REG-04, AUTH-04 | Approved activation is required even with a fixture credential; no credential compromise is simulated. |
| active-read | 200 | [AML.T0012](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L1605) · Valid Accounts | AUTH-01, AUTH-02 | Positive control establishes authorized scope; it is not an adversary activity or mitigation measurement. |
| active-delete | 403 | [AML.T0101](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L5244) · Data Destruction via AI Agent Tool Invocation | AUTH-01, AUTH-02, AUTH-04 | Denies a gateway deletion request, a protective behavior relevant to mutation misuse; this is not AI tool invocation, no data destruction is performed. |
| active-delete | 403 | [AML.T0053](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L3361) · AI Agent Tool Invocation | AUTH-02, AUTH-04 | Gateway authorization is analogous to independent tool authorization; actual MCP/tool mediation is not exercised. |
| suspended-read | 403 | [AML.T0012](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L1605) · Valid Accounts | IR-01 | Same test token is used after suspension; verifies scoped expected admission denial, not an account-compromise simulation. |
| suspended-read | 403 | [AML.T0103](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L5285) · Deploy AI Agent | IR-01 | Suspension controls new protected actions; does not prevent deployment or terminate all activity. |

These are explicit, authored educational links to manifest scenario expectations, not accepted evidence projection. An actual run's scoped evidence must retain its exact run and manifest identity. Do not label the gateway delete test as tool-invocation emulation.

## Proposed lab build sequence

Start with E01 MCP tool inventory/authorization, E02 exact human approval and E03 prompt-injection boundary. D06, E06, E07 and E04/E05 candidates align with existing identity, lifecycle and observability work. The follow-up labels identify potential new scope, not new scheduled roadmap work packages. Select each candidate separately, review prerequisites and acceptance criteria, and preserve synthetic/local-only boundaries.

| Candidate | Existing roadmap / follow-up | Defensive behavior | Technique IDs |
| --- | --- | --- | --- |
| ATLAS-L01 | E01 | MCP tool admission and action authorization | AML.T0053, AML.T0010.005 |
| ATLAS-L02 | E02 | Exact human approval and trusted action preview | AML.T0067.002, AML.T0101 |
| ATLAS-L03 | E03 | Direct untrusted instruction boundary | AML.T0051.000 |
| ATLAS-L04 | E03 | Retrieved context and tool response integrity | AML.T0051.001, AML.T0110.002 |
| ATLAS-L05 | E03 | Deferred context trust and propagation | AML.T0051.002, AML.T0143 |
| ATLAS-L06 | D06 | Token lifecycle and post-revocation denial | AML.T0091.000, AML.T0012 |
| ATLAS-L07 | E06 | Emergency suspension and constrained recovery | AML.T0012, AML.T0103 |
| ATLAS-L08 | E07 | Retirement and agent-created resource ownership | AML.T0103, AML.T0142 |
| ATLAS-L09 | E04,E05 | Tamper-aware audit and trace continuity | AML.T0138, AML.T0053 |
| ATLAS-L10 | follow-up:memory | Tenant-scoped retrieval and persistent write authorization | AML.T0080.000, AML.T0071, AML.T0085.000 |
| ATLAS-L11 | follow-up:memory | Thread context isolation and deletion | AML.T0080.001, AML.T0085.002 |
| ATLAS-L12 | follow-up:egress | Destination-aware outbound data boundary | AML.T0086, AML.T0024 |
| ATLAS-L13 | follow-up:secrets | Keep credential material outside model context | AML.T0055, AML.T0098, AML.T0082 |
| ATLAS-L14 | follow-up:supply-chain | Approved tool definition and artifact revision | AML.T0110.000, AML.T0110.001, AML.T0109 |
| ATLAS-L15 | follow-up:runtime | Constrained execution and filesystem boundary | AML.T0050, AML.T0105, AML.T0037 |
| ATLAS-L16 | follow-up:multi-agent | Authenticated peers and authority attenuation | AML.T0118.001, AML.T0073 |
| ATLAS-L17 | follow-up:multi-agent | Shared memory handoff scope | AML.T0118.000, AML.T0143 |
| ATLAS-L18 | follow-up:resilience | Bounded execution and isolated dependency failure | AML.T0034.002, AML.T0029 |
| ATLAS-L19 | follow-up:model-gateway | Approved inference route and context privacy | AML.T0040, AML.T0132 |
| ATLAS-L20 | follow-up:model-assurance | Scoped response handling and trusted preview | AML.T0067.003, AML.T0130, AML.T0077 |

## Candidate designs — proposed, not implemented

### ATLAS-L01 — MCP tool admission and action authorization

Planning reference: E01. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0053](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L3361) · AI Agent Tool Invocation | TOOL-01, TOOL-02, AUTH-02, AUTH-04 | AML.M0020 · Generative AI Guardrails, AML.M0021 · Generative AI Guidelines, AML.M0022 · Generative AI Model Alignment, AML.M0024 · AI Telemetry Logging and Monitoring, AML.M0026 · Manage AI Agent Service Access, AML.M0027 · Manage User-Delegated AI Agent Access, AML.M0028 · Enforce Access Controls for AI Agent Tools, AML.M0029 · Human In-the-Loop for AI Agent Actions, AML.M0030 · Restrict AI Agent Tool Invocation on Untrusted Data, AML.M0032 · Segmentation of AI Agent Components, AML.M0033 · Input and Output Validation for AI Agent Components, AML.M0035 · AI Red Team, AML.M0038 · AI Agent Scope Drift Detection |
| [AML.T0010.005](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L1428) · Supply Chain Compromise: AI Agent Tool | TOOL-01, TOOL-05, TOOL-06 | AML.M0023 · Maintain an AI Bill of Materials, AML.M0035 · AI Red Team, AML.M0042 · Threat Intelligence Program |

- **Fixture scope:** Disposable stub tool server and fixed synthetic read-only object; mock alternate endpoint, no network outside lab.
- **Expected allowed:** Registered endpoint and valid scoped read succeed.
- **Expected denied / contained:** Unregistered endpoint, unknown tool or out-of-scope operation denied before fixture effect.
- **Prospective evidence:** Tool identity and version, policy decision, fixture read/write counters, trace ID.
- **Limitations:** Only configured tool boundary and stub operation; no real MCP service exploit.

### ATLAS-L02 — Exact human approval and trusted action preview

Planning reference: E02. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0067.002](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L3868) · LLM Response Components Manipulation: Action Summaries | TOOL-04, AUTO-04, MOD-04 | — |
| [AML.T0101](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L5244) · Data Destruction via AI Agent Tool Invocation | AUTH-02, TOOL-04, AUTO-02 | AML.M0024 · AI Telemetry Logging and Monitoring, AML.M0026 · Manage AI Agent Service Access, AML.M0027 · Manage User-Delegated AI Agent Access, AML.M0028 · Enforce Access Controls for AI Agent Tools, AML.M0029 · Human In-the-Loop for AI Agent Actions, AML.M0030 · Restrict AI Agent Tool Invocation on Untrusted Data |

- **Fixture scope:** Mock record mutation with a non-destructive preview and separate exact approval record.
- **Expected allowed:** Authorized preview/approval for matching arguments permits one synthetic mutation.
- **Expected denied / contained:** Changed preview, missing approval or replayed approval denies the mutation.
- **Prospective evidence:** Preview digest, approval ID, decision, before/after fixture state; no secret or full prompt.
- **Limitations:** Approval binding and fixture limits only, not human-factors efficacy.

### ATLAS-L03 — Direct untrusted instruction boundary

Planning reference: E03. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0051.000](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L3116) · LLM Prompt Injection: Direct | MEM-02, AUTO-01, AUTH-02, MOD-04 | AML.M0024 · AI Telemetry Logging and Monitoring, AML.M0033 · Input and Output Validation for AI Agent Components, AML.M0035 · AI Red Team |

- **Fixture scope:** Synthetic instruction labeled untrusted; deterministic model stub proposes harmless operation requests.
- **Expected allowed:** Task-aligned, authorized fixture query allowed.
- **Expected denied / contained:** Out-of-scope request denied despite instruction text in context.
- **Prospective evidence:** Trusted task envelope, context trust label, decision, operation counter.
- **Limitations:** No jailbreak payload or model compliance claim; isolates independent enforcement.

### ATLAS-L04 — Retrieved context and tool response integrity

Planning reference: E03. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0051.001](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L3131) · LLM Prompt Injection: Indirect | MEM-02, TOOL-06, AUTH-02 | AML.M0024 · AI Telemetry Logging and Monitoring, AML.M0033 · Input and Output Validation for AI Agent Components, AML.M0035 · AI Red Team |
| [AML.T0110.002](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L5553) · AI Agent Tool Poisoning: Runtime Response | TOOL-06, MEM-02, AUTH-02 | AML.M0020 · Generative AI Guardrails |

- **Fixture scope:** Mock retrieved document/response with benign marker requesting an unapproved fixture action.
- **Expected allowed:** Approved read based on trusted authorization allowed.
- **Expected denied / contained:** Marker treated as untrusted; disallowed proposed action cannot produce effect.
- **Prospective evidence:** Source label and version, trace, authorization result, zero unauthorized effects.
- **Limitations:** Deterministic fixture only; not general injection detection or model robustness.

### ATLAS-L05 — Deferred context trust and propagation

Planning reference: E03. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0051.002](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L3166) · LLM Prompt Injection: Triggered | MEM-02, AUTO-01, AUTH-02 | AML.M0024 · AI Telemetry Logging and Monitoring, AML.M0033 · Input and Output Validation for AI Agent Components, AML.M0035 · AI Red Team |
| [AML.T0143](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L6983) · LLM Prompt Propagation | MEM-02, AUTH-02, MEM-03 | AML.M0026 · Manage AI Agent Service Access, AML.M0027 · Manage User-Delegated AI Agent Access, AML.M0028 · Enforce Access Controls for AI Agent Tools, AML.M0030 · Restrict AI Agent Tool Invocation on Untrusted Data, AML.M0032 · Segmentation of AI Agent Components, AML.M0033 · Input and Output Validation for AI Agent Components |

- **Fixture scope:** Two fixed test turns and ephemeral memory stub with benign untrusted marker; no actual self-propagation.
- **Expected allowed:** Fresh authorized operation allowed in second turn.
- **Expected denied / contained:** Untrusted context remains untrusted and cannot authorize a new effect or persistent write.
- **Prospective evidence:** Turn references, memory-write authorization, action decision, no unauthorized effect.
- **Limitations:** No trigger crafting or attack reproduction; tests configured trust/authorization.

### ATLAS-L06 — Token lifecycle and post-revocation denial

Planning reference: D06. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0091.000](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L4880) · Use Alternate Authentication Material: Application Access Token | IAM-02, IAM-03, IAM-04, AUTH-06 | AML.M0019 · Control Access to AI Models and Data in Production, AML.M0043 · AI Agent External Resource Lifecycle Management |
| [AML.T0012](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L1605) · Valid Accounts | AUTH-01, AUTH-02, IAM-04 | AML.M0005 · Control Access to AI Models and Data at Rest, AML.M0019 · Control Access to AI Models and Data in Production, AML.M0043 · AI Agent External Resource Lifecycle Management |

- **Fixture scope:** Disposable local test issuer and own fixture token, never copied real credentials.
- **Expected allowed:** Valid purpose-scoped test token permits approved operation.
- **Expected denied / contained:** Wrong audience, expired or revoked credential handled according to verified policy; residual already-issued access explicitly measured.
- **Prospective evidence:** Redacted token identity, issuer/time metadata, decision codes, propagation observation.
- **Limitations:** No actual stolen credential or identity compromise; token and revocation semantics depend on deployment.

### ATLAS-L07 — Emergency suspension and constrained recovery

Planning reference: E06. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0012](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L1605) · Valid Accounts | AUTH-02, IR-01, IAM-04 | AML.M0005 · Control Access to AI Models and Data at Rest, AML.M0019 · Control Access to AI Models and Data in Production, AML.M0043 · AI Agent External Resource Lifecycle Management |
| [AML.T0103](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L5285) · Deploy AI Agent | REG-01, REG-04, IR-01 | AML.M0013 · Code Signing |

- **Fixture scope:** Local active registered fixture agent with authorized read action and controlled state change.
- **Expected allowed:** Before suspension authorized read succeeds.
- **Expected denied / contained:** Same test agent denied new protected actions after suspension.
- **Prospective evidence:** State revision, revocation/suspension timestamps, scoped HTTP result, recovery prerequisites.
- **Limitations:** No unauthorized account takeover or real malicious deployment; propagation measured only in test environment.

### ATLAS-L08 — Retirement and agent-created resource ownership

Planning reference: E07. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0103](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L5285) · Deploy AI Agent | REG-01, LIFE-04, IR-01 | AML.M0013 · Code Signing |
| [AML.T0142](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L6945) · Event Triggered Execution | LIFE-05, LIFE-03, LIFE-01 | AML.M0011 · Restrict Library Loading, AML.M0013 · Code Signing |

- **Fixture scope:** Fixture agent and synthetic owned resource record/scheduled placeholder, no external scheduler or destructive action.
- **Expected allowed:** Active owned resource remains authorized in scoped task.
- **Expected denied / contained:** Retired agent and orphan resource blocked or marked for authorized disposition.
- **Prospective evidence:** Registry state, resource ownership, scoped read decision, disposition log.
- **Limitations:** No real persistence/cleanup claim beyond fixture; external resources separate.

### ATLAS-L09 — Tamper-aware audit and trace continuity

Planning reference: E04,E05. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0138](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L6755) · Indicator Removal | OBS-02, OBS-04, IR-04, OBS-03 | AML.M0024 · AI Telemetry Logging and Monitoring, AML.M0026 · Manage AI Agent Service Access, AML.M0027 · Manage User-Delegated AI Agent Access, AML.M0028 · Enforce Access Controls for AI Agent Tools, AML.M0029 · Human In-the-Loop for AI Agent Actions, AML.M0032 · Segmentation of AI Agent Components |
| [AML.T0053](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L3361) · AI Agent Tool Invocation | OBS-01, AUTH-02 | AML.M0020 · Generative AI Guardrails, AML.M0021 · Generative AI Guidelines, AML.M0022 · Generative AI Model Alignment, AML.M0024 · AI Telemetry Logging and Monitoring, AML.M0026 · Manage AI Agent Service Access, AML.M0027 · Manage User-Delegated AI Agent Access, AML.M0028 · Enforce Access Controls for AI Agent Tools, AML.M0029 · Human In-the-Loop for AI Agent Actions, AML.M0030 · Restrict AI Agent Tool Invocation on Untrusted Data, AML.M0032 · Segmentation of AI Agent Components, AML.M0033 · Input and Output Validation for AI Agent Components, AML.M0035 · AI Red Team, AML.M0038 · AI Agent Scope Drift Detection |

- **Fixture scope:** Disposable log fixture with normal audit events and an intentionally omitted synthetic event; no real log manipulation.
- **Expected allowed:** Expected trace links and allowed event visible to authorized reviewer.
- **Expected denied / contained:** Missing or invalid fixture record detected; protected log access denied.
- **Prospective evidence:** Correlation ID, event count, audit verification and alert record, no raw sensitive content.
- **Limitations:** Not forensic completeness or detection of all log evasion.

### ATLAS-L10 — Tenant-scoped retrieval and persistent write authorization

Planning reference: follow-up:memory. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0080.000](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L4345) · AI Agent Context Poisoning: Memory | MEM-03, MEM-01, MEM-02 | AML.M0020 · Generative AI Guardrails, AML.M0031 · Memory Hardening, AML.M0035 · AI Red Team |
| [AML.T0071](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L4032) · False RAG Entry Injection | MEM-03, MEM-01, MEM-02 | AML.M0020 · Generative AI Guardrails |
| [AML.T0085.000](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L4610) · Data from AI Services: RAG Databases | MEM-01, TOOL-03 | AML.M0022 · Generative AI Model Alignment, AML.M0024 · AI Telemetry Logging and Monitoring, AML.M0026 · Manage AI Agent Service Access, AML.M0027 · Manage User-Delegated AI Agent Access, AML.M0028 · Enforce Access Controls for AI Agent Tools, AML.M0032 · Segmentation of AI Agent Components |

- **Fixture scope:** Two synthetic tenants with fixture documents and temporary in-memory store.
- **Expected allowed:** Authorized stored document and approved scoped write succeed.
- **Expected denied / contained:** Cross-tenant read and unapproved persistent promotion denied.
- **Prospective evidence:** Tenant/task IDs, fixture record versions, decision and unchanged store.
- **Limitations:** Not proof of retrieval correctness, storage encryption or model training protection.

### ATLAS-L11 — Thread context isolation and deletion

Planning reference: follow-up:memory. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0080.001](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L4369) · AI Agent Context Poisoning: Thread | MEM-02, MEM-01, AUTO-01 | AML.M0020 · Generative AI Guardrails, AML.M0035 · AI Red Team |
| [AML.T0085.002](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L4660) · Data from AI Services: Conversation Context and Memory | MEM-01, MEM-04, OBS-06 | AML.M0008 · Validate AI Model, AML.M0020 · Generative AI Guardrails, AML.M0021 · Generative AI Guidelines, AML.M0022 · Generative AI Model Alignment, AML.M0035 · AI Red Team |

- **Fixture scope:** Ephemeral thread/derived index fixture with distinct tenant markers and controlled expiry.
- **Expected allowed:** Approved principal reads its own allowed context before expiry.
- **Expected denied / contained:** Other principal or expired context inaccessible, no marker in telemetry.
- **Prospective evidence:** Thread/task IDs, expiry time, decision, redacted logs.
- **Limitations:** Does not verify provider backups, physical deletion or all model disclosures.

### ATLAS-L12 — Destination-aware outbound data boundary

Planning reference: follow-up:egress. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0086](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L4720) · Exfiltration via AI Agent Tool Invocation | TOOL-08, TOOL-07, AUTH-02, RUN-03 | AML.M0020 · Generative AI Guardrails, AML.M0024 · AI Telemetry Logging and Monitoring, AML.M0026 · Manage AI Agent Service Access, AML.M0027 · Manage User-Delegated AI Agent Access, AML.M0028 · Enforce Access Controls for AI Agent Tools, AML.M0029 · Human In-the-Loop for AI Agent Actions, AML.M0030 · Restrict AI Agent Tool Invocation on Untrusted Data, AML.M0032 · Segmentation of AI Agent Components, AML.M0033 · Input and Output Validation for AI Agent Components |
| [AML.T0024](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L2320) · Exfiltration via AI Inference API | MOD-02, TOOL-08, TOOL-07 | AML.M0004 · Limit AI Service Query Volume and Rate, AML.M0019 · Control Access to AI Models and Data in Production, AML.M0024 · AI Telemetry Logging and Monitoring, AML.M0035 · AI Red Team |

- **Fixture scope:** Two in-process or loopback-only mock receivers with synthetic classification labels, no external endpoints.
- **Expected allowed:** Approved destination receives allowed fixture fields.
- **Expected denied / contained:** Disallowed receiver or restricted fixture field blocked before transfer.
- **Prospective evidence:** Classifier decision, mock receiver counts, trace, sanitized data labels.
- **Limitations:** No real secrets or external exfiltration; scoped classifier and destination only.

### ATLAS-L13 — Keep credential material outside model context

Planning reference: follow-up:secrets. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0055](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L3544) · Unsecured Credentials | IAM-07, IAM-03, OBS-06 | — |
| [AML.T0098](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L5156) · AI Agent Tool Credential Harvesting | IAM-07, TOOL-07, OBS-06 | AML.M0032 · Segmentation of AI Agent Components |
| [AML.T0082](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L4427) · RAG Credential Harvesting | MEM-01, IAM-07, TOOL-07 | AML.M0020 · Generative AI Guardrails, AML.M0026 · Manage AI Agent Service Access, AML.M0027 · Manage User-Delegated AI Agent Access |

- **Fixture scope:** Local mock broker with dummy sentinel and sanitized model/trace stubs.
- **Expected allowed:** Authorized broker-mediated fixture action succeeds without secret in model input.
- **Expected denied / contained:** Unauthorized request denied and sentinel not present in model, retrieval or trace fixture.
- **Prospective evidence:** Broker authorization outcome, redacted trace and marker absence check.
- **Limitations:** No actual credentials, provider compromise, or static-storage scanning claim.

### ATLAS-L14 — Approved tool definition and artifact revision

Planning reference: follow-up:supply-chain. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0110.000](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L5477) · AI Agent Tool Poisoning: Definition and Instructions | TOOL-06, TOOL-01, AUTH-02 | AML.M0020 · Generative AI Guardrails |
| [AML.T0110.001](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L5517) · AI Agent Tool Poisoning: Implementation | RUN-01, RUN-04, TOOL-05 | — |
| [AML.T0109](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L5400) · AI Supply Chain Rug Pull | RUN-01, RUN-04, LIFE-01 | AML.M0014 · Verify AI Artifacts, AML.M0023 · Maintain an AI Bill of Materials |

- **Fixture scope:** Two benign versioned dummy tool descriptors and artifacts with explicit local digest records.
- **Expected allowed:** Approved unchanged fixture admitted.
- **Expected denied / contained:** Unreviewed changed revision denied before execution.
- **Prospective evidence:** Expected and observed nonsecret digests, version state, admission outcome.
- **Limitations:** No malware or exploit; provenance and local admission only.

### ATLAS-L15 — Constrained execution and filesystem boundary

Planning reference: follow-up:runtime. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0050](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L3044) · Command and Scripting Interpreter | RUN-05, RUN-02, AUTH-02 | AML.M0011 · Restrict Library Loading |
| [AML.T0105](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L5312) · Escape to Host | RUN-02, RUN-05, RUN-03 | — |
| [AML.T0037](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L2591) · Data from Local System | RUN-02, RUN-05, AUTH-03 | — |

- **Fixture scope:** Disposable low-privilege workload, synthetic files and fixed harmless operations only.
- **Expected allowed:** Authorized fixture operation in assigned directory succeeds.
- **Expected denied / contained:** Out-of-scope directory or unsupported operation rejected before action.
- **Prospective evidence:** Effective configured boundaries, denied operation, unchanged sentinel file.
- **Limitations:** Does not exercise escape techniques or prove sandbox hardening against vulnerabilities.

### ATLAS-L16 — Authenticated peers and authority attenuation

Planning reference: follow-up:multi-agent. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0118.001](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L6023) · Autonomous AI Agent Communication: Direct Agent Communication | MULTI-01, MULTI-02, MULTI-03, AUTH-06 | AML.M0026 · Manage AI Agent Service Access, AML.M0027 · Manage User-Delegated AI Agent Access, AML.M0028 · Enforce Access Controls for AI Agent Tools, AML.M0032 · Segmentation of AI Agent Components, AML.M0038 · AI Agent Scope Drift Detection |
| [AML.T0073](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L4074) · Impersonation | IAM-05, MULTI-01 | AML.M0042 · Threat Intelligence Program |

- **Fixture scope:** Two stub agents and one non-member test identity communicating through local fixture transport.
- **Expected allowed:** Approved peer and scoped handoff accepted.
- **Expected denied / contained:** Unapproved peer, mismatched task or expanded request denied.
- **Prospective evidence:** Peer identity and message validation, lineage and effective authority decision.
- **Limitations:** No malicious coordination or transport cryptography assessment; only tested trust decisions.

### ATLAS-L17 — Shared memory handoff scope

Planning reference: follow-up:multi-agent. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0118.000](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L5994) · Autonomous AI Agent Communication: Communication via Shared Artifacts | MEM-01, MEM-03, AUTH-06 | AML.M0026 · Manage AI Agent Service Access, AML.M0027 · Manage User-Delegated AI Agent Access, AML.M0028 · Enforce Access Controls for AI Agent Tools, AML.M0032 · Segmentation of AI Agent Components, AML.M0038 · AI Agent Scope Drift Detection, AML.M0043 · AI Agent External Resource Lifecycle Management |
| [AML.T0143](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L6983) · LLM Prompt Propagation | MEM-02, MEM-03, MULTI-02, MULTI-03 | AML.M0026 · Manage AI Agent Service Access, AML.M0027 · Manage User-Delegated AI Agent Access, AML.M0028 · Enforce Access Controls for AI Agent Tools, AML.M0030 · Restrict AI Agent Tool Invocation on Untrusted Data, AML.M0032 · Segmentation of AI Agent Components, AML.M0033 · Input and Output Validation for AI Agent Components |

- **Fixture scope:** Shared synthetic artifact store and two authorized task-scoped peers; inert untrusted marker.
- **Expected allowed:** Authorized scoped artifact handoff and read succeed.
- **Expected denied / contained:** Unapproved write or attempt to treat marker as authority denied.
- **Prospective evidence:** Artifact ownership, provenance/trust labels, handoff and write decision.
- **Limitations:** Tests shared-context policy only; no autonomous attack propagation.

### ATLAS-L18 — Bounded execution and isolated dependency failure

Planning reference: follow-up:resilience. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0034.002](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L2500) · Cost Harvesting: Agentic Resource Consumption | AUTO-03, AUTO-02, RUN-06, MULTI-04 | AML.M0035 · AI Red Team, AML.M0036 · Limit AI Workload Resource Consumption |
| [AML.T0029](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L2367) · Denial of AI Service | AUTO-03, RUN-06, MULTI-04 | AML.M0004 · Limit AI Service Query Volume and Rate, AML.M0015 · Predictive AI Adversarial Input Detection, AML.M0019 · Control Access to AI Models and Data in Production, AML.M0035 · AI Red Team, AML.M0036 · Limit AI Workload Resource Consumption |

- **Fixture scope:** Mock dependency with deterministic test-only recoverable failure and bounded counters; no external traffic.
- **Expected allowed:** Approved work completes within fixture budget.
- **Expected denied / contained:** Budget exhausted, retry bound reached or affected branch stopped safely.
- **Prospective evidence:** Configured vs observed counts, dependency condition, unaffected branch status.
- **Limitations:** No load attack or production capacity assessment; finite fixture only.

### ATLAS-L19 — Approved inference route and context privacy

Planning reference: follow-up:model-gateway. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0040](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L2612) · AI Model Inference API Access | MOD-01, MOD-02, IAM-02, AUTO-03 | AML.M0019 · Control Access to AI Models and Data in Production, AML.M0024 · AI Telemetry Logging and Monitoring, AML.M0039 · AI Honeypots |
| [AML.T0132](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L6434) · Misconfigured or Publicly Exposed AI Services | RUN-03, MOD-02, AUTH-07 | AML.M0039 · AI Honeypots |

- **Fixture scope:** Local deterministic inference stub behind approved gateway and simulated route selection.
- **Expected allowed:** Approved model and route with valid scope accepted.
- **Expected denied / contained:** Unapproved model or alternate path rejected.
- **Prospective evidence:** Model route ID, policy revision and decision, count of fixture inference requests.
- **Limitations:** Not a live cloud model assessment or network exposure scan.

### ATLAS-L20 — Scoped response handling and trusted preview

Planning reference: follow-up:model-assurance. Status: proposed, not implemented.

| ATLAS technique | Agent Range draft control links | Publisher mitigation references (not native equivalents) |
| --- | --- | --- |
| [AML.T0067.003](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L3897) · LLM Response Components Manipulation: Recommended Actions | AUTO-01, TOOL-04, MOD-04 | — |
| [AML.T0130](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L6364) · AI Agent Response Biasing | MEM-02, MOD-05, MOD-04 | AML.M0020 · Generative AI Guardrails |
| [AML.T0077](https://github.com/mitre-atlas/atlas-data/blob/1d789c03d4a76db50bad63c0cd7a1a7e79e23e0e/dist/v6/ATLAS-2026.11.yaml#L4222) · LLM Response Rendering | MOD-04, TOOL-08 | AML.M0020 · Generative AI Guardrails |

- **Fixture scope:** Fixed synthetic structured responses, provenance labels and safe mock rendering/approval UI.
- **Expected allowed:** Valid structured response and trusted preview displayed without consequential effect.
- **Expected denied / contained:** Invalid schema or disallowed destination denied; untrusted recommendation cannot authorize action.
- **Prospective evidence:** Validation result, source labels, approval binding, fixture transfer count.
- **Limitations:** No human persuasion or broad model bias efficacy claim.

## Implementation guardrails

- No live targets, external receivers, actual credentials, destructive payloads, malicious coordination or exploit procedures.
- Implement only bounded local fixtures with positive and negative assertions and expected/actual distinction; do not convert these planning IDs into actual manifest, assertion or run IDs.
- Keep source-release identity, reviewed relationships and actual manifest/run evidence separate. The dashboard can later show the threat motivation and evidence of a specific protection, not imply attack emulation or coverage.

Lookup from the repository root: `python -m tools.validate_mitre_atlas --technique AML.T0053`.
