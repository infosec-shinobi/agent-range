# Agent Range canonical control framework

The native control catalog is a versioned, vendor-neutral **draft design framework** for architecture reviews, scoped control assessment and hands-on security labs. It does not establish an organization's compliance, control effectiveness or product capability.

## Current catalog

| Version | Domains | Controls | Status |
| --- | ---: | ---: | --- |
| [0.2](controls.json) | 13 | 71 | Current draft; 30 refined original IDs and 41 new planned controls |
| [0.1](history/0.1.json) | 8 | 30 | Immutable historical snapshot for G01, G02 and G07 |

- [F06 architecture and manifest coverage review](../architecture/current-implementation-review.md): technical inventory of current authored scenario links and an advanced design backlog, separate from observed evidence.
- [Control matrix](control-matrix.md): concise overview of canonical IDs, profile membership, owners, enforcement points and lab status.
- [Control handbook](control-catalog.md): full objectives, risks, architecture patterns, technology categories, positive/negative acceptance criteria and proposed evidence requirements.
- [Control profile design](profiles.md): foundational + sensitive data, high autonomy and multi-agent overlays; additive custom organizational design; explicit capability triggers and architecture examples.
- [Catalog schema](../../schemas/control-catalog.schema.json): declarative 0.2 contract.
- [G07 industry gap register](../frameworks/industry-gap-analysis/README.md): design provenance for extensions and refinements; not an approved external mapping.
- [ADR-012](../adr/ADR-012-canonical-control-catalog.md): migration, versioning and scope semantics.

## Control definition

Every control has a stable ID/dedicated security objective, risk addressed, accountable owner, enforcement point, vendor-neutral architecture pattern and technology options, selected profile membership, capability applicability and scope. Positive and negative acceptance criteria are proposed assessments; `test` is the backwards-compatible text rendering of those criteria. `evidence_kind` distinguishes technical, manual and hybrid evaluations; `evidence` lists proposed artifact fields rather than an implemented evidence schema. The lab status remains independent of control definitions, implementation and assessment results.

All 41 additions are accepted into the **draft native catalog** from G07. No new control claims lab coverage. The 30 old IDs, names, and earlier lab labels are preserved; their specific definitions are refined. The 0.1 snapshot retains the original data byte-for-byte. Technology categories are candidate implementation approaches, not feature or certification assertions; historical product examples are retained for traceability and remain unverified.

## Profiles and assessment

Foundational membership contains 50 selections, of which many are capability-conditional. The sensitive-data, high-autonomy and multi-agent profiles add 9, 13 and 13 direct members respectively, with overlaps. Capability triggers can independently require controls outside chosen profiles. Unknown capability scope is not an exemption; documented scope review is necessary before not-applicable status. Custom organizational profile import/export and enforcement are future G06 work.

Keep design, applicability, configuration, test execution, assertion pass/fail, evidence freshness, exceptions and assessed control effectiveness separate. A configured or observed control is not a verified control. Preserve exact evidence identity and tested scope; never treat a passing old lab assertion as proof of an expanded objective.

## External framework alignment

[Framework mapping packs](../frameworks/README.md) remain separate and independently versioned. The NIST AI RMF 1.0 diagnostic revision 1 is pinned to historical catalog 0.1; validate it explicitly with `--historical`. Default validation only accepts the current catalog pin. G09 published [NIST AI RMF revision 2](../frameworks/nist-ai-rmf/1.0/revision-2-gap-analysis.md), pinned to 0.2 with 141 proposed relationships, explicit residual gaps, and pending human review. G03 has added the [NIST AI 600-1 action-level draft](../frameworks/nist-ai-600-1/2024-07/gap-analysis.md) against the same native catalog. The [OWASP 2026 draft risk pack](../frameworks/owasp-agentic-top10/2026/gap-analysis.md) relates 67 native controls to ten risks and includes 20 unimplemented synthetic validation candidate designs. The [scoped SP 800-53 Release 5.2.0 draft](../frameworks/nist-sp-800-53/5.2.0/gap-analysis.md) selects 77 base/enhancement entries with 204 draft links and explicit residual gaps; no technical or organizational assessment is implied. The [MITRE ATLAS threat draft](../frameworks/mitre-atlas/2026.11/gap-analysis.md) retains 235 technique/sub-technique IDs and 226 explicit draft potential-mitigation links; the [lab guide](../frameworks/mitre-atlas/2026.11/lab-guide.md) includes manifest-pinned Lab 01 reading references and 20 proposed defensive lab designs; G04–G06 will introduce reviewed evidence projection and profile configuration. The synthetic example revision 2 demonstrates current pinning but does not represent external alignment.

## Regenerate and validate

From repository root:

```bash
python -m tools.validate_control_catalog
python -m tools.validate_control_catalog --render
python -m unittest tools.test_control_catalog -v
```

Edit the canonical JSON, regenerate derived Markdown, and use a new version and exact digest for a released definition change. This validator checks structure and G08 scope/provenance; source accuracy, applicability in a specific environment and human control review are separate.
