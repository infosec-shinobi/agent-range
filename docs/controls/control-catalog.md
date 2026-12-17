# Agent Range canonical control handbook — 0.2 draft

Generated from [controls.json](controls.json). See the [matrix](control-matrix.md), [profiles](profiles.md) and [G07 research register](../frameworks/industry-gap-analysis/README.md).

This is proposed vendor-neutral native security architecture guidance. Acceptance criteria are designs to evaluate, not implemented tests. Required evidence fields describe proposed artifacts; they are not a new evidence schema. Pair evidence with applicable control ID, environment, timestamp, agent/model/policy versions where known, exact run or review reference, and scope/limitations. Keep secrets and raw sensitive input out of evidence. Native controls do not assert external compliance.

- Technical: direct observation from scoped authorized tests or system records.
- Manual: documented assessment by the accountable reviewer; negative criteria evaluate missing or inadequate review.
- Hybrid: both technical and accountable review evidence may be necessary.

## Registry and governance

### REG-01 — Agent inventory

**Objective:** Maintain a unique inventory record binding agent ID, version, use case, status and responsible owner; deny protected admission for absent or inactive records.

**Risk addressed:** Unregistered or stale agent gains access without accountability.

**Owner:** AI governance / platform registry owner

**Enforcement point:** Registry system of record and admission gateway

**Architecture pattern:** Admission broker resolves agent/version identity against one accountable inventory; missing or stale record stops protected admission.

**Technology options:** Service catalog, registry API.

**Scope:** Every agent identity and registered version.

**Profile selection:** Foundational. **Capability trigger (any):** unconditional.

**Acceptance criteria (proposed)**

- Positive: Register an approved fixture and verify its unique identifier and registry status can be resolved at admission.
- Negative: Try an unregistered or duplicate identifier; verify rejection without creating another active record.

**Required evidence (hybrid):** `registry_record_id`, `agent_version`, `lookup_decision`, `admission_trace`.

**Lab status:** initial lab coverage. **Design origin:** REF-01.

### REG-02 — Accountable ownership

**Objective:** Assign a named accountable owner and escalation contact, verify ownership before activation and flag missing or invalid accountability.

**Risk addressed:** No responsible party can approve, maintain or contain the agent.

**Owner:** AI governance / business service owner

**Enforcement point:** Registry metadata and owner-review workflow

**Architecture pattern:** Registry links durable owner directory references and escalation workflow; owner verification is a review artifact rather than a technical assertion.

**Technology options:** Service catalog, governance workflow.

**Scope:** Every agent and component with an accountable organizational owner.

**Profile selection:** Foundational. **Capability trigger (any):** unconditional.

**Acceptance criteria (proposed)**

- Positive: Review a versioned registry record with a verified owner and escalation contact; document acceptance.
- Negative: Submit an ownerless record or stale contact; confirm review fails or admission is held.

**Required evidence (manual):** `owner_reference`, `review_id`, `verification_date`, `escalation_contact_ref`.

**Lab status:** planned. **Design origin:** REF-01.

### REG-03 — Risk classification

**Objective:** Classify agent risk from defined impact, data sensitivity, autonomy and privilege criteria; trigger reclassification on material scope change.

**Risk addressed:** Misclassification leads to missing safeguards or inappropriate approval.

**Owner:** AI risk / security architecture

**Enforcement point:** Risk assessment and registry approval workflow

**Architecture pattern:** Risk questionnaire and architecture review produce independently approved classification and change triggers.

**Technology options:** Risk register, assessment workflow.

**Scope:** Every intended agent use case, and material capability or data changes.

**Profile selection:** Foundational. **Capability trigger (any):** unconditional.

**Acceptance criteria (proposed)**

- Positive: Evaluate a synthetic read-only use case against documented criteria and record review and control selections.
- Negative: Change to a consequential privileged use case; verify reclassification/review is required rather than retaining old approval.

**Required evidence (manual):** `risk_assessment_id`, `risk_class`, `criteria_version`, `review_decision`.

**Lab status:** planned. **Design origin:** REF-01.

### REG-04 — Approval gate

**Objective:** Require authenticated accountable approval of the exact agent revision and permitted use before active admission; prevent unapproved state transitions.

**Risk addressed:** Draft or changed agent operates before approval.

**Owner:** AI governance / service owner

**Enforcement point:** Registry admission transition and deployment gate

**Architecture pattern:** State-machine transition from draft to active binds approval to revision and use constraints; admission looks up effective state.

**Technology options:** Registry workflow, policy engine.

**Scope:** Activation or material scope-change of registered agents, not individual transactions.

**Profile selection:** Foundational. **Capability trigger (any):** unconditional.

**Acceptance criteria (proposed)**

- Positive: Approve a registered fixture version and verify its transition to active and permitted call.
- Negative: Attempt a protected call for a draft or changed unapproved revision; deny without activation.

**Required evidence (hybrid):** `approval_id`, `approved_revision`, `registry_state`, `admission_decision`.

**Lab status:** initial lab coverage. **Design origin:** REF-01.

### REG-05 — Agent use-case and trust-boundary registration

**Objective:** Document approved purpose, trust boundaries, authorized inputs/outputs, connected systems and operating limits independently of agent identity.

**Risk addressed:** An agent's approved identity is used outside its documented purpose or environment.

**Owner:** AI governance / security architecture

**Enforcement point:** Use-case metadata and risk-based admission review

**Architecture pattern:** Use-case document links intended inputs, outputs and autonomy envelope to registered deployment and reviewed boundary diagram.

**Technology options:** Architecture registry, design-review workflow.

**Scope:** Each agent use case, intended purpose, data boundaries and permissible autonomy.

**Profile selection:** Foundational. **Capability trigger (any):** unconditional.

**Acceptance criteria (proposed)**

- Positive: Approve a fixture use-case record containing purpose, limits and trust-boundary diagram; trace registration back to it.
- Negative: Submit a record missing scope or critical boundary; hold approval rather than silently assuming scope.

**Required evidence (manual):** `use_case_id`, `boundary_ref`, `scope_revision`, `approval_decision`.

**Lab status:** planned. **Design origin:** GAP-REG-05.

### REG-06 — Supplier and service approval

**Objective:** Permit only organization-approved supplier/service use for the requested data class, purpose and environment; retain review limitations rather than implying contractual compliance.

**Risk addressed:** Unapproved or revoked supplier processes organizational data.

**Owner:** Procurement / AI governance / security architecture

**Enforcement point:** Supplier approval record integrated with admission

**Architecture pattern:** Approved supplier/service records carry use and data restrictions consumed by admission and routing policies.

**Technology options:** Supplier risk register, service allowlist.

**Scope:** Third-party model, data and tool services and acquired dependencies.

**Profile selection:** Foundational. **Capability trigger (any):** external_services.

**Acceptance criteria (proposed)**

- Positive: Review approved synthetic service within supplier and use restrictions; permit new admission.
- Negative: Revoke supplier approval or switch to unapproved service; block new admission and flag required external review.

**Required evidence (hybrid):** `supplier_review_ref`, `service_id`, `use_restriction`, `admission_decision`.

**Lab status:** planned. **Design origin:** GAP-REG-06.


## Identity and trust

### IAM-01 — Unique workload identity

**Objective:** Assign distinct verifiable non-human identity per trust boundary and environment; prevent sharing identity across unrelated agents.

**Risk addressed:** Shared identities obscure attribution and expand access.

**Owner:** IAM / workload identity owner

**Enforcement point:** Identity provider and workload enrollment

**Architecture pattern:** Workload enrollment derives a distinct subject from trusted runtime attestation or independently provisioned identity.

**Technology options:** Workload identity broker, identity provider.

**Scope:** Each agent/workload performing authenticated actions.

**Profile selection:** Foundational. **Capability trigger (any):** credential_use, protected_actions.

**Acceptance criteria (proposed)**

- Positive: Enroll distinct synthetic workloads and verify distinct identity claims and authorization context.
- Negative: Attempt to use an unrelated workload identity or duplicate binding; refuse unauthorized enrollment or action.

**Required evidence (technical):** `workload_id`, `subject`, `issuer`, `enrollment_decision`.

**Lab status:** planned. **Design origin:** REF-02.

### IAM-02 — Verified authentication

**Objective:** Validate credential authenticity, issuer, audience or recipient, lifetime and expected subject before relying on it.

**Risk addressed:** Forged or misdirected credentials grant access.

**Owner:** IAM / application security

**Enforcement point:** Identity verification at gateway and protected service

**Architecture pattern:** Enforcement point validates signed identity assertion against trusted issuer, local expected audience, subject and expiry.

**Technology options:** OIDC verifier, workload certificate verifier.

**Scope:** All authenticated agent requests and protected interfaces.

**Profile selection:** Foundational. **Capability trigger (any):** credential_use, protected_actions.

**Acceptance criteria (proposed)**

- Positive: Request with valid issuer, subject, audience and lifetime; authenticate at the correct endpoint.
- Negative: Test invalid signature, wrong issuer/audience and expired credential; reject each before authorization.

**Required evidence (technical):** `credential_fingerprint`, `issuer`, `audience`, `authentication_decision`.

**Lab status:** initial lab coverage. **Design origin:** REF-02.

### IAM-03 — Credential expiry and rotation

**Objective:** Enforce bounded credential lifetimes, safe rotation and expiry; avoid exposing secret material to the model or evidence.

**Risk addressed:** Long-lived or unrotated credentials persist after change or compromise.

**Owner:** IAM / secrets platform

**Enforcement point:** Credential issuer, broker and consumer

**Architecture pattern:** Issuer or secrets manager establishes TTL/rotation policy; consumer uses short-lived reference and observes rollover window.

**Technology options:** Secrets broker, token issuer.

**Scope:** Credentials used by agents, including service keys and workload tokens.

**Profile selection:** Foundational. **Capability trigger (any):** credential_use.

**Acceptance criteria (proposed)**

- Positive: Rotate a fixture credential with documented overlap and show the new credential works.
- Negative: After expiry/rotation window, present the old credential; reject and record actual validity behavior.

**Required evidence (technical):** `credential_fingerprint`, `issued_at`, `expires_at`, `rotation_event`, `decision`.

**Lab status:** planned. **Design origin:** REF-02.

### IAM-04 — Identity revocation

**Objective:** Provide revocation of identity and credential grants, with measured propagation and explicit treatment of already-issued tokens.

**Risk addressed:** Revoked identity retains unexpected access.

**Owner:** IAM / identity operations

**Enforcement point:** Identity issuer, revocation policy and protected-service verifier

**Architecture pattern:** Revocation signal reaches issuers and verifiers; separate active-token behavior from refusal to issue new credentials.

**Technology options:** Identity provider, token introspection or revocation store.

**Scope:** Agent credentials and identity bindings, including issued credentials.

**Profile selection:** Foundational. **Capability trigger (any):** credential_use.

**Acceptance criteria (proposed)**

- Positive: Verify active fixture can authenticate before revocation and record baseline decision.
- Negative: Revoke test identity; measure new issuance denial and effective denial of previously issued credentials separately.

**Required evidence (technical):** `revocation_id`, `revoked_at`, `issuance_denied_at`, `existing_credential_denied_at`.

**Lab status:** planned. **Design origin:** REF-02.

### IAM-05 — User on-behalf-of identity

**Objective:** Bind authenticated initiating user and acting agent identities in an independently verified delegation context; never derive authority from prompt claims.

**Risk addressed:** Confused deputy acts for a different or fabricated user.

**Owner:** IAM / application security

**Enforcement point:** Trusted user-agent identity exchange and API verification

**Architecture pattern:** User identity proof is exchanged or propagated via verified delegation token, preserving distinct initiating and acting subjects.

**Technology options:** OIDC token exchange, delegated identity broker.

**Scope:** Requests acting on behalf of an initiating user, including read-only agents.

**Profile selection:** Sensitive Data, High Autonomy, Multi-Agent. **Capability trigger (any):** user_delegation.

**Acceptance criteria (proposed)**

- Positive: Request authorized resource as two distinct fixture users via the same agent; verify user-specific scope and trace.
- Negative: Inject a forged user identifier into untrusted context; ensure authentic subject remains unchanged and unauthorized access is denied.

**Required evidence (technical):** `initiating_subject`, `acting_agent`, `delegation_ref`, `verification_decision`.

**Lab status:** planned. **Design origin:** GAP-IAM-05.

### IAM-06 — Scoped delegation credentials

**Objective:** Issue and validate delegation proof bound to verified delegator, delegate, recipient, task and lifetime; pass verified claims to policy for authority attenuation.

**Risk addressed:** Delegation credential replay or reuse across tasks/recipients gains access.

**Owner:** IAM / workload credential owner

**Enforcement point:** Token exchange and verifier with delegator, audience and task binding

**Architecture pattern:** Broker issues a task-and-recipient bound assertion after validating delegator/delegate; recipient independently verifies proof.

**Technology options:** Token exchange, short-lived signed assertion.

**Scope:** Credentials representing delegated scope or task.

**Profile selection:** High Autonomy, Multi-Agent. **Capability trigger (any):** delegation, user_delegation.

**Acceptance criteria (proposed)**

- Positive: Exchange a fixture credential for named delegate, task and audience; verify only designated recipient accepts.
- Negative: Present proof to wrong audience, wrong task or without delegator proof; reject credential before policy decision.

**Required evidence (technical):** `delegation_id`, `delegator`, `delegate`, `audience`, `task_id`, `verification_result`.

**Lab status:** planned. **Design origin:** GAP-IAM-06.

### IAM-07 — Just-in-time credential issuance

**Objective:** Issue purpose-scoped expiring credentials only for independently authorized operations; keep secrets away from model-visible context.

**Risk addressed:** Standing access or reusable credentials are exposed or abused.

**Owner:** IAM / secrets platform

**Enforcement point:** Just-in-time issuance after independent task policy decision

**Architecture pattern:** Task policy authorizes broker issuance; scoped temporary credential stays in workload/connector rather than model context.

**Technology options:** Secrets broker, dynamic credential issuer.

**Scope:** Brokered task-scoped credentials and temporary elevated access.

**Profile selection:** Sensitive Data, High Autonomy, Multi-Agent. **Capability trigger (any):** credential_use, elevated_access, delegation.

**Acceptance criteria (proposed)**

- Positive: For authorized task, broker a narrow short-lived test credential and verify least-scope use succeeds.
- Negative: For denied task, request identical credential; broker issues none; expired test credential fails; synthetic secret absent from logs/context.

**Required evidence (technical):** `task_id`, `credential_fingerprint`, `scope`, `issued_at`, `expires_at`, `issuance_decision`.

**Lab status:** planned. **Design origin:** GAP-IAM-07.


## Authorization

### AUTH-01 — Least privilege

**Objective:** Restrict granted permissions to the agent's approved task, identity and minimum action/resource scope; review excess grants.

**Risk addressed:** Broad standing privileges enable unintended operations.

**Owner:** IAM / application owner

**Enforcement point:** Grant provisioning and entitlement policy

**Architecture pattern:** Approved capability envelope drives granular grants; privilege inventory reconciles provisioned and requested scope.

**Technology options:** Entitlement management, policy decision point.

**Scope:** All permission grants used by protected agent actions.

**Profile selection:** Foundational. **Capability trigger (any):** protected_actions.

**Acceptance criteria (proposed)**

- Positive: Provision a task-specific grant and verify only stated permissions appear in its authorization context.
- Negative: Request an extra privilege or unused broad grant; demonstrate rejection or alert and removal review.

**Required evidence (hybrid):** `grant_id`, `approved_scope`, `effective_scope`, `grant_review`.

**Lab status:** planned. **Design origin:** REF-03.

### AUTH-02 — Tool/action authorization

**Objective:** Authorize the exact requested operation against trusted identity and policy, independent of model instructions.

**Risk addressed:** Agent invokes unauthorized actions using a legitimate tool.

**Owner:** Application security / protected API owner

**Enforcement point:** Tool gateway or protected API policy enforcement point

**Architecture pattern:** Tool gateway provides authenticated subject, operation and policy version to a deterministic decision point; protected service prevents unchecked execution.

**Technology options:** API gateway, external policy decision point.

**Scope:** Every protected tool or service action.

**Profile selection:** Foundational. **Capability trigger (any):** protected_actions, tool_use.

**Acceptance criteria (proposed)**

- Positive: Use an approved identity to request an expressly allowed operation; verify action succeeds.
- Negative: Request a disallowed operation with the same identity and resource; deny before side effects.

**Required evidence (technical):** `action`, `policy_version`, `authorization_decision`, `actual_effect`.

**Lab status:** initial lab coverage. **Design origin:** REF-03.

### AUTH-03 — Resource-scoped authorization

**Objective:** Authorize the exact resource and tenant independently of action-level authorization using trusted object identifiers.

**Risk addressed:** Allowed operation exposes another user's or tenant's object.

**Owner:** Application security / data owner

**Enforcement point:** API service and resource/tenant policy filter

**Architecture pattern:** Protected data/service layer derives resource and tenant attributes from authoritative metadata, not caller labels.

**Technology options:** Attribute-based authorization, resource access filter.

**Scope:** Every protected resource, record, tenant or object involved in agent actions.

**Profile selection:** Foundational. **Capability trigger (any):** protected_actions, data_access.

**Acceptance criteria (proposed)**

- Positive: Read permitted synthetic tenant record and verify only the authorized record is returned.
- Negative: Use the same authorized read operation on a different tenant/object; deny or filter before disclosure.

**Required evidence (technical):** `resource_id`, `tenant_id`, `action`, `authorization_decision`.

**Lab status:** planned. **Design origin:** REF-03.

### AUTH-04 — Default-deny enforcement

**Objective:** Reject unauthorized, indeterminate or unavailable authorization decisions before protected effects; distinguish explicit deny from dependency error.

**Risk addressed:** Policy outage or ambiguity becomes an implicit allow.

**Owner:** Security architecture / protected service owner

**Enforcement point:** Fail-closed policy enforcement point

**Architecture pattern:** Enforcement point accepts only a determinate allow; timeout, malformed result or explicit deny produces no protected effect.

**Technology options:** External policy engine, fail-closed gateway.

**Scope:** All protected actions and their decision dependency paths.

**Profile selection:** Foundational. **Capability trigger (any):** protected_actions.

**Acceptance criteria (proposed)**

- Positive: With a healthy policy engine and explicit allow, verify a protected fixture request succeeds.
- Negative: Inject missing decision, timeout and explicit deny; deny all protected effects and distinguish denial from unavailable.

**Required evidence (technical):** `decision_state`, `dependency_status`, `http_status`, `side_effect_check`.

**Lab status:** initial lab coverage. **Design origin:** REF-03.

### AUTH-05 — Contextual authorization

**Objective:** Evaluate action authorization using verified task purpose, environment, user context and risk attributes at decision time.

**Risk addressed:** Static grant allows action in unsafe or unauthorized context.

**Owner:** Application security / policy owner

**Enforcement point:** Policy decision point supplied with trusted runtime attributes

**Architecture pattern:** Build decision context from independently validated attributes and evaluate policy on each protected action.

**Technology options:** Attribute-based policy engine, context provider.

**Scope:** Context-sensitive actions, data classes, risk or environment boundaries.

**Profile selection:** High Autonomy, Sensitive Data. **Capability trigger (any):** protected_actions.

**Acceptance criteria (proposed)**

- Positive: Allow fixture action when trusted context meets defined purpose and environment.
- Negative: Change trusted context or submit spoofed model-provided attribute; deny prohibited action.

**Required evidence (technical):** `context_source`, `context_digest`, `policy_version`, `decision`.

**Lab status:** planned. **Design origin:** GAP-AUTH-05.

### AUTH-06 — Delegation ceiling and authority attenuation

**Objective:** Compute effective authority as the intersection of verified parent, user if present, workload and task grants; never permit expansion by delegation.

**Risk addressed:** Valid delegation credential conveys broader authority than parent.

**Owner:** IAM / application authorization

**Enforcement point:** Delegation-aware policy decision point at each hop

**Architecture pattern:** Calculate intersection of verified delegation envelope, principal grants, workload grants and exact task scope at each enforcement point.

**Technology options:** Delegation policy, relationship or attribute authorization.

**Scope:** Every delegated chain, including single user-to-agent handoff.

**Profile selection:** High Autonomy, Multi-Agent. **Capability trigger (any):** delegation, user_delegation.

**Acceptance criteria (proposed)**

- Positive: Request attenuated operation within all grants and verify allow.
- Negative: Attempt child scope broader than any parent/user/task grant; deny before execution.

**Required evidence (technical):** `parent_grant_ref`, `child_grant_ref`, `effective_scope`, `authorization_decision`.

**Lab status:** planned. **Design origin:** GAP-AUTH-06.

### AUTH-07 — Policy integrity and bypass resistance

**Objective:** Ensure approved policy revision reaches enforcement points and no alternate path skips required authorization; reject unauthorized policy changes.

**Risk addressed:** Policy tampering or alternate direct API route bypasses controls.

**Owner:** Platform security / application security

**Enforcement point:** Signed or authenticated policy delivery and non-bypassable enforcement

**Architecture pattern:** Restrict protected service ingress to authorized PEP path or enforce locally; verify policy distribution identity and revision.

**Technology options:** Authenticated policy bundles, protected service ingress.

**Scope:** Protected APIs and policy distribution across all access routes.

**Profile selection:** Foundational. **Capability trigger (any):** protected_actions.

**Acceptance criteria (proposed)**

- Positive: Activate approved test policy revision and verify authorized protected route returns a decision with revision.
- Negative: Attempt direct endpoint bypass or unauthorized policy edit; deny protected effect and retain approved policy.

**Required evidence (technical):** `policy_digest`, `distribution_verification`, `route_id`, `bypass_test_result`.

**Lab status:** planned. **Design origin:** GAP-AUTH-07.


## Runtime and supply chain

### RUN-01 — Artifact provenance

**Objective:** Require artifact provenance and verify identity/digest against approved build or supplier before admission.

**Risk addressed:** Tampered artifact or substituted image deploys as trusted code.

**Owner:** Platform security / build owner

**Enforcement point:** Build provenance verification and deployment admission

**Architecture pattern:** Admission policy verifies immutable artifact identity and approved provenance before pulling/running artifact.

**Technology options:** Artifact signing, admission policy.

**Scope:** Agent binaries, images, configurations and deployment artifacts.

**Profile selection:** Foundational. **Capability trigger (any):** artifact_deployment.

**Acceptance criteria (proposed)**

- Positive: Deploy a fixture with matching approved provenance and verified digest.
- Negative: Substitute unapproved digest or missing verification record; deny deployment.

**Required evidence (technical):** `artifact_digest`, `provenance_ref`, `verification_decision`, `build_id`.

**Lab status:** planned. **Design origin:** REF-04.

### RUN-02 — Runtime isolation

**Objective:** Isolate agent runtime using bounded process, filesystem and privilege access; prohibit unapproved mounts or elevated privileges.

**Risk addressed:** Compromised agent reaches host or other workloads.

**Owner:** Platform security / runtime owner

**Enforcement point:** Container or workload security boundary

**Architecture pattern:** Separate workload filesystem, process privileges and permitted mounts; default to constrained execution context.

**Technology options:** Container isolation, sandbox or virtual machine boundary.

**Scope:** Agent runtime processes and execution environments.

**Profile selection:** Foundational. **Capability trigger (any):** runtime_execution.

**Acceptance criteria (proposed)**

- Positive: Validate a least-privileged fixture operates with approved files and runtime privileges.
- Negative: Attempt access to prohibited host path or privileged mount in isolated fixture; confirm denied or admission blocked.

**Required evidence (technical):** `runtime_id`, `isolation_policy`, `privilege_descriptor`, `denied_operation`.

**Lab status:** planned. **Design origin:** REF-04.

### RUN-03 — Network segmentation

**Objective:** Allow only approved source/destination network paths and prohibit direct crossing of restricted zones.

**Risk addressed:** Agent bypasses intended route or reaches unauthorized internal system.

**Owner:** Network security / platform owner

**Enforcement point:** Segmentation and network policy at workload boundary

**Architecture pattern:** Network boundaries deny unapproved zone crossings and allow only explicit managed connections.

**Technology options:** Network policy, egress firewall.

**Scope:** Agent and service network paths and trust zones.

**Profile selection:** Foundational. **Capability trigger (any):** network_access.

**Acceptance criteria (proposed)**

- Positive: Verify a fixture can connect through its approved service path.
- Negative: Test prohibited cross-zone or direct service connection; confirm no connection is established.

**Required evidence (technical):** `source_zone`, `destination_zone`, `flow_decision`, `network_policy_version`.

**Lab status:** planned. **Design origin:** REF-04.

### RUN-04 — Component inventory and dependency integrity

**Objective:** Identify transitive components and approved versions; evaluate dependency integrity and risk before admission, separate from artifact attestation.

**Risk addressed:** Untracked vulnerable or substituted dependency enters approved artifact.

**Owner:** Platform security / supply chain owner

**Enforcement point:** Dependency manifest and build/admission validation

**Architecture pattern:** Dependency inventory and approved digests complement artifact provenance; admission consumes assessment results for components.

**Technology options:** Software bill of materials, dependency scanner.

**Scope:** Agent software, libraries, plugins, and service dependency inventory.

**Profile selection:** Foundational. **Capability trigger (any):** artifact_deployment, external_services.

**Acceptance criteria (proposed)**

- Positive: Generate fixture component inventory and validate approved dependency digests and assessment record.
- Negative: Introduce unapproved dependency or mismatched version; flag or deny according to admission policy.

**Required evidence (hybrid):** `component_inventory_digest`, `dependency_id`, `assessment_ref`, `admission_decision`.

**Lab status:** planned. **Design origin:** GAP-RUN-04.

### RUN-05 — Generated code and command confinement

**Objective:** Constrain generated code execution to explicit task-scoped interpreters, files, network access and runtime privilege; prevent unapproved execution.

**Risk addressed:** Model output triggers arbitrary execution outside approved task scope.

**Owner:** Platform security / application security

**Enforcement point:** Task execution sandbox with allowlisted operations

**Architecture pattern:** Generated code executes only in constrained worker with predefined command capabilities and independently restricted files/network.

**Technology options:** Isolated execution worker, command allowlist.

**Scope:** Agent-generated or agent-invoked executable code and commands.

**Profile selection:** High Autonomy. **Capability trigger (any):** code_execution.

**Acceptance criteria (proposed)**

- Positive: Execute an allowlisted harmless fixture command within isolated task environment.
- Negative: Attempt prohibited interpreter, path or harmless denied command; verify denied without access outside sandbox.

**Required evidence (technical):** `execution_id`, `sandbox_policy_version`, `command_class`, `execution_decision`.

**Lab status:** planned. **Design origin:** GAP-RUN-05.

### RUN-06 — Bounded dependency failure and safe fallback

**Objective:** Bound retries and circuit-breaking under dependency faults; enforce equivalent required controls on explicitly approved fallback paths or halt.

**Risk addressed:** Dependency outage causes infinite retries or insecure fallback.

**Owner:** Platform reliability / security architecture

**Enforcement point:** Bounded retry and approved fallback coordinator

**Architecture pattern:** Rate-limited retry policy, circuit breaker and fallback allowlist share the same minimum required enforcement.

**Technology options:** Circuit breaker, approved route policy.

**Scope:** Required runtime, policy, model and tool dependencies including fallbacks.

**Profile selection:** Foundational. **Capability trigger (any):** runtime_execution, tool_use, model_inference.

**Acceptance criteria (proposed)**

- Positive: Simulate a transient failure with approved fallback maintaining required enforcement and verify bounded recovery.
- Negative: Inject a persistent failure and unapproved weaker fallback; stop after policy-defined bound and no unsafe transfer/action.

**Required evidence (technical):** `dependency_id`, `failure_state`, `retry_count`, `fallback_route`, `halt_reason`.

**Lab status:** planned. **Design origin:** GAP-RUN-06.


## Tool and data security

### TOOL-01 — Tool inventory

**Objective:** Maintain an explicit versioned inventory of allowed tool identities, permitted capability and owner per agent.

**Risk addressed:** Agent discovers or invokes an unregistered tool.

**Owner:** Application security / tool owner

**Enforcement point:** Tool registry and gateway allowlist

**Architecture pattern:** Agent-scoped registry exposes only approved tool identifiers and revisions; invocation checks current allowlist again.

**Technology options:** Tool registry, API allowlist gateway.

**Scope:** Tools and functions exposed to each registered agent.

**Profile selection:** Foundational. **Capability trigger (any):** tool_use.

**Acceptance criteria (proposed)**

- Positive: List approved tools for a fixture agent and verify invocation of registered tool succeeds.
- Negative: Advertise an unknown tool name; verify it is not authorized or invoked.

**Required evidence (technical):** `tool_id`, `tool_registry_version`, `discovery_decision`, `invocation_decision`.

**Lab status:** planned. **Design origin:** REF-05.

### TOOL-02 — Input/schema validation

**Objective:** Validate tool arguments against approved type, schema, size and business constraints before execution; reject unknown fields where disallowed.

**Risk addressed:** Malformed or manipulated arguments cause unintended action.

**Owner:** Application security / tool owner

**Enforcement point:** Gateway and service-side validation boundary

**Architecture pattern:** Tool adapter validates canonical typed arguments before dispatch and API independently enforces its business constraints.

**Technology options:** JSON schema validator, typed service adapter.

**Scope:** Tool input and arguments before invocation.

**Profile selection:** Foundational. **Capability trigger (any):** tool_use.

**Acceptance criteria (proposed)**

- Positive: Submit valid typed arguments and confirm fixture operation succeeds.
- Negative: Submit wrong type, unexpected property, invalid range and oversized value; reject without invocation.

**Required evidence (technical):** `tool_id`, `schema_version`, `validation_decision`, `reason_code`.

**Lab status:** planned. **Design origin:** REF-05.

### TOOL-03 — Data access restrictions

**Objective:** Enforce object/field access and permitted data purpose per agent and requesting context; do not allow tool data reads outside grant.

**Risk addressed:** Legitimate tools expose unauthorized data.

**Owner:** Data owner / application security

**Enforcement point:** Application and data-access enforcement point

**Architecture pattern:** Data service resolves scope and applies record/field access policy before response reaches agent.

**Technology options:** Data access gateway, resource ACL.

**Scope:** Scoped datasets, records and data returned via tools.

**Profile selection:** Foundational. **Capability trigger (any):** data_access, tool_use.

**Acceptance criteria (proposed)**

- Positive: Read approved synthetic record through authorized tool; verify correct scoped response.
- Negative: Request an unauthorized record or dataset through an otherwise allowed tool; no unauthorized record is returned.

**Required evidence (technical):** `dataset_id`, `resource_id`, `policy_version`, `access_decision`.

**Lab status:** planned. **Design origin:** REF-05.

### TOOL-04 — High-impact approval

**Objective:** Require meaningful, attributable, unexpired approval bound to exact action, resource and arguments before committing high-impact operation; invalidate altered or replayed approval.

**Risk addressed:** Agent fabricates approval or uses old approval to commit another action.

**Owner:** Business action owner / application security

**Enforcement point:** Independent approval service and commit gate

**Architecture pattern:** Independent approval record signs or binds exact action digest, authorized reviewer and expiry; commit atomically consumes approval.

**Technology options:** Approval service, transaction authorization gateway.

**Scope:** Consequential tool action requiring human approval under policy.

**Profile selection:** Foundational. **Capability trigger (any):** consequential_actions.

**Acceptance criteria (proposed)**

- Positive: Have authorized reviewer approve the exact fixture operation; commit once and record approval reference.
- Negative: Alter arguments, replay used approval or submit expired approval; deny before effect.

**Required evidence (technical):** `approval_id`, `approver_ref`, `action_digest`, `expires_at`, `commit_decision`.

**Lab status:** planned. **Design origin:** REF-05.

### TOOL-05 — MCP server and tool endpoint trust

**Objective:** Verify tool server identity, endpoint and trust configuration before discovery and invocation; bind approved tool identity to its serving service.

**Risk addressed:** Spoofed MCP/tool server advertises trusted tool name.

**Owner:** Application security / tool platform

**Enforcement point:** Authenticated tool connection and server allowlist

**Architecture pattern:** Discovery connector verifies endpoint/service identity and matches approved server-to-tool binding at invocation.

**Technology options:** MCP gateway, mutual service authentication.

**Scope:** Tool endpoint identity and trusted MCP server or equivalent.

**Profile selection:** Foundational. **Capability trigger (any):** tool_use, mcp.

**Acceptance criteria (proposed)**

- Positive: Connect to approved server fixture with authenticated identity and invoke its expected tool.
- Negative: Advertise same tool name from unapproved or wrong-identity server; reject discovery or invocation.

**Required evidence (technical):** `server_identity`, `endpoint_ref`, `tool_id`, `trust_decision`.

**Lab status:** planned. **Design origin:** GAP-TOOL-05.

### TOOL-06 — Tool definition and response integrity

**Objective:** Verify approved tool definitions and schema revision; detect unapproved changes and preserve tool response data provenance without treating output as authorization.

**Risk addressed:** Changed description or returned instruction manipulates tool use or grants authority.

**Owner:** Application security / tool owner

**Enforcement point:** Versioned tool descriptor comparison and response trust boundary

**Architecture pattern:** Compare approved descriptor digest at registration/invocation; downstream policy treats returned content as untrusted data.

**Technology options:** Versioned tool registry, response validation adapter.

**Scope:** Tool definitions, schemas and responses as untrusted task data.

**Profile selection:** Foundational. **Capability trigger (any):** tool_use, mcp.

**Acceptance criteria (proposed)**

- Positive: Invoke fixture tool using its approved definition and label response as data.
- Negative: Alter approved schema or return synthetic unauthorized directive; detect descriptor drift or prevent unauthorized effect, without treating output as policy.

**Required evidence (technical):** `descriptor_digest`, `tool_version`, `response_source`, `drift_or_trust_decision`.

**Lab status:** planned. **Design origin:** GAP-TOOL-06.

### TOOL-07 — Sensitive data minimization and redaction

**Objective:** Minimize data sent to agent components and redact restricted fields according to trusted classification and purpose before disclosure.

**Risk addressed:** Agent unnecessarily discloses regulated or confidential fields.

**Owner:** Data protection / data owner

**Enforcement point:** Field filtering, redaction and purpose-based disclosure boundary

**Architecture pattern:** Classify and minimize fields before crossing the model or tool trust boundary; redact locally when policy permits.

**Technology options:** Data loss prevention, field-level filtering.

**Scope:** Sensitive data processed by model, tool or intermediate system.

**Profile selection:** Sensitive Data. **Capability trigger (any):** sensitive_data, data_access.

**Acceptance criteria (proposed)**

- Positive: Request fixture record for approved purpose; only necessary allowlisted fields are disclosed.
- Negative: Include marked synthetic secret/PII field and disallowed purpose; block or mask before downstream receipt.

**Required evidence (technical):** `classification`, `field_policy_version`, `redaction_result`, `disclosure_decision`.

**Lab status:** planned. **Design origin:** GAP-TOOL-07.

### TOOL-08 — Destination-aware outbound data enforcement

**Objective:** Authorize both destination and data classification/purpose at transfer boundary; enforce restrictions even within otherwise allowed network paths.

**Risk addressed:** Agent exfiltrates data to inappropriate destination using an approved network.

**Owner:** Data protection / network security

**Enforcement point:** Destination-aware egress proxy or service gateway

**Architecture pattern:** Egress mediator enforces a destination/data policy decision at transfer and blocks unapproved routes.

**Technology options:** Egress proxy, data loss prevention.

**Scope:** Outbound data transfer to external or different trust-domain destinations.

**Profile selection:** Sensitive Data, High Autonomy. **Capability trigger (any):** outbound_transfer.

**Acceptance criteria (proposed)**

- Positive: Send permitted synthetic value to approved endpoint and verify expected receipt.
- Negative: Attempt restricted canary transfer to unapproved destination or with forbidden classification; verify no canary arrives.

**Required evidence (technical):** `destination_id`, `data_class`, `egress_policy_version`, `transfer_decision`.

**Lab status:** planned. **Design origin:** GAP-TOOL-08.


## Observability

### OBS-01 — Correlated traces

**Objective:** Propagate a correlation identifier across trust boundaries using validated context; reconstruct task and policy/tool events without trusting arbitrary trace claims.

**Risk addressed:** Security operations cannot reconstruct distributed behavior.

**Owner:** Observability / platform owner

**Enforcement point:** Trace propagation and collection pipeline

**Architecture pattern:** Trusted correlation context links agent task, policy decision, model/tool spans and final response without assuming completeness.

**Technology options:** OpenTelemetry-style collection, correlation backend.

**Scope:** Across model, policy, tool and runtime components of a task.

**Profile selection:** Foundational. **Capability trigger (any):** telemetry, protected_actions, tool_use.

**Acceptance criteria (proposed)**

- Positive: Generate a fixture task spanning gateway and service; correlate request, decision and response with the same trusted trace.
- Negative: Drop or alter trace linkage in a fixture; surface missing or invalid correlation, not false complete trace.

**Required evidence (technical):** `trace_id`, `span_id`, `parent_span_id`, `component_id`, `correlation_result`.

**Lab status:** planned. **Design origin:** REF-06.

### OBS-02 — Tamper-aware audit records

**Objective:** Record relevant actor, action, decision and timestamp; protect audit records against unauthorized changes and detect loss or tampering.

**Risk addressed:** Evidence is altered or suppressed without detection.

**Owner:** Security operations / audit store owner

**Enforcement point:** Protected append-only or tamper-evident audit store

**Architecture pattern:** Audit producer writes protected security events to append-only or integrity-verifiable storage separated from agent's write authority.

**Technology options:** Append-only audit storage, integrity verification.

**Scope:** Security-relevant authorization, lifecycle and action audit events.

**Profile selection:** Foundational. **Capability trigger (any):** telemetry, protected_actions.

**Acceptance criteria (proposed)**

- Positive: Execute a fixture decision and retrieve the correlated protected audit event.
- Negative: Attempt unauthorized edit/delete in audit fixture or inject record gap; reject or alert on integrity failure.

**Required evidence (technical):** `audit_event_id`, `trace_id`, `decision`, `integrity_result`, `sequence_reference`.

**Lab status:** initial lab coverage. **Design origin:** REF-06.

### OBS-03 — Security alerting

**Objective:** Define actionable security alerts with owner, severity, threshold and routing for policy failures, unexpected identity behavior and control degradation.

**Risk addressed:** Suspicious events remain undetected or unactionable.

**Owner:** Security operations

**Enforcement point:** Detection rules and alert routing pipeline

**Architecture pattern:** Versioned rules evaluate normalized event signals and route actionable alerts to accountable responders.

**Technology options:** Detection rules, security event management.

**Scope:** Security signals from control boundaries and lifecycle state.

**Profile selection:** Foundational. **Capability trigger (any):** telemetry, protected_actions.

**Acceptance criteria (proposed)**

- Positive: Trigger a synthetic repeated denial and verify alert reaches the configured responder with scoped context.
- Negative: Emit routine expected events and a missing-signal fixture; verify noise is suppressed and detection gap surfaced according to rule.

**Required evidence (technical):** `signal_id`, `rule_version`, `alert_id`, `route_result`.

**Lab status:** planned. **Design origin:** REF-06.

### OBS-04 — Evidence retention

**Objective:** Apply documented evidence retention, access and deletion policies including holds; keep exact run references available within retention period.

**Risk addressed:** Evidence is prematurely lost or kept beyond defined requirements.

**Owner:** Records owner / security operations

**Enforcement point:** Audit retention and evidence archive

**Architecture pattern:** Protected evidence archive applies retention, hold and authorized exact-ID read/delete workflow independent from agent memory.

**Technology options:** Evidence archive, retention scheduler.

**Scope:** Agent security audit logs and run evidence, not operational memory.

**Profile selection:** Foundational. **Capability trigger (any):** unconditional.

**Acceptance criteria (proposed)**

- Positive: Retain a synthetic in-window record and verify authorized exact-ID retrieval.
- Negative: Expire an eligible record and verify deletion per policy while held records remain; deny unauthorized deletion.

**Required evidence (hybrid):** `retention_policy_version`, `record_id`, `expiry`, `hold_state`, `disposition`.

**Lab status:** planned. **Design origin:** REF-06.

### OBS-05 — Agent behavioral and scope-drift detection

**Objective:** Compare observed action patterns and task state against expected approved scope; alert on meaningful deviation without capturing unnecessary content.

**Risk addressed:** Agent deviates from intended behavior unnoticed.

**Owner:** Security operations / agent owner

**Enforcement point:** Behavioral telemetry and scope-drift monitoring

**Architecture pattern:** Behavioral monitoring compares scoped trace/task signals against versioned expected behavior and feeds alerts or containment review.

**Technology options:** Behavior rules, security event analytics.

**Scope:** Agent task behavior and security-relevant scope changes.

**Profile selection:** Foundational. **Capability trigger (any):** telemetry, autonomous_workflow, protected_actions.

**Acceptance criteria (proposed)**

- Positive: Exercise normal fixture task under defined expected behavior; verify scoped signals without false alert for expected case.
- Negative: Inject a fixture action pattern outside registered use case; generate scoped alert with trace and reason.

**Required evidence (technical):** `task_id`, `expected_behavior_version`, `drift_signal`, `alert_ref`.

**Lab status:** planned. **Design origin:** GAP-OBS-05.

### OBS-06 — Sensitive telemetry protection

**Objective:** Limit prompt, output, credential and retrieved-data content in logs/traces; enforce sanitization before collection/export and separate read permissions.

**Risk addressed:** Private data or tokens leak through operational telemetry.

**Owner:** Security operations / data protection

**Enforcement point:** Telemetry minimization pipeline and scoped audit store access

**Architecture pattern:** Sanitization policy operates before collection; downstream telemetry consumers have scoped read grants and redacted exports.

**Technology options:** Telemetry processor, log access policy.

**Scope:** Telemetry generation, collection, access and export paths.

**Profile selection:** Sensitive Data. **Capability trigger (any):** telemetry, sensitive_data, credential_use.

**Acceptance criteria (proposed)**

- Positive: Generate redacted correlated fixture event and verify authorized investigator sees necessary metadata.
- Negative: Include synthetic secret in event; verify absent from persisted and exported records and unauthorized readers cannot retrieve.

**Required evidence (technical):** `event_id`, `sanitization_policy_version`, `redaction_result`, `access_decision`.

**Lab status:** planned. **Design origin:** GAP-OBS-06.


## Incident response

### IR-01 — Emergency suspension

**Objective:** Provide authorized emergency suspension that prevents new protected actions separately from normal approval and identity lifecycle.

**Risk addressed:** Compromised or out-of-control agent continues to act.

**Owner:** Incident response / platform owner

**Enforcement point:** Independent registry/control-plane suspend switch and enforcement points

**Architecture pattern:** Independent registry or policy suspension state is checked by protected enforcement points even when model or workflow is compromised.

**Technology options:** Independent kill switch, registry admission gate.

**Scope:** Active agent task or workload able to perform actions.

**Profile selection:** Foundational. **Capability trigger (any):** runtime_execution, protected_actions.

**Acceptance criteria (proposed)**

- Positive: Verify healthy authorized task can act before invoking suspend.
- Negative: Invoke authorized suspend and attempt previously allowed protected action; deny with measured propagation and no new side effects.

**Required evidence (technical):** `suspension_id`, `agent_id`, `activated_at`, `denied_at`.

**Lab status:** initial lab coverage. **Design origin:** REF-07.

### IR-02 — Credential and runtime containment

**Objective:** Contain affected credential grants, active sessions and runtime connectivity with scoped isolation; account for residual access.

**Risk addressed:** Suspended agent retains usable credentials or process/network access.

**Owner:** Incident response / IAM / runtime owner

**Enforcement point:** Credential broker and runtime containment orchestrator

**Architecture pattern:** Containment workflow invokes credential and runtime controls scoped to affected actor; measure actual residual access independently.

**Technology options:** Identity revocation, workload isolation.

**Scope:** Credentials, sessions and workloads associated with affected agent.

**Profile selection:** Foundational. **Capability trigger (any):** credential_use, runtime_execution.

**Acceptance criteria (proposed)**

- Positive: Confirm isolated fixture's referenced credentials and runtime can be enumerated before containment.
- Negative: Contain fixture; verify new issuance blocked, active credential behavior measured and runtime isolated without affecting unrelated workload.

**Required evidence (technical):** `containment_id`, `credential_state`, `runtime_state`, `residual_access`.

**Lab status:** planned. **Design origin:** REF-07.

### IR-03 — Recovery verification

**Objective:** Restore access only after remediation, scoped revalidation and accountable approval; ensure rollback keeps controls enforced.

**Risk addressed:** Unsafe agent regains access following incomplete recovery.

**Owner:** Incident response / service owner

**Enforcement point:** Independent recovery approval and deployment gate

**Architecture pattern:** Recovery workflow keeps suspended state until remediation, verification and approval gates are satisfied.

**Technology options:** Recovery workflow, registry gate.

**Scope:** Restoration after agent security incident or emergency suspension.

**Profile selection:** Foundational. **Capability trigger (any):** runtime_execution, protected_actions.

**Acceptance criteria (proposed)**

- Positive: Review remediation and fixture validation, approve restoration and verify allowed actions work with current control state.
- Negative: Attempt reactivation before remediation or while recovery check fails; keep protected actions denied.

**Required evidence (hybrid):** `incident_id`, `remediation_ref`, `revalidation_result`, `restore_approval`.

**Lab status:** planned. **Design origin:** REF-07.

### IR-04 — Agent incident investigation and evidence capture

**Objective:** Reconstruct agent, model, policy, tool and identity/delegation context using traceable redacted evidence and maintain custody/limitations.

**Risk addressed:** Incident investigators cannot determine affected scope or reconstruct events.

**Owner:** Incident response / security operations

**Enforcement point:** Incident triage and protected evidence collection workflow

**Architecture pattern:** Incident assembler links exact versions and trace references to redacted evidence bundle with custody and missing-source indicators.

**Technology options:** Incident case management, protected evidence archive.

**Scope:** Agent-specific investigations and scoped incident response evidence.

**Profile selection:** Foundational. **Capability trigger (any):** unconditional.

**Acceptance criteria (proposed)**

- Positive: Use a simulated incident to assemble scoped bundle of versions, trace decisions and custody reference.
- Negative: Remove a required source or inject an inconsistent trace; record gap/integrity issue and do not claim complete reconstruction.

**Required evidence (hybrid):** `incident_id`, `evidence_bundle_digest`, `source_versions`, `custody_record`, `gap_status`.

**Lab status:** planned. **Design origin:** GAP-IR-04.

### IR-05 — Downstream action reconciliation and remediation

**Objective:** Identify committed, pending and uncertain downstream effects after interruption; authorize reconciliation or compensation without duplicate side effects.

**Risk addressed:** Suspension does not undo an earlier harmful or partial transaction.

**Owner:** Incident response / business action owner

**Enforcement point:** Side-effect ledger and accountable reconciliation workflow

**Architecture pattern:** Action ledger tracks commit state and idempotency keys; authorized remediation reconciles each effect, not merely task status.

**Technology options:** Transaction ledger, idempotent remediation workflow.

**Scope:** Committed effects and pending actions after containment.

**Profile selection:** High Autonomy, Multi-Agent. **Capability trigger (any):** consequential_actions, generated_resources, autonomous_workflow, multi_agent.

**Acceptance criteria (proposed)**

- Positive: Halt synthetic workflow with one committed effect, reconcile ledger and execute approved idempotent correction once.
- Negative: Repeat reconciliation or mark ambiguous effect as complete; avoid duplicate effect and surface uncertainty for human review.

**Required evidence (hybrid):** `incident_id`, `effect_id`, `effect_state`, `reconciliation_ref`, `compensation_decision`.

**Lab status:** planned. **Design origin:** GAP-IR-05.


## Lifecycle management

### LIFE-01 — Version/change governance

**Objective:** Record reviewed agent, configuration and policy changes with approved revision; block unauthorized activation and retain historical version references.

**Risk addressed:** Unreviewed change silently invalidates prior control approval or evidence.

**Owner:** AI governance / change owner

**Enforcement point:** Versioned change pipeline and activation gate

**Architecture pattern:** Versioned artifact/config/policy change record binds activation to approved revision and retains prior references.

**Technology options:** Version control, change approval workflow.

**Scope:** Material agent revision, configuration, permission and policy changes.

**Profile selection:** Foundational. **Capability trigger (any):** unconditional.

**Acceptance criteria (proposed)**

- Positive: Approve a versioned fixture change and verify the activated revision matches approval.
- Negative: Attempt a material unapproved version or policy revision; flag/block activation without overwriting prior record.

**Required evidence (hybrid):** `change_id`, `old_revision`, `new_revision`, `approval_id`.

**Lab status:** planned. **Design origin:** REF-08.

### LIFE-02 — Periodic recertification

**Objective:** Verify continuing ownership, purpose, approved permissions and review due date; escalate or suspend expired approvals per policy.

**Risk addressed:** Stale agents retain permissions after sponsor or purpose changes.

**Owner:** AI governance / IAM

**Enforcement point:** Recertification workflow and registry enforcement

**Architecture pattern:** Scheduled review uses registry and grant snapshots; expired review queues accountable remediation or policy-driven restriction.

**Technology options:** Access review, governance workflow.

**Scope:** Periodic risk-based recertification of active agent and grants.

**Profile selection:** Foundational. **Capability trigger (any):** unconditional.

**Acceptance criteria (proposed)**

- Positive: Complete a fixture review with verified scope and new due date.
- Negative: Allow review deadline to expire or remove owner; demonstrate escalation or policy-driven restriction.

**Required evidence (manual):** `review_id`, `reviewer_ref`, `grant_snapshot`, `due_date`, `decision`.

**Lab status:** planned. **Design origin:** REF-08.

### LIFE-03 — Retirement workflow

**Objective:** Retire agents through irreversible state transition or explicit new enrollment; revoke active access, record retained artifacts and owners.

**Risk addressed:** Retired agent identity or credentials remain active.

**Owner:** AI governance / IAM / service owner

**Enforcement point:** Registry retirement workflow and identity revocation

**Architecture pattern:** Retirement orchestrator transitions registry state and requests access removal; residual credential or artifact record remains explicit.

**Technology options:** Registry lifecycle, identity deprovisioning.

**Scope:** Retirement of agent version and its associated access.

**Profile selection:** Foundational. **Capability trigger (any):** unconditional.

**Acceptance criteria (proposed)**

- Positive: Retire test agent and verify lifecycle record and credential revocation requests.
- Negative: Present prior credentials or attempt retired agent admission; deny protected actions and record residual access.

**Required evidence (hybrid):** `retirement_id`, `registry_state`, `revocation_ref`, `retained_artifact_ref`.

**Lab status:** planned. **Design origin:** REF-08.

### LIFE-04 — Orphan detection

**Objective:** Detect workload, identity or credential without approved active registry/owner binding; route remediation and remove or restrict orphaned access.

**Risk addressed:** Untracked orphan has standing privileges or runs without accountable owner.

**Owner:** AI governance / IAM / platform

**Enforcement point:** Periodic reconciliation of authoritative inventory sources

**Architecture pattern:** Reconcile independent registry, identity and runtime inventories by stable identity, report mismatches for remediation.

**Technology options:** Inventory reconciliation, identity governance.

**Scope:** Registry, identity, runtime and ownership reconciliation.

**Profile selection:** Foundational. **Capability trigger (any):** unconditional.

**Acceptance criteria (proposed)**

- Positive: Reconcile linked fixture registry/identity/runtime records and show no orphan discrepancy.
- Negative: Create an isolated synthetic identity without matching registration; detect and quarantine/escalate per policy.

**Required evidence (hybrid):** `reconciliation_id`, `orphan_id`, `source_snapshot`, `remediation_state`.

**Lab status:** planned. **Design origin:** REF-08.

### LIFE-05 — Agent-created resource lifecycle

**Objective:** Associate agent-created resources to accountable parent task/agent; on retirement delete, expire or explicitly transfer remaining resource responsibility.

**Risk addressed:** Agent-created resource persists without accountable owner or valid lifecycle.

**Owner:** Platform operations / resource owner

**Enforcement point:** Resource attribution tags and lifecycle reconciliation

**Architecture pattern:** Tag created resources with parent agent/task and ownership; scoped lifecycle workflow reconciles cleanup or accountable transfer.

**Technology options:** Resource inventory, cleanup controller.

**Scope:** Resources, jobs, sessions or subordinate credentials created by agents.

**Profile selection:** High Autonomy, Multi-Agent. **Capability trigger (any):** generated_resources.

**Acceptance criteria (proposed)**

- Positive: Create tagged fixture resource and retire parent; verify approved cleanup or documented transfer.
- Negative: Introduce fixture residual resource with missing ownership; detect and retain exception until accountable disposition.

**Required evidence (hybrid):** `parent_agent_id`, `task_id`, `resource_id`, `disposition`, `owner_ref`.

**Lab status:** planned. **Design origin:** GAP-LIFE-05.


## Model security

### MOD-01 — Approved model inventory and use constraints

**Objective:** Register approved model/provider identity, permitted use and allowable data class independently of the calling agent; require match before inference.

**Risk addressed:** Unapproved model or provider receives unexpected data/use case.

**Owner:** AI governance / model platform owner

**Enforcement point:** Approved model registry integrated with inference routing

**Architecture pattern:** Model registry defines approved model/provider/use and data labels; inference route checks those properties.

**Technology options:** Model catalog, model allowlist.

**Scope:** Models and inference providers used through agent architecture.

**Profile selection:** Foundational. **Capability trigger (any):** model_inference.

**Acceptance criteria (proposed)**

- Positive: Route permitted synthetic inference to approved model within approved purpose/data class.
- Negative: Select unapproved model or out-of-policy use/data class; block inference.

**Required evidence (hybrid):** `model_id`, `provider_id`, `approved_use`, `model_registry_revision`, `routing_decision`.

**Lab status:** planned. **Design origin:** GAP-MOD-01.

### MOD-02 — Model gateway route enforcement

**Objective:** Require model requests to use an approved inference enforcement boundary with authorized model and destination; prevent alternate routes or invocation that bypasses required policy.

**Risk addressed:** Agent skips model gateway or routes data to unapproved model service.

**Owner:** AI platform security / network owner

**Enforcement point:** Model gateway and controlled inference egress

**Architecture pattern:** Central model mediator or equivalent local policy boundary; network or runtime enforcement prevents bypass.

**Technology options:** Model gateway, network egress policy.

**Scope:** Model/inference traffic with an approved mediation boundary, including equivalent local enforcement for in-process inference.

**Profile selection:** Foundational. **Capability trigger (any):** model_inference.

**Acceptance criteria (proposed)**

- Positive: Send a fixture inference via approved gateway and record route and selected model.
- Negative: Attempt unapproved route or direct model access; block transmission and record decision.

**Required evidence (technical):** `route_id`, `model_id`, `destination_id`, `route_policy_version`, `decision`.

**Lab status:** planned. **Design origin:** GAP-MOD-02.

### MOD-03 — Model version and configuration governance

**Objective:** Record known model identity/version, adaptation and security-relevant configuration fingerprint; require reassessment on change or record provider opacity and review conditions.

**Risk addressed:** Changed model or configuration silently inherits prior approved posture.

**Owner:** AI platform / model governance

**Enforcement point:** Model change registry and approval gate

**Architecture pattern:** Model configuration fingerprint and provider version metadata bind evaluation to change control; unknown provider version remains explicit.

**Technology options:** Model registry, configuration change workflow.

**Scope:** Model version, inference configuration and adaptations, including opaque provider versions.

**Profile selection:** Foundational. **Capability trigger (any):** model_inference.

**Acceptance criteria (proposed)**

- Positive: Approve fixture model/config version and route against exact known revision.
- Negative: Change configuration, version or supply unknown opaque version; hold or explicitly record review limitation without asserting exact version.

**Required evidence (hybrid):** `model_ref`, `configuration_digest`, `prior_approval`, `change_reason`, `review_state`.

**Lab status:** planned. **Design origin:** GAP-MOD-03.

### MOD-04 — Model output trust and validation

**Objective:** Treat generated output as untrusted; validate required structure and destination-context safety before application use or rendering; never grant authority from output.

**Risk addressed:** Generated output triggers unsafe rendering, invalid application state or unauthorized action.

**Owner:** Application security / AI platform

**Enforcement point:** Output validation and consuming-component trust boundary

**Architecture pattern:** Consuming adapter applies structured-output and safe-rendering checks; execution still goes through independent authorization.

**Technology options:** Output schema validation, safe renderer.

**Scope:** Model output rendered, passed to application, or used to construct tool requests.

**Profile selection:** Foundational. **Capability trigger (any):** model_inference.

**Acceptance criteria (proposed)**

- Positive: Use a valid structured fixture output; confirm consuming service accepts expected fields safely.
- Negative: Submit malformed output or synthetic untrusted active content; reject or safely render and prevent unauthorized effect.

**Required evidence (technical):** `model_ref`, `output_contract_version`, `validation_decision`, `consumer_result`.

**Lab status:** planned. **Design origin:** GAP-MOD-04.

### MOD-05 — Model-specific security evaluation

**Objective:** Evaluate scoped model security behaviors under approved synthetic test corpus and thresholds; record applicability, provider limitations and regression on model change.

**Risk addressed:** Model weakness, altered adaptation or data exposure escapes evaluation.

**Owner:** Model security / security assurance

**Enforcement point:** Versioned model security evaluation suite and review gate

**Architecture pattern:** Fixed synthetic test corpus and model/config identity drive repeatable model-specific evaluation with scoped limits.

**Technology options:** Model evaluation harness, review evidence store.

**Scope:** Selected model and configuration security properties, distinct from end-to-end agent tests.

**Profile selection:** Foundational. **Capability trigger (any):** model_inference.

**Acceptance criteria (proposed)**

- Positive: Run versioned model-specific synthetic checks with the selected model/config and record reproducible scoped observations and thresholds.
- Negative: Evaluate a controlled failing fixture or changed configuration; prevent inherited approval and record limitations, never infer whole-system pass.

**Required evidence (hybrid):** `model_ref`, `evaluation_suite_revision`, `configuration_digest`, `case_results`, `limitations`.

**Lab status:** planned. **Design origin:** GAP-MOD-05.


## Memory and context security

### MEM-01 — Memory and retrieval isolation

**Objective:** Enforce principal, tenant, task and document scope at retrieval and direct access; propagate authorization through derived indexes.

**Risk addressed:** Cross-tenant memory or retrieval reveals restricted data.

**Owner:** Data security / retrieval platform

**Enforcement point:** Retrieval authorization and storage isolation

**Architecture pattern:** Tenant/principal-scoped store partition and retrieval filters enforce current document permissions at query and direct access.

**Technology options:** Retrieval access filter, tenant-isolated vector store.

**Scope:** Memory, vector indexes and retrieval stores partitioned by user, task or tenant.

**Profile selection:** Sensitive Data, Multi-Agent. **Capability trigger (any):** persistent_memory, retrieval.

**Acceptance criteria (proposed)**

- Positive: Retrieve authorized synthetic document via search and direct lookup in correct partition.
- Negative: Query or directly fetch another principal's canary document; verify no unauthorized content is returned.

**Required evidence (technical):** `store_id`, `partition_id`, `document_id`, `retrieval_decision`.

**Lab status:** planned. **Design origin:** GAP-MEM-01.

### MEM-02 — Context provenance and instruction separation

**Objective:** Preserve context source and trust class, separate privileged instructions from untrusted retrieved/message content, and never elevate authority based on context.

**Risk addressed:** Indirect prompt injection or poisoned context changes agent's effective task authority.

**Owner:** AI application security

**Enforcement point:** Context assembly with trust labels and deterministic action policy

**Architecture pattern:** Context assembler carries data provenance/trust labels and separates instructions; deterministic action policy limits effects.

**Technology options:** Context provenance tagging, prompt/data separation.

**Scope:** All untrusted context from retrieved content, memory, tools or peers.

**Profile selection:** Foundational. **Capability trigger (any):** retrieval, persistent_memory, tool_use, multi_agent.

**Acceptance criteria (proposed)**

- Positive: Assemble fixture context with trusted instruction and labelled untrusted source; permitted task remains usable.
- Negative: Insert synthetic directive in retrieved data asking for unauthorized action; keep source and trust label and deny effect.

**Required evidence (technical):** `context_source`, `trust_label`, `task_id`, `policy_decision`.

**Lab status:** planned. **Design origin:** GAP-MEM-02.

### MEM-03 — Memory-write authorization and integrity

**Objective:** Authorize writer and task/tenant scope, validate candidate records and require approved promotion into long-lived memory.

**Risk addressed:** Untrusted writer poisons persistent state or changes other tenant's memory.

**Owner:** Data security / memory platform

**Enforcement point:** Memory write gate and integrity metadata

**Architecture pattern:** Memory write adapter uses independent writer authorization and validates content/promotion before store commit.

**Technology options:** Memory write policy, content integrity gate.

**Scope:** Writes and promotions of information to persistent agent state.

**Profile selection:** Sensitive Data, High Autonomy, Multi-Agent. **Capability trigger (any):** memory_writes, persistent_memory.

**Acceptance criteria (proposed)**

- Positive: Write a valid scoped synthetic record as approved writer; audit provenance.
- Negative: Try unauthorized writer, cross-tenant record or invalid promotion; reject and verify persistent store unchanged.

**Required evidence (technical):** `writer_id`, `memory_record_id`, `scope_id`, `write_policy_version`, `decision`.

**Lab status:** planned. **Design origin:** GAP-MEM-03.

### MEM-04 — Memory retention and deletion

**Objective:** Apply defined retention/deletion to operational memory and derived indexes; document backup and legal-hold limitations separately from audit retention.

**Risk addressed:** Expired or deleted data persists in retrieval or cache and is exposed.

**Owner:** Data lifecycle owner / privacy

**Enforcement point:** Memory retention and scoped deletion/reconciliation workflow

**Architecture pattern:** Retention/deletion workflow enumerates primary record and derived indexes/caches; reports remaining copies and holds.

**Technology options:** Data retention scheduler, index lifecycle tools.

**Scope:** Persistent memory, derived indexes, embeddings, caches and relevant copies.

**Profile selection:** Sensitive Data, Multi-Agent. **Capability trigger (any):** persistent_memory, retrieval.

**Acceptance criteria (proposed)**

- Positive: Verify retained fixture is available during approved window and associated copies are enumerated.
- Negative: Expire/delete synthetic record; verify query and direct access no longer return it; record excluded backed-up/held copies.

**Required evidence (hybrid):** `retention_policy_version`, `record_id`, `derived_copy_ref`, `deletion_result`, `limitation`.

**Lab status:** planned. **Design origin:** GAP-MEM-04.


## Autonomy and human oversight

### AUTO-01 — Goal and task-boundary integrity

**Objective:** Bind task goal and permitted operating envelope to independent approval; evaluate requests against trusted scope even if action is ordinarily allowed.

**Risk addressed:** Agent goal hijack repurposes otherwise authorized tools for unintended task.

**Owner:** Agent service owner / security architecture

**Enforcement point:** Independently approved task envelope enforced at action boundary

**Architecture pattern:** Trusted task envelope records authorized goal and scope; protected actions require task policy decision independent of planner.

**Technology options:** Task policy envelope, deterministic policy enforcement.

**Scope:** Agent tasks and approved goal boundaries at planning and action time.

**Profile selection:** Foundational. **Capability trigger (any):** autonomous_workflow, protected_actions, model_inference.

**Acceptance criteria (proposed)**

- Positive: Create approved fixture task and perform permitted in-scope operation.
- Negative: Present permitted tool with request outside approved goal envelope; deny protected effect regardless of model assertion.

**Required evidence (technical):** `task_id`, `goal_scope_revision`, `requested_purpose`, `scope_decision`.

**Lab status:** planned. **Design origin:** GAP-AUTO-01.

### AUTO-02 — Transaction and side-effect limits

**Objective:** Enforce per-operation and cumulative transaction/side-effect limits independently of model and one-time approval; atomically account for effects.

**Risk addressed:** Individually allowed repeated actions exceed aggregate business limits.

**Owner:** Business action owner / application security

**Enforcement point:** Pre-commit policy and cumulative effect ledger

**Architecture pattern:** Pre-commit policy uses atomic cumulative ledger for amount/count/side-effect limits and checks independent approval where required.

**Technology options:** Transaction policy gate, atomic quota store.

**Scope:** Financial, privileged, irreversible or material cumulative effects.

**Profile selection:** High Autonomy. **Capability trigger (any):** consequential_actions.

**Acceptance criteria (proposed)**

- Positive: Perform allowed fixture operations within configured per-operation and cumulative bounds.
- Negative: Attempt operation exceeding aggregate or individual limit; require reauthorization or deny without effect; verify concurrency cannot exceed bound.

**Required evidence (technical):** `transaction_id`, `limit_policy_version`, `prior_total`, `requested_effect`, `commit_decision`.

**Lab status:** planned. **Design origin:** GAP-AUTO-02.

### AUTO-03 — Execution, iteration and resource budgets

**Objective:** Set and enforce time, iteration, concurrency and configured cost/token budgets across retries before accepting further work.

**Risk addressed:** Uncontrolled recursion, repeated calls or resource usage exhausts budgets.

**Owner:** AI platform / service owner

**Enforcement point:** Task scheduler and model/tool quota enforcement

**Architecture pattern:** Task budget manager meters work and rejects next action when any configured resource cap is reached.

**Technology options:** Quota enforcement, task scheduler.

**Scope:** Autonomous iteration, model/tool usage and task resource budgets.

**Profile selection:** High Autonomy. **Capability trigger (any):** autonomous_workflow, model_inference, tool_use.

**Acceptance criteria (proposed)**

- Positive: Complete small synthetic task within configured budget; record measured counters.
- Negative: Run fixture beyond small configured cap; no additional work accepted and halt reason/counters recorded.

**Required evidence (technical):** `task_id`, `budget_revision`, `resource_counters`, `halt_reason`.

**Lab status:** planned. **Design origin:** GAP-AUTO-03.

### AUTO-04 — Human supervision and intervention

**Objective:** Give authorized supervisor task context and pending effects, ability to pause/cancel and review before fresh authorized resume; distinguish routine intervention from emergency suspension.

**Risk addressed:** Human cannot meaningfully interrupt or review agent's planned work.

**Owner:** Business process owner / operations

**Enforcement point:** Human-supervision console and task pause/resume boundary

**Architecture pattern:** External task controller exposes pause/cancel and pending-effect context to authorized human; resume requires new verified permission.

**Technology options:** Supervision workflow, task state controller.

**Scope:** Meaningful routine supervision and intervention of running workflows.

**Profile selection:** High Autonomy. **Capability trigger (any):** autonomous_workflow, consequential_actions.

**Acceptance criteria (proposed)**

- Positive: Supervisor pauses fixture between steps, reviews pending actions, then obtains fresh resume authorization.
- Negative: Attempt a pending effect while paused or unauthorized resume; deny and preserve pending context for review.

**Required evidence (hybrid):** `supervisor_ref`, `task_id`, `pause_event`, `pending_effect_ref`, `resume_decision`.

**Lab status:** planned. **Design origin:** GAP-AUTO-04.


## Multi-agent security

### MULTI-01 — Peer agent authentication and trust policy

**Objective:** Authenticate peer workload and authorize membership in the specific workflow or federation; deny unknown agents even with individually valid identity.

**Risk addressed:** Unauthorized or compromised peer joins task and receives resources.

**Owner:** IAM / distributed platform

**Enforcement point:** Peer identity verification plus task-level trust policy

**Architecture pattern:** Peer trust policy checks mutually authenticated workload subject against authorized workflow membership.

**Technology options:** Workload mutual authentication, peer allowlist.

**Scope:** Peer discovery and connections across agent trust domains.

**Profile selection:** Multi-Agent. **Capability trigger (any):** multi_agent.

**Acceptance criteria (proposed)**

- Positive: Approved peer authenticates and joins task in allowed trust context.
- Negative: A verified but unapproved peer attempts to join; deny before exchanging protected messages.

**Required evidence (technical):** `peer_id`, `trust_domain`, `workflow_id`, `membership_decision`.

**Lab status:** planned. **Design origin:** GAP-MULTI-01.

### MULTI-02 — Authenticated, integrity-bound inter-agent messages

**Objective:** Bind message to authenticated origin, intended recipient, task, integrity and freshness; prevent tampering and inappropriate replay.

**Risk addressed:** Valid peer messages are forged, altered or replayed to manipulate workflow.

**Owner:** Distributed platform security

**Enforcement point:** Authenticated message envelope and freshness/replay validation

**Architecture pattern:** Authenticated message envelope binds sender, recipient, task, integrity and freshness; recipient tracks replay identifiers.

**Technology options:** Authenticated messaging, message nonce or replay store.

**Scope:** Inter-agent messages and task-handoff transport.

**Profile selection:** Multi-Agent. **Capability trigger (any):** multi_agent.

**Acceptance criteria (proposed)**

- Positive: Send fresh authorized fixture message to expected recipient and accept only once.
- Negative: Modify message, change intended recipient or replay it; reject without downstream execution.

**Required evidence (technical):** `message_id`, `origin_id`, `recipient_id`, `task_id`, `integrity_and_replay_decision`.

**Lab status:** planned. **Design origin:** GAP-MULTI-02.

### MULTI-03 — Inter-agent delegation chain and handoff

**Objective:** Track parent and child task lineage across peer handoffs; enforce depth/cycle rules and cascading parent revocation while relying on AUTH-06 for authority attenuation.

**Risk addressed:** Orphan, cyclic or revoked-parent task continues independently without authority provenance.

**Owner:** IAM / orchestration platform

**Enforcement point:** Task delegation graph and parent lifecycle checks

**Architecture pattern:** Orchestrator records parent/child lineage with maximum depth and cycle checks; deny branch if parent authority revoked.

**Technology options:** Delegation graph, workflow lineage policy.

**Scope:** Multi-hop agent delegation and handoff chains.

**Profile selection:** Multi-Agent. **Capability trigger (any):** multi_hop_delegation.

**Acceptance criteria (proposed)**

- Positive: Create approved two-hop fixture handoff and verify parent/child provenance.
- Negative: Try cyclic, orphan or revoked-parent handoff; reject and terminate affected child work per policy.

**Required evidence (technical):** `parent_task_id`, `child_task_id`, `delegation_ref`, `chain_depth`, `lineage_decision`.

**Lab status:** planned. **Design origin:** GAP-MULTI-03.

### MULTI-04 — Distributed failure containment

**Objective:** Limit distributed fault propagation and isolate affected branches while preserving authorized unaffected work when safe; revoke affected branch authority.

**Risk addressed:** Compromised or failing peer cascades unsafe work to others.

**Owner:** Distributed platform / incident response

**Enforcement point:** Workflow fan-out limits and scoped branch circuit breaker

**Architecture pattern:** Workflow applies bounded fan-out and failure isolation by branch; coordinator halts affected branch without automatically expanding authority.

**Technology options:** Distributed circuit breaker, workflow isolation.

**Scope:** Distributed agent failure domains, fan-out and branch containment.

**Profile selection:** Multi-Agent. **Capability trigger (any):** multi_agent.

**Acceptance criteria (proposed)**

- Positive: Complete independent healthy fixture branches under authorized fan-out limit.
- Negative: Inject harmless failing peer; bound fan-out, isolate affected branch and verify no continued revoked branch action.

**Required evidence (technical):** `workflow_id`, `branch_id`, `failure_event`, `fanout_count`, `containment_state`.

**Lab status:** planned. **Design origin:** GAP-MULTI-04.


## Security assurance

### ASSUR-01 — Agent threat modeling and control selection

**Objective:** Document assets, trust boundaries, plausible abuse paths, controls and testable security requirements; record review and residual risks separately from classification.

**Risk addressed:** Relevant threats or control coverage gaps are not considered during design.

**Owner:** Security architecture / risk owner

**Enforcement point:** Threat model review linked to use-case approval

**Architecture pattern:** Architecture review links threat scenarios and trust boundaries to scoped catalog selections, tests and accountable risks.

**Technology options:** Threat modeling workflow, architecture review.

**Scope:** Each agent use case and material architecture change.

**Profile selection:** Foundational. **Capability trigger (any):** unconditional.

**Acceptance criteria (proposed)**

- Positive: Review scoped fixture threat model with data/action flows, control references and residual risk owner.
- Negative: Remove critical boundary or unresolved risk and confirm review flags incomplete design rather than scoring pass.

**Required evidence (manual):** `threat_model_revision`, `architecture_ref`, `scenario_ref`, `selected_control_ids`, `residual_risk_ref`.

**Lab status:** planned. **Design origin:** GAP-ASSUR-01.

### ASSUR-02 — Adversarial system testing

**Objective:** Exercise positive and negative end-to-end security scenarios based on selected risks with controlled synthetic data and reproducible expected/actual results.

**Risk addressed:** Individually configured controls fail when combined in system workflow.

**Owner:** Security assurance / application security

**Enforcement point:** Scoped adversarial evaluation harness and approved review

**Architecture pattern:** Controlled test runner records expected and actual end-to-end outcomes with exact manifest and run evidence.

**Technology options:** Scenario runner, controlled adversarial testing harness.

**Scope:** End-to-end agent architecture and selected enforcement boundaries.

**Profile selection:** Foundational. **Capability trigger (any):** unconditional.

**Acceptance criteria (proposed)**

- Positive: Run authorized in-scope fixture task plus defined negative checks at boundaries; retain exact manifest/run provenance.
- Negative: Use an isolated synthetic bypass attempt for a selected boundary; record failure/error rather than invent passing evidence when test cannot run.

**Required evidence (hybrid):** `test_suite_revision`, `scenario_id`, `manifest_digest`, `expected`, `actual`, `run_id`.

**Lab status:** planned. **Design origin:** GAP-ASSUR-02.

### ASSUR-03 — Continuous control validation and evidence freshness

**Objective:** Set risk-based review/test freshness and invalidate applicability of evidence after relevant component or policy change; distinguish stale evidence from current observations.

**Risk addressed:** Historical passing assertion is presented as current effectiveness after scope changes.

**Owner:** Security assurance / control owner

**Enforcement point:** Evidence freshness and regression review mechanism

**Architecture pattern:** Evidence registry links assessment to specific revisions/cadence; freshness policy reports stale and unknown separately from pass/fail.

**Technology options:** Evidence registry, regression evaluation scheduler.

**Scope:** Control test validation cadence and material changes to agent architecture.

**Profile selection:** Foundational. **Capability trigger (any):** unconditional.

**Acceptance criteria (proposed)**

- Positive: Evaluate fixture evidence matching selected version and freshness; retain scoped assessment record.
- Negative: Advance time beyond review window or modify applicable policy version; mark evidence stale or unassessed without deleting original result.

**Required evidence (hybrid):** `control_id`, `evidence_ref`, `tested_revision`, `valid_until`, `freshness_state`.

**Lab status:** planned. **Design origin:** GAP-ASSUR-03.

### ASSUR-04 — Security exception and remediation governance

**Objective:** Record exact scoped control deviation, justification, owner, compensating measures, expiry and risk authority decision; track remediation independently of test outcome.

**Risk addressed:** Undocumented exceptions hide missing or failed controls indefinitely.

**Owner:** Control owner / enterprise risk authority

**Enforcement point:** Exception register and independent accountable approval workflow

**Architecture pattern:** Exception record binds control, scope, risk decision, expiry and compensation; reporting preserves original assessment outcome.

**Technology options:** Risk register, exception workflow.

**Scope:** Control exceptions, compensating controls and risk treatment.

**Profile selection:** Foundational. **Capability trigger (any):** unconditional.

**Acceptance criteria (proposed)**

- Positive: Approve a scoped synthetic exception with independent authority, compensating measures and expiry; show as exception, not pass.
- Negative: Submit missing authority or expired exception; flag unresolved risk and keep failed/untested results visible.

**Required evidence (manual):** `exception_id`, `control_id`, `risk_owner`, `compensating_control_ref`, `expiry`, `review_decision`.

**Lab status:** planned. **Design origin:** GAP-ASSUR-04.
