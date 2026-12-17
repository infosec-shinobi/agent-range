# ADR-011 — Versioned framework mapping packs

Status: Accepted (G01); contract and offline validation implemented. G02 adds a source-checked NIST AI RMF 1.0 diagnostic pack; its links remain draft until human review after catalog expansion. No external framework crosswalk is loaded in the dashboard.

## Context

Agent Range's existing [canonical control catalog](../controls/controls.json) and lab manifests describe the lab's control intent and assertion references. External frameworks, risk taxonomies, and threat taxonomies have different purposes and change at their own pace. Replacing canonical control IDs with external identifiers would couple lab execution and stored evidence to a particular standard and version. A passing lab assertion also cannot establish that an organization meets a broader governance outcome.

## Decision

Use a separate, declarative JSON mapping pack with a versioned [JSON Schema](../../schemas/framework-mapping.schema.json) and an offline semantic validator. Keep catalog IDs, manifests, execution and evidence unchanged. The contract has one namespace and published (or organization-owned) framework version per pack, an explicit inventory of in-scope external entries, and an array of pairwise links. A single canonical control may link to multiple external entries, and multiple controls may link to one entry.

| Field | Meaning |
| --- | --- |
| `schema_version` | Format version (integer 1); changes only when the contract changes. |
| `pack_id`, `mapping_revision` | Stable pack namespace and positive integer review/content revision. Increment for any change to a released pack; do not silently overwrite a revision. |
| `framework.id`, `framework.version` | Stable external namespace and exact published document/release or internal policy version; not a moving "latest" label. Independent of mapping revision. |
| `framework.kind`, `framework.origin` | Control/outcome framework, risk taxonomy, or threat taxonomy; public, organization, or synthetic origin. |
| `framework.publisher`, `framework.source` | Publisher and version-specific citation. Public packs require an HTTPS source reference; organizational sources may use an offline document reference. |
| `catalog.schema_version`, `catalog.sha256` | Version and content digest of the exact canonical catalog against which this pack is validated. |
| `scope`, `limitations` | Explicit inventory scope and pack-level limitations, including omissions and intended use. |
| `outcomes` | Unique external entry IDs, plain display titles and source locators (section, table, entry ID, or page); optional entry-level HTTPS source URL. For taxonomies these entries represent risks or threats, not control requirements. |
| `mappings` | Unique canonical-control/external-entry pairs with typed relationship, rationale, limitations and review record. |

The canonical catalog pin and pack digest use SHA-256 of the UTF-8 encoding of JSON normalized by Python `json.dumps(ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))`, without a trailing newline. Formatting, line endings, and object-key order do not affect the hash; array order and changed content do. Catalog drift fails current validation even if an old control ID still exists. G08 ([ADR-012](ADR-012-canonical-control-catalog.md)) provides explicit offline `--historical` validation against the exact repository-owned 0.1 snapshot. A future historical viewer must use the matching catalog snapshot and pack identity instead of silently joining an old pack to current definitions.

Consumers must retain the schema version, pack ID, mapping revision, framework ID/version/kind, catalog version/digest and exact pack content digest with any projection or export. Authors must increment the mapping revision, including on publisher-version changes, catalog re-review, rationale changes, and review-status changes. G01 does not maintain a registry of prior packs and cannot independently enforce monotonicity or detect a reused revision from an isolated file; G06 must resolve identity conflicts before accepting imported packs.

### Relationships

| Framework kind | Relationship | Interpretation |
| --- | --- | --- |
| Control framework | `supports` | Control intent has a direct supporting relationship with the stated outcome. Not a claim that the entire outcome is satisfied. |
| Control framework | `partially_supports` | Only part of the outcome or its scope is addressed. The rationale and limitations describe what remains. |
| Risk taxonomy | `addresses_risk` | Control design is relevant to reducing the named risk. No finding of actual reduction. |
| Threat taxonomy | `potential_mitigation` | Control design could mitigate the named threat. No observed attack, prevention, or control-effectiveness claim. |

**G03 source-type clarification:** NIST AI 600-1 is a contextual suggested-action profile of AI RMF 1.0. The profile uses existing `control_framework` contribution relationships with action-level external entries, not an assertion that the actions are normative standalone controls. Its separately pinned review register explicitly declares `source_entry_kind: suggested_action` and `parent_core_role: cross_reference_only`. No inherited Core relationship, action aggregation into Core satisfaction, or automatic action-to-sibling relationship is permitted. G04/G05 must distinguish action entries from Core outcomes, and future pack loaders must retain the companion metadata. The G01 pack shape and original version-1 packs are unchanged.

There is no equivalence, compliance, or coverage-percentage relationship. Each link requires rationale and at least one limitation. The outcome inventory is separate from links so an explicitly in-scope outcome may have no mappings; missing outcomes outside the inventory are *not assessed*, not automatically unmapped or satisfied. A partial link remains partial regardless of how many lab assertions pass.

### Review and provenance

Each mapping carries a review status:

- **draft** — proposed link; may have notes but no claimed reviewer or review date.
- **reviewed** — accepted relationship after source and control-intent review; requires reviewer, calendar date, and notes.
- **rejected** — reviewed but not accepted; requires the same provenance and a reason in notes. Retain it for traceability but do not treat it as an accepted alignment.

The author/reviewer must verify the publisher, specific version, exact entry ID and locator, rationale, and limitations against the source and pinned control catalog. Re-review changed links against updated sources or catalog definitions. Review metadata is a declarative record, not a digital signature or verification of reviewer identity. The validator checks structure and references; it cannot certify source accuracy, reviewer authority or substantive alignment. Synthetic example packs must never be offered as recognized frameworks or included in assurance views. G02 begins with verified NIST source entries; it is separate from the synthetic G01 example.

### Separation from evidence and UI

G04 will join accepted reviewed control-framework links to the existing validated control/scenario/run references and preserve manifest mismatch, error, not-run, untested, partial and unmapped distinctions. Draft and rejected links remain visible only as review context, not accepted coverage. A lab assertion relates to its tested scenario in its recorded environment; it does not prove that a policy, process, enterprise capability, or framework outcome is satisfied. Risk/threat views are separate design traceability, not a compliance score. J11 will consume this typed provenance and preserve those distinctions in diagrams.

**G03 risk-planning clarification:** The OWASP 2026 `risk_taxonomy` pack uses only draft `addresses_risk` relationships. Its separately pinned, offline review/candidate register includes risk-gap discussion and non-executable proposed validation scenarios. Candidate IDs are planning references, never actual lab manifests, assertion IDs, executed runs or evidence. Candidate control IDs must reference draft links for the same risk; allowed/denied expectations and evidence descriptions remain prospective. Risk views must not turn a link, design candidate or passing assertion into a risk score, risk closure or compliance finding, nor infer a different source relationship from a shared native control. G04/G05 and J11 must preserve provenance; implementation of selected candidates requires separate lab work.

The validator consumes UTF-8 JSON from an explicit local CLI path (maximum 2 MiB), checks the bundled schema and current repository-owned catalog (or explicit known archived baseline in historical inspection mode), rejects duplicate keys, unknown fields, unsupported versions, invalid review records, duplicate or unknown IDs, conflicting relationships, and mismatched catalog pins. Each file allows at most 2,000 external entries and 10,000 links. Source URLs are inert HTTPS metadata, not network request targets; validation does not fetch or open them. There are no executable actions, templates, credentials, remote schema references, evidence uploads, Docker operations, or API routes in this contract. Text is display data, not HTML. A future import API must also enforce bounded request bodies, safe storage, revision/conflict handling and explicit trust/review boundaries; it must not treat a successful schema check as permission to execute, fetch a URL or grant access.

The dashboard's `framework_mapping` capability remains false until real framework evidence projection and discovery are implemented. Native Controls, Autopilot and stored evidence are unaffected.

## Validation

Use the [synthetic example revision 2](../../examples/framework-mapping.json), pinned to catalog 0.2; [revision 1](../../examples/framework-mapping-revision-1.json) is preserved and requires `--historical`. Its three invented outcomes demonstrate a many-to-many mapping, an explicit unmapped entry and draft review records. The [validator](../../tools/validate_framework_mapping.py) prints the pack identity and content digest on success, with a nonzero exit code on invalid input.

PowerShell (repository root):

```powershell
.\.venv\Scripts\python.exe -m tools.validate_framework_mapping examples/framework-mapping.json
.\.venv\Scripts\python.exe -m unittest tools.test_framework_mapping -v
```

Bash (repository root):

```bash
.venv/bin/python -m tools.validate_framework_mapping examples/framework-mapping.json
.venv/bin/python -m unittest tools.test_framework_mapping -v
```

The validator uses the existing pinned jsonschema dependency. No new package is needed.

## Alternatives considered

- Add standard-specific fields to every control: rejected because source versions, multiple mappings, reviews and independent releases would change the native control catalog and evidence joins.
- Flatten every taxonomy into a common compliance score: rejected because threat mitigation, risk reduction, control support and observed evidence mean different things.
- Import executable templates or retrieve remote mapping/schema references: rejected in favor of bounded, offline validation. Custom organizational profiles can remain purely declarative in G06.

## Consequences

Framework alignment can evolve independently of the lab runner, while downstream views must explicitly carry mapping and evidence provenance. The pack is an index of reviewed or proposed design relationships, not a certification or evidence store. Versioned digests make mismatched catalogs visible, but do not attest the authenticity of an untrusted mapping pack.


**G03 selected control-framework clarification:** The SP 800-53 Release 5.2.0 draft uses the existing `control_framework` relationship family and exact OSCAL external keys. Published zero-padded labels, XML locations, base/enhancement entry kinds, and parent cross-references are pinned by the accompanying source inventory and review register. A selected inventory is not a full framework assessment: classify omitted families and other unselected entries as outside this authored scope, not N/A or failed. Selected but unlinked entries have their own residual-gap disposition. Base/enhancement links are explicit and independent; never infer inheritance, roll-up, baseline membership, parameter values, or SP 800-53A assessment results. G04–G06 must retain these distinctions rather than treating this pack as the complete SP 800-53 catalog or silently assigning compliance.


**G03 threat-source and lab-design clarification:** ATLAS v2026.11 uses `threat_taxonomy` and draft `potential_mitigation` pairs only. Complete technique ID inventory does not imply complete mapping scope. Distinguish selected linked, selected unlinked and unassessed entries. The separately pinned source inventory retains exact tactic, parent and publisher mitigation edges; these are source metadata, not native mapped controls or transitive relationships. Neither publisher mitigation relationships nor common native control IDs establish efficacy, equivalence, inferred attack paths, cross-framework links or parent/child propagation. The manifest-pinned Lab 01 reading register joins only explicitly authored scenario, native ID and threat pairs and records manifest expectations, never observed run results. Additional defensive candidates are design-only, not manifest IDs, assertion IDs or evidence. G04/G05/J11 must preserve these distinctions; real lab evidence can establish only the actual scoped behavior exercised, not prevention of a named ATLAS technique.
