# Framework alignment

Agent Range's [canonical controls](../controls/README.md) are the source of truth. External outcomes and risk/threat taxonomies are related through the separately versioned [mapping contract](../adr/ADR-011-versioned-framework-mapping.md).

| Pack | Published version | Mapping revision | Catalog | Status |
| --- | --- | --- | --- | --- |
| [NIST AI RMF](nist-ai-rmf/1.0/revision-1.json) | 1.0 (NIST AI 100-1, January 2023) | 1 | 0.1 (historical) | Source-checked diagnostic; all links draft; G09 revision pending |
| NIST GenAI profile | Planned | — | — | G03 |
| OWASP agentic risks | Planned | — | — | G03 |
| NIST SP 800-53 | Planned, optional | — | — | G03 |
| MITRE ATLAS | Planned, separate threat taxonomy | — | — | G03 |

Start with the [NIST baseline gap analysis](nist-ai-rmf/1.0/gap-analysis.md). It inventories the complete Core and identifies where expansion and organizational coordination are needed. This is not a compliance assessment. No external pack has been activated in the dashboard.

The [G07 industry gap register](industry-gap-analysis/README.md) compares the baseline against four additional source-versioned industry resources. It includes 41 extensions, refinements to all current controls, coordination and deferral decisions, and draft selection guidance for the five profiles. G08 has published the expanded native draft 0.2. G09 revalidates versioned mappings against it and records actual review decisions; validate revision 1 only in explicit historical mode. G04–G06 will then project existing evidence, support framework drilldown and enable organizational profiles.
