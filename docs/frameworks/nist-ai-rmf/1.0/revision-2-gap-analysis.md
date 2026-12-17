# NIST AI RMF 1.0 · revision 2 diagnostic (G09)

Generated from the [draft mapping](revision-2.json) and [review register](revision-2-review.json).
Source: [NIST AI 100-1, January 2023, Core Tables 1–4](https://doi.org/10.6028/NIST.AI.100-1).
This is an author's technical reassessment of proposed control relationships, not an authorized human review or compliance assessment. No pack is active in the dashboard.

## Revision summary

| Metric | Historical revision 1 | Current draft revision 2 |
| --- | ---: | ---: |
| Native catalog controls | 30 | 71 |
| Core outcomes | 72 | 72 |
| Outcomes with proposed relationships | 28 | 43 |
| Outcomes without proposed relationships | 44 | 29 |
| Proposed relationships | 53 | 141 |
| Direct support proposals | 4 | 4 |
| Partial support proposals | 49 | 137 |
| Accepted relationships | 0 | 0 |
| Human-rejected relationships | 0 | 0 |

Author dispositions: **50 reassessed/retained, 91 added, 3 proposed withdrawals**. All 144 pair decisions remain pending human review. Withdrawals are proposed omissions from the new draft, not human rejections. All 72 outcomes retain residual gaps.

## Exact identities

| Revision | Catalog version | Catalog SHA-256 (normalized) | Mapping SHA-256 (normalized) |
| --- | --- | --- | --- |
| 1 | 0.1 | `141e8e4ba5992aebe8ae6f43eb3f2934d15493560a3f27fc8b8ab2960f7f2899` | `320ab9f1a7cee140d3489a9f898afa668e98f14812df5b954b022a597199206a` |
| 2 | 0.2 | `5ea3714b1d6a62c130abd5b23d4b72859d6f94c9e627a38efe8b663ce6d105a6` | `43e586400f729bff68835a80d2e0fbc8af2df4852c64cfa46dc946d978dc94b1` |

## Core function comparison

| Function | Outcomes | Previously linked | Currently linked (draft) | Currently unlinked | Proposed links |
| --- | ---: | ---: | ---: | ---: | ---: |
| GOVERN | 19 | 10 | 11 | 8 | 21 |
| MAP | 18 | 4 | 11 | 7 | 25 |
| MEASURE | 22 | 7 | 10 | 12 | 65 |
| MANAGE | 13 | 7 | 11 | 2 | 30 |

These are counts of proposed semantic relationships, not compliance percentages. MEASURE 2.7 includes many scoped test intents; no evaluation was executed by this mapping.

## Proposed withdrawals

| Outcome | Control | Author rationale |
| --- | --- | --- |
| GOVERN 6.1 | RUN-01 | Artifact admission provenance is not supplier governance; REG-06 is a better scoped contributor. |
| MAP 3.3 | AUTH-03 | Object/tenant authorization is not documentation of intended application scope; REG-05 and AUTO-01 address distinct scope concepts. |
| MANAGE 3.1 | RUN-01 | Artifact admission is point-in-time and not ongoing third-party risk monitoring; MOD-03 and ASSUR-03 provide narrower lifecycle contributions. |

## Residual gaps for every outcome

Ownership is a suggested coordination interface, not a claim of assigned responsibility. Direct and partial relationships remain draft; no gap is considered closed. A blank relationship set is not N/A.

| Source outcome | Draft native relationships | Remaining gap | Suggested ownership |
| --- | --- | --- | --- |
| [GOVERN 1.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=27) · AI legal obligations | — | Identify applicable laws, regulatory duties and resulting AI policies; no native legal control. | Legal and compliance |
| [GOVERN 1.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=27) · Trustworthiness in internal policy | — | Define organizational trustworthy-AI requirements and integrate them into policy, beyond technical security. | AI governance |
| [GOVERN 1.3](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=27) · Risk-tiered oversight | REG-03 | Approve risk appetite and set the intensity of AI risk activities by risk tier. | Enterprise risk |
| [GOVERN 1.4](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=27) · Transparent risk procedures | REG-04, ASSUR-04 | Document transparent program-wide policy, risk priorities and decision communication. | AI governance |
| [GOVERN 1.5](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=28) · Recurring risk review and ownership | LIFE-02, ASSUR-03 | Define program-level review roles, frequency and assessment of the risk process itself. | AI governance |
| [GOVERN 1.6](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=28) · AI asset inventory and resourcing | REG-01 (direct), LIFE-04, MOD-01 | Reconcile complete AI inventory, prioritization and risk-based resourcing outside registered agents. | AI asset governance |
| [GOVERN 1.7](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=28) · Safe system phase-out | LIFE-03 (direct), LIFE-05, MEM-04 | Plan safe phaseout, downstream transition and retained obligations across affected systems. | Service ownership |
| [GOVERN 2.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=28) · Risk role clarity and communication | REG-02, AUTO-04 | Assign and communicate the full risk responsibility and escalation model. | AI governance |
| [GOVERN 2.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=28) · Risk-management training | — | Provide role-based AI risk training and verify staff proficiency. | People and training |
| [GOVERN 2.3](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=28) · Executive risk accountability | — | Establish executive accountability for AI risk decisions and escalation. | Executive governance |
| [GOVERN 3.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=28) · Inclusive risk decisions | — | Involve diverse disciplines, populations and perspectives in risk decisions. | AI governance |
| [GOVERN 3.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=28) · Responsibilities for human oversight | TOOL-04, AUTO-04 | Define all human-AI roles and assess whether oversight is effective, accessible and staffed. | AI governance and operations |
| [GOVERN 4.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=28) · Safety-oriented organizational culture | — | Establish risk-aware culture and evaluate actual organizational behavior. | Executive governance |
| [GOVERN 4.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=29) · Document and communicate potential harms | REG-03, ASSUR-01 | Document wider AI impacts and communicate risks to relevant actors. | Enterprise risk |
| [GOVERN 4.3](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=29) · Support evaluation and incident learning | OBS-03, ASSUR-02 | Coordinate testing, incident identification and information sharing across the AI program. | Security operations and governance |
| [GOVERN 5.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=29) · Gather external impact perspectives | — | Establish channels to collect external actor and affected-group feedback. | Stakeholder engagement |
| [GOVERN 5.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=29) · Incorporate resolved feedback | — | Demonstrate feedback incorporation in AI design and implementation decisions. | Stakeholder engagement |
| [GOVERN 6.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=29) · Supplier and third-party risk governance | REG-06 | Establish procurement and supplier risk policy, contracts, data and intellectual-property rights. | Third-party risk and legal |
| [GOVERN 6.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=29) · High-risk supplier contingency planning | RUN-06 | Plan and exercise business contingencies for high-risk supplier software and data failures. | Third-party risk and continuity |
| [MAP 1.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=31) · Purpose, users and operating context | REG-05 | Document societal context, applicable laws and norms, intended users and impacts, not just security boundaries. | Product and AI risk |
| [MAP 1.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=31) · Cross-disciplinary context assessment | — | Include context-specific interdisciplinary expertise and diverse perspectives during risk mapping. | AI governance |
| [MAP 1.3](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=31) · Organizational AI goals | — | Connect AI use to organizational mission and strategic AI goals. | Business ownership |
| [MAP 1.4](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=31) · Business-use justification | — | Define business value, use context and value assumptions. | Business ownership |
| [MAP 1.5](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=31) · Documented risk tolerance | REG-03 | Determine and document authorized risk tolerance for this system. | Enterprise risk |
| [MAP 1.6](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=31) · Stakeholder-derived system requirements | ASSUR-01 | Elicit and document requirements from relevant actors and socio-technical context. | Product and stakeholder engagement |
| [MAP 2.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=31) · Defined tasks and AI methods | REG-05 | Document full task, AI method and implementation choices beyond the security envelope. | AI engineering |
| [MAP 2.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=31) · Knowledge boundaries and output oversight | AUTO-04, MOD-03 | Document model knowledge limits, appropriate output use and oversight expectations. | Model risk and human factors |
| [MAP 2.3](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=32) · Evaluation design and data suitability | MOD-05, ASSUR-02 | Assess evaluation design, scientific validity, data suitability and representativeness. | Model risk and evaluation |
| [MAP 3.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=32) · Expected benefits | — | Identify anticipated benefits against intended use and impacted parties. | Business ownership |
| [MAP 3.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=32) · Costs of unreliable outcomes | — | Evaluate expected costs, negative impacts and errors within the intended context. | Enterprise risk and business |
| [MAP 3.3](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=32) · Intended application boundaries | REG-05, AUTO-01 | Validate intended functional scope and appropriateness for real-world use. | Product ownership |
| [MAP 3.4](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=32) · Operator competence and proficiency | — | Define operator knowledge requirements and verify proficiency. | People and operations |
| [MAP 3.5](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=32) · Defined and evaluated human supervision | TOOL-04, AUTO-04 | Assess, document and verify the design of oversight procedures in realistic conditions. | Human factors and operations |
| [MAP 4.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=32) · Component and third-party legal risk assessment | REG-06, RUN-04, ASSUR-01 | Assess all relevant component risks including legal and intellectual-property obligations. | Third-party risk and legal |
| [MAP 4.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=32) · Documented component safeguards | RUN-01, RUN-02, RUN-03, TOOL-01, TOOL-05, TOOL-06, MOD-01, MOD-02, MEM-02 | Document and verify internal controls across every identified risk and component. | Architecture and risk |
| [MAP 5.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=32) · Impact likelihood and magnitude | ASSUR-01 | Evaluate likelihood and magnitude of impacts using deployment context and stakeholder inputs. | Impact assessment |
| [MAP 5.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=33) · Ongoing impact feedback and engagement | — | Engage relevant actors regularly to identify impacts and incorporate feedback. | Stakeholder engagement |
| [MEASURE 1.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=34) · Risk measurement selection and known gaps | ASSUR-01, MOD-05 | Choose and document metrics for all prioritized risks and explicitly identify risks that cannot be measured. | Model risk and evaluation |
| [MEASURE 1.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=34) · Reassess metrics and safeguards | LIFE-02, ASSUR-03 | Assess appropriateness of metrics and effectiveness of all risk controls; freshness is not metric validity. | Risk and assurance |
| [MEASURE 1.3](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=34) · Independent assessment input | — | Include independent assessors, relevant experts and community input as appropriate. | Independent assurance |
| [MEASURE 2.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=34) · Document evaluation instruments | ASSUR-02, MOD-05 | Document full evaluation test sets, measures and tools, not only synthetic security tests. | Model risk and evaluation |
| [MEASURE 2.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=34) · Protect and represent human participants | — | Meet requirements for evaluations involving human participants. | Research ethics and privacy |
| [MEASURE 2.3](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=34) · Deployment-representative evaluation | ASSUR-02 | Validate performance and assurance under representative deployment conditions; lab results alone do not qualify. | Model risk and evaluation |
| [MEASURE 2.4](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=34) · Monitor deployed system behavior | OBS-01 (direct), OBS-03, OBS-05 | Monitor deployed AI performance and risk behavior across the whole system, with thresholds and coverage verified. | Operations and model risk |
| [MEASURE 2.5](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=34) · Reliability and generalization boundaries | — | Assess validity, reliability and generalizability limits for intended use. | Model risk and evaluation |
| [MEASURE 2.6](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=35) · Safety validation and safe degradation | AUTH-04, RUN-06, AUTO-02, AUTO-03, MULTI-04 | Identify and measure safety hazards and assess safe degradation and failure across real-world contexts. | Safety and domain experts |
| [MEASURE 2.7](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=35) · Evaluate security and resilience | IAM-01, IAM-02, IAM-03, IAM-04, IAM-05, IAM-06, IAM-07, AUTH-01, AUTH-02, AUTH-03, AUTH-04, AUTH-05, AUTH-06, AUTH-07, RUN-01, RUN-02, RUN-03, RUN-04, RUN-05, RUN-06, TOOL-02, TOOL-05, TOOL-06, OBS-02, IR-02, MOD-02, MOD-04, MOD-05, MEM-01, MEM-02, MEM-03, AUTO-01, AUTO-02, AUTO-03, MULTI-01, MULTI-02, MULTI-03, MULTI-04, ASSUR-02 | Measure security and resilience risks identified in MAP with actual scoped evidence and production-relevant conditions; draft test intent is not a result. | Security assurance |
| [MEASURE 2.8](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=35) · Transparency and accountability risk | OBS-02, OBS-01 | Examine and document broader transparency and accountability risks including model and stakeholder transparency. | AI governance and model risk |
| [MEASURE 2.9](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=35) · Model interpretation and validation | — | Validate explanation, output interpretation and suitability within context. | Model risk and human factors |
| [MEASURE 2.10](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=35) · Privacy risk evaluation | TOOL-03, TOOL-07, TOOL-08, MEM-01, MEM-04, OBS-06 | Assess and document privacy risks and lawful processing across all data flows and parties. | Privacy |
| [MEASURE 2.11](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=35) · Fairness assessment | — | Evaluate fairness and bias in context with appropriate measures and affected groups. | Fairness and model risk |
| [MEASURE 2.12](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=35) · Environmental footprint assessment | — | Assess environmental impacts of development, operation and supporting infrastructure. | Sustainability |
| [MEASURE 2.13](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=35) · Validate evaluation methodology | — | Evaluate the effectiveness of evaluation metrics and methods themselves. | Independent assurance |
| [MEASURE 3.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=35) · Track evolving operational risks | OBS-03, OBS-05, ASSUR-03 | Track evolving risks across the lifecycle including nonsecurity risks and documented treatment status. | Enterprise risk and operations |
| [MEASURE 3.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=35) · Track hard-to-quantify risks | — | Develop approaches to tracking risks that are difficult to measure or for which metrics are not available. | Enterprise risk and evaluation |
| [MEASURE 3.3](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=36) · Problem reporting and appeals | — | Establish feedback and appeal processes and integrate resulting risk metrics. | Stakeholder engagement |
| [MEASURE 4.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=36) · Contextual measurement with user input | — | Use relevant stakeholder input in measurement design and review. | Risk and stakeholder engagement |
| [MEASURE 4.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=36) · Stakeholder-informed performance validation | — | Interpret measurement results in context with relevant external expertise. | Model risk and domain experts |
| [MEASURE 4.3](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=36) · Track changes in measured performance | — | Use field data and stakeholder consultation to evaluate improvement and change measures. | Operations and stakeholder engagement |
| [MANAGE 1.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=37) · Decide whether deployment should proceed | REG-04 | Determine fitness for intended purpose and authorize go/no-go using complete risk and benefit assessment. | Business and risk ownership |
| [MANAGE 1.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=37) · Prioritize risk treatment | REG-03, ASSUR-04 | Prioritize treatment using impact, likelihood and available resources across the full risk register. | Enterprise risk |
| [MANAGE 1.3](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=37) · Plan responses to priority risks | ASSUR-01, ASSUR-04 | Approve and resource documented responses to every high-priority risk, beyond security exceptions. | Risk ownership |
| [MANAGE 1.4](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=37) · Record downstream residual risks | ASSUR-04 | Document residual negative impacts and communicate them to downstream acquirers and users. | Business, legal and risk |
| [MANAGE 2.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=37) · Consider alternatives and risk resources | — | Evaluate non-AI alternatives and available resources for managing risks. | Business and architecture |
| [MANAGE 2.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=37) · Sustain deployed-system value | — | Maintain mechanisms to sustain realized value of deployed AI over time. | Business ownership |
| [MANAGE 2.3](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=37) · Response to newly discovered risks | IR-01, IR-03, IR-05 | Plan discovery, treatment and recovery of previously unidentified risks across the AI lifecycle. | Incident management and risk |
| [MANAGE 2.4](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=37) · Remove unsuitable AI systems from service | IR-01 (direct), IAM-04, LIFE-03, AUTO-04, IR-02 | Define accountable suspension decisions and demonstrate effective stoppage across all relevant paths. | Operations and decision authority |
| [MANAGE 3.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=37) · Ongoing third-party risk management | MOD-03, ASSUR-03 | Monitor supplier and third-party risks continuously, including contractual and data risks. | Third-party risk |
| [MANAGE 3.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=37) · Monitor reused pretrained models | MOD-03, MOD-05 | Monitor all relevant pretrained-model risks during regular maintenance, beyond security tests and version controls. | Model risk and operations |
| [MANAGE 4.1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=38) · Operational monitoring and intervention plans | OBS-01, IR-01, IR-02, LIFE-01, LIFE-02, AUTO-04, IR-03 | Establish complete post-deployment plans including user input, appeal, override, retirement, incident response and change. | Operations and product |
| [MANAGE 4.2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=38) · Measurable improvement with stakeholder input | ASSUR-03 | Implement measurable improvement based on risk management and relevant stakeholder engagement. | AI governance and risk |
| [MANAGE 4.3](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=38) · Incident communication and documented recovery | OBS-04, IR-03, IR-04, IR-05 | Communicate incidents and errors to appropriate affected actors and maintain tracking, response and recovery documentation. | Incident management, legal and communications |

## Review procedure

1. Verify the exact source outcome, catalog objective and acceptance criteria, the proposed rationale and limitation, and the actual operating context. The mapping includes prospective evaluation criteria, not test results.
2. For each pair record an accountable human reviewer, date, decision and substantive notes. Review all proposed withdrawals as well as additions and retentions. Keep unresolved records pending; do not infer acceptance from publication.
3. Publish decisions in a subsequent immutable mapping revision, retaining both prior packs and the migration register. The G01 contract supports explicit reviewed/rejected links with reviewer provenance; retain rejected or withdrawn decisions in its companion decision record. Re-pin the catalog and mapping digests.
4. Review residual gaps with suggested organizational owners. Assign owners and establish scope/work plans separately from technical relationships. Do not mark unlinked outcomes inapplicable without explicit risk review.
5. G04 may build the evidence projection mechanism, but only compatible reviewed relationships may contribute to accepted alignment. A link never proves that its entire outcome is satisfied; compatibility, scoped evidence, freshness and applicable limitations remain required.

### Verification

```bash
python -m tools.validate_framework_mapping --historical docs/frameworks/nist-ai-rmf/1.0/revision-1.json
python -m tools.validate_framework_mapping docs/frameworks/nist-ai-rmf/1.0/revision-2.json
python -m tools.validate_nist_ai_rmf_revision
python -m unittest tools.test_nist_ai_rmf_revision -v
```

Historical catalog 0.1, mapping revision 1, manifests and run evidence are unchanged. No framework scorecard or profile activation occurs in G09.
