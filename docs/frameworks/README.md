# Framework alignment

Agent Range's [canonical controls](../controls/README.md) are the source of truth. External outcomes and risk/threat taxonomies are related through the separately versioned [mapping contract](../adr/ADR-011-versioned-framework-mapping.md).

| Pack | Published version | Mapping revision | Catalog | Status |
| --- | --- | --- | --- | --- |
| [NIST AI RMF](nist-ai-rmf/1.0/revision-2.json) | 1.0 (NIST AI 100-1, January 2023) | 2 | 0.2 (current) | 141 draft links; 144 human-review decisions pending; [revision diagnostic](nist-ai-rmf/1.0/revision-2-gap-analysis.md) |
| [NIST AI RMF — historical](nist-ai-rmf/1.0/revision-1.json) | 1.0 (NIST AI 100-1, January 2023) | 1 | 0.1 (historical) | Original source-checked diagnostic; explicit historical validation only |
| [NIST AI 600-1 GenAI profile](nist-ai-600-1/2024-07/revision-1.json) | July 2024 | 1 | 0.2 (current) | 212 suggested actions; 164 draft links; [diagnostic](nist-ai-600-1/2024-07/gap-analysis.md); authorized review pending |
| [OWASP agentic risks](owasp-agentic-top10/2026/revision-1.json) | 2026 edition (December 2025) | 1 | 0.2 (current) | 10 risk categories; 148 draft risk links; [diagnostic and 20 candidate designs](owasp-agentic-top10/2026/gap-analysis.md); authorized review pending |
| [NIST SP 800-53 selected controls](nist-sp-800-53/5.2.0/revision-1.json) | Rev. 5, Release 5.2.0 (August 2025; OSCAL content v1.5.0) | 1 | 0.2 (current) | 77 selected entries; 204 draft links; [diagnostic](nist-sp-800-53/5.2.0/gap-analysis.md); authorized review pending |
| [MITRE ATLAS threat taxonomy](mitre-atlas/2026.11/revision-1.json) | v2026.11 (format 6.2.0) | 1 | 0.2 (current) | 235 techniques/sub-techniques; 226 draft links; [diagnostic](mitre-atlas/2026.11/gap-analysis.md); [defensive lab guide](mitre-atlas/2026.11/lab-guide.md); authorized review pending |

Start with the [current NIST diagnostic](nist-ai-rmf/1.0/revision-2-gap-analysis.md) and its [review register](nist-ai-rmf/1.0/revision-2-review.json). The [historical baseline](nist-ai-rmf/1.0/gap-analysis.md) remains immutable. All 72 outcomes have explicit residual gaps; 29 lack proposed relationships. This is not a compliance assessment. No external pack has been activated in the dashboard.

The [G07 industry gap register](industry-gap-analysis/README.md) compares the baseline against four additional source-versioned industry resources. It includes 41 extensions, refinements to all current controls, coordination and deferral decisions, and draft selection guidance for the five profiles. G08 has published the expanded native draft 0.2. G09 revalidated the draft mapping against it and records proposed author dispositions separately from pending human review; validate revision 1 only in explicit historical mode. Run `python -m tools.validate_nist_ai_rmf_revision` to check pins, pair dispositions and the residual-gap report. G03 may author additional draft packs while authorized review proceeds. G04–G06 will project compatible reviewed evidence, support framework drilldown and enable organizational profiles.

## GenAI profile action semantics

The [NIST AI 600-1 draft](nist-ai-600-1/2024-07/revision-1.json) adds a complete July 2024 action-level inventory. Its [companion register](nist-ai-600-1/2024-07/revision-1-review.json) pins the action pack and Core revision 2 independently and explicitly labels entries as suggested actions, parent IDs as cross-references only. There are 83 actions with proposed relationships and 129 without; all 212 retain explicit gaps. The draft spans 61 of 71 native control IDs. The unlinked entries and controls are not findings of inapplicability or failure. The package uses the G01 control/outcome relationship family with action semantics, not a new normative catalog. Do not roll up, inherit or merge action relationships into the Core based on parent IDs. No mappings are human-reviewed or activated.

Validate with `python -m tools.validate_nist_ai_600_1`; regenerate the derived report with `--render`. G04/G05 must preserve source kind and parent cross-reference-only semantics before activation. OWASP uses the risk relationship family and ATLAS uses the distinct threat relationship family.


## OWASP agentic risk semantics and validation candidates

The [OWASP 2026 pack](owasp-agentic-top10/2026/revision-1.json) inventories all ten published ASI categories. Its 148 proposed `addresses_risk` links identify design contributions from 67 native controls, not measured mitigation or compliance. The [review/candidate register](owasp-agentic-top10/2026/revision-1-review.json) pins the exact pack and catalog, discusses remaining gaps for all ten risks and proposes 20 isolated synthetic candidate scenarios covering 50 native control IDs. Every candidate is `proposed_not_implemented`; its allowed/denied expectations and evidence descriptions are prospective, not executed results. Candidate IDs are planning references only, never actual lab, assertion or run IDs. The [source attribution](owasp-agentic-top10/2026/SOURCE.md) describes publisher edition and CC BY-SA 4.0 scope.

Validate with `python -m tools.validate_owasp_agentic_top10`; regenerate the diagnostic with `--render`. G04/G05/J11 must preserve separate risk relationship semantics and cannot infer risk reduction from passing assertions or infer NIST/ATLAS relationships from a shared native ID. Select actual candidates as separate future lab packages with validated manifests and scoped evidence. The scoped SP 800-53 and MITRE ATLAS draft packs are now authored.


## Selected SP 800-53 control and enhancement semantics

The [SP 800-53 Release 5.2.0 draft](nist-sp-800-53/5.2.0/revision-1.json) selects 69 base controls and eight independent enhancements spanning 15 of 20 families. The [selected source inventory](nist-sp-800-53/5.2.0/source-inventory.json) pins exact OSCAL control IDs, zero-padded source labels, titles and XML line locators to NIST's OSCAL content v1.5.0 catalog commit/blob. The G07 diagnostic's earlier Rev. 5 source remains unchanged. The [review register](nist-sp-800-53/5.2.0/revision-1-review.json) pins the draft mapping and source inventory, includes all 20 family dispositions, five selected but unlinked entries, and explicit residual gaps/coordination roles for every selected entry. All 204 links (24 direct contributions, 180 partial) across 65 native IDs await human review.

The [diagnostic](nist-sp-800-53/5.2.0/gap-analysis.md) is *not* all of SP 800-53, an SP 800-53B baseline, SP 800-53A assessment, an organization-defined parameter assignment or a finding. Neither base nor enhancement inherits links in either direction. Out-of-scope families and unselected controls within included families remain unassessed; selected unlinked entries are distinct. No projection or activation occurs.

Validate with `python -m tools.validate_nist_sp_800_53`; regenerate the diagnostic with `--render`. G04/G05 must preserve exact source, selection scope, inert enhancement parent metadata, human review, catalog compatibility and assessment/evidence limits before activation.


## MITRE ATLAS threat techniques and defensive lab planning

The [ATLAS v2026.11 draft](mitre-atlas/2026.11/revision-1.json) preserves the complete publisher 137-technique and 98-sub-technique ID inventory. The [source inventory](mitre-atlas/2026.11/source-inventory.json) pins 16 tactics, 235 technique/sub-technique IDs, 44 publisher mitigation IDs and 901 exact typed source edges (264 tactic associations, 98 parent relationships, 539 publisher mitigation relationships) to one publisher commit/blob. See [source attribution and Apache-2.0 license](mitre-atlas/2026.11/SOURCE.md); publisher narratives/case studies are not redistributed. G07's older source pin remains unchanged.

The [review register](mitre-atlas/2026.11/revision-1-review.json) selects 62 entries for design review: 58 with 226 explicit draft `potential_mitigation` links across 61 native IDs and four without any proposed native link. All 62 have residual gaps; 173 other entries remain unassessed (navigation metadata only). Exact tactic and parent associations and publisher mitigation edges do not imply any native relationship, risk reduction, attack path or inheritance. Human review is pending.

The [lab guide](mitre-atlas/2026.11/lab-guide.md) offers eight explicit manifest-pinned educational reading links across five existing Lab 01 scenarios and 20 proposed bounded local fixture designs spanning 40 techniques and 54 native IDs. Candidate expectations and Lab 01 expected HTTP statuses are not executed results; the historical G03 register remains immutable. E01 subsequently implements the bounded ATLAS-L01 subset in [Lab 05](../../labs/05-mcp-tool-authorization/README.md), with a [separate exact manifest/pack-pinned trace](../../labs/05-mcp-tool-authorization/atlas-trace.json) of 13 explicit scenario/technique references and actual local fixture observations. E02 implements the bounded ATLAS-L02 subset in [Lab 06](../../labs/06-human-approval/README.md), with a [separate exact manifest/pack-pinned trace](../../labs/06-human-approval/atlas-trace.json) of 16 explicit scenario/technique references and actual local approval/mutation observations. E03 implements the bounded ATLAS-L03–L05 subsets in [Lab 07](../../labs/07-context-trust/README.md), with a [separate exact manifest/pack-pinned trace](../../labs/07-context-trust/atlas-trace.json) of 26 explicit scenario/technique references and actual local context/protected-effect observations. E04 implements the initial ATLAS-L09 telemetry subset in [Lab 08](../../labs/08-telemetry/README.md), with a [separate exact manifest/pack-pinned trace](../../labs/08-telemetry/atlas-trace.json) of ten explicit scenario/technique references and actual local OTLP observations. E05 audit visualization/validation remains separate. No attack emulation, accepted evidence projection or dashboard activation; other candidate subsets remain planning references.

Offline commands:
```bash
python -m tools.validate_mitre_atlas
python -m tools.validate_mitre_atlas --technique AML.T0051.001
python -m unittest tools.test_mitre_atlas -v
```

The exact-ID lookup displays source metadata, selected scope, draft native contributions, publisher mitigation references, relevant candidate designs and Lab 01 expectations where explicitly authored. It never executes a lab or reads evidence. Regenerate the diagnostic and guide with `--render`. G04/G05/J11 must maintain both source-edge and native-relationship types, preserve scope and review, and never conflate a scoped control test with an ATLAS technique attack or mitigation finding.
