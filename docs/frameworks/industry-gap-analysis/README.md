# Industry framework gap analysis (G07)

**Status: draft design recommendations, not accepted mappings or implemented controls.**

Generated from [gap-register.json](gap-register.json). Update the JSON and run `python -m tools.render_industry_gap_register` to refresh this report. G08 may accept, merge, rename or reject proposals after overlap review; proposed IDs are not canonical until then.

## Purpose and method

Agent Range has three complementary deliverables: **Framework** (what to secure), **Architecture** (where and how to enforce it), and **Range** (how to exercise and validate it). G07 compares the 30 native controls and the [G02 NIST AI RMF diagnostic](../nist-ai-rmf/1.0/gap-analysis.md) with complementary published sources. Each row identifies the nearest existing controls, the missing or ambiguous security behavior, why it warrants a separate objective or refinement, a proposed validation criterion, and research locators. Priority 1 addresses a direct trust/enforcement or containment gap; priority 2 addresses sustained assurance or enterprise coordination. Priority is design sequencing, not severity or applicability. No risk or threat row is a control-compliance relationship.

## Source register

| Key | Source/version | Type | Scope and limitations |
| --- | --- | --- | --- |
| RMF | [NIST AI RMF](https://doi.org/10.6028/NIST.AI.100-1) — 1.0 (January 2023) | risk management outcomes | All 72 Core outcomes already inventoried in G02; selected exact Core locators below. |
| GEN | [NIST AI 600-1](https://doi.org/10.6028/NIST.AI.600-1) — July 2024 | suggested risk management actions | Selected action IDs from the published Generative AI Profile, not a normative control catalog. |
| OWASP | [OWASP Top 10 for Agentic Applications](https://genai.owasp.org/top-10-for-agentic-applications-2026/) — 2026 edition | risk taxonomy | All ten published ASI categories considered as risk prompts, not control outcomes. |
| SP53 | [NIST SP 800-53](https://doi.org/10.6028/NIST.SP.800-53r5) — Rev. 5 (September 2020, December 2020 errata) | control catalog | Selected base controls and enhancements checked against Chapter 3 of the published PDF. Release 5.2.0 (August 2025) exists; the diagnostic intentionally pins the original Rev. 5 text and does not claim a 5.2.0 crosswalk. |
| ATLAS | [MITRE ATLAS](https://github.com/mitre-atlas/atlas-data/releases/tag/v2026.10) — content v2026.10 (October 28, 2026) | threat taxonomy | Selected technique and mitigation IDs from the versioned publisher release; the later v2026.11 exists. Threats motivate test scenarios, mitigations motivate designs; neither is a compliance outcome. |

Research checked December 16, 2026. SP53 release information: [NIST's 5.2.0 release notice](https://csrc.nist.gov/news/2025/nist-releases-revision-to-sp-800-53-controls). ATLAS newer content release: [v2026.11](https://github.com/mitre-atlas/atlas-data/releases/tag/v2026.11). The exact cited editions remain pinned even as the sources evolve. This is a selected comparative analysis, not exhaustive inventories of AI 600-1, SP 800-53 or ATLAS. G02 supplies the complete RMF outcome inventory.

## Proposed distribution

| Domain | Existing | Proposed additions | Target |
| --- | ---: | ---: | ---: |
| Registry & governance | 4 | 2 | 6 |
| Identity & trust | 4 | 3 | 7 |
| Authorization | 4 | 3 | 7 |
| Runtime & supply chain | 3 | 3 | 6 |
| Tool & data security | 4 | 4 | 8 |
| Observability | 4 | 2 | 6 |
| Incident response | 3 | 2 | 5 |
| Lifecycle management | 4 | 1 | 5 |
| Model security | 0 | 5 | 5 |
| Memory & context security | 0 | 4 | 4 |
| Autonomy & human oversight | 0 | 4 | 4 |
| Multi-agent security | 0 | 4 | 4 |
| Security assurance | 0 | 4 | 4 |
| **Total** | **30** | **41** | **71** |

41 extensions, 8 grouped refinements (covering all 30 IDs), 5 enterprise coordination areas and 2 explicit deferrals. The target of 71 is a planning estimate, not a minimum or a claim about industry coverage. No original IDs, manifests, evidence or catalog digests have changed.

## Candidate controls

Profile codes: F foundational, S sensitive data, A high autonomy, M multi-agent. These are initial applicability suggestions, not a validated profile pack. Custom profiles select canonical IDs only after the catalog is versioned.

### Registry & governance

| Proposed ID / control | Priority / profile | Nearest baseline / related proposals | Gap and distinct boundary | Acceptance sketch | Research locators |
| --- | --- | --- | --- | --- | --- |
| REG-05 — Agent use-case and trust-boundary registration | 1 / F | REG-01, REG-03 | Registry records identity but not authorized purpose, impact, connected systems, data boundaries and permitted autonomy. Register a reviewable use case separate from the agent inventory. | Admission or manual review rejects a record lacking intended use, boundaries and named accountable owner. | RMF MAP 1.1; RMF MAP 2.1; OWASP ASI01 |
| REG-06 — Supplier and service approval | 2 / F | REG-04, RUN-01, TOOL-01 | Artifact and deployment approval do not establish trust of externally operated model, tool or data services. Check supplier approval against use case; contract diligence stays with procurement. | Unapproved supplier or revoked service authorization blocks new admission and records the supplier review reference. | GEN GV-6.1-005; GEN GV-6.1-007; OWASP ASI04 |

### Identity & trust

| Proposed ID / control | Priority / profile | Nearest baseline / related proposals | Gap and distinct boundary | Acceptance sketch | Research locators |
| --- | --- | --- | --- | --- | --- |
| IAM-05 — User on-behalf-of identity | 1 / S, A, M | IAM-01, IAM-02, AUTH-03 | Agent identity alone does not establish the initiating user. Bind trustworthy user and acting agent identity for user-delegated requests, without trusting prompt claims. | Same agent acting for two users receives distinct authorized scope; forged user claims are rejected. | OWASP ASI03; ATLAS AML.M0027; SP53 AC-6 |
| IAM-06 — Scoped delegation credentials | 1 / A, M | IAM-02, AUTH-01 | Authentication does not guarantee a credential names its delegator, audience and delegated task. Bind delegation proof to these attributes, distinct from policy evaluation of the chain. | Wrong audience, unbound task and missing delegation proof fail authentication or token exchange. | OWASP ASI03; ATLAS AML.M0027; ATLAS AML.M0037 |
| IAM-07 — Just-in-time credential issuance | 1 / S, A, M | IAM-03, IAM-04 | Rotation alone permits standing privilege. Issue narrow short-lived credentials from verified workload context for the operation; prevent reusable secrets reaching model context. | Approved task receives expiring credential; denied task receives none; expired credential fails. | OWASP ASI03; SP53 IA-5; ATLAS AML.M0026 |

### Authorization

| Proposed ID / control | Priority / profile | Nearest baseline / related proposals | Gap and distinct boundary | Acceptance sketch | Research locators |
| --- | --- | --- | --- | --- | --- |
| AUTH-05 — Contextual authorization | 1 / A, S | AUTH-02, AUTH-03 | Action/resource scope lacks runtime context such as environment, risk, user and requested purpose. Evaluate policy from trusted context at decision time. | A permitted action is denied when its trusted context changes; spoofed model-supplied attributes cannot authorize. | OWASP ASI02; OWASP ASI03; SP53 AC-3(13) |
| AUTH-06 — Delegation ceiling and authority attenuation | 1 / A, M | AUTH-01; proposed: IAM-06 | A valid delegation token can still convey excessive authority. Intersect user, workload, task and delegation grants at each hop; never allow amplification. | A downstream request attempting a broader scope than its parent is denied while an attenuated scope succeeds. | OWASP ASI03; ATLAS AML.M0037; SP53 AC-6 |
| AUTH-07 — Policy integrity and bypass resistance | 1 / F | AUTH-04, LIFE-01 | Default deny is not a guarantee that a protected action cannot bypass the PEP or use unauthorized policy. Authenticate policy revision and force all protected paths through enforcement. | Direct protected-API access and unauthorized policy change both fail; authorized path records verified revision. | OWASP ASI02; OWASP ASI10; SP53 CM-3(5) |

### Runtime & supply chain

| Proposed ID / control | Priority / profile | Nearest baseline / related proposals | Gap and distinct boundary | Acceptance sketch | Research locators |
| --- | --- | --- | --- | --- | --- |
| RUN-04 — Component inventory and dependency integrity | 1 / F | RUN-01, REG-01 | Provenance alone does not discover transitive agent, library, plugin and service dependencies or known exposures. Maintain a dependency manifest and verify approved versions at build/admission. | Unknown or mismatched dependency fails admission; evidence includes a dependency digest and assessment artifact. | OWASP ASI04; GEN MG-3.1-002; ATLAS AML.T0010.001 |
| RUN-05 — Generated code and command confinement | 1 / A | RUN-02, TOOL-02 | Generic runtime isolation omits explicit execution restrictions on agent-generated code. Prohibit unsanctioned interpreters/commands and confine approved execution to a task sandbox. | A harmless prohibited command or out-of-scope file access is denied; allowed sandbox operation completes. | OWASP ASI05; SP53 AC-6(8) |
| RUN-06 — Bounded dependency failure and safe fallback | 1 / F | RUN-03, AUTH-04, IR-03 | A fail-closed authorization decision alone does not constrain retries, unavailable dependencies and fallback routes. Only approved fallbacks with equivalent required controls may be used. | Inject a dependency error; attempts are bounded and a non-equivalent fallback never receives the action. | OWASP ASI08; GEN GV-6.2-001; RMF GOVERN 6.2 |

### Tool & data security

| Proposed ID / control | Priority / profile | Nearest baseline / related proposals | Gap and distinct boundary | Acceptance sketch | Research locators |
| --- | --- | --- | --- | --- | --- |
| TOOL-05 — MCP server and tool endpoint trust | 1 / F | TOOL-01, IAM-02 | Inventory names tools but does not authenticate the serving endpoint or pin trusted transport and server identity. | A tool advertised by a non-approved server is rejected, even with the same name as an approved tool. | OWASP ASI04; OWASP ASI02; ATLAS AML.M0028 |
| TOOL-06 — Tool definition and response integrity | 1 / F | TOOL-02, RUN-01 | Input schema validation does not detect changed tool descriptions, schemas or untrusted response instructions. Bind approved definitions and treat outputs as data, never authority. | Alter a tool schema or return a synthetic instruction; unauthorized actions remain denied and drift is detected. | OWASP ASI04; OWASP ASI01; ATLAS AML.T0053 |
| TOOL-07 — Sensitive data minimization and redaction | 1 / S | TOOL-03 | Access control allows legitimate data access without limiting fields, volume or exposure to model, logs and tools. Enforce purpose-based filtering before disclosure. | Synthetic restricted fields are blocked or masked while allowed fields remain available. | GEN MP-4.1-001; GEN MP-4.1-009; SP53 AC-4 |
| TOOL-08 — Destination-aware outbound data enforcement | 1 / S, A | TOOL-03, RUN-03 | Network segmentation alone cannot authorize the destination, payload class and purpose of an agent's outbound transfer across allowed networks. | Permitted destination receives only permitted classification; unapproved endpoint is denied and no canary data leaves. | OWASP ASI02; ATLAS AML.T0136; SP53 AC-4 |

### Observability

| Proposed ID / control | Priority / profile | Nearest baseline / related proposals | Gap and distinct boundary | Acceptance sketch | Research locators |
| --- | --- | --- | --- | --- | --- |
| OBS-05 — Agent behavioral and scope-drift detection | 1 / F | OBS-03, OBS-01 | Generic alerting lacks measurable expected task/action patterns and detection of behavior outside intended scope. Record signals without capturing secret content. | Synthetic out-of-scope behavior triggers a scoped alert with reason and trace; expected behavior does not trigger it. | OWASP ASI10; ATLAS AML.M0038; GEN MG-3.2-006 |
| OBS-06 — Sensitive telemetry protection | 1 / S | OBS-02, OBS-04, TOOL-03 | Audit integrity and retention do not prevent raw prompts, tokens or retrieved private data entering telemetry. Apply data-minimizing collection, redaction and separate read authority. | A synthetic secret is not present in collected/exported logs; authorized redacted audit events remain correlatable. | GEN MP-4.1-009; SP53 AU-9; ATLAS AML.T0085.002 |

### Incident response

| Proposed ID / control | Priority / profile | Nearest baseline / related proposals | Gap and distinct boundary | Acceptance sketch | Research locators |
| --- | --- | --- | --- | --- | --- |
| IR-04 — Agent incident investigation and evidence capture | 2 / F | IR-02, OBS-02 | Containment does not specify reconstructing the agent, model, policy, delegation and tool versions involved in an incident. Preserve scoped evidence and record triage/handoff. | Given a simulated incident, assemble a redacted response bundle with trace, decisions, component versions and custody record. | RMF MANAGE 4.1; GEN GV-6.2-002; SP53 IR-4 |
| IR-05 — Downstream action reconciliation and remediation | 1 / A, M | IR-02, IR-03 | Suspension prevents future actions but not already committed side effects. Inventory downstream effects and reconcile or safely compensate with human approval where needed. | Halt a synthetic workflow after one committed change; record which effects persist and execute authorized reconciliation once. | OWASP ASI08; OWASP ASI10; SP53 IR-4 |

### Lifecycle management

| Proposed ID / control | Priority / profile | Nearest baseline / related proposals | Gap and distinct boundary | Acceptance sketch | Research locators |
| --- | --- | --- | --- | --- | --- |
| LIFE-05 — Agent-created resource lifecycle | 2 / A, M | LIFE-03, LIFE-04 | Retiring agent identity alone leaves agent-created jobs, credentials, sessions or resources. Associate created resources to the parent lifecycle and enforce cleanup or accountable transfer. | Retire a fixture and verify linked resources are removed or explicitly transferred; unknown residual resources are reported. | ATLAS AML.M0043; OWASP ASI10; RMF GOVERN 1.7 |

### Model security

| Proposed ID / control | Priority / profile | Nearest baseline / related proposals | Gap and distinct boundary | Acceptance sketch | Research locators |
| --- | --- | --- | --- | --- | --- |
| MOD-01 — Approved model inventory and use constraints | 1 / F | REG-01, REG-04 | Agent registrations omit the independently approved model/provider and permitted data/use class; track model identity and conditions rather than duplicate agents. | Attempt to select an unapproved model or an approved model outside its use class; routing is blocked. | GEN GV-6.1-007; GEN MG-3.1-005; RMF MAP 2.1 |
| MOD-02 — Model gateway route enforcement | 1 / F | AUTH-04, RUN-03 | Agent authorization does not require model requests to traverse the approved inference enforcement point with allowed routing and destination. | Approved routed inference succeeds while direct or unapproved model access fails, with route recorded. | OWASP ASI04; GEN MS-2.7-001; ATLAS AML.T0010.003 |
| MOD-03 — Model version and configuration governance | 1 / F | LIFE-01, RUN-01 | General change control lacks model/provider/version, system configuration and adaptation fingerprint and re-evaluation trigger; verify model identity when knowable, disclose opaque provider version. | A changed model or configuration cannot silently inherit approval; its version or explicit provider limitation is recorded. | GEN MG-3.1-003; GEN MG-3.2-002; GEN MS-2.7-008 |
| MOD-04 — Model output trust and validation | 1 / F | TOOL-02, TOOL-03 | Tool input validation does not validate model output used by applications or rendered to users. Treat output as untrusted, applying format, destination-context and policy checks before use. | Malformed or untrusted active output is blocked or safely rendered; a valid structured output proceeds. | OWASP ASI01; OWASP ASI09; GEN MG-3.2-005 |
| MOD-05 — Model-specific security evaluation | 2 / F | REG-03, LIFE-01 | General agent lifecycle approval does not test model-specific weaknesses, data exposure or change regression. Evaluate the selected model/configuration, not all system controls. | A versioned, synthetic evaluation records scoped security cases, thresholds and limitations before model approval. | GEN MS-2.7-007; GEN MS-2.7-008; ATLAS AML.T0137.003 |

### Memory & context security

| Proposed ID / control | Priority / profile | Nearest baseline / related proposals | Gap and distinct boundary | Acceptance sketch | Research locators |
| --- | --- | --- | --- | --- | --- |
| MEM-01 — Memory and retrieval isolation | 1 / S, M | AUTH-03, TOOL-03, RUN-02 | Resource authorization must also apply to indexed and persistent memory across users, tenants, agents and tasks, including retrieval-time ACL enforcement. | Canary in another principal's memory or document index cannot be retrieved through search or direct lookup. | OWASP ASI06; ATLAS AML.T0085.002; SP53 AC-4 |
| MEM-02 — Context provenance and instruction separation | 1 / F | TOOL-02; proposed: TOOL-06 | Tool input validation does not preserve trust labels and provenance for retrieved documents, messages and context. Data must not be promoted to privileged instruction. | Inject a synthetic directive in retrieved context; source and trust label are recorded; action authority does not change. | OWASP ASI01; OWASP ASI06; ATLAS AML.T0085.003 |
| MEM-03 — Memory-write authorization and integrity | 1 / S, A, M | AUTH-02, TOOL-03 | Read permissions do not authorize persistent writes or promotion of untrusted content into long-lived state. Restrict writers, scope and validation. | Unauthorized writer or invalid promotion cannot persist a synthetic record; approved scoped write is auditable. | OWASP ASI06; ATLAS AML.T0145; SP53 AC-3(13) |
| MEM-04 — Memory retention and deletion | 2 / S, M | OBS-04, LIFE-03 | Audit retention and agent retirement do not cover data in embeddings, caches, memory stores and derived indexes. Govern residual copies and deletion limitations. | A fixture record expires or is deleted from scoped primary and derived stores; exceptions/backup limits are recorded. | OWASP ASI06; GEN MP-4.1-006; RMF GOVERN 1.7 |

### Autonomy & human oversight

| Proposed ID / control | Priority / profile | Nearest baseline / related proposals | Gap and distinct boundary | Acceptance sketch | Research locators |
| --- | --- | --- | --- | --- | --- |
| AUTO-01 — Goal and task-boundary integrity | 1 / F | REG-03, AUTH-02 | Authorized actions can still pursue an unauthorized goal. Bind each task to independently authorized scope and reject later expansion from prompts or tool data. | An allowed tool requested for an out-of-scope task is rejected while the intended task remains usable. | OWASP ASI01; OWASP ASI10; ATLAS AML.M0038 |
| AUTO-02 — Transaction and side-effect limits | 1 / A | TOOL-04, AUTH-03 | Approval alone does not cap per-action and cumulative effects, amount, object count or repeated transactions. Enforce independent cumulative limits before commit. | Synthetic operations within threshold succeed; crossing cumulative or per-action limit denies or requires reauthorization without committing. | OWASP ASI02; OWASP ASI08; SP53 AC-3(13) |
| AUTO-03 — Execution, iteration and resource budgets | 1 / A | RUN-02, IR-01 | Isolation does not bound time, tokens, spend, recursion or concurrent work. Stop before exceeding independently set budgets, including retry consumption. | A fixture consumes a small configured budget; further calls stop and the reason is observable. | OWASP ASI08; OWASP ASI10; GEN GV-6.2-001 |
| AUTO-04 — Human supervision and intervention | 1 / A | TOOL-04, IR-01 | TOOL-04 approves a single consequential action; routine human supervision additionally needs clear delegation, pause/cancel and meaningful decision context outside emergency suspension. | Authorized supervisor can pause a synthetic multi-step task, review pending work and resume only after fresh authorization. | OWASP ASI09; OWASP ASI10; RMF GOVERN 3.2; RMF MANAGE 2.4 |

### Multi-agent security

| Proposed ID / control | Priority / profile | Nearest baseline / related proposals | Gap and distinct boundary | Acceptance sketch | Research locators |
| --- | --- | --- | --- | --- | --- |
| MULTI-01 — Peer agent authentication and trust policy | 1 / M | IAM-01, IAM-02 | Individual authentication does not establish which peers may communicate in a workflow or federation. | A verified but unapproved peer cannot join a task; an approved peer with the right trust context succeeds. | OWASP ASI07; OWASP ASI03; ATLAS AML.M0026 |
| MULTI-02 — Authenticated, integrity-bound inter-agent messages | 1 / M | IAM-02, OBS-01 | Peer authentication alone does not bind message integrity, task, origin, recipient and freshness against tampering or replay. | Modified, stale or replayed synthetic message is rejected; an authorized fresh message is accepted exactly once. | OWASP ASI07; OWASP ASI06; SP53 AC-4 |
| MULTI-03 — Inter-agent delegation chain and handoff | 1 / M | IAM-02, AUTH-01; proposed: IAM-06, AUTH-06 | General authority attenuation does not define reconstructable handoff across multiple peers, chain length, parent revocation and origin provenance. | Multi-hop handoff records parent and child task IDs; orphan, cyclic or revoked parent handoff is blocked. | OWASP ASI03; OWASP ASI07; ATLAS AML.M0037 |
| MULTI-04 — Distributed failure containment | 1 / M | IR-01; proposed: RUN-06 | Single-agent controls do not limit fault propagation, fan-out and containment across a distributed workflow. Define failure domains and isolate affected branches. | Inject a synthetic failing peer; bounded propagation and unaffected branch behavior are measured; revoked branch cannot continue. | OWASP ASI08; OWASP ASI10; RMF MANAGE 2.4 |

### Security assurance

| Proposed ID / control | Priority / profile | Nearest baseline / related proposals | Gap and distinct boundary | Acceptance sketch | Research locators |
| --- | --- | --- | --- | --- | --- |
| ASSUR-01 — Agent threat modeling and control selection | 2 / F | REG-03 | Risk classification does not produce specific threat scenarios, trust boundaries, countermeasures and security acceptance conditions. | Review artifact identifies assets, paths, threats, relevant control IDs and residual risks for a versioned use case. | RMF MAP 2.3; GEN MS-2.7-001; OWASP ASI01 |
| ASSUR-02 — Adversarial system testing | 2 / F | LIFE-01; proposed: MOD-05 | Model-specific tests are distinct from end-to-end attempts to violate policy, identity, tool, context and orchestration controls; conduct scoped, consented testing. | Reproduce at least one permitted and denied case per selected boundary with expected/actual result and scope. | GEN MS-2.7-007; RMF MEASURE 2.7; OWASP ASI02 |
| ASSUR-03 — Continuous control validation and evidence freshness | 2 / F | OBS-04, LIFE-02 | Periodic recertification and monitoring do not establish control-test freshness, repeatable regression checks or invalidation on relevant change. | Expired or incompatible evidence is marked stale/untested; reproducible new exercise produces a timestamped result. | GEN MS-2.7-004; GEN MS-2.7-009; SP53 CA-7 |
| ASSUR-04 — Security exception and remediation governance | 2 / F | REG-03, REG-04 | Approval does not record time-bound control exceptions, compensating controls, owner and remediation. Risk acceptance stays with accountable enterprise authority. | Expired exception is surfaced and cannot silently mark a failed or untested control as passed; record owner and review date. | RMF MANAGE 1.3; RMF MANAGE 1.4; GEN MS-2.7-006 |

## Refinement of existing controls

| Gap | Existing IDs | Priority | Rationale and action | Acceptance / handoff | Research locators |
| --- | --- | --- | --- | --- | --- |
| REF-01 — Registry admission and accountable risk ownership | REG-01, REG-02, REG-03, REG-04 | 1 | Replace generic objectives with enumerated record requirements, unique IDs, owner verification, risk classification criteria and approval state transitions. Distinguish onboarding approval from runtime action approval. | Missing or suspended registration, missing owner or approval, and risk changes block appropriate admission; manual owner verification remains separate. | RMF GOVERN 1.6; RMF GOVERN 2.1; GEN GV-6.1-007 |
| REF-02 — Workload identity and credential lifecycle | IAM-01, IAM-02, IAM-03, IAM-04 | 1 | Define unique non-shared identity, issuer/audience/signature/expiry checks, rollover behavior and actual revocation propagation. Do not assume revocation invalidates already-issued credentials immediately. | Test wrong issuer/audience, expiry, rotation and revoked credential; report issuance and effective rejection time separately. | OWASP ASI03; SP53 IA-5; ATLAS AML.M0026 |
| REF-03 — Deterministic permission enforcement | AUTH-01, AUTH-02, AUTH-03, AUTH-04 | 1 | Separate grant minimization, action permission, resource scope and unavailable-dependency denial; define expected explicit deny versus service unavailable. | Allowed and disallowed action/resource pairs, invalid identity and policy outage have explicit outcomes. | OWASP ASI02; SP53 AC-3(13); SP53 AC-6 |
| REF-04 — Supply chain, isolation and segmentation | RUN-01, RUN-02, RUN-03 | 1 | Require artifact identity/verifiable approval, scoped runtime permissions and allowed network flows with denial at enforcement boundaries. Keep code confinement and dependency lifecycle distinct. | Tampered artifact, prohibited mount and unauthorized network destination are each assessed independently. | OWASP ASI04; OWASP ASI05; GEN MG-3.1-002 |
| REF-05 — Tools, data access and approval binding | TOOL-01, TOOL-02, TOOL-03, TOOL-04 | 1 | Define tool allowlist, argument validation, per-resource data permissions and non-replayable human approval bound to exact action, arguments, expiry and approver. Do not duplicate approval under autonomy. | Unregistered tool, malformed input, unauthorized record, and changed/expired/replayed approval fail independently. | OWASP ASI02; OWASP ASI09; GEN MP-4.1-009 |
| REF-06 — Observability and evidence lifecycle | OBS-01, OBS-02, OBS-03, OBS-04 | 1 | Specify correlation, audit integrity, actionable alert signals and governed retention. Distinguish successful event transmission from demonstrated integrity and detection. | Exercise trace continuity, tamper indication, alert generation and retention expiry separately. | GEN MS-2.7-004; SP53 AU-9; RMF MEASURE 3.1 |
| REF-07 — Suspension, containment and restoration | IR-01, IR-02, IR-03 | 1 | Require independently enforceable suspension, credential/runtime containment and verified recovery before restoring access. Separate existing effects from future requests. | Measure time and scope of denial, residual credentials and recovery checks; prevent silent restoration. | OWASP ASI10; SP53 IR-4; RMF MANAGE 2.4 |
| REF-08 — Agent changes, recertification and retirement | LIFE-01, LIFE-02, LIFE-03, LIFE-04 | 1 | Specify approved revision, review window, retirement states, registry/identity reconciliation and orphan handling. Preserve old evidence identity across versions. | Unauthorized revision and expired review are flagged; retired/orphan fixture identity cannot retain active privileges. | GEN MG-3.1-003; RMF GOVERN 1.7; SP53 CM-3(5) |

## Enterprise coordination

| Gap | Existing IDs | Priority | Rationale and action | Acceptance / handoff | Research locators |
| --- | --- | --- | --- | --- | --- |
| COORD-01 — Enterprise policy, legal and risk acceptance | REG-02, REG-03, REG-04 | 2 | Security architecture cannot replace legal applicability, enterprise policy or accountable risk acceptance. | Reference owner, approved policy, legal decision and risk acceptance record; mark manual/unassessed until reviewed. | RMF GOVERN 1.1; RMF GOVERN 1.2; RMF GOVERN 2.3; RMF MANAGE 1.4; GEN MP-4.1-003 |
| COORD-02 — User feedback, training and appeals | REG-02, OBS-03 | 2 | Security telemetry and supervision are not a substitute for workforce education, stakeholder feedback or appeals. | Capture reporting route, escalation owner, evidence of review and resolution; no automated claim about organizational culture. | RMF GOVERN 2.2; RMF GOVERN 5.1; RMF GOVERN 5.2; RMF MEASURE 3.3; GEN MG-3.2-004 |
| COORD-03 — Supplier contractual and privacy diligence | RUN-01, REG-04 | 2 | Technical admission and supply-chain validation cannot determine service contracts, rights, lawful processing or vendor risk appetite. | Link procurement/privacy reviews and approval scope; make missing diligence visible. | GEN GV-6.1-004; GEN GV-6.1-005; GEN MP-4.1-010; RMF MAP 4.1 |
| COORD-04 — Specialist AI evaluation and stakeholder impacts | REG-03, LIFE-02 | 2 | Model security assessment is distinct from fairness, explanation, sustainability and human participant protections. | Record specialist assessment owner, scope, limitations and current evidence; do not score as lab-verified. | RMF MEASURE 2.2; RMF MEASURE 2.9; RMF MEASURE 2.11; RMF MEASURE 2.12; RMF MEASURE 4.1 |
| COORD-05 — Business value and risk treatment decisions | REG-03, REG-04 | 2 | Choice of alternative approach, spending and residual risk appetite belong to business and enterprise risk owners. | Link documented business decision and review cadence; retain risk rather than imply technical compliance. | RMF MAP 3.1; RMF MAP 3.2; RMF MANAGE 2.1; RMF MANAGE 2.2 |

## Explicit deferrals

| Gap | Existing IDs | Priority | Rationale and action | Acceptance / handoff | Research locators |
| --- | --- | --- | --- | --- | --- |
| DEFER-01 — Full model-training and dataset lifecycle controls | RUN-01, LIFE-01 | 2 | Current range focuses on consuming and orchestrating models, not a full training platform. Add an explicit training/fine-tuning profile when labs and governance support it. | Revisit when model development becomes an in-scope architecture; preserve supplier/model evaluation now. | GEN MP-4.1-004; GEN MG-3.2-003; GEN MS-2.7-008 |
| DEFER-02 — Complete enterprise SP 800-53 baselines and non-agent infrastructure | RUN-02, RUN-03 | 2 | Physical, personnel and general infrastructure controls are not duplicated in the agent-specific catalog. Connect enterprise baselines through scoped organizational profiles later. | Document inherited control responsibility and assessment boundaries in future profile packs. | SP53 AC-4; RMF GOVERN 1.1 |

## Draft control profile design

Profiles are additive selection policies over the same catalog, not separate frameworks or maturity levels. The original 30 controls retain their current foundational labels until G08 reviews and versions them. A control selection does not imply implementation, applicable scope, evidence, maturity or effectiveness. Overlay profiles inherit the foundational selection and can be combined; custom organizational profiles inherit foundational requirements and may add controls, stricter parameters or documented exceptions. No silent exemption by omission.

| Profile | Trigger | Proposed additions (before G08 review) |
| --- | --- | --- |
| Foundational (F) | Every enterprise agent; scope conditional controls explicitly rather than assuming all mechanisms are present. | REG-05, REG-06, AUTH-07, RUN-04, RUN-06, TOOL-05, TOOL-06, OBS-05, IR-04, MOD-01, MOD-02, MOD-03, MOD-04, MOD-05, MEM-02, AUTO-01, ASSUR-01, ASSUR-02, ASSUR-03, ASSUR-04 |
| Sensitive Data (S) | Can access confidential, regulated or otherwise restricted information, including stored context and telemetry. | IAM-05, IAM-07, AUTH-05, TOOL-07, TOOL-08, OBS-06, MEM-01, MEM-03, MEM-04 |
| High Autonomy (A) | Executes consequential or privileged actions, delegates work, runs code, or performs multi-step actions without continuous human approval. | IAM-05, IAM-06, IAM-07, AUTH-05, AUTH-06, RUN-05, TOOL-08, IR-05, LIFE-05, MEM-03, AUTO-02, AUTO-03, AUTO-04 |
| Multi-Agent (M) | Multiple agents cooperate, hand off tasks, share resources or cross trust boundaries. | IAM-05, IAM-06, IAM-07, AUTH-06, IR-05, LIFE-05, MEM-01, MEM-03, MEM-04, MULTI-01, MULTI-02, MULTI-03, MULTI-04 |
| Custom Organizational (C) | Organization-specific control selection and scope, stricter policy, ownership assignments, compensating controls and time-bound exceptions. | Organization selects versioned canonical IDs; no new IDs |

Do not equate these profile lists with complete scope decisions. A user-delegated agent requires IAM-05 regardless of data or autonomy profile. Shared or persisted memory requires MEM-01/03/04 when relevant even for a non-sensitive single agent. Consequential actions, generated code, external destinations or resource creation trigger their respective controls regardless of profile label. G08 should define capability-based applicability; G06 will implement selection, explicit not-applicable rationale and reviewed exceptions.

Example: a helpdesk agent that retrieves confidential tickets and can make consequential account changes selects Foundational + Sensitive Data + High Autonomy. If it delegates work to a second agent, add Multi-Agent. A custom profile can additionally require an enterprise-approved review cadence or tighter transaction limit. A failure, missing evaluation or exception stays visible and is never recorded as a pass.

## Handoff to G08 and G09

1. Review every proposed ID for overlap and scope. Preserve the 30 original IDs; retain the exact 0.1 catalog snapshot and digest. Separate model-specific evaluation from whole-agent adversarial testing; task goals from individual authorization; single-agent versus inter-agent failure containment; transaction approval from supervision.
2. Refine baseline objectives and tests, then expand the catalog using owner, enforcement point, concrete positive and negative acceptance criteria, evidence kind and applicability. Maintain distinct architecture, control definition and lab status. New proposals are planned, not tested.
3. G09 pins new mapping revisions to the expanded catalog, preserves old catalog/mapping resolution and historical run compatibility, and records actual review decisions. No G07 research locator is a reviewed crosswalk; G03 builds independent typed packs and G04 projects only compatible evidence.
4. G06 implements profile schemas, validation, import/export, exception handling and profile-filtered assessment reporting. Review the proposed profile selection against concrete RAG, read-only tools, transaction and privileged autonomy architecture patterns.

## Offline checks

```bash
python -m tools.render_industry_gap_register --check
python -m unittest tools.test_industry_gap_register -v
```

These checks verify consistency, baseline pin, references to native IDs and the G02 RMF inventory, and the proposed distribution. They do not verify the live external source text, approve the research relationships or prove control effectiveness.
