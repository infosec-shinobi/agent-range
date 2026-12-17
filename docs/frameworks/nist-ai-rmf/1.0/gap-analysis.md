# NIST AI RMF 1.0 — baseline diagnostic (G02)

## Source and scope

- **Framework:** [NIST AI 100-1, January 2023, AI RMF 1.0](https://doi.org/10.6028/NIST.AI.100-1), section 5, tables 1–4 (printed pp. 22–24, 26–28, 29–31 and 32–33).
- **Mapping pack:** [revision 1](revision-1.json), pinned to the [historical 0.1 catalog](../../../controls/history/0.1.json) (30 proposed controls). G08 introduced current 0.2; G09 must produce a new mapping revision before current alignment. The exact catalog digest is inside the pack.
- **As of December 16, 2026:** the published 1.0 release is the baseline for this work. NIST's [framework development](https://www.nist.gov/itl/ai-risk-management-framework) and [resource center](https://airc.nist.gov/) indicate a revision is underway; the successor draft is not substituted for the published 1.0 entries.
- **Method:** check each of the 72 identifiers and table/page locators against the primary source; use short, original display labels, then compare each proposed relationship to the current native control intent and enforcement point. Do not assign links merely to make a gap disappear. All current links are draft, pending human review and the expanded catalog. NIST has not endorsed these mappings.

## Diagnostic snapshot

| Function | Inventoried outcomes | With draft link(s) | No proposed links | Draft links |
| --- | ---: | ---: | ---: | ---: |
| GOVERN | 19 | 10 | 9 | 11 |
| MAP | 18 | 4 | 14 | 7 |
| MEASURE | 22 | 7 | 15 | 20 |
| MANAGE | 13 | 7 | 6 | 15 |
| **Total** | **72** | **28** | **44** | **53** |

All 30 native control IDs have at least one proposed relationship. Of the 53 links, 4 are direct supporting relationships and 49 are partial. **Zero links are human-reviewed or accepted.** A count of entries with a proposed link is an inventory measure, not an alignment, implementation, test, compliance or maturity percentage. Every one of the 72 outcomes still requires an organization-specific assessment. Follow a source locator to the full published wording; the short labels in the JSON file are navigation aids.

The strongest design overlap is technical security evaluation, inventory, access boundaries, monitoring, suspension and retirement. Even these links do not establish that the broader risk outcome has been achieved: for example, a passing gateway authorization test is evidence for a narrowly scoped enforcement scenario, not evidence that all security and resilience risks under MEASURE 2.7 were evaluated.

## Unmapped baseline outcomes and proposed disposition

These are the 44 entries with no proposed link in revision 1. The groups are Agent Range design recommendations, not NIST categories. "Extend" means investigate a distinct agent-security control in G07–G08; "coordinate" means define a governance or evidence interface with the accountable enterprise function rather than implying a technical range implements the program. Mixed groups need both. None of these dispositions means not applicable.

| Gap | Exact source IDs (AI RMF 1.0) | Recommended response |
| --- | --- | --- |
| Enterprise policy and decision authority | GOVERN 1.1, GOVERN 1.2, GOVERN 2.2, GOVERN 2.3, GOVERN 3.1, GOVERN 4.1 | Coordinate with legal, risk, governance and training owners. Agent Range should support documentation of security requirements and assigned responsibility, not replace organizational policy, executive oversight, inclusive decision-making or workforce culture. |
| User feedback, appeals and improvement | GOVERN 5.1, GOVERN 5.2, MAP 5.2, MEASURE 3.3, MEASURE 4.1, MEASURE 4.2, MEASURE 4.3, MANAGE 4.2 | Extend reporting/triage and human override interfaces; coordinate stakeholder engagement and assessment of real-world feedback and performance change. |
| Third parties, disruption and model upkeep | GOVERN 6.2, MAP 4.1, MANAGE 3.2 | Extend model/tool/dependency approval, monitoring, fallback and supplier failure testing. Coordinate contractual and rights assessment. |
| Intended use and contextual impact | MAP 1.1, MAP 1.2, MAP 1.3, MAP 1.4, MAP 1.6, MAP 2.1, MAP 2.2, MAP 3.1, MAP 3.2, MAP 3.4, MAP 5.1 | Extend agent use-case metadata, trust boundaries, scope, autonomy limits, documented limitations and threat modeling. Coordinate business justification, diverse expertise, operator competency and non-security impact assessment. |
| Evaluation design and continual assurance | MAP 2.3, MEASURE 1.1, MEASURE 1.3, MEASURE 2.1, MEASURE 2.3, MEASURE 2.5, MEASURE 2.13, MEASURE 3.2 | Extend security test design, risk-based scenario selection, evidence provenance, regression monitoring and metrics. Coordinate independent assessment, scientific methodology and reliability validation. |
| Broader model and human impacts | MEASURE 2.2, MEASURE 2.9, MEASURE 2.11, MEASURE 2.12 | Extend model inventory and security validation with clear limits. Coordinate human participant protection, model explanation, fairness, and sustainability with the appropriate specialist teams. |
| Risk treatment and value management | MANAGE 1.3, MANAGE 1.4, MANAGE 2.1, MANAGE 2.2 | Extend security exception and remediation tracking with explicit owner and expiry. Coordinate residual risk acceptance, alternatives, budget and business-value decisions. |

The linked outcomes also have gaps; every proposed pair in the pack has a specific limitation. In G07, review both missing links and weaknesses in existing links rather than treating the 28 linked entries as resolved.

## Candidate areas for G07 industry comparison

Compare the 30 controls and the NIST diagnostic against the published [NIST AI 600-1](https://doi.org/10.6028/NIST.AI.600-1), [OWASP agentic risks](https://genai.owasp.org/top-10-for-agentic-applications-2026/), [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/final) and [MITRE ATLAS](https://atlas.mitre.org/). Pin source versions in that work. This was the research agenda; [G07 now records the comparative design recommendations](../../industry-gap-analysis/README.md). The research register is not a completed mapping to those sources.

| Priority | Candidate areas | Why the current catalog warrants review |
| --- | --- | --- |
| 1 | Goal integrity, model routing and approved models, output checks, memory/context integrity | Existing tool-input validation and authorization cannot by themselves constrain changed agent goals or unsafe model/context behavior. |
| 1 | Delegation, user-to-agent identity, scoped short-lived credentials, multi-agent trust | Existing unique identity and authentication describe individual workloads but do not specify delegated authority or communication between agents. |
| 1 | Execution and cost limits, retry/circuit-breaker policy, human intervention, containment | Existing high-impact approval and suspension need explicit triggers, stop authority, resource bounds and recovery scenarios. |
| 1 | Tool/MCP trust, egress/data boundaries and dependency integrity | Existing tool inventory, artifact provenance and resource scope need more specific component and data trust guarantees. |
| 2 | Threat modeling, adversarial evaluation, risk exceptions, continuous assurance and telemetry | Current generic objectives/tests lack scenario-specific, reproducible criteria and distinguishable design versus operating evidence. |
| 2 | Agent use-case registration, classification, oversight and third-party risks | Expand metadata, owner and policy checks; link to enterprise governance owners for non-technical outcomes. |

## Expansion acceptance gates (G07–G09)

1. G07 produces a source-versioned gap register across the selected standards/taxonomies; for each candidate, decide extend, refine existing, coordinate, or defer with rationale. No control is introduced solely to increase the count.
2. G08 targets roughly 60–75 scoped controls (not a quota). Keep the existing 30 IDs; preserve their historical definitions and manifests. Improve vague objectives and proposed tests; give each distinct control an accountable owner, asset/scope, enforcement point, testable criteria, appropriate evidence type and profile applicability. Planned controls remain planned until implemented and tested. Include separate links for governance/manual attestations rather than faking lab results.
3. G09 versions the catalog, retains the exact baseline snapshot and revision-1 mapping, produces a new mapping revision pinned to the expanded catalog, and checks referential integrity and historical evidence compatibility. Review relationships with an authorized reviewer; record accepted, rejected or pending decisions accurately. G03 and G04 consume only compatible, reviewed mapping packs; if human review remains pending, do not label them accepted.
4. G06 supports a foundational profile and optional sensitive-data, high-autonomy, multi-agent and organizational profiles. Every profile selects existing control IDs and expresses scope/exceptions; it does not redefine the canonical controls. Scope is not a control-effectiveness verdict.

## Reproduce the diagnostic

From repository root (PowerShell):

```powershell
.\.venv\Scripts\python.exe -m tools.validate_framework_mapping --historical docs/frameworks/nist-ai-rmf/1.0/revision-1.json
.\.venv\Scripts\python.exe -m unittest tools.test_nist_ai_rmf -v
```

On macOS/Linux, use `.venv/bin/python` with the same arguments. No network or Docker is needed. These tests validate the pinned inventory, locators, relationship and gap counts, catalog references, and conservative draft status. Factual and substantive review is still separate from machine validation.
