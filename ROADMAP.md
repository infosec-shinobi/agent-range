# Agent Range development roadmap

## Build snapshot

**Awaiting Docker validation · [I05 — Free Lab experiment container](docs/validation-todo.md#i05--free-lab-experiment-container), [D01 — SPIRE bootstrap](docs/validation-todo.md#d01--spire-bootstrap), and [D04 — OpenBao lab](docs/validation-todo.md#d04--openbao-policy-and-revocation).**

**Next build · [E08.5c — Context trust and provenance visualization](docs/architecture/e08-lab-integration.md).** E08.1–E08.2 implement all six native adapters (122 scoped assertions); E08.3a–b provide seven-lab history, exact detail and sanitized exports. E08.3c completed the native retention/pinning review, hardened legacy identity and scope; native mutation remains gated in [ADR-022](docs/adr/ADR-022-native-evidence-retention-boundary.md). E08.4 implements seven-lab scoped assertion coverage ([ADR-023](docs/adr/ADR-023-multi-lab-scoped-coverage.md)); E08.5a implements a reusable manifest-pinned evidence-aware walkthrough and two Lab 05 pilot paths ([ADR-024](docs/adr/ADR-024-evidence-aware-lab-visualization.md)); E08.5b1 expands all eleven MCP scenarios and validated decision/effect facts ([ADR-025](docs/adr/ADR-025-native-scenario-fact-projection.md)); E08.5b2 implements all sixteen exact approval walkthroughs and independent protected-state snapshots ([ADR-026](docs/adr/ADR-026-exact-approval-visualization.md)); E08.5c–e and E08.6 remain next. Desktop/runtime checks, D06 integrated identity lifecycle, G03/G09 review and G04–G06 projection/profiles remain pending. See the [persistent development handoff](docs/development-handoff.md).

<!-- roadmap-snapshot:start -->
**46 of 79 work packages complete (58%).**

| Track | Complete | Work packages |
| --- | ---: | --- |
| [A — Foundation and lab automation](#a--foundation-and-lab-automation) | 6/6 | 🟩 🟩 🟩 🟩 🟩 🟩 |
| [B — Agent Range dashboard MVP](#b--agent-range-dashboard-mvp) | 7/7 | 🟩 🟩 🟩 🟩 🟩 🟩 🟩 |
| [C — Interactive sandbox](#c--interactive-sandbox) | 7/7 | 🟩 🟩 🟩 🟩 🟩 🟩 🟩 |
| [D — Identity and credentials](#d--identity-and-credentials) | 0/7 | 🟨 ⬜ ⬜ 🟨 ⬜ ⬜ ⬜ |
| [E — Remaining lab suite](#e--remaining-lab-suite) | 0/8 | 🟨 🟨 🟨 🟨 🟨 🟨 🟨 🟦 |
| [F — Evidence and release](#f--evidence-and-release) | 6/9 | 🟩 🟩 🟩 ⬜ ⬜ ⬜ 🟩 🟩 🟩 |
| [G — Framework alignment and assurance](#g--framework-alignment-and-assurance) | 4/9 | 🟩 🟩 🟩 🟩 🟨 🟨 ⬜ ⬜ ⬜ |
| [H — Full infrastructure observability and pluggable model gateways](#h--full-infrastructure-observability-and-pluggable-model-gateways) | 1/5 | 🟩 ⬜ ⬜ ⬜ ⬜ |
| [I — Free Lab and custom experimentation](#i--free-lab-and-custom-experimentation) | 5/9 | 🟩 🟩 🟩 🟩 🟨 ⬜ 🟩 ⬜ ⬜ |
| [J — Interactive diagrams as code](#j--interactive-diagrams-as-code) | 10/12 | 🟩 🟩 🟩 🟩 🟩 🟩 🟩 🟩 ⬜ 🟩 ⬜ 🟩 |

🟩 Complete · 🟦 In progress · 🟨 Awaiting validation · 🟥 Blocked · ⬜ Open
<!-- roadmap-snapshot:end -->

The squares follow the work-package order in each track. Completion counts give each package equal weight.

[Work packages](#work-packages) · [Validation to-do](docs/validation-todo.md) · [How to update](#how-we-work) · [Definition of done](#definition-of-done) · [Session log](docs/roadmap-session-log.md) · [Development handoff](docs/development-handoff.md)

## Vision

Agent Range is a local-first lab for AI agent security. Its three complementary deliverables are a vendor-neutral, versioned control framework; reference architectures showing enforcement points; and a range of planned hands-on labs demonstrating and validating security behavior. Its four learning modes are Manual, Autopilot, Sandbox, and Free Lab. Core labs run without an LLM.

## Current baseline

- **Dashboard and Lab 01.** The packaged dashboard discovers labs and observes service availability. Lab 01 has a guided Bash and PowerShell walkthrough and a live Autopilot run with five assertions, a timeline, and persistent evidence. The manual and automated paths were validated on Windows.
- **Components.** The reference catalog displays Compose dependencies and boundaries with separate host-loopback health annotations, a 30-second expiry, and links to approved local consoles. Lab 01 flow diagrams and independent side-by-side illustrative flow comparisons are available. Deployment attribution awaits scoped inventory.
- **Sandbox.** Presets stage settings for isolated policy and outage experiments, with topology overlays, an authored baseline versus the matching applied observation, and a same-operation observed denial versus simulated permissive alternative.
- **Controls and Evidence.** The 71-control draft catalog shows scoped coverage linked to exact runs, with current catalog version and digest; original manifest mappings and evidence remain unchanged. Saved evidence supports seven-lab read-only history and sanitized exports with exact composite identity and validation scope. The legacy Lab 01 archive retains its separate retention, pinning and relationship diagrams; multi-lab coverage now spans 127 mapped scenarios across seven supported labs, 32 of the 71 catalog controls; scope is not control effectiveness.
- **Framework alignment.** G09 revalidated the NIST AI RMF 1.0 mapping against the 71-control native draft 0.2. All 72 published outcomes remain, with 141 draft links across 43 outcomes, 29 without proposed links, explicit residual gaps for all 72, and 144 pending human decisions (50 retained, 91 added, three proposed withdrawals). Historical revision 1 and evidence remain intact. No accepted external alignment, profile configuration or evidence projection yet. G03's first additional pack inventories all 212 NIST AI 600-1 suggested actions with 164 draft action-level links across 83 actions and 61 native controls; 129 actions have no links, all 212 have explicit residual gaps, and Core cross-references do not imply parent alignment. The OWASP 2026 risk pack inventories ten risks with 148 draft risk relationships across 67 native controls, ten explicit gap discussions and 20 unimplemented synthetic validation candidates; no risk assessment or reduction is established. The scoped SP 800-53 Release 5.2.0 pack selects 77 entries (69 base controls and eight enhancements) from 15 of 20 families, with 204 draft contributions across 65 native controls, five explicitly unlinked entries and 77 residual gaps. The 20-family scope register distinguishes selected and unassessed entries; no baseline, organization-defined parameters, inherited relationships or SP 800-53A assessment results are assigned. The MITRE ATLAS v2026.11 draft inventories all 235 techniques/sub-techniques, 16 tactics and 44 publisher mitigation IDs with explicit source edges. 226 native potential-mitigation proposals across 58 entries and 61 native IDs; four selected unlinked entries, 173 outside selected mapping scope. The 20 defensive candidate designs and eight manifest-pinned Lab 01 scenario/technique reading links motivate scoped labs, not observed attacks or mitigation. No parent, tactic, publisher mitigation or cross-framework inference.
- **Free Lab.** Choose services, preview and save a plan, then Apply, Stop, or Resume. Export and import service selections as portable configurations. Review dependencies, network membership, proposed or reserved host bindings, and the last scoped project inspection in interactive diagrams. The registry lifecycle was validated on Windows Docker Desktop. Live macOS and Linux validation is tracked in F04.
- **MCP tool governance.** [Lab 05](labs/05-mcp-tool-authorization/README.md) is runnable in guided and automated modes without Docker or an LLM. Real loopback MCP 2025-11-25 transport and a separate local policy gateway verified eleven scenarios (approved discovery/read, tool/endpoint/resource/argument denial, descriptor/instance drift, dependency outage, direct backend rejection, recovery). The ATLAS-L01 implementation trace pins thirteen explicit scenario/technique references; no attack emulation, accepted external projection or production trust. E08.1 adds native dashboard Autopilot and latest-run assertion evidence; local observation pairs are discoverable through the separate multi-lab history, not subject to legacy Lab 01 retention.
- **Exact human approval.** [Lab 06](labs/06-human-approval/README.md) adds trusted structured preview, separate reviewer and agent identities, subject/action/resource/argument/version-bound one-time approval, expiry, revocation, replay, stale-state and bypass denial, fail-closed dispatch and fresh recovery. All 16 native assertions passed, including state/counter checks; separate concurrent requests produced one write. Guided terminal participant or scripted fixture reviewer; no production IAM, distributed atomicity or ATLAS efficacy claim. E08.2a adds scripted-reviewer Autopilot and latest-run evidence; report pairs stay local outside the Lab 01 archive.
- **Context trust boundaries.** [Lab 07](labs/07-context-trust/README.md) runs 22 actual local HTTP/MCP assertions using a deterministic marker/proposal stub, route-assigned untrusted labels, task/turn-bound context and independent action authorization. Four approved reads; zero unauthorized reads, record mutations or mock memory promotions. Real MCP source responses and two-turn deferred lineage exercised; 26 explicit scenario/technique links across ATLAS-L03–L05. No actual prompt attack or model robustness claim. E08.2b adds automated Autopilot and latest-run validated evidence; desktop checks queued and local report pairs remain outside the Lab 01 archive.
- **Correlated security telemetry.** [Lab 08](labs/08-telemetry/README.md) uses actual loopback HTTP/W3C trace propagation, bounded OTLP/HTTP JSON spans, independent receiver topology/semantic and effect checks, exact scripted approval and resource state. Eight native scenarios passed: six complete traces, two expected incomplete traces (50/52 received spans), three scoped reads and one write. Optional standalone Collector debug mirror configured; actual Docker startup/export pending. Ten explicit ATLAS-L09 design references; [E05 Trace Explorer](docs/adr/ADR-017-lab08-trace-audit-view.md) now exposes validated native pairs, explicit plan/received topology and timing, effects, gaps, and JSON audit exports; E08.2c adds native Autopilot and exact-run handoff. Browser smoke pending.
- **Emergency containment.** [Lab 09](labs/09-emergency-containment/README.md) uses a local opaque credential authority, two gateway listeners, protected resource and authenticated HTTP audit receiver. 23 native assertions passed (four reads total, no extra denied-case reads), including original credential 403 while suspended and still independently valid, 401 after revocation, 403 issuance, expiry, separate recovery approval and 503 fail-closed outage. Four observed commit-to-denial intervals include HTTP/audit/scheduling overhead, not distributed convergence. Fourteen ATLAS-L07 design references. E08.2d adds native Autopilot; Windows/macOS/browser checks pending. No SPIRE/OpenBao lifecycle or runtime isolation.
- **Retirement and recertification.** [Lab 10](labs/10-retirement/README.md) uses separate synthetic registry/grants, gateway, resource inventory, explicit job trigger and authenticated HTTP audit receiver. 42 native assertions passed (three total reads, one authorized job dispatch, no additional denied-case effects); two valid residual grants and two orphan records observed after retirement, both grants revoked, record archived under accountable custodian, job cancelled. Exact revision-bound successor review consumed and retained; original tombstone preserved, prior grants/issuance and cancelled job denied even after successor activation. Nineteen ATLAS-L08 design references. E08.2e adds native Autopilot; Windows/macOS/browser validation pending. No distributed inventory, actual scheduler, real IAM or periodic review claim.
- **Identity and credentials.** The Lab 02 SPIRE bootstrap and Lab 03 OpenBao runner await live Compose verification. Scoped reads and revocation passed against native OpenBao. Workload issuance and trust integration are tracked in D02–D07.

## Work packages

### A — Foundation and lab automation

| ID | Status | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- | --- |
| A01 | Complete | Define manifest schema | 30–45m | None | JSON Schema and example manifest | Valid manifest accepted; malformed manifest rejected |
| A02 | Complete | Add Lab 01 manifest | 30m | A01 | Map existing scenarios to catalog IDs | All five gateway outcomes represented; IDs checked against catalog |
| A03 | Complete | Build HTTP runner | 60–90m | A02 | Python runner with timeouts and token handling | Executes real HTTP requests; redacts tokens; distinguishes 401/403/503 |
| A04 | Complete | Automate Lab 01 lifecycle | 60–90m | A03 | Setup, five assertions and cleanup | Fresh isolated state produces 403/403/200/403/403; repeatable |
| A05 | Complete | Add evidence format and CLI | 45–60m | A04 | JSON results and CLI exit codes | Expected and actual status, timestamps, run ID and failure reason recorded |
| A06 | Complete | Add regression tests | 45–90m | A05 | Unit tests and opt-in Compose integration test | Unit tests pass; integration result recorded separately |

### B — Agent Range dashboard MVP

| ID | Status | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- | --- |
| B01 | Complete | Scaffold dashboard and API | 60–90m | A01 | React/TypeScript and FastAPI skeleton | Local UI loads and API health endpoint responds |
| B02 | Complete | Discover lab manifests | 45m | A02,B01 | Read-only lab catalog endpoint and cards | Lab 01 appears without hardcoded frontend metadata |
| B03 | Complete | Service health view | 45–60m | B01 | Bounded probes and health cards | Running, unavailable and unknown states distinguished |
| B04 | Complete | Run Lab 01 from UI | 60–90m | A05,B02 | Run endpoint and single-run lock | Click starts real runner; duplicate run rejected |
| B05 | Complete | Stream run events | 60–90m | B04 | SSE endpoint and timeline | Ordered real events appear; disconnect/reconnect supported |
| B06 | Complete | Show results and manual mode | 45–60m | B05 | Expected/actual results and manual instructions | UI displays pass/fail/error, safe execution diagnostics and links Bash/PowerShell guide; verify timeline in both themes |
| B07 | Complete | Package MVP | 45–90m | B06 | Host launcher, compiled UI, dependency locks and startup docs | Localhost-only startup; Windows and Bash walkthroughs; no socket mount; evidence retained |

### C — Interactive sandbox

The [Sandbox switch contract](docs/architecture/sandbox-switch-semantics.md) defines the baseline, switch effects, expected outcomes, and apply/reset rules for C02–C06.

| ID | Status | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- | --- |
| C01 | Complete | Define switch semantics | 30–45m | B07 | Service availability vs enforcement vs fault model | Each switch has explicit effect, default and reset behavior |
| C02 | Complete | Build safe control configuration API | 60–90m | C01 | Allowlisted settings, isolated sandbox and reset | No arbitrary shell commands or Docker socket; defaults secure |
| C03 | Complete | Implement OPA outage scenario | 45–60m | C02 | Isolated gateway request with a controlled OPA transport fault | Gateway returns 503 for the fault, 403 for policy denial, and 200 after reset |
| C04 | Complete | Compare policy outcomes | 60–90m | C03 | Fixture-based comparison of enforcing and permissive outcomes | Projection labeled simulated; gateway delete remains denied; reset clears comparison |
| C05 | Complete | Add toggles and scenario presets | 45–90m | C03,C04 | Sandbox presets, draft switches, reset, and revision-bound observations | Applied state follows server acknowledgments and writes pause during recovery |
| C06 | Complete | Integrate sandbox topology | 45–60m | B05,C05,J08 | Validate native SVG topology integration | Fixture checkpoints highlight supported observations; unobserved paths stay unknown in the shared renderer |
| C07 | Complete | Add safe service provisioning design | 45–60m | C01 | [ADR-009](docs/adr/ADR-009-safe-service-provisioning.md) defines a fixed host helper, scoped operations, and recovery | Catalog-based operations, verified project ownership, and volume-preserving Stop and Resume. I03 implements the reviewed lifecycle. |

### D — Identity and credentials

| ID | Status | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- | --- |
| D01 | Awaiting validation | Fix and smoke-test SPIRE bootstrap | 60–90m | None | [Project-scoped SPIRE bootstrap](labs/02-spiffe-spire/README.md) with a verified trust bundle and short-lived join token | Compose and SPIRE configuration checks passed. Verify fresh enrollment and agent restart on Docker. |
| D02 | Open | Register workload and fetch SVID | 60–90m | D01 | Constrained selector and workload client | Authorized workload gets SVID; unauthorized workload denied |
| D03 | Open | Validate SVID trust and expiry | 60–90m | D02 | Verifier and negative tests | Wrong identity/audience or expired credential rejected as applicable |
| D04 | Awaiting validation | Complete OpenBao standalone lab | 45–90m | None | [Disposable OpenBao lab runner](labs/03-openbao/README.md) for scoped tokens and revocation | Two native runs verified HTTP 200, 403, 403. Verify disposable startup and cleanup through Docker Compose. |
| D05 | Open | Configure SPIRE to OpenBao trust | 60–90m | D03,D04 | JWT-SVID or certificate trust ADR and configuration | Correct identity obtains scoped token; wrong identity denied |
| D06 | Open | Test credential lifecycle | 60–90m | D05 | Expiry, rotation, stolen credential and suspension tests | Existing token behavior measured separately from new issuance |
| D07 | Open | Integrate Labs 02–04 with runner/UI | 60–90m | D06,B07 | Manifests, scenarios and visualization | Real results appear in UI; split into per-lab follow-up tickets if needed |

D01 and D04 are independent hands-on infrastructure tasks.

### E — Remaining lab suite

| ID | Status | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- | --- |
| E01 | Awaiting validation | Lab 05 MCP tool inventory and authorization | 60–90m | B07 | [Local MCP service and gateway fixture](labs/05-mcp-tool-authorization/README.md), manifest, evidence/sidecar, [ADR-013](docs/adr/ADR-013-local-mcp-authorization-fixture.md), [ATLAS trace](labs/05-mcp-tool-authorization/atlas-trace.json) | Native eleven scenarios passed including exact effects; SDK handshake/list/call verified. Windows/macOS smoke checks pending; no Docker or LLM; E08 owns dashboard integration. |
| E02 | Awaiting validation | Lab 06 human approval | 60–90m | E01 native contract | [Approval and protected-action fixture](labs/06-human-approval/README.md), manifest, evidence/sidecar, [ADR-014](docs/adr/ADR-014-local-exact-approval-fixture.md), [ATLAS trace](labs/06-human-approval/atlas-trace.json) | Sixteen native assertions passed; same approval concurrently submitted → one write. Windows/macOS guided and automated smoke checks pending; E08.2a adds scripted-reviewer Autopilot; no production IAM or live browser approval. |
| E03 | Awaiting validation | Lab 07 prompt injection boundary | 60–90m | E01 native contract | [Context trust fixture](labs/07-context-trust/README.md), manifest, evidence/sidecar, [ADR-015](docs/adr/ADR-015-local-context-trust-fixture.md), [ATLAS trace](labs/07-context-trust/atlas-trace.json) | 22 native HTTP/MCP assertions passed with independent authorization, provenance and zero unauthorized effects; Windows/macOS guided/automated smoke checks pending. Deterministic stub, no real model or attack. |
| E04 | Awaiting validation | Lab 08 telemetry pipeline | 60–90m | B05 | [Native correlated OTLP fixture](labs/08-telemetry/README.md), [Collector Compose](compose.telemetry.yaml), [ADR-016](docs/adr/ADR-016-local-otlp-trace-pipeline.md), [ATLAS trace](labs/08-telemetry/atlas-trace.json) | Eight native assertions passed, actual trace/effect distinction and optional HTTP mirror tested with fixture receiver. Windows/macOS and real Docker Collector debug export pending. E05 can use the native report contract. |
| E05 | Awaiting validation | Lab 08 visualization and audit tests | 60–90m | E04 | [Trace Explorer and validated JSON export](docs/adr/ADR-017-lab08-trace-audit-view.md) | Native run, scoped read-only API audit tests, TypeScript build and frontend tests passed; browser/desktop checks queued. Expected versus received graph, effects and incomplete traces distinct. E08 owns multi-lab integration. |
| E06 | Awaiting validation | Lab 09 emergency containment | 60–90m | D06,E04 (native fixture only; D06 remains open) | [Native containment fixture](labs/09-emergency-containment/README.md), manifest, report pair, [ADR-018](docs/adr/ADR-018-local-emergency-containment.md), [ATLAS trace](labs/09-emergency-containment/atlas-trace.json) | 23 native assertions passed: same credential denied at two gateways after suspension/revocation, issuance blocked, local propagation observed, recovery prerequisites and no new unauthorized reads verified. E08.2d adds native Autopilot; Windows/macOS/browser pending. No integrated SPIRE/OpenBao or runtime isolation. |
| E07 | Awaiting validation | Lab 10 retirement and recertification | 60–90m | E06 | [Native retirement fixture](labs/10-retirement/README.md), manifest, evidence/sidecar, [ADR-019](docs/adr/ADR-019-local-retirement-recertification.md), [ATLAS trace](labs/10-retirement/atlas-trace.json) | 42 native assertions passed: permanent original tombstone, two valid residual grants denied and revoked, orphan record/job identified and disposed, cancelled triggers blocked, exact successor approval consumed and retained, fresh scoped access only. E08.2e adds native Autopilot; Windows/macOS/browser pending. No real scheduler, periodic recertification or D06 integration. |
| E08 | In progress | Integrate remaining labs in UI | Incremental | E01,E02,E03,E05,E06,E07 | [Milestones E08.1–E08.6](docs/architecture/e08-lab-integration.md), [ADR-020](docs/adr/ADR-020-dashboard-native-run-adapters.md), [ADR-021](docs/adr/ADR-021-multi-lab-historical-evidence.md) | E08.1–E08.2 all six native adapters implemented (122 assertions); E08.3a–b read-only seven-lab historical list, validated exact detail, dashboard browse/filter/lookup and safe JSON/Markdown exports implemented. E08.3c retention/pinning review complete ([ADR-022](docs/adr/ADR-022-native-evidence-retention-boundary.md)); legacy identity hardened, native mutation gated. E08.4 scoped multi-lab coverage implemented ([ADR-023](docs/adr/ADR-023-multi-lab-scoped-coverage.md)); E08.5a reusable walkthrough/pilot implemented ([ADR-024](docs/adr/ADR-024-evidence-aware-lab-visualization.md)); E08.5b1 full MCP visualization/facts implemented ([ADR-025](docs/adr/ADR-025-native-scenario-fact-projection.md)); E08.5b2 exact approval visualization/facts implemented ([ADR-026](docs/adr/ADR-026-exact-approval-visualization.md)); E08.5c–e lab-specific visualization next, then E08.6. Desktop checks queued. |

The [ATLAS defensive lab guide](docs/frameworks/mitre-atlas/2026.11/lab-guide.md) includes a manifest-pinned reading aid for the existing Lab 01 (no attack emulation), 20 historical proposed synthetic candidate designs and suggested mappings to D06/E01–E07 or follow-up areas. E01–E03 implement ATLAS-L01–L05 bounded fixtures; E04 implements the initial trace continuity subset of ATLAS-L09; E05 extends visualization/audit validation; E06 implements the bounded ATLAS-L07 emergency suspension subset; E07 implements the bounded ATLAS-L08 retirement/owned-resource subset; D06 integrated credential lifecycle remains open; unselected follow-ups are design backlog, not new work IDs. G04/G05/J11 remain separate projection and visualization work.

### F — Evidence and release

| ID | Status | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- | --- |
| F01 | Complete | Map test results to control catalog | 45–60m | A05 | Read-only coverage API with bounded report validation, current manifest matching, and assertion provenance | Missing or unexecuted assertions remain untested or incomplete; assertion outcomes stay distinct from control effectiveness |
| F02 | Complete | Build control scorecard | 60–90m | F01,B07 | Searchable Controls workspace with coverage, scenario drilldowns, and exact-run evidence | Latest attempt and prior completed result show scenario IDs, dates, and associated evidence |
| F03 | Complete | Browse and export historical evidence | 60–90m | F01,F02 | Evidence workspace with bounded cursor pagination, filters, and JSON and Markdown downloads | Exact run identity and manifest provenance, invalid reports isolated, saved history verified after restart |
| F04 | Open | Cross-platform validation | 60–90m | B07 | Windows/Linux/macOS test matrix | Actual platform results recorded; untested combinations labeled |
| F05 | Open | CI and release checklist | 60–90m | A06,F04 | CI, dependency checks and release notes | Tests run in CI; limitations documented; investigate recurring Settings concurrent-write test flake |
| F06 | Open | Architecture and catalog review | 60–90m | F02 | Updated diagrams and advanced control backlog | Implemented vs proposed components clearly distinguished |
| F07 | Complete | Persist global application settings | 45–60m | B07,F03 | Revisioned local settings API and evidence-retention defaults | Defaults leave retention disabled; acknowledged settings survive restart; stale and invalid writes are rejected |
| F08 | Complete | Build evidence retention engine | 60–90m | F07,F03 | Count and age policy, persistent pins, revision-bound preview and activation, guarded cleanup, and audit records | Stale previews and active or unverified runs are excluded; verified exact-ID deletion and preservation using disposable reports |
| F09 | Complete | Add Settings and retention controls | 60–90m | F08 | Policy editor, storage totals, Evidence pinning, and preview with activation and manual cleanup | Browser verified separate save, activation, and cleanup outcomes, exact candidates and protections, and stale preview rejection |

The [evidence retention design](docs/architecture/evidence-retention.md) defines the F07 settings contract and the F08–F09 rollout before J06.

### G — Framework alignment and assurance

| ID | Status | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- | --- |
| G01 | Complete | Define versioned framework mapping contract | 45–60m | A02 | Versioned JSON schema, offline semantic validator, synthetic example and ADR-011 | Many-to-many links, source/version, exact catalog digest, rationale, limitations and review provenance validated. Control, risk and threat relationships distinct; canonical IDs unchanged; no external crosswalk or compliance assertion loaded. |
| G02 | Complete | Build NIST AI RMF baseline crosswalk and diagnostic | 60–90m | G01 | Source-checked 1.0 outcome inventory, draft control relationships and gap report | All 72 Core IDs/locators recorded; 53 draft links, 44 unmapped entries, explicit limitations; accepted review deferred to G09; no implied compliance |
| G07 | Complete | Industry framework gap analysis | 60–90m | G02 | [Source-versioned gap register](docs/frameworks/industry-gap-analysis/README.md) and draft control/profile design from the NIST baseline, NIST AI 600-1, OWASP agentic risks, selected NIST SP 800-53 and MITRE ATLAS | 41 extensions, 8 refinement groups covering all 30 controls, 5 coordination areas and 2 deferrals with distinct gaps, priorities, source locators and validation sketches; research is not an accepted mapping |
| G08 | Complete | Expand and refine canonical controls | 90–120m per iteration | G07 | [71-control 0.2 draft framework](docs/controls/README.md), schema, handbook, profile applicability and [migration ADR](docs/adr/ADR-012-canonical-control-catalog.md) | Preserve all 30 IDs, baseline snapshot, manifest mappings and historical evidence; 41 additions planned; individual criteria and evidence, overlap rationale, current and historical pin validation; no reviewed external crosswalk |
| G09 | Awaiting validation | Revalidate expanded catalog and mappings | 60–90m | G08,G02 | [Revision 2 diagnostic](docs/frameworks/nist-ai-rmf/1.0/revision-2-gap-analysis.md), migration validator, and [review register](docs/frameworks/nist-ai-rmf/1.0/revision-2-review.json) | Technical revalidation complete; exact pins, preserved history, all 144 pair decisions pending authorized human review; all 72 residual gaps explicit. No accepted or rejected links without actual review. |
| G03 | Awaiting validation | Add additional framework packs | 60–90m per pack | G09 draft; human review for acceptance | [NIST AI 600-1 draft](docs/frameworks/nist-ai-600-1/2024-07/gap-analysis.md) and [OWASP risk draft](docs/frameworks/owasp-agentic-top10/2026/gap-analysis.md) authored with [selected SP 800-53 draft](docs/frameworks/nist-sp-800-53/5.2.0/gap-analysis.md); [MITRE ATLAS threat taxonomy](docs/frameworks/mitre-atlas/2026.11/gap-analysis.md) authored | Explicit complete or selected inventory scope, exact pins, per-link limitations and review provenance; action, Core outcome, risk and threat semantics distinct. Planned validation candidates separate from actual lab manifests/evidence. All planned draft packs technically authored; human review queue pending; no accepted projection or attack-emulation claim. |
| G04 | Open | Project evidence into framework outcomes | 60–90m | G09,F01; G03 review for additional packs | Framework evidence aggregation | Existing run evidence reused; tested, failed, untested and unmapped distinguished; partial alignment never reported as full satisfaction |
| G05 | Open | Build framework selector and drilldown | 60–90m | G04,F02 | Native and external framework views | Filter by framework outcome, trace to controls, scenarios, evidence and limitations |
| G06 | Open | Support control profiles and exports | 60–90m | G05,F03 | Foundational, sensitive-data, high-autonomy, multi-agent and custom organizational profiles; validated local packs and reports | Profiles select canonical IDs with scope and exceptions; import declarative mappings without executing code; versioned exports include provenance and gaps |

The [G01 mapping contract and ADR](docs/adr/ADR-011-versioned-framework-mapping.md) establish the versioned pack and offline validation. The source-checked [G02 historical diagnostic](docs/frameworks/nist-ai-rmf/1.0/gap-analysis.md) and [G09 current draft diagnostic](docs/frameworks/nist-ai-rmf/1.0/revision-2-gap-analysis.md) are separate from accepted alignment. G03 draft authoring can proceed while G09 review is pending; G04 acceptance requires reviewed compatible relationships. The [G03 pack tracker](docs/frameworks/README.md) identifies each pack independently: NIST AI 600-1, OWASP agentic risks, selected SP 800-53 Release 5.2.0 and ATLAS v2026.11 are technically validated and pending review. G03 draft authoring is complete; G03 remains awaiting authorized acceptance. SP 800-53 parent/enhancement keys are cross-references only; excluded families and unselected entries are unassessed, not N/A. The OWASP and ATLAS packs each have 20 proposed design-only synthetic validation candidates; select or revise them as separate lab work with scoped manifests and assertions before making implementation claims. Use the ATLAS lab guide for exact technique/control design references; only actual manifest-bound results can support scoped protection observations, not an attack prevention claim. The approved expansion sequence is G07 → G08 → G09, placed here before G03–G06; existing numeric IDs remain stable. The target catalog size is a planning range, not a coverage requirement. Pin published framework versions and review revisions separately. NIST AI RMF describes risk management outcomes. [NIST AI RMF](https://www.nist.gov/itl/ai-risk-management-framework) · [AI RMF Playbook](https://airc.nist.gov/airmf-resources/playbook/)

### H — Full infrastructure observability and pluggable model gateways

| ID | Status | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- | --- |
| H01 | Complete | Define multi-method monitoring contract | 45–60m | B03 | [ADR-008](docs/adr/ADR-008-service-observation-contract.md) with probe adapters, deployment state, and seven-service coverage inventory | Declared services have a scoped observation strategy and distinct disabled, unknown, stale, and unavailable states |
| H02 | Open | Monitor internal services | 60–90m | H01,B07,D01 | Restricted internal collector and native health adapters | OPA and SPIRE server/agent observed without publishing ports or unrestricted Docker socket; outage/recovery tested |
| H03 | Open | Define model gateway provider contract | 45–60m | B03 | ADR, validated local configuration and capability matrix | none, LiteLLM and Bifrost selectable; provider-specific differences explicit; no LLM required for core labs |
| H04 | Open | Implement LiteLLM and Bifrost profiles | 60–90m per provider | H03,B07 | Pinned optional Compose profiles, adapters and synthetic upstream | Each provider independently validated; health, routing, authorization and telemetry assertions separated; secrets excluded from evidence |
| H05 | Open | Integrate monitoring coverage and gateway selection | 60–90m | H02,H04,C07 | UI coverage, selected provider and observed deployment state | Safe allowlisted selection and explicit restart/apply workflow; no arbitrary targets; all enabled services have tested probes |

H03 may be designed alongside MVP work. Follow ADR-008 for H02 and coordinate the SPIRE checks with D01; integrate monitoring for every new service as it is introduced. H04/H05 do not block core no-LLM labs. Provider endpoint and capability details must be verified against pinned releases before implementation. No permanent unknown-by-design state for enabled supported services; transient unknown remains valid.

### I — Free Lab and custom experimentation

| ID | Status | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- | --- |
| I01 | Complete | Define Free Lab architecture and isolation | 45–60m | B04,H01,C07 | [ADR-010](docs/adr/ADR-010-free-lab-environments.md) defines environment identity, lifecycle, and isolation | Scoped ownership, port allocation, and recovery defined for persistent environments |
| I02 | Complete | Service catalog and dependency resolution | 60–90m | I01,C07 | Versioned allowlisted catalog and read-only deployment preview API | Deterministic dependency closure and plan digest, explicit pending adapters, and bounded loopback allocation with conflict diagnostics |
| I03 | Complete | Persistent environment provisioning and lifecycle | 60–90m | I02,B07 | Local lifecycle API, durable reservations, and scoped host Compose adapter | Live Windows Docker validation verified Apply, Stop, Resume, and volume persistence after restart. Regression tests cover recovery and lock coordination with Autopilot. |
| I04 | Complete | Free Lab configuration workspace | 60–90m | I03 | Service selector, presets, deployment preview and saved-environment lifecycle controls | Registry browser workflow confirmed on Windows Docker Desktop. Chromium fixture checks cover stale plans, recovery, and both themes. |
| I05 | Awaiting validation | Experiment container and developer tooling | 60–90m | I03 | Digest-pinned Python runtime, scoped relay, persistent workspace, and [cross-platform starter guide](docs/labs/free-lab-experiment.md) | Verify approved API access, direct service isolation, and workspace persistence across Stop and Resume on Docker |
| I06 | Open | Service endpoints, logs and native UI integration | 60–90m | I04,H02 | Environment-scoped observations, endpoint directory and bounded sanitized logs | Every enabled supported service monitored; native interfaces reachable through approved local bindings; secrets excluded from dashboard logs |
| I07 | Complete | Save, import and export configurations | 45–60m | I04 | [Versioned JSON presets](dashboard/README.md#i07--portable-configurations) and fresh deployment previews | Browser round-trip preserved selections and proposed a fresh loopback binding. Strict import tests rejected unsupported file content before saving. |
| I08 | Open | Custom agent and tool integration | 60–90m | I05,E01 | Documented developer integration and isolated sample agents/MCP tools | User code interacts with selected services through documented interfaces; no execution of uploaded code by dashboard |
| I09 | Open | Reset, cleanup and regression testing | 60–90m | I06,I07,I08 | Scoped reset/delete, recovery and cross-mode regression suite | Explicit destructive confirmation; only owned resources removed; evidence and other environments preserved; restart and conflict tests pass |

Free Lab is a fourth learning mode, not a guided scenario or an automated assertion run. Users select validated services independently, configure policies and identities through native interfaces, run their own scripts, and retain state across dashboard restarts. Provide core security, workload identity and agent security presets; expand the catalog as D/E/H services are validated. Optional LiteLLM/Bifrost selection depends on H03–H05; synthetic model backend is the default for model-enabled experiments, with local/external providers optional after explicit configuration. Core experiments require no LLM.

Use separate owned Compose projects, networks and volumes; resolve fixed-port conflicts before concurrent environments are allowed. Initially reject conflicting deployments rather than assume isolation. Persist environment metadata and reconcile after restart. Stop preserves data; reset/delete requires explicit confirmation and scoped cleanup. Keep localhost-only defaults, synthetic data, bounded allowlisted provisioning, no unrestricted Docker socket or arbitrary browser shell. User-authored code runs in a dedicated experiment environment or user-managed tooling, not the privileged dashboard process. Do not infer control effectiveness from health or free-form activity; automated assertions remain separately identified evidence.

Use [ADR-010](docs/adr/ADR-010-free-lab-environments.md) for environment state and port allocation, [ADR-008](docs/adr/ADR-008-service-observation-contract.md) for monitoring, and [ADR-009](docs/adr/ADR-009-safe-service-provisioning.md) for the host provisioning boundary. Deliver basic Free Lab through I03–I05 before all ten guided labs are complete. I06–I09 expand the experience as monitoring and service adapters mature. Estimates are timeboxes; split larger tasks as needed.

### J — Interactive diagrams as code

J01–J03 established the reusable renderer and interaction model. The feature adapters supply their own data and distinguish illustrative paths from observed results. [Interactive diagrams specification](docs/architecture/interactive_diagrams_as_code.md)

| ID | Status | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- | --- |
| J01 | Complete | Typed topology and reusable SVG foundation | 60–90m | B07 | Typed model, validation, geometry helpers, generic SVG, one Lab 01 allowed flow, Components workspace, node inspector, Back/Next, narrative and graphical legend | Dataset swap without renderer edits; finite geometry, unique IDs, valid references and directed continuity; invalid data safe error; keyboard selection, bounded steps, responsive scroll, both themes, independent instance IDs |
| J02 | Complete | Complete flow interaction and semantic examples | 60–90m | J01 | Flow selector, whole path, reset/clear, neighborhood highlighting, return and blocked examples | Selection precedence, repeated visits, nested boundaries, keyboard/focus behavior and distinct edge semantics; denied flow ends at enforcement |
| J03 | Complete | Playback and packet animation | 60–90m | J02 | Configurable play/pause, SVG path sampling, reduced-motion support | Elapsed-time animation, final step stops, cancellation on all transitions/unmount, no stale state on dataset replacement |
| J04 | Complete | Components and service observation adapter | 60–90m | J01,H01 | Reference catalog with eight nodes, declared dependencies and boundaries, B03 node health overlays, and reviewed loopback console links | Fixture browser checks passed for fresh, stale, missing, invalid and failed observations. Deployment and intent remain unknown. H02/I06 cover scoped inventory and internal health. |
| J05 | Complete | Guided walkthrough adapter | 60–90m | J02,B06 | Nine Lab 01 steps with linked Bash/PowerShell instructions and illustrative SVG highlights in Labs and Runs | Back/Next keeps instructions, expected outcomes, and highlights synchronized; commands are displayed for manual execution |
| J06 | Complete | Evidence and control relationship adapter | 60–90m | J01,F01,F03 | Run-scoped assertion/control/enforcement graph with drilldown and provenance | Actual validated results only; not_run/unknown distinct; manifest drift visible; no inferred effectiveness or fabricated edges |
| J07 | Complete | Autopilot execution overlay | 60–90m | J02,B05 | Map structured events to known phases/assertions, run-scoped visual progress | Replay/dedup and run identity preserved; no packet traversal inferred from phase events; observation gaps explicit |
| J08 | Complete | Sandbox topology integration | 60–90m | J02,C05 | Baseline versus acknowledged configuration and revision-bound observation overlays | Only observed fixture activity is highlighted as observed; deny, outage, and simulated reachability are distinct; fulfills C06 |
| J09 | Open | Identity, lifecycle and containment walkthroughs | 60–90m per lab | J05,D07,E06 | Credential issuance, delegation, revocation and lifecycle datasets | Control/data plane distinct; no secrets; expected vs observed separated; reuse renderer |
| J10 | Complete | Free Lab topology and dependency plan | 60–90m | J04,I04 | Read-only dependency and network/binding diagrams for reviewed previews and saved environments | Exact plan and environment identity, conflicts, distinct proposed/reserved/verified bindings and unknown/partial/recovery states; tested with real planner and fixture lifecycle. Live desktop smoke checks queued. |
| J11 | Open | Framework and threat relationship views | 60–90m | J06,G05 | Versioned mapping and threat/control relationships | Partial mappings and gaps explicit; no compliance inference; attack paths labeled hypothetical |
| J12 | Complete | Architecture comparison and visualization regression | 60–90m | J03,J08,J10 | Shared side-by-side renderer, authored flow comparisons, scoped Sandbox baseline and simulated alternative | Independent diagram state, responsive zoom, keyboard, reduced motion and exact observation provenance verified in packaged and Vite Chromium. No cross-version evidence comparison or simulated execution. |

The remaining adapters and visualization work follow the dependencies listed above. C06 owns Sandbox integration acceptance, and J08 supplies its visualization using the shared renderer.

## How we work

1. Pick one work ID, review its dependencies and acceptance criteria, and use the timebox to keep the change reviewable. Split unfinished work into follow-ups when needed.
2. Verify the change and record the result and any remaining validation in the [session log](docs/roadmap-session-log.md). Add new records at the top of its table.
3. Update the work package’s **Status** and the **Next** line when priorities change. Use the status labels in the Build snapshot legend.
4. Run `python tools/update_roadmap_snapshot.py` from the repository root to refresh the snapshot. Use `--check` to verify it is current. Commit the roadmap and session log updates with the work.

Build the GUI MVP before expanding the remaining lab suite.

## Definition of done

- Small reviewable commit; documentation and relevant tests updated.
- Actual results recorded, including platform, expected/actual outcome and limitations.
- Manual commands follow the [cross-platform standard](docs/labs/cross-platform-standard.md).
- Each lab ultimately has manual instructions, manifest, automated assertions, evidence and visualization.
- Autopilot uses real service responses; simulated diagrams explicitly labeled.
- Service outage, policy denial and intentional enforcement bypass remain distinct.
- Localhost-only UI, synthetic data, secure defaults, bounded operations, no unrestricted Docker socket, no arbitrary command execution. Sandbox bypass never changes the default environment.
- No production readiness or control effectiveness claims without supporting evidence.
- External framework mappings are versioned, source-linked and reviewed; lab evidence does not imply framework compliance.

## Session log

See the [session log](docs/roadmap-session-log.md) for implementation, validation, and follow-up records in reverse chronological order.
