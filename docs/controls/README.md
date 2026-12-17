# Control catalog design

Controls are grouped by lifecycle domain and labeled foundational or advanced. Each control will have a stable ID, objective, threats addressed, accountable owner, enforcement point, test procedure, evidence schema, open-source options, commercial options, and relevant framework crosswalks.

## Foundational groups (30 proposed controls)

| Domain | IDs | Count |
| --- | --- | --- |
| Registry and governance | REG-01 through REG-04 | 4 |
| Identity and trust | IAM-01 through IAM-04 | 4 |
| Authorization | AUTH-01 through AUTH-04 | 4 |
| Runtime and supply chain | RUN-01 through RUN-03 | 3 |
| Tool and data security | TOOL-01 through TOOL-04 | 4 |
| Observability | OBS-01 through OBS-04 | 4 |
| Incident response | IR-01 through IR-03 | 3 |
| Lifecycle | LIFE-01 through LIFE-04 | 4 |

**Total: 30.** This table establishes namespaces and scope; individual control definitions require review before being called normative.

## Framework crosswalks

Native controls retain their stable IDs. Versioned [framework mapping packs](../adr/ADR-011-versioned-framework-mapping.md) relate those IDs to external outcomes, risks or threats with source/version provenance, scope, rationale, limitations and per-link review status. The [synthetic example](../../examples/framework-mapping.json) illustrates the format only; no reviewed external mappings or compliance conclusions are loaded yet. The [NIST AI RMF 1.0 diagnostic](../frameworks/nist-ai-rmf/1.0/gap-analysis.md) compares all 72 core outcomes to our proposed control intent, retains unmapped entries and marks every link draft.

The roadmap now treats the canonical control framework as a first-class deliverable. The [G07 industry comparison](../frameworks/industry-gap-analysis/README.md) now proposes 41 additions and refinement of all 30 existing IDs for a 71-control target across 13 domains. G08 will review, refine and extend the catalog (roughly 60–75 meaningful controls, not a quota); G09 will preserve catalog snapshots, revalidate mapping revisions and record human review. The 30 existing IDs remain stable. Foundational, sensitive-data, high-autonomy, multi-agent and organizational profiles will select canonical controls rather than clone them.

## Advanced areas

Agent-to-agent trust, delegated user permissions, credential brokering, just-in-time privilege, contextual risk, MCP tool discovery, agent memory security, prompt injection containment, transaction limits, cross-agent delegation, dynamic containment, provenance, federation, policy simulation, and continuous validation.

## Scorecard rule

Track **implemented**, **tested**, **passed**, **failed**, **not applicable**, and **exception** separately. A configured control is not a verified control. Test evidence must reference agent version, policy version, environment and timestamp.
