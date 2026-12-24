# F06 — Architecture and canonical catalog review

Review date: 2026-12-24. Baseline implementation: [90ec76a](https://github.com/infosec-shinobi/agent-range/commit/90ec76a362f8133abe4e0b1507b89685bb4dd3c2).

This is an internal technical architecture and **design-coverage** review,
not an external framework review, a production assessment, an observed
deployment, a maturity score or a release. Every mapped control remains
subject to the complete positive/negative criteria in the [canonical
catalog](../controls/control-catalog.md), applicability and evidence review.
An unmapped control has no scenario in the seven current dashboard
contracts; it may still have manual guidance, infrastructure scaffolding,
or separate regression/standalone evidence outside these contracts.

## Implementation inventory

| Capability / boundary | Implemented scope | Not established / follow-up |
| --- | --- | --- |
| Registry, identity and policy | Lab 01 [Compose](../../compose.yaml), [control API](../../services/control-api/app.py), [OPA policy](../../policies/agent.rego), [shared gateway](../../agent_range_gateway.py). SQLite lifecycle state, Keycloak JWT/JWKS, independent policy decision, synthetic response. | Current container acceptance F05; no enterprise inventory/risk review, independent resource API, integrated workload identity or user delegation. |
| Workload trust and secrets | Separate [SPIRE](../../compose.identity.yaml) scaffold and [OpenBao](../../compose.secrets.yaml) dev fixture. Standalone OpenBao scoped-policy checks recorded historically. | D01/D04 real Docker acceptance; D02–D06 actual workload identity, broker integration and lifecycle. Not connected to Lab 01. |
| MCP and protected mutations | [Lab 05](../../labs/05-mcp-tool-authorization/README.md) real local MCP HTTP fixture and [Lab 06](../../labs/06-human-approval/README.md) exact transaction-bound approval and independently checked mutation state. | E01/E02/E08 desktop validation; no enterprise tool catalog, distributed approval service or operational human participation in Autopilot. |
| Context and memory | [Lab 07](../../labs/07-context-trust/README.md) deterministic trust/provenance fixture, independent authorization and effect checks. | No real LLM, long-term memory system, production DLP or robustness/attack prevention measurement. |
| Telemetry, investigation and response | [Lab 08](../../labs/08-telemetry/README.md) local correlated OTLP fixture and Trace Explorer. [Lab 09](../../labs/09-emergency-containment/README.md) and [Lab 10](../../labs/10-retirement/README.md) separate local authority, revocation, retirement and reconciliation fixtures. | Real Collector mirror acceptance; integrated IAM/runtime containment, continuous alerting, incident investigation and periodic review. H02 and D06. |
| Dashboard execution and evidence | [Adapters](../../dashboard/backend/run_adapters.py), [multi-lab coverage](../../dashboard/backend/multi_lab_coverage.py), [history](../../dashboard/backend/multi_lab_history.py); seven runnable contracts; native cancellation and read gates. Legacy Lab 01 pin/retention separate from native history. | No automatic native evidence deletion/pinning, framework evidence projection or production effectiveness assertion. E08 desktop acceptance and G04–G06 review gates. |
| Sandbox / Free Lab | [Sandbox](../../dashboard/backend/sandbox.py) isolated synthetic policy experiments; [Free Lab](../../dashboard/backend/free_lab.py) persistent owned environment configuration, lifecycle and preview; [experiment guide](../labs/free-lab-experiment.md). | Comparison projections are not actual enforcement. I05 actual isolated experiment Docker validation; I06–I09 endpoint/log/access/cleanup integration. |
| Model, peer and enterprise governance | Catalog design objectives, candidate products and profiles. | H03–H05 model gateway selection, routing and observations; multi-agent trust, production orchestration, runtime and assurance controls remain design/advanced backlog. No integrated OpenFGA, PostgreSQL registry, Loki/Tempo/Grafana stack or model-provider route shipped in core labs. |

The [reference architecture](reference-architecture.md) provides separate
diagrams for the implemented Lab 01 Compose design, native dashboard paths
and proposed enterprise pattern. The latter is deliberately not labeled
as the shipped topology.

## Manifest design inventory

Catalog 0.2 SHA-256: `5ea3714b1d6a62c130abd5b23d4b72859d6f94c9e627a38efe8b663ce6d105a6`.
Validated via the actual seven-adapter contract loader: **71 canonical controls, 127 authored scenarios, 32 controls with at least one scenario, 39 without one, 301 distinct control–scenario links.**

| Lab | Authored scenarios | Distinct mapped controls | Manifest SHA-256 |
| --- | ---: | ---: | --- |
| lab-01 | 5 | 6 | `22507262a3a9c4e92d035dea38288b573f12b418920f9aacfe84eb12ae5f7335` |
| lab-05 | 11 | 8 | `de2b77cd261edfa94ad038c8aa9a6708e9569dbfa47c57806c69dfecba95364f` |
| lab-06 | 16 | 8 | `73fbce7646f6dc38e2599841274b1dccfcd561e4d100f7aa88f4ca1c2db8e990` |
| lab-07 | 22 | 11 | `cdff71d871a327e75f078d0727a9f7eed3994ad1ce83db955ef59b4dfe4fdae6` |
| lab-08 | 8 | 8 | `c535d064477489f397fa818d1a6b90f46f6562451eb5f60fc15acaf1aa929016` |
| lab-09 | 23 | 11 | `df44f59859c46281860bc3530f8d7c8e6b1301935effe64e34a0f85d67092cbe` |
| lab-10 | 42 | 11 | `9edb37b23fffe4deebf5d1f5a9e97650bd7de4ec9760be7f3eed1d73e03e9ed0` |

Domain inventory below partitions the native catalog. The scenario-link column counts composite (lab, scenario, control) links, not assertions passed or individual controls proven effective. The static catalog lab-status field is design provenance, not runtime coverage.

| Domain | Catalog controls | With scenario | Without scenario | Scenario links | Unmapped IDs |
| --- | ---: | ---: | ---: | ---: | --- |
| REG — Registry and governance | 6 | 2 | 4 | 17 | REG-02, REG-03, REG-05, REG-06 |
| IAM — Identity and trust | 7 | 3 | 4 | 19 | IAM-01, IAM-02, IAM-05, IAM-06 |
| AUTH — Authorization | 7 | 5 | 2 | 87 | AUTH-05, AUTH-06 |
| RUN — Runtime and supply chain | 6 | 0 | 6 | 0 | RUN-01, RUN-02, RUN-03, RUN-04, RUN-05, RUN-06 |
| TOOL — Tool and data security | 8 | 5 | 3 | 37 | TOOL-03, TOOL-07, TOOL-08 |
| OBS — Observability | 6 | 3 | 3 | 20 | OBS-03, OBS-04, OBS-05 |
| IR — Incident response | 5 | 3 | 2 | 21 | IR-04, IR-05 |
| LIFE — Lifecycle management | 5 | 4 | 1 | 60 | LIFE-02 |
| MOD — Model security | 5 | 1 | 4 | 3 | MOD-01, MOD-02, MOD-03, MOD-05 |
| MEM — Memory and context security | 4 | 3 | 1 | 23 | MEM-04 |
| AUTO — Autonomy and human oversight | 4 | 3 | 1 | 14 | AUTO-03 |
| MULTI — Multi-agent security | 4 | 0 | 4 | 0 | MULTI-01, MULTI-02, MULTI-03, MULTI-04 |
| ASSUR — Security assurance | 4 | 0 | 4 | 0 | ASSUR-01, ASSUR-02, ASSUR-03, ASSUR-04 |
| **Total** | **71** | **32** | **39** | **301** | |

Do not interpret the fraction 32/71 as risk reduction or compliance. A
mapped control may have only a narrow negative case; native simulated
authorities are not production IAM; an actual run can fail, be missing,
or produce incomplete evidence. Use the current
[scoped evidence endpoint](../../dashboard/backend/multi_lab_coverage.py)
for observed run outcomes, not this point-in-time table. Source hashes
must be recalculated if the catalog or manifests change.

## Advanced control backlog

Priorities below are a **technical recommendation**, not new formal
roadmap IDs or accepted external mapping decisions. All 39 controls
without a dashboard scenario are assigned once. Product/service
candidates do not imply supported functionality. Build scoped fixtures
and evidence first, review mappings separately, and preserve existing
canonical IDs.

| Priority / workstream | Canonical IDs without a current scenario | Candidate follow-up and scoped positive / negative design |
| --- | --- | --- |
| P1 Workload identity and delegation | IAM-01, IAM-02, IAM-05, IAM-06, AUTH-06 | D02–D06 and future user delegation. Admit an enrolled, audience-bound workload; reject wrong workload/audience, broader delegated authority or use outside the original task. Separate actual SPIRE/OpenBao integration from synthetic identity. |
| P1 Model governance | MOD-01, MOD-02, MOD-03, MOD-05 | H03–H05 plus explicit evaluation design. Allow approved route/version; deny unapproved provider/route/config change; use a synthetic upstream before any real model assessment. |
| P1 Runtime and confinement | RUN-02, RUN-03, RUN-05 | I05/I08 and advanced runtime testing. Permit approved relay and scoped workspace; verify denied direct network path and no access outside owned boundary. No unrestricted dashboard code execution. |
| P1 Software supply chain | RUN-01, RUN-04 | F05 and later scoped scenario design. Verify approved artifact provenance/inventory and refuse mismatched digest or unreviewed dependency. CI audits are not manifest control assertions. |
| P2 Governance and periodic review | REG-02, REG-03, REG-05, REG-06, LIFE-02, ASSUR-04 | Advanced registry and review workflow. Permit independently approved owner/use/risk/supplier record; refuse missing or expired review; preserve evidence of exception decisions. Human review stays separate from automated fixtures. |
| P2 Contextual and data policy | AUTH-05, TOOL-03, TOOL-07, TOOL-08, MEM-04 | Extension of E01/E03, document destination and memory policy. Allow permitted context/data/destination, reject out-of-scope record or egress; independently verify redaction, deletion and no unauthorized effects. |
| P2 Operations and recovery | OBS-03, OBS-04, OBS-05, IR-04, IR-05, RUN-06 | H02, E04–E07 extensions and evidence review. Detect drift/fault/alert condition, capture evidence, verify bounded fallback and downstream reconciliation; prevent false-success from missing telemetry. Existing retention engine is legacy evidence storage, not proof of enterprise retention policy. |
| P2 Autonomy budgets | AUTO-03 | Advanced bounded executor fixture. Allow within budget; halt or deny excess iterations/resources, verify no further protected effects. |
| P2 Multi-agent trust | MULTI-01, MULTI-02, MULTI-03, MULTI-04 | New scoped peer-agent and delegation fixtures after D06. Authenticate permitted peers and integrity-bound messages, reject unauthorized handoff; independent failure containment and no unauthorized downstream effects. |
| P3 Assurance process | ASSUR-01, ASSUR-02, ASSUR-03 | G04–G06 after human mapping review and future assurance-specific tests. Record reviewed threat model, scoped test results and freshness; reject unknown/stale evidence as assessment proof. No automatic compliance assertion. |

For the 32 mapped controls, retain exact-scenario provenance and review
whether positive/negative criteria and evidence are sufficient for the
specific deployment. Do not promote the current draft catalog status
or mark any control effective based on a mapping alone.

### Reproduce the inventory

In a pinned host venv, run the existing contract check (no services or
customer evidence accessed):

```bash
python -m tools.validate_control_catalog
python -c "from dashboard.backend.multi_lab_coverage import load_contracts; c=load_contracts(None); links={(i,s.id,k) for i,v in c.items() for s in v.scenarios.values() for k in s.controls}; print(len(c),sum(len(v.scenarios) for v in c.values()),len({k for _,_,k in links}),len(links))"
```

Expected for the reviewed hashes: seven contracts, 127 scenarios, 32
mapped controls, 301 links. The same commands work in PowerShell. These
load the actual validated manifest and adapter contracts, not the
historical catalog design labels.
