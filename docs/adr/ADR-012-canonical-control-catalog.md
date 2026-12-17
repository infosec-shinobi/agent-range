# ADR-012 — Versioned native control catalog and capability-based applicability

Status: Accepted design (G08); catalog 0.2 contains draft controls awaiting substantive human review. External mapping review, profile import/export and framework evidence projection remain separate work packages.

## Context

The 30 native IDs in 0.1 were optimized around early local identity and authorization labs. G02 and G07 diagnosed gaps using complementary sources while keeping outcomes, risks and threat techniques separate. G08 expands Agent Range from a lab-oriented catalog into a vendor-neutral architecture and assurance framework. The active control catalog is consumed by lab discovery, manifest validation, current control coverage and framework mapping validation.

## Decision

Retain all 30 original IDs/names and lab labels, refine their objectives, and accept all 41 G07 candidate IDs as draft additions after review of their security boundaries. Keep a transparent design provenance reference to each G07 extension or refinement group. Do not assign new lab scenario mappings or launch any new enforcement mechanism. The [0.2 catalog](../controls/controls.json) is canonical; the [0.1 snapshot](../controls/history/0.1.json) is byte-for-byte historical data, with the same normalized catalog digest as G01/G02/G07.

The 0.2 JSON Schema validates required fields and bounded declarative content. Native controls describe the agent-specific design objective, risk, scope, responsibility, enforcement architecture, technology categories, positive and negative acceptance criteria, and proposed evidence. Technical evidence refers to observed system behavior, manual evidence refers to accountable assessment, and hybrid requires evidence appropriate to both. Criteria and proposed fields are not claims of implemented tests, evidence format changes or validated technology features. Existing candidate product names are inherited as unverified examples; new controls use vendor-neutral implementation categories rather than implying that specific products implement the control.

### Distinct security boundaries

| Candidate cluster | Separation |
| --- | --- |
| IAM-05, IAM-06, IAM-07, AUTH-06, MULTI-03 | Initiating-user identity, validity of delegation proof, task-time credential issuance, effective authorization intersection, and multi-hop task lineage/revocation are distinct. |
| REG-04, TOOL-04, AUTO-01, AUTO-02, AUTO-04, IR-01 | Agent activation, exact-operation approval, authorized task goal, cumulative effects, routine supervision and emergency suspension are distinct. |
| RUN-01, RUN-04, TOOL-05, TOOL-06, MOD-01/02/03 | Artifact provenance; dependency inventory/risk; server trust; descriptor/response integrity; model inventory, routing and version/configuration governance address different assets or boundaries. |
| RUN-02/03/05/06, TOOL-08, MULTI-04 | Runtime confinement, network path restrictions, code execution limits, safe dependency fallback, data-aware destination policy and distributed branch containment have separate enforcement and test scope. |
| TOOL-02/03/07, MOD-04, MEM-01/02/03/04, OBS-06 | Argument validation, resource access, minimization, model output validation, retrieval isolation, context trust, memory writes, memory retention and telemetry disclosure are separate data paths. |
| OBS-03/05, IR-04/05, ASSUR-01/02/03/04 | General security alerts, behavioral detection, incident evidence/effect reconciliation, threat modeling, scoped system tests, freshness and accountable exceptions are distinct from assessment of model-specific risks under MOD-05. |

Enterprise-wide legal, procurement, business risk acceptance, independent model evaluation and governance remain coordinated interfaces or deferred coverage as documented in G07. The 71 count is not a compliance baseline or guarantee of completeness.

### Catalog identity and compatibility

The existing mapping contract uses `schema_version` plus normalized SHA-256 for catalog identity; 0.2 changes content and shape explicitly. Keep archived catalog versions and mapping revisions immutable and known; add a new version when released definitions change. Archive identity is anchored to its known digest and fixed repository-owned path; never derive a filesystem path from imported mapping content.

- Default mapping validation rejects a historical pin even if all IDs still exist.
- Explicit CLI `--historical` resolves a known archived catalog only. It verifies the archived version and immutable digest before validating the pack against that catalog. It is for inspection, not current activation or projection. Unknown version, drifted archive, changed catalog pin or newly introduced control ID in an older revision fails the appropriate validation.
- G02 NIST RMF revision 1, G07 register and historical synthetic example revision 1 remain unchanged. The synthetic G01 example at its canonical path is revision 2 pinned to 0.2 and remains fictional. G09 prepared the [next proposed real crosswalk revision](../frameworks/nist-ai-rmf/1.0/revision-2-gap-analysis.md) with explicit author dispositions and pending human review; relationships are not silently carried forward, accepted or otherwise promoted.
- Lab manifests and evidence formats are unchanged; existing reports reference exact manifest digest and stable control IDs, not a recorded catalog definition version. Do not invent missing catalog provenance. The current scorecard reports current catalog version and digest alongside scoped mapped assertions, no inferred control effectiveness. Old run detail and exports remain exact assertion evidence; current contextual names/definitions are not retrospective historical assessment.
- G04 must join only compatible, reviewed real mapping revisions and scoped evidence; evidence generated against a particular manifest cannot demonstrate additional expanded criteria without a relevant evaluation.

### Profile scope

Native membership selects from the same catalog, with a foundational base and additive sensitive-data, high-autonomy and multi-agent overlays. A separate capability vocabulary expresses OR triggers; empty trigger set is unconditional. Presence independently selects an applicable control even when an overlay wasn't selected. Explicitly absent alternatives mean scope condition not triggered; any still-unknown alternative means scope unknown. Unknown is never N/A. Selection, scope, exception and test outcome are distinct.

Generated examples are offline selection previews, not profile imports, policies or assessments. Custom organizational packs, parameter and exception records, complete applicability review and exports are deferred to G06. G08 does not permit custom profiles to silently omit a required foundational/capability control.

## Validation

```bash
python -m tools.validate_control_catalog
python -m tools.validate_framework_mapping examples/framework-mapping.json
python -m tools.validate_framework_mapping --historical docs/frameworks/nist-ai-rmf/1.0/revision-1.json
python -m tools.render_industry_gap_register --check
python -m unittest tools.test_control_catalog tools.test_framework_mapping tools.test_nist_ai_rmf tools.test_industry_gap_register -v
```

Regenerate derived handbook, matrix and profile design with `python -m tools.validate_control_catalog --render` after canonical changes. The check rejects missing/duplicate IDs, invalid fields and profile inheritance, unknown capabilities, drift of required historical identity/provenance, new lab-coverage claims and stale derived documents. Scope preview tests distinguish unknown capabilities and additive selections. Full dashboard regression includes exact old run retrieval and the new 71-row scorecard: six controls with mapped assertions after a complete passing Lab 01 fixture; 65 remain untested.

## Consequences and limits

Canonical model now supports architecture review and future assessment, but substantive owner/reviewer approval is still required. No new Docker services, lab scenarios, framework activation or control-effectiveness assessment. G09 has performed technical crosswalk revalidation; authorized human decisions remain pending in the review register. G06 delivers organization profile workflows. New dependencies are unnecessary.
