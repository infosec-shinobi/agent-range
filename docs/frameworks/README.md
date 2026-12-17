# Framework alignment

Agent Range's [canonical controls](../controls/README.md) are the source of truth. External outcomes and risk/threat taxonomies are related through the separately versioned [mapping contract](../adr/ADR-011-versioned-framework-mapping.md).

| Pack | Published version | Mapping revision | Catalog | Status |
| --- | --- | --- | --- | --- |
| [NIST AI RMF](nist-ai-rmf/1.0/revision-2.json) | 1.0 (NIST AI 100-1, January 2023) | 2 | 0.2 (current) | 141 draft links; 144 human-review decisions pending; [revision diagnostic](nist-ai-rmf/1.0/revision-2-gap-analysis.md) |
| [NIST AI RMF — historical](nist-ai-rmf/1.0/revision-1.json) | 1.0 (NIST AI 100-1, January 2023) | 1 | 0.1 (historical) | Original source-checked diagnostic; explicit historical validation only |
| [NIST AI 600-1 GenAI profile](nist-ai-600-1/2024-07/revision-1.json) | July 2024 | 1 | 0.2 (current) | 212 suggested actions; 164 draft links; [diagnostic](nist-ai-600-1/2024-07/gap-analysis.md); authorized review pending |
| OWASP agentic risks | Planned | — | — | Next G03 pack; risk taxonomy |
| NIST SP 800-53 | Planned, optional | — | — | G03 |
| MITRE ATLAS | Planned, separate threat taxonomy | — | — | G03 |

Start with the [current NIST diagnostic](nist-ai-rmf/1.0/revision-2-gap-analysis.md) and its [review register](nist-ai-rmf/1.0/revision-2-review.json). The [historical baseline](nist-ai-rmf/1.0/gap-analysis.md) remains immutable. All 72 outcomes have explicit residual gaps; 29 lack proposed relationships. This is not a compliance assessment. No external pack has been activated in the dashboard.

The [G07 industry gap register](industry-gap-analysis/README.md) compares the baseline against four additional source-versioned industry resources. It includes 41 extensions, refinements to all current controls, coordination and deferral decisions, and draft selection guidance for the five profiles. G08 has published the expanded native draft 0.2. G09 revalidated the draft mapping against it and records proposed author dispositions separately from pending human review; validate revision 1 only in explicit historical mode. Run `python -m tools.validate_nist_ai_rmf_revision` to check pins, pair dispositions and the residual-gap report. G03 may author additional draft packs while authorized review proceeds. G04–G06 will project compatible reviewed evidence, support framework drilldown and enable organizational profiles.

## GenAI profile action semantics

The [NIST AI 600-1 draft](nist-ai-600-1/2024-07/revision-1.json) adds a complete July 2024 action-level inventory. Its [companion register](nist-ai-600-1/2024-07/revision-1-review.json) pins the action pack and Core revision 2 independently and explicitly labels entries as suggested actions, parent IDs as cross-references only. There are 83 actions with proposed relationships and 129 without; all 212 retain explicit gaps. The draft spans 61 of 71 native control IDs. The unlinked entries and controls are not findings of inapplicability or failure. The package uses the G01 control/outcome relationship family with action semantics, not a new normative catalog. Do not roll up, inherit or merge action relationships into the Core based on parent IDs. No mappings are human-reviewed or activated.

Validate with `python -m tools.validate_nist_ai_600_1`; regenerate the derived report with `--render`. G04/G05 must preserve source kind and parent cross-reference-only semantics before activation. OWASP and ATLAS will use their distinct risk and threat relationship families.
