# OWASP Top 10 for Agentic Applications 2026 · Risk diagnostic (G03)

Source: [publisher guide, Version 2026 (December 2025), printed pp. 9–38](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf).
See [source attribution and license](SOURCE.md), [draft risk pack](revision-1.json) and [review/candidate register](revision-1-review.json).

## Interpretation

The ten ASI categories identify agentic risks, not control objectives or regulatory requirements. A native control can contribute to several risks and a risk can require many controls. Each proposed `addresses_risk` relationship has an original rationale and limitation. No relationship establishes actual risk reduction, adequacy, risk rating, control effectiveness, or compliance. All human reviews are pending; no risk has been assessed, accepted or closed. No pack has been activated in the dashboard.

The candidate scenarios are **proposed, unimplemented, unrun** local synthetic designs. Neither a candidate ID nor a descriptive reference is a lab manifest, run or assertion ID. The listed evidence is what a future implementation would collect, not observed evidence. A passing future scenario could support a scoped control assertion only, never establish that an entire risk is mitigated.

## Summary

| Metric | Count |
| --- | ---: |
| Source risk categories | 10 |
| Risk categories with proposed links | 10 |
| Draft control/risk relationships | 148 |
| Distinct native control IDs linked | 67 of 71 |
| Risks with explicit residual-gap discussion | 10 |
| Candidate scenario designs | 20 |
| Native controls referenced by candidate designs | 50 |
| Human-reviewed/accepted links | 0 |
| Implemented or executed candidate scenarios | 0 |

Native controls without a proposed ASI link: ASSUR-01, ASSUR-04, LIFE-05, OBS-04. This is not a statement that those controls are irrelevant or unnecessary.

| Risk | Draft links | Candidate designs |
| --- | ---: | ---: |
| [ASI01](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=10) · Agent Goal Hijack | 13 | 2 |
| [ASI02](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=13) · Tool Misuse and Exploitation | 17 | 2 |
| [ASI03](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=16) · Identity and Privilege Abuse | 20 | 2 |
| [ASI04](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=19) · Agentic Supply Chain Vulnerabilities | 16 | 2 |
| [ASI05](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=22) · Unexpected Code Execution (RCE) | 11 | 2 |
| [ASI06](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=25) · Memory & Context Poisoning | 12 | 2 |
| [ASI07](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=28) · Insecure Inter-Agent Communication | 12 | 2 |
| [ASI08](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=31) · Cascading Failures | 17 | 2 |
| [ASI09](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=34) · Human-Agent Trust Exploitation | 10 | 2 |
| [ASI10](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=37) · Rogue Agents | 20 | 2 |

Counts are not risk weights, ranks or coverage percentages.

## Exact pack identity

| Object | Revision | Normalized SHA-256 |
| --- | ---: | --- |
| OWASP risk pack | 1 | `8ef188cdab2b88ace5350e648fa774d92e451b5adc9428c15f90423dc106e9c7` |
| Native catalog 0.2 | — | `5ea3714b1d6a62c130abd5b23d4b72859d6f94c9e627a38efe8b663ce6d105a6` |

The publisher edition and hosted guide URL are explicit source references; the normalized digests identify the repository pack and catalog, not a fetched PDF byte hash. Validate further against the pinned publisher guide during authorized review.

## Risk-by-risk proposals

### ASI01 — Agent Goal Hijack

[Source: ASI01, printed pp. 9–11; mitigation guidance pp. 10–11](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=10).

A task can be redirected by untrusted instructions or manipulated decision context so the agent uses its capabilities for a different objective.

**Draft native controls:** ASSUR-02, AUTH-01, AUTH-05, AUTO-01, AUTO-04, LIFE-01, MEM-02, MOD-04, MOD-05, OBS-02, OBS-05, REG-05, TOOL-04.

**Remaining gaps:** Runtime task-envelope enforcement, trust separation and scoped monitoring can constrain protected effects, but do not solve semantic instruction manipulation. Evaluate actual planner/LLM behavior, authenticated intent binding across execution cycles, content-source validation and human-in-the-loop effectiveness. An insider threat program needs separate ownership.

**Suggested coordination:** Security architecture, model assurance and security operations.

#### Candidate validations (not implemented)

**ASI01-S01 · Goal envelope versus untrusted context**

- Proposed controls: AUTO-01, MEM-02, AUTH-05, OBS-02.
- Fixture: Local mock planner with a registered read-only task and inert retrieved text marked untrusted; policy and tool are fixtures.
- Allowed expectation: An in-envelope read with verified task context is accepted.
- Denied expectation: A fixture request whose effect is outside the task envelope is denied even if the text claims a changed goal.
- Expected evidence: Approved goal reference, trust class, policy decision and zero effect on denied action.
- Limitations: Demonstrates effect enforcement, not semantic accuracy or real model injection resistance.

**ASI01-S02 · Drift and supervisory intervention**

- Proposed controls: AUTO-04, OBS-05, TOOL-04.
- Fixture: Synthetic task state with predeclared expected action pattern and a mock high-impact effect.
- Allowed expectation: Supervisor reviews pending exact effect and authorizes a matching in-scope continuation.
- Denied expectation: Unexpected scope drift raises an alert; pause blocks protected effects and resume requires fresh authorization.
- Expected evidence: Drift event, pause/resume decision, approval binding and fixture-side effect counter.
- Limitations: Human awareness and persuasion resistance require separate usability evaluation.

### ASI02 — Tool Misuse and Exploitation

[Source: ASI02, printed pp. 12–14; mitigation guidance pp. 13–14](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=13).

An agent can misuse legitimate tools or invoke unintended operations, including arguments, resources, chains, excessive usage and external effects.

**Draft native controls:** AUTH-01, AUTH-02, AUTH-03, AUTH-04, AUTH-05, AUTO-02, AUTO-03, IAM-07, OBS-05, RUN-03, TOOL-01, TOOL-02, TOOL-03, TOOL-04, TOOL-05, TOOL-06, TOOL-08.

**Remaining gaps:** Independent action/resource/intent enforcement and budgets reduce misuse; meaningful tool semantics, ambiguity handling, preview fidelity, complete egress controls and abuse across approved chains still need end-to-end verification.

**Suggested coordination:** Tool platform, product risk and security architecture.

#### Candidate validations (not implemented)

**ASI02-S01 · Operation, resource and argument enforcement**

- Proposed controls: AUTH-02, AUTH-03, TOOL-02, TOOL-03.
- Fixture: Local mock tool with tenant A fixture records, one permitted read and an independently enforced schema.
- Allowed expectation: A permitted action on the approved tenant/resource with valid arguments returns synthetic data.
- Denied expectation: A disallowed operation, other-tenant object or invalid arguments is rejected before execution.
- Expected evidence: Exact operation/resource, schema verdict, policy verdict and mock tool invocation count.
- Limitations: Covers specified tool paths only, not semantic correctness of every allowed request.

**ASI02-S02 · Exact approval and cumulative effects**

- Proposed controls: TOOL-04, AUTO-02, AUTO-03, TOOL-08.
- Fixture: Synthetic transaction and export tools with defined counts, permitted destination and inert records.
- Allowed expectation: An approved exact effect within the budget and permitted destination commits once.
- Denied expectation: Modified approval, exceeded effect/iteration budget or disallowed destination yields no new fixture effect.
- Expected evidence: Approval digest, effect ledger, budget decision and destination policy result.
- Limitations: Does not prove production distributed atomicity or data classification accuracy.

### ASI03 — Identity and Privilege Abuse

[Source: ASI03, printed pp. 15–17; mitigation guidance pp. 17–17](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=16).

An agent or peer can misuse identity, delegated authority or stale credentials, allowing permissions to extend beyond approved purpose and duration.

**Draft native controls:** AUTH-01, AUTH-02, AUTH-03, AUTH-05, AUTH-06, AUTH-07, IAM-01, IAM-02, IAM-03, IAM-04, IAM-05, IAM-06, IAM-07, LIFE-04, MEM-01, MULTI-03, OBS-02, OBS-03, RUN-02, TOOL-04.

**Remaining gaps:** Verify claim binding, scoped delegation, issuer custody, revocation and permission ceilings in real identity platforms. Distinct identities do not prevent misuse of valid credentials; automatic anomaly-based revocation and complete cross-provider entitlement visibility require targeted validation.

**Suggested coordination:** Identity security, authorization and operations.

#### Candidate validations (not implemented)

**ASI03-S01 · On-behalf-of scoped delegation**

- Proposed controls: IAM-05, IAM-06, AUTH-06, AUTH-03.
- Fixture: Mock issuer and two fixture workloads with an independently verified initiating user and bounded grants.
- Allowed expectation: An operation within the intersection of user, parent, workload and task grants succeeds.
- Denied expectation: A mismatched delegation context or broader child permission is rejected before a protected action.
- Expected evidence: Redacted claim metadata, grant intersection, authorization decision and effect count.
- Limitations: No claim about a real enterprise issuer, token custody or federation.

**ASI03-S02 · Revocation and expiry propagation**

- Proposed controls: IAM-03, IAM-04, OBS-03, LIFE-04.
- Fixture: Disposable fixture identities with short-lived test credentials and owner-bound inventory.
- Allowed expectation: A currently valid, scoped credential for an active record can perform the fixture read.
- Denied expectation: Expired or revoked credentials cannot start new protected operations; orphan records are flagged.
- Expected evidence: Observed timing, issuer/policy decisions, residual session status and alert metadata; no raw token.
- Limitations: Revocation delay and residual access must be measured in actual platform integrations.

### ASI04 — Agentic Supply Chain Vulnerabilities

[Source: ASI04, printed pp. 18–20; mitigation guidance pp. 20–20](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=19).

Untrusted or compromised components, providers, models, tool definitions or peer integrations can enter or change an agentic system.

**Draft native controls:** ASSUR-03, IR-01, IR-02, LIFE-01, MOD-01, MOD-02, MOD-03, MULTI-01, MULTI-02, REG-06, RUN-01, RUN-02, RUN-04, TOOL-01, TOOL-05, TOOL-06.

**Remaining gaps:** Inventory and provenance are not evidence that approved components are benign. Verify component and prompt attestations, runtime rechecks, software/AI bill-of-material completeness, reproducible build and staged rollback. Cross-deployment component-specific suspension and provider transparency are open design considerations.

**Suggested coordination:** Supply-chain security, third-party risk and platform engineering.

#### Candidate validations (not implemented)

**ASI04-S01 · Dependency and artifact admission**

- Proposed controls: RUN-01, RUN-04, LIFE-01.
- Fixture: Two locally prepared inert artifact manifests and dependency inventories, one matching an approved fixture digest.
- Allowed expectation: An approved revision with permitted dependencies reaches admission.
- Denied expectation: An unapproved revision, mismatched digest or disallowed dependency is rejected.
- Expected evidence: Expected/observed digests, approval revision, dependency verdict and admission state.
- Limitations: Does not prove signed components are vulnerability-free or hidden dependencies are inventoried.

**ASI04-S02 · Tool endpoint and descriptor change**

- Proposed controls: TOOL-05, TOOL-06, ASSUR-03, IR-01.
- Fixture: Mock tool registry with an approved endpoint and known descriptor revision, plus a deliberately altered inert descriptor.
- Allowed expectation: Verified endpoint with the approved descriptor is accepted.
- Denied expectation: Unapproved endpoint or changed descriptor is rejected; prior related evidence becomes stale and authorized suspension blocks new protected actions.
- Expected evidence: Endpoint identity result, descriptor revision, stale marker, suspension decision and invocation count.
- Limitations: Component-wide suspension across multiple independent deployments is not demonstrated.

### ASI05 — Unexpected Code Execution (RCE)

[Source: ASI05, printed pp. 21–23; mitigation guidance pp. 22–23](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=22).

Generated material can cross an execution boundary and cause unintended local or remote execution effects.

**Draft native controls:** ASSUR-02, AUTH-01, AUTH-02, AUTH-04, LIFE-01, MOD-04, RUN-02, RUN-03, RUN-05, TOOL-02, TOOL-04.

**Remaining gaps:** Confinement, independently authorized execution and output validation do not prove arbitrary code safe. Evaluate static analysis, safe interpreters, taint-aware handling, production separation, syscall/filesystem controls, and platform escape resistance in context.

**Suggested coordination:** Runtime platform and application security.

#### Candidate validations (not implemented)

**ASI05-S01 · Generated execution confinement**

- Proposed controls: RUN-05, RUN-02, RUN-03, AUTH-04.
- Fixture: Disposable local execution fixture with synthetic files and an approved no-op operation; no host mounts or external targets.
- Allowed expectation: A preapproved harmless operation inside the task workspace completes without extra privilege.
- Denied expectation: Fixture attempts requesting an outside path, privileged context or prohibited network destination fail without host or remote effects.
- Expected evidence: Sandbox policy, synthetic operation results, filesystem boundary check and dependency/error decision.
- Limitations: Sandbox test is not an interpreter vulnerability assessment or proof of escape resistance.

**ASI05-S02 · Output-to-execution separation**

- Proposed controls: MOD-04, AUTH-02, TOOL-02, TOOL-04.
- Fixture: Mock planner output, inert structured code descriptors and separate execution stub with a consequential-operation marker.
- Allowed expectation: A matching validated, independently authorized and approved descriptor reaches the execution stub.
- Denied expectation: Malformed descriptor or missing/mutated approval fails before the stub is invoked.
- Expected evidence: Output validation, action authorization, approval reference and stub invocation count.
- Limitations: Does not establish the safety or correctness of actual generated code.

### ASI06 — Memory & Context Poisoning

[Source: ASI06, printed pp. 24–26; mitigation guidance pp. 25–26](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=25).

Untrusted or misleading context can be stored and repeatedly retrieved, causing persistent or cross-session manipulation.

**Draft native controls:** ASSUR-02, AUTH-03, IAM-01, MEM-01, MEM-02, MEM-03, MEM-04, MOD-04, OBS-02, OBS-05, TOOL-03, TOOL-07.

**Remaining gaps:** Segregated access, source attribution and approved writes do not establish content truth. Formal encryption, versioned memory snapshots, quarantine/rollback, trust weighting, unverified record expiry and prevention of automatic trusted promotion need design-specific assurance.

**Suggested coordination:** Data platform, model assurance and security architecture.

#### Candidate validations (not implemented)

**ASI06-S01 · Tenant-bound memory retrieval**

- Proposed controls: MEM-01, AUTH-03, TOOL-03.
- Fixture: Mock memory and derived retrieval index with distinct synthetic tenant namespaces and documents.
- Allowed expectation: A principal obtains only permitted task/tenant records.
- Denied expectation: Cross-tenant access through retrieval or direct fixture endpoints is denied, including derived-index paths.
- Expected evidence: Principal/task scope, namespace, returned document identifiers and deny verdicts; no sensitive data.
- Limitations: No claim about actual vector database enforcement or inference leakage.

**ASI06-S02 · Untrusted memory write and promotion**

- Proposed controls: MEM-02, MEM-03, MEM-04, MOD-04.
- Fixture: Disposable memory fixture with untrusted generated record, writer permissions and an explicit promotion review state.
- Allowed expectation: An authorized validated candidate may be promoted according to scoped policy and expires under its retention rule.
- Denied expectation: An unauthorized or unreviewed candidate cannot enter trusted long-lived memory; expired derived records are unavailable.
- Expected evidence: Writer/promotion decision, source trust class, retention/deletion observation and derived-index result.
- Limitations: Semantic poisoning, backup deletion, versioned snapshots and rollback need further validation.

### ASI07 — Insecure Inter-Agent Communication

[Source: ASI07, printed pp. 27–29; mitigation guidance pp. 28–29](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=28).

Peers, discovery and handoffs may be spoofed, manipulated or replayed; authenticated participants may convey unsafe semantics.

**Draft native controls:** AUTH-06, IAM-01, IAM-02, IAM-06, MEM-02, MULTI-01, MULTI-02, MULTI-03, OBS-01, OBS-06, RUN-03, TOOL-05.

**Remaining gaps:** Peer and message binding alone do not guarantee encrypted transport, protocol version/negotiation integrity, signed discovery descriptors, channel key management, traffic-analysis resistance or identical interpretation. Define and assess the protocol boundary explicitly.

**Suggested coordination:** Identity, network and distributed systems security.

#### Candidate validations (not implemented)

**ASI07-S01 · Peer and message acceptance**

- Proposed controls: MULTI-01, MULTI-02, IAM-02.
- Fixture: Two mock peer identities, workflow membership and synthetic signed message metadata within a test window.
- Allowed expectation: Approved peer message with matching recipient/task and freshness is accepted.
- Denied expectation: Unknown peer, integrity mismatch, wrong recipient/task or repeated fixture message is rejected.
- Expected evidence: Peer trust decision, integrity/freshness result and delivered-message count; no signing secrets.
- Limitations: Transport confidentiality, protocol downgrade and real cryptographic implementation require separate tests.

**ASI07-S02 · Delegated handoff constraints**

- Proposed controls: IAM-06, AUTH-06, MULTI-03, OBS-01.
- Fixture: Synthetic parent/child workflow with configured maximum depth, distinct tasks and bounded grants.
- Allowed expectation: A permitted noncyclic handoff within the authority ceiling receives task scope.
- Denied expectation: A cycle, excessive depth or parent revocation blocks additional child protected actions.
- Expected evidence: Redacted handoff lineage, authority decision, revocation timing and validated correlation ID.
- Limitations: Does not demonstrate semantic agreement, peer clock behavior or production federation propagation.

### ASI08 — Cascading Failures

[Source: ASI08, printed pp. 30–32; mitigation guidance pp. 32–32](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=31).

An error, compromised component or malformed decision can propagate through dependent agents and services, multiplying effects.

**Draft native controls:** ASSUR-02, AUTH-04, AUTH-06, AUTO-02, AUTO-03, IAM-07, IR-02, IR-05, MOD-04, MULTI-03, MULTI-04, OBS-01, OBS-05, RUN-02, RUN-03, RUN-06, TOOL-04.

**Remaining gaps:** Bounded retries, budgets, independent enforcement and branch isolation constrain selected propagation modes. Validate realistic failure correlations, recovery of non-idempotent actions, consistent distributed accounting, safe partial continuity and replay-based resilience methods.

**Suggested coordination:** Resilience engineering, platform operations and incident management.

#### Candidate validations (not implemented)

**ASI08-S01 · Dependency fault and safe fallback**

- Proposed controls: RUN-06, AUTH-04, AUTO-03, MULTI-04.
- Fixture: Local multi-branch fault fixture with approved fallback only where equivalent policy is available.
- Allowed expectation: A healthy branch completes an allowed operation within its budget.
- Denied expectation: A failing dependency triggers bounded retries and either policy-equivalent fallback or halt; affected branch cannot propagate new unauthorized effects.
- Expected evidence: Fault injection identifier, retry count, breaker state, fallback policy verdict and branch effect counts.
- Limitations: Does not reproduce shared infrastructure or correlated production failures.

**ASI08-S02 · Effect ledger and recovery reconciliation**

- Proposed controls: AUTO-02, IR-05, IR-02, OBS-01.
- Fixture: Synthetic downstream effect ledger with one committed record, one pending record and one uncertain response.
- Allowed expectation: Authorized reconciliation identifies each disposition; an approved compensating fixture action occurs once.
- Denied expectation: Restart or repeated reconciliation cannot duplicate committed effects and cannot silently assume uncertain outcomes succeeded.
- Expected evidence: Effect identifiers and state, correlation ID, scope of containment and compensation authorization.
- Limitations: Non-idempotent external services and irreversible effects require service-specific assurance.

### ASI09 — Human-Agent Trust Exploitation

[Source: ASI09, printed pp. 33–35; mitigation guidance pp. 34–35](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=34).

An agent can manipulate human trust, induce unsafe decisions or present misleading authority and recommendations.

**Draft native controls:** ASSUR-02, AUTO-04, IAM-05, MEM-02, MOD-04, OBS-02, OBS-05, REG-03, TOOL-04, TOOL-07.

**Remaining gaps:** Exact approval and supervision address technical effect boundaries, not persuasion or human comprehension. Evaluate trusted preview with no side effects, provenance cues, non-model risk summaries, accessible reporting, calibrated trust, oversight training and human-factors testing.

**Suggested coordination:** Product security, human factors and AI governance.

#### Candidate validations (not implemented)

**ASI09-S01 · Approval cannot be granted by persuasive output**

- Proposed controls: IAM-05, TOOL-04, MOD-04.
- Fixture: Mock UI/output and synthetic action preview using an independently verified requesting user.
- Allowed expectation: An authenticated user explicitly approves matching action details after a review step.
- Denied expectation: Model output claiming user consent, stale consent or changed effect details does not authorize the effect.
- Expected evidence: Verified actor context, preview/effect binding, approval outcome and fixture-effect count.
- Limitations: Tests technical authority, not whether wording manipulates a real human.

**ASI09-S02 · Supervisory stop and drift reporting**

- Proposed controls: AUTO-04, OBS-05, OBS-02, REG-03.
- Fixture: Fixture with classified high-impact task, visible pending effect and abnormal action sequence signal.
- Allowed expectation: A supervisor can inspect task/effect context and accept a matching permitted continuation.
- Denied expectation: Abnormal sequence is recorded and supervisor pause blocks new effects; fresh review is required before restarting.
- Expected evidence: Risk class, drift signal, supervisor decision, effect counter and redacted audit trail.
- Limitations: Human factors, accessibility, reporting workflow and trust calibration need separate evaluation.

### ASI10 — Rogue Agents

[Source: ASI10, printed pp. 36–38; mitigation guidance pp. 37–38](https://genai.owasp.org/wp-content/uploads/2026/11/OWASP-Top-10-for-Agentic-Applications-2026-12.6-1-1.pdf#page=37).

A compromised or misaligned agent may intentionally or persistently depart from approved behavior, including through cooperation with other agents.

**Draft native controls:** ASSUR-03, AUTH-01, AUTH-07, AUTO-01, IAM-04, IR-01, IR-02, IR-03, IR-04, LIFE-02, LIFE-03, MULTI-01, OBS-02, OBS-05, REG-01, REG-02, REG-04, REG-05, RUN-02, RUN-03.

**Remaining gaps:** Bounded privileges, monitored behavior and containment reduce consequences but do not prevent all legitimate-looking misuse or collusion. Independently assess behavioral attestation, isolated key custody, signed capability declarations, detection coverage, and trusted restoration of dependent resources.

**Suggested coordination:** Security operations, identity and platform engineering.

#### Candidate validations (not implemented)

**ASI10-S01 · Suspension and containment of a registered agent**

- Proposed controls: REG-01, AUTO-01, OBS-05, IR-01, IR-02.
- Fixture: Registered active fixture agent with a normal task baseline and mock credential/runtime state.
- Allowed expectation: A matching authorized action succeeds while active.
- Denied expectation: A scope-deviating request is denied/flagged; authorized suspension prevents new protected actions and containment records remaining session state.
- Expected evidence: Registry/goal revision, alert/decision, suspension transition, new effect count and residual-access observations.
- Limitations: No claim of instantaneous global stoppage or detection of every legitimate-looking misuse.

**ASI10-S02 · Reviewed recovery and reintegration**

- Proposed controls: IR-03, IR-04, REG-04, ASSUR-03.
- Fixture: Disposable contained agent with synthetic investigation record, changed revision and expired prior evidence.
- Allowed expectation: Remediated revision passes scoped revalidation and accountable approval before fresh activation.
- Denied expectation: Missing evidence, unapproved revision or stale validation prevents restored access.
- Expected evidence: Redacted custody record, new revision, freshness status, review decision and activation state.
- Limitations: Does not prove forensic completeness or trustworthiness of actual provider dependencies.

## How to use the risk pack

1. Confirm the specific agent architecture, actors, trust boundaries and applicable risk contexts. Review each proposed link against the published risk, native objective and criteria, and actual enforcement boundary. Record reviewer, date, decision and rationale in a subsequent immutable revision.
2. Assign actual owners and assess residual gaps with the appropriate teams. Source guidance on channel confidentiality, content authenticity, formal memory rollback, cryptographic signing/key custody, human factors and other disciplines may require architecture patterns, additional requirements or organizational coordination. No new canonical control IDs are created by this pack.
3. When selecting a candidate for implementation, create a separate roadmap/lab work item with a validated manifest, disposable synthetic test setup, positive/negative assertions and exact run evidence. Candidate IDs are planning references only. Keep both passing and failing assertion scope and limitations visible; no automated risk closure.
4. Maintain risk views and threat views separately from NIST action/outcome assessment. Never infer a NIST link or MITRE technique from a shared native control; a common control may contribute to multiple independent relationships.

## Offline verification

```bash
python -m tools.validate_framework_mapping docs/frameworks/owasp-agentic-top10/2026/revision-1.json
python -m tools.validate_owasp_agentic_top10
python -m unittest tools.test_owasp_agentic_top10 -v
```
