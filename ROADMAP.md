# Agent Range development roadmap

## Build snapshot

**Next · I05 — Experiment container and developer tooling.** Provide an isolated runtime and starter scripts for interacting with enabled Free Lab services.

<!-- roadmap-snapshot:start -->
**38 of 76 work packages complete (50%).**

| Track | Complete | Work packages |
| --- | ---: | --- |
| [A — Foundation and lab automation](#a--foundation-and-lab-automation) | 6/6 | 🟩 🟩 🟩 🟩 🟩 🟩 |
| [B — Agent Range dashboard MVP](#b--agent-range-dashboard-mvp) | 7/7 | 🟩 🟩 🟩 🟩 🟩 🟩 🟩 |
| [C — Interactive sandbox](#c--interactive-sandbox) | 7/7 | 🟩 🟩 🟩 🟩 🟩 🟩 🟩 |
| [D — Identity and credentials](#d--identity-and-credentials) | 0/7 | ⬜ ⬜ ⬜ ⬜ ⬜ ⬜ ⬜ |
| [E — Remaining lab suite](#e--remaining-lab-suite) | 0/8 | ⬜ ⬜ ⬜ ⬜ ⬜ ⬜ ⬜ ⬜ |
| [F — Evidence and release](#f--evidence-and-release) | 6/9 | 🟩 🟩 🟩 ⬜ ⬜ ⬜ 🟩 🟩 🟩 |
| [G — Framework alignment and assurance](#g--framework-alignment-and-assurance) | 0/6 | ⬜ ⬜ ⬜ ⬜ ⬜ ⬜ |
| [H — Full infrastructure observability and pluggable model gateways](#h--full-infrastructure-observability-and-pluggable-model-gateways) | 1/5 | 🟩 ⬜ ⬜ ⬜ ⬜ |
| [I — Free Lab and custom experimentation](#i--free-lab-and-custom-experimentation) | 4/9 | 🟩 🟩 🟩 🟩 ⬜ ⬜ ⬜ ⬜ ⬜ |
| [J — Interactive diagrams as code](#j--interactive-diagrams-as-code) | 7/12 | 🟩 🟩 🟩 ⬜ 🟩 🟩 🟩 🟩 ⬜ ⬜ ⬜ ⬜ |

🟩 Complete · 🟦 In progress · 🟨 Awaiting validation · 🟥 Blocked · ⬜ Open
<!-- roadmap-snapshot:end -->

The squares follow the work-package order in each track. Completion counts give each package equal weight.

After changing a status in the [work-package tables](#work-packages), run `python tools/update_roadmap_snapshot.py` from the repository root. Add `--check` to verify the snapshot is current.

## Vision

Agent Range is a local-first lab for AI agent security with a vendor-neutral lifecycle framework, control catalog and ten hands-on labs. Four learning modes: manual (guided Bash and Windows PowerShell 5.1/7+ exercises), autopilot (real automated tests), sandbox (controlled security experiments), and Free Lab (persistent, independently configurable infrastructure for open-ended experimentation). No LLM required for core labs.

## Current baseline

- [x] Lab 01 manually completed by a Windows PowerShell user; other platforms unverified.
- [x] Initial architecture and 30-control catalog published.
- [x] Lab 02 SPIRE bootstrap scaffold and Lab 03 OpenBao exercise published; execution unverified, SVID issuance and trust integration incomplete.
- [x] Lab 01 automated lifecycle and persistent JSON evidence validated by a Windows PowerShell user.
- [x] Dashboard shell and API validated by a Windows PowerShell user.
- [x] Read-only manifest discovery and dynamic lab cards validated on Windows.
- [x] Host-side service observations validated on Windows, including optional OpenBao.
- [x] Lab 01 trusted execution UI validated by user (B04).
- [x] B05 live events and both themes validated by user.
- [x] B06 results and manual mode validated, including UI refinements.
- [x] Sandbox presets, acknowledged settings, reset, and fixture observations validated in the browser (C05).
- [x] Sandbox topology verified against isolated fixture observations, including deny, outage, and simulation (J08/C06).
- [x] Guided Lab 01 walkthrough verified with both manual shell variants and illustrative topology highlights (J05).
- [x] Validated Lab 01 results aggregate into the native control catalog with separate latest attempts and results (F01).
- [x] Controls workspace displays coverage and opens exact-run evidence from scenario drilldowns (F02).
- [x] Historical Evidence workspace lists validated saved runs and exports JSON and Markdown (F03).
- [x] Global evidence-retention preferences persist across dashboard restarts (F07).
- [x] Evidence retention previews, pins, guarded cleanup, and audit records verified (F08).
- [x] Settings and Evidence expose retention policy, preview, pinning, and confirmed cleanup (F09).
- [x] Saved evidence visualizes assertion, canonical control, and enforcement relationships with run and manifest provenance (J06).
- [x] Autopilot shows run-scoped checkpoints, assertion progress, and observed service checks from its event stream (J07).
- [x] Free Lab's registry lifecycle passes live dashboard validation on Windows (I04).

## How we work

Pick one work ID per session. Read its dependencies, agree on the change, implement, review, run the smallest relevant test, record actual results and commit. Estimates are timeboxes, not guarantees; split unfinished tasks into smaller follow-ups. Do not mark a task complete solely because code was committed. Use GitHub issues optionally for discussion; this file is the canonical backlog. Update status and next action after each session.

D01 and D04 can be picked independently for hands-on infrastructure sessions. Build the GUI MVP before expanding the remaining lab suite.

## Work packages

### A — Foundation and lab automation

| Status / ID | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| Complete · A01 | Define manifest schema | 30–45m | None | JSON Schema and example manifest | Valid manifest accepted; malformed manifest rejected |
| Complete · A02 | Add Lab 01 manifest | 30m | A01 | Map existing scenarios to catalog IDs | All five gateway outcomes represented; IDs checked against catalog |
| Complete · A03 | Build HTTP runner | 60–90m | A02 | Python runner with timeouts and token handling | Executes real HTTP requests; redacts tokens; distinguishes 401/403/503 |
| Complete · A04 | Automate Lab 01 lifecycle | 60–90m | A03 | Setup, five assertions and cleanup | Fresh isolated state produces 403/403/200/403/403; repeatable |
| Complete · A05 | Add evidence format and CLI | 45–60m | A04 | JSON results and CLI exit codes | Expected and actual status, timestamps, run ID and failure reason recorded |
| Complete · A06 | Add regression tests | 45–90m | A05 | Unit tests and opt-in Compose integration test | Unit tests pass; integration result recorded separately |

### B — Agent Range dashboard MVP

| Status / ID | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| Complete · B01 | Scaffold dashboard and API | 60–90m | A01 | React/TypeScript and FastAPI skeleton | Local UI loads and API health endpoint responds |
| Complete · B02 | Discover lab manifests | 45m | A02,B01 | Read-only lab catalog endpoint and cards | Lab 01 appears without hardcoded frontend metadata |
| Complete · B03 | Service health view | 45–60m | B01 | Bounded probes and health cards | Running, unavailable and unknown states distinguished |
| Complete · B04 | Run Lab 01 from UI | 60–90m | A05,B02 | Run endpoint and single-run lock | Click starts real runner; duplicate run rejected |
| Complete · B05 | Stream run events | 60–90m | B04 | SSE endpoint and timeline | Ordered real events appear; disconnect/reconnect supported |
| Complete · B06 | Show results and manual mode | 45–60m | B05 | Expected/actual results and manual instructions | UI displays pass/fail/error, safe execution diagnostics and links Bash/PowerShell guide; verify timeline in both themes |
| Complete · B07 | Package MVP | 45–90m | B06 | Host launcher, compiled UI, dependency locks and startup docs | Localhost-only startup; Windows and Bash walkthroughs; no socket mount; evidence retained |

### C — Interactive sandbox

The [Sandbox switch contract](docs/architecture/sandbox-switch-semantics.md) defines the baseline, switch effects, expected outcomes, and apply/reset rules for C02–C06.

| Status / ID | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| Complete · C01 | Define switch semantics | 30–45m | B07 | Service availability vs enforcement vs fault model | Each switch has explicit effect, default and reset behavior |
| Complete · C02 | Build safe control configuration API | 60–90m | C01 | Allowlisted settings, isolated sandbox and reset | No arbitrary shell commands or Docker socket; defaults secure |
| Complete · C03 | Implement OPA outage scenario | 45–60m | C02 | Isolated gateway request with a controlled OPA transport fault | Gateway returns 503 for the fault, 403 for policy denial, and 200 after reset |
| Complete · C04 | Compare policy outcomes | 60–90m | C03 | Fixture-based comparison of enforcing and permissive outcomes | Projection labeled simulated; gateway delete remains denied; reset clears comparison |
| Complete · C05 | Add toggles and scenario presets | 45–90m | C03,C04 | Sandbox presets, draft switches, reset, and revision-bound observations | Applied state follows server acknowledgments and writes pause during recovery |
| Complete · C06 | Integrate sandbox topology | 45–60m | B05,C05,J08 | Validate native SVG topology integration | Fixture checkpoints highlight supported observations; unobserved paths stay unknown in the shared renderer |
| Complete · C07 | Add safe service provisioning design | 45–60m | C01 | [ADR-009](docs/adr/ADR-009-safe-service-provisioning.md) defines a fixed host helper, scoped operations, and recovery | Catalog-based operations, verified project ownership, and volume-preserving Stop and Resume. I03 implements the reviewed lifecycle. |

### D — Identity and credentials

| Status / ID | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| Open · D01 | Fix and smoke-test SPIRE bootstrap | 60–90m | None | Working server/agent Compose overlay | Fresh bootstrap succeeds; no unresolved token interpolation |
| Open · D02 | Register workload and fetch SVID | 60–90m | D01 | Constrained selector and workload client | Authorized workload gets SVID; unauthorized workload denied |
| Open · D03 | Validate SVID trust and expiry | 60–90m | D02 | Verifier and negative tests | Wrong identity/audience or expired credential rejected as applicable |
| Open · D04 | Complete OpenBao standalone lab | 45–90m | None | Test scoped token issuance and revocation | Allowed read 200; restricted and revoked reads denied |
| Open · D05 | Configure SPIRE to OpenBao trust | 60–90m | D03,D04 | JWT-SVID or certificate trust ADR and configuration | Correct identity obtains scoped token; wrong identity denied |
| Open · D06 | Test credential lifecycle | 60–90m | D05 | Expiry, rotation, stolen credential and suspension tests | Existing token behavior measured separately from new issuance |
| Open · D07 | Integrate Labs 02–04 with runner/UI | 60–90m | D06,B07 | Manifests, scenarios and visualization | Real results appear in UI; split into per-lab follow-up tickets if needed |

### E — Remaining lab suite

| Status / ID | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| Open · E01 | Lab 05 MCP tool inventory and authorization | 60–90m | B07 | Minimal MCP service and policy test | Unapproved tool denied |
| Open · E02 | Lab 06 human approval | 60–90m | E01 | Approval state and protected action | High-impact action waits for valid approval |
| Open · E03 | Lab 07 prompt injection boundary | 60–90m | E01 | Synthetic malicious tool response and policy test | Untrusted instructions cannot grant permissions |
| Open · E04 | Lab 08 telemetry pipeline | 60–90m | B05 | OTel collector and initial trace correlation | Trace IDs correlate real events across components |
| Open · E05 | Lab 08 visualization and audit tests | 60–90m | E04 | Grafana or dashboard trace view | Missing telemetry identified; trace evidence exportable |
| Open · E06 | Lab 09 emergency containment | 60–90m | D06,E04 | Suspension and revocation scenario | Previously valid credential tested; propagation measured |
| Open · E07 | Lab 10 retirement and recertification | 60–90m | E06 | Retirement and orphan checks | Retired agent denied; residual credentials accounted for |
| Open · E08 | Integrate remaining labs in UI | 60–90m | E01,E02,E03,E05,E06,E07 | Per-lab manifests and runner adapters | Each lab has manual and automated paths; split by lab as needed |

### F — Evidence and release

| Status / ID | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| Complete · F01 | Map test results to control catalog | 45–60m | A05 | Read-only coverage API with bounded report validation, current manifest matching, and assertion provenance | Missing or unexecuted assertions remain untested or incomplete; assertion outcomes stay distinct from control effectiveness |
| Complete · F02 | Build control scorecard | 60–90m | F01,B07 | Searchable Controls workspace with coverage, scenario drilldowns, and exact-run evidence | Latest attempt and prior completed result show scenario IDs, dates, and associated evidence |
| Complete · F03 | Browse and export historical evidence | 60–90m | F01,F02 | Evidence workspace with bounded cursor pagination, filters, and JSON and Markdown downloads | Exact run identity and manifest provenance, invalid reports isolated, saved history verified after restart |
| Open · F04 | Cross-platform validation | 60–90m | B07 | Windows/Linux/macOS test matrix | Actual platform results recorded; untested combinations labeled |
| Open · F05 | CI and release checklist | 60–90m | A06,F04 | CI, dependency checks and release notes | Tests run in CI; limitations documented |
| Open · F06 | Architecture and catalog review | 60–90m | F02 | Updated diagrams and advanced control backlog | Implemented vs proposed components clearly distinguished |
| Complete · F07 | Persist global application settings | 45–60m | B07,F03 | Revisioned local settings API and evidence-retention defaults | Defaults leave retention disabled; acknowledged settings survive restart; stale and invalid writes are rejected |
| Complete · F08 | Build evidence retention engine | 60–90m | F07,F03 | Count and age policy, persistent pins, revision-bound preview and activation, guarded cleanup, and audit records | Stale previews and active or unverified runs are excluded; verified exact-ID deletion and preservation using disposable reports |
| Complete · F09 | Add Settings and retention controls | 60–90m | F08 | Policy editor, storage totals, Evidence pinning, and preview with activation and manual cleanup | Browser verified separate save, activation, and cleanup outcomes, exact candidates and protections, and stale preview rejection |

The [evidence retention design](docs/architecture/evidence-retention.md) defines the F07 settings contract and the F08–F09 rollout before J06.

### G — Framework alignment and assurance

| Status / ID | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| Open · G01 | Define versioned framework mapping contract | 45–60m | A02 | Schema and mapping ADR | Many-to-many mappings, source/version, rationale, review status and limitations; canonical control IDs unchanged |
| Open · G02 | Build NIST AI RMF crosswalk | 60–90m | G01 | Reviewed subcategory mappings for foundational controls | Source references verified; partial and unmapped outcomes explicit; no implied compliance |
| Open · G03 | Add additional framework packs | 60–90m per pack | G01 | NIST AI 600-1, OWASP agentic risks and optional NIST SP 800-53 mappings; MITRE ATLAS as separate threat taxonomy | Versioned source references and reviewed relationships; threat coverage distinct from control coverage |
| Open · G04 | Project evidence into framework outcomes | 60–90m | G02,F01 | Framework evidence aggregation | Existing run evidence reused; tested, failed, untested and unmapped distinguished; partial alignment never reported as full satisfaction |
| Open · G05 | Build framework selector and drilldown | 60–90m | G04,F02 | Native and external framework views | Filter by framework outcome, trace to controls, scenarios, evidence and limitations |
| Open · G06 | Support custom organizational profiles and exports | 60–90m | G05,F03 | Validated local mapping packs and reports | Import declarative mappings without executing code; versioned exports include provenance and gaps |

Start G01/G02 alongside or after the GUI MVP; do not block B01. Pin published framework versions and review revisions separately. NIST AI RMF is a risk outcomes framework, not a technical certification checklist. See https://www.nist.gov/itl/ai-risk-management-framework and https://airc.nist.gov/airmf-resources/playbook/.

### H — Full infrastructure observability and pluggable model gateways

| Status / ID | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| Complete · H01 | Define multi-method monitoring contract | 45–60m | B03 | [ADR-008](docs/adr/ADR-008-service-observation-contract.md) with probe adapters, deployment state, and seven-service coverage inventory | Declared services have a scoped observation strategy and distinct disabled, unknown, stale, and unavailable states |
| Open · H02 | Monitor internal services | 60–90m | H01,B07,D01 | Restricted internal collector and native health adapters | OPA and SPIRE server/agent observed without publishing ports or unrestricted Docker socket; outage/recovery tested |
| Open · H03 | Define model gateway provider contract | 45–60m | B03 | ADR, validated local configuration and capability matrix | none, LiteLLM and Bifrost selectable; provider-specific differences explicit; no LLM required for core labs |
| Open · H04 | Implement LiteLLM and Bifrost profiles | 60–90m per provider | H03,B07 | Pinned optional Compose profiles, adapters and synthetic upstream | Each provider independently validated; health, routing, authorization and telemetry assertions separated; secrets excluded from evidence |
| Open · H05 | Integrate monitoring coverage and gateway selection | 60–90m | H02,H04,C07 | UI coverage, selected provider and observed deployment state | Safe allowlisted selection and explicit restart/apply workflow; no arbitrary targets; all enabled services have tested probes |

H03 may be designed alongside MVP work. Follow ADR-008 for H02 and coordinate the SPIRE checks with D01; integrate monitoring for every new service as it is introduced. H04/H05 do not block core no-LLM labs. Provider endpoint and capability details must be verified against pinned releases before implementation. No permanent unknown-by-design state for enabled supported services; transient unknown remains valid.

### I — Free Lab and custom experimentation

| Status / ID | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| Complete · I01 | Define Free Lab architecture and isolation | 45–60m | B04,H01,C07 | [ADR-010](docs/adr/ADR-010-free-lab-environments.md) defines environment identity, lifecycle, and isolation | Scoped ownership, port allocation, and recovery defined for persistent environments |
| Complete · I02 | Service catalog and dependency resolution | 60–90m | I01,C07 | Versioned allowlisted catalog and read-only deployment preview API | Deterministic dependency closure and plan digest, explicit pending adapters, and bounded loopback allocation with conflict diagnostics |
| Complete · I03 | Persistent environment provisioning and lifecycle | 60–90m | I02,B07 | Local lifecycle API, durable reservations, and scoped host Compose adapter | Live Windows Docker validation verified Apply, Stop, Resume, and volume persistence after restart. Regression tests cover recovery and lock coordination with Autopilot. |
| Complete · I04 | Free Lab configuration workspace | 60–90m | I03 | Service selector, presets, deployment preview and saved-environment lifecycle controls | Registry browser workflow confirmed on Windows Docker Desktop. Chromium fixture checks cover stale plans, recovery, and both themes. |
| Open · I05 | Experiment container and developer tooling | 60–90m | I03 | Pinned experiment image, sample scripts and Bash/PowerShell access instructions | Users can independently interact with enabled APIs and develop agents; no host socket or privileged browser shell |
| Open · I06 | Service endpoints, logs and native UI integration | 60–90m | I04,H02 | Environment-scoped observations, endpoint directory and bounded sanitized logs | Every enabled supported service monitored; native interfaces reachable through approved local bindings; secrets excluded from dashboard logs |
| Open · I07 | Save, import and export configurations | 45–60m | I04 | Versioned declarative configuration and presets | Round-trip configuration without secrets; reject unknown fields, executable content and arbitrary images/paths |
| Open · I08 | Custom agent and tool integration | 60–90m | I05,E01 | Documented developer integration and isolated sample agents/MCP tools | User code interacts with selected services through documented interfaces; no execution of uploaded code by dashboard |
| Open · I09 | Reset, cleanup and regression testing | 60–90m | I06,I07,I08 | Scoped reset/delete, recovery and cross-mode regression suite | Explicit destructive confirmation; only owned resources removed; evidence and other environments preserved; restart and conflict tests pass |

Free Lab is a fourth learning mode, not a guided scenario or an automated assertion run. Users select validated services independently, configure policies and identities through native interfaces, run their own scripts, and retain state across dashboard restarts. Provide core security, workload identity and agent security presets; expand the catalog as D/E/H services are validated. Optional LiteLLM/Bifrost selection depends on H03–H05; synthetic model backend is the default for model-enabled experiments, with local/external providers optional after explicit configuration. Core experiments require no LLM.

Use separate owned Compose projects, networks and volumes; resolve fixed-port conflicts before concurrent environments are allowed. Initially reject conflicting deployments rather than assume isolation. Persist environment metadata and reconcile after restart. Stop preserves data; reset/delete requires explicit confirmation and scoped cleanup. Keep localhost-only defaults, synthetic data, bounded allowlisted provisioning, no unrestricted Docker socket or arbitrary browser shell. User-authored code runs in a dedicated experiment environment or user-managed tooling, not the privileged dashboard process. Do not infer control effectiveness from health or free-form activity; automated assertions remain separately identified evidence.

Use [ADR-010](docs/adr/ADR-010-free-lab-environments.md) for environment state and port allocation, [ADR-008](docs/adr/ADR-008-service-observation-contract.md) for monitoring, and [ADR-009](docs/adr/ADR-009-safe-service-provisioning.md) for the host provisioning boundary. Deliver basic Free Lab through I03–I05 before all ten guided labs are complete. I06–I09 expand the experience as monitoring and service adapters mature. Estimates are timeboxes; split larger tasks as needed.

### J — Interactive diagrams as code

Normative baseline: [Interactive architecture diagrams as code](docs/architecture/interactive_diagrams_as_code.md). J01 is the deliberately limited first iteration; J02–J03 complete the remaining baseline interaction requirements. Subsequent adapters reuse the renderer, not a universal domain model. No diagram is proof of execution.

| Status / ID | Task | Timebox | Depends on | Deliverable | Acceptance criteria |
| --- | --- | --- | --- | --- | --- |
| Complete · J01 | Typed topology and reusable SVG foundation | 60–90m | B07 | Typed model, validation, geometry helpers, generic SVG, one Lab 01 allowed flow, Components workspace, node inspector, Back/Next, narrative and graphical legend | Dataset swap without renderer edits; finite geometry, unique IDs, valid references and directed continuity; invalid data safe error; keyboard selection, bounded steps, responsive scroll, both themes, independent instance IDs |
| Complete · J02 | Complete flow interaction and semantic examples | 60–90m | J01 | Flow selector, whole path, reset/clear, neighborhood highlighting, return and blocked examples | Selection precedence, repeated visits, nested boundaries, keyboard/focus behavior and distinct edge semantics; denied flow ends at enforcement |
| Complete · J03 | Playback and packet animation | 60–90m | J02 | Configurable play/pause, SVG path sampling, reduced-motion support | Elapsed-time animation, final step stops, cancellation on all transitions/unmount, no stale state on dataset replacement |
| Open · J04 | Components and service observation adapter | 60–90m | J01,H01 | Component catalog topology, dependency and trust-boundary views, observed status overlays, approved local UI links | Planned vs deployed vs observed distinct; unknown/stale explicit; no arbitrary URL probing or automatic external requests |
| Complete · J05 | Guided walkthrough adapter | 60–90m | J02,B06 | Nine Lab 01 steps with linked Bash/PowerShell instructions and illustrative SVG highlights in Labs and Runs | Back/Next keeps instructions, expected outcomes, and highlights synchronized; commands are displayed for manual execution |
| Complete · J06 | Evidence and control relationship adapter | 60–90m | J01,F01,F03 | Run-scoped assertion/control/enforcement graph with drilldown and provenance | Actual validated results only; not_run/unknown distinct; manifest drift visible; no inferred effectiveness or fabricated edges |
| Complete · J07 | Autopilot execution overlay | 60–90m | J02,B05 | Map structured events to known phases/assertions, run-scoped visual progress | Replay/dedup and run identity preserved; no packet traversal inferred from phase events; observation gaps explicit |
| Complete · J08 | Sandbox topology integration | 60–90m | J02,C05 | Baseline versus acknowledged configuration and revision-bound observation overlays | Only observed fixture activity is highlighted as observed; deny, outage, and simulated reachability are distinct; fulfills C06 |
| Open · J09 | Identity, lifecycle and containment walkthroughs | 60–90m per lab | J05,D07,E06 | Credential issuance, delegation, revocation and lifecycle datasets | Control/data plane distinct; no secrets; expected vs observed separated; reuse renderer |
| Open · J10 | Free Lab topology and dependency plan | 60–90m | J04,I04 | Planned and deployed environment diagrams | Environment identity and dependency conflicts explicit; read-only visualization; provisioning remains existing safe API |
| Open · J11 | Framework and threat relationship views | 60–90m | J06,G05 | Versioned mapping and threat/control relationships | Partial mappings and gaps explicit; no compliance inference; attack paths labeled hypothetical |
| Open · J12 | Architecture comparison and visualization regression | 60–90m | J03,J08,J10 | Side-by-side baseline/variant views, reusable fixtures and accessibility regression | Independent diagram state, responsive zoom, keyboard, reduced motion, no misleading comparison across evidence versions |

Recommended sequence: B07 closure → J01 → J02 → C01–C05 (J03/J05 can be independent follow-ups) → C06/J08. J04/J06/J07/J09–J12 follow their domain dependencies. J01–J03 are the reusable foundation; C06 owns Sandbox integration acceptance and J08 owns its visualization implementation, not a second renderer.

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

| Session | Work ID | Outcome | Next action |
| --- | --- | --- | --- |
| Roadmap revision | Planning | Dashboard direction and backlog established | A01 |
| A01 implementation | A01 | Schema, validator, fixtures and instructions published; execution pending | Validate both fixtures locally |
| A01 validation | A01 | User confirmed Windows PowerShell valid fixture accepted and invalid fixture rejected with exit 1; other platforms untested | A02 |
| A02 implementation | A02 | Five ordered scenarios and catalog mappings published; local schema validation pending | Validate Lab 01 manifest |
| A02 validation | A02 | User confirmed Lab 01 manifest VALID, exit 0, on Windows PowerShell; live execution not tested | A03 |
| A03 implementation | A03 | HTTP runner, smoke CLI, unit tests and instructions published; execution pending | Run tests and live smoke |
| A03 validation | A03 | User confirmed unit tests passed and live Windows PowerShell unregistered-read returned expected 403, actual 403, pass, exit 0; full lifecycle and other platforms untested | A04 |
| A04 implementation | A04 | Disposable Compose orchestrator and registry error handling published; execution pending | Validate repeatability and cleanup |
| A04 validation | A04 | User confirmed Windows validation: A03 unit tests pass, two complete five-assertion runs pass, unique project IDs, cleanup, original environment preservation and occupied-port protection pass | A05 |
| A05 implementation | A05 | Versioned evidence schema, persistence, report CLI and unit tests published; execution pending | Validate success and blocked-run reports |
| A05 validation | A05 | User confirmed all 12 checks: seven unit tests, successful run exit 0, JSON metadata and assertions/control mappings, cleanup success, CLI report, occupied-port exit 2 with five not_run scenarios, separate files and Git exclusion | A06 |
| A06 implementation | A06 | Offline regression and opt-in two-run Compose integration suite published; execution pending | Validate both suites separately |
| A06 validation | A06 | User confirmed all ten acceptance checks: 22 offline tests pass, one integration skip by default, two real runs pass with distinct evidence and scoped cleanup; Windows user-reported | B01 |
| Framework alignment planning | G01–G06 | Added versioned crosswalks, framework evidence views and custom profiles; implementation pending | B01 remains next |
| B01 implementation | B01 | Local React/TypeScript and FastAPI scaffold, health API, navigation, theme and API tests published; runtime validation pending | Validate build and connectivity |
| B01 validation | B01 | User confirmed all 14 acceptance checks: four API tests, frontend build, eight navigation destinations, theme persistence, connectivity failure/recovery and existing regression suite pass | B02 |
| B02 implementation | B02 | Read-only discovery, typed catalog routes, dynamic cards and ADR published; validation pending | Validate discovery and regression suite |
| B02 validation | B02 | Windows user confirmed backend and original regression suites, API contracts, frontend build, details, themes, dynamic discovery and removal, duplicate-ID exclusion and diagnostics, and API failure/recovery. PowerShell CRLF fixture instructions corrected; exact symlink skip count not reported. | B03 |
| B03 implementation | B03 | Read-only allowlisted host probes, typed API, service cards and ADR published; validation pending | Validate offline tests and live service states |
| B03 validation | B03 | Windows user confirmed all 18 acceptance checks and optional live OpenBao test; exact symlink skip count not reported. | B04 |
| Monitoring and gateway planning | H01–H05 | User requested full infrastructure monitoring and configurable LiteLLM/Bifrost; added follow-up work packages, implementation pending | B04 remains next |
| B04 implementation | B04 | Trusted runner adapter, persistent dashboard lock, status API, UI and ADR published; validation pending | Validate offline tests and live execution |
| B04 validation | B04 | User explicitly confirmed B04 validated; individual check results, exact test/skip counts and platform were not restated. No independent execution by author. | B05 |
| Free Lab planning | I01–I09 | Added fourth learning mode, persistent independent experiments, isolation, provisioning, monitoring and developer tooling requirements; implementation pending | B05 remains next |
| B05 implementation | B05 | Bounded runner observations, SSE replay, React timeline and ADR-005 published; validation pending | Validate offline and live runs |
| B05 validation | B05 | User confirmed 17 of 18 acceptance checks passed on 2026-11-25: dashboard and tools regression, frontend build, live events, assertion results, ordered SSE replay and reconnect, invalid cursor rejection, browser independence, evidence agreement, lock release, scoped cleanup and occupied-port protection. Original tools suite reported 22 tests and one skip; discrepancy from expected 23 remains unreconciled. Light/dark timeline verification outstanding, carried into B06. No independent execution by author. | B06 |
| B06 implementation | B06 | Read-only evidence projection, safe diagnostics, manual viewer and ADR-006; validation pending | Validate results and themes |


B06 implementation history (2026-11-30): User confirmed all 22 original acceptance criteria, including lock/spool removal and B05 theme verification. UI refinement remains pending validation: duplicate sibling React keys corrected with distinct evidence/timeline prefixes; evidence collapsed by default with run ID, finish time, compact table and outcome colors; manual rendered using pinned react-markdown 10.1.0 and remark-gfm 4.0.1, raw HTML skipped, links inert and images suppressed. Run npm install and npm run build; verify one evidence panel across polling and successive runs, collapse state, both themes and rendered manual. Lockfile generation and independent build validation remain outstanding. Refinement subsequently validated; B06 complete.


2026-11-30: User confirmed all 22 original B06 checks and all 12 UI refinement checks, including lock/spool cleanup, both themes, rendered Markdown, compact collapsible evidence, run identity, no duplicate panels during polling, replacement on subsequent runs and SSE continuity. B05 theme check closed. No independent runtime execution by author; dependency lockfile and original tools test-count discrepancy remain outstanding.

F01 should establish bounded validated evidence discovery and aggregation; F03 exposes the historical browser in the Evidence workspace and reuses B06 details. B07 remains next. No historical browser implemented in this session.


B07 implementation: host-side launcher and compiled static UI, candidate Python version lock, five static routing tests and ADR-007 published. Existing npm lock stale; regenerate and commit before acceptance. No runtime validation yet. Compose profile deliberately replaced by host launcher to avoid socket exposure.


2026-11-30 — Diagram planning: reviewed specification and React/TypeScript shell, Labs and shared CSS. Added J01–J12; native SVG replaces proposed React Flow for C06. Detailed implementation plan: [diagram delivery plan](docs/architecture/interactive_diagrams_delivery_plan.md). No application implementation or build performed in this planning session.


B07 closure (2026-11-30): User reported 25/25 functional and 5/5 final checks, 54 application tests passing, clean environment setup, Vite 6.4.6, npm ci and audit zero findings, production build and packaged startup. Vite started; API proxy refused connections because backend was stopped, so simultaneous development API integration was not reverified. esbuild 0.25.12 install-script approval warning nonblocking; no blanket approval recommended. Python hash lock, Python/container audits, Linux/macOS and independent execution remain unverified. B07 complete; J01 next.


J01 initial implementation: native SVG Components workspace, typed authored Lab 01 dataset, validation, geometry, node inspection and bounded step navigation. No dependencies or backend changes. Run npm ci, npm run build and npm audit from dashboard/frontend. J02/J03 retain whole-path/reset/playback and additional examples. No live telemetry claims.

J01 validation: Windows manual validation passed all 22 initial checks. The Components legend now sits above the diagram and shows the renderer’s arrow styles, resources, active resources and boundaries. Independent verification passed `npm ci`, the production build with TypeScript checks, `npm audit` (zero findings), all 54 dashboard tests and 22 tools tests (one opt-in Docker lifecycle test skipped). Packaged Chromium checks passed at 360px and 1280px in both themes, including legend placement and wrapping, edge swatches, favicon response, all nine flow steps and keyboard selection. The esbuild install-script notice was nonblocking. Frontend lint and test scripts are absent.

J01 closure: The Windows follow-up passed all three remaining checks. Five invalid fixtures displayed actionable errors. Swapping a dataset with reused IDs cleared the primary flow and inspector. Two diagrams kept independent selection, progress, SVG IDs, arrow markers, and accessibility references. Independent Chromium validation also passed all three checks. The dashboard and temporary validation page use the Agent Range network A at `/assets/agent-range-favicon.svg`. J02 is next. Windows validation confirmed the Agent Range icon appeared after the favicon fix.

J02 closure: Components ships Allowed read, Credential return, and Blocked delete, with whole-path and step views, reset, clear, and keyboard inspection. The denied flow ends at the tool gateway with illustrative HTTP 403 and leaves the protected operation dimmed. Independent Chromium checks passed for the packaged dashboard in both themes at desktop and mobile widths and for the Vite dashboard. Checks covered bounded navigation, return direction, blocked styling, selection precedence, focus restoration, same-ID dataset replacement, and independent diagrams. The production build and TypeScript checks passed, npm audit reported zero findings, and the backend and tools suites passed (54 and 22 tests respectively, one opt-in Docker lifecycle test skipped). J03 is next.

J03 closure: Components ships Play, Pause, and three playback speeds. The default is two seconds per step. Packet motion follows directed SVG paths in declared edge order. Playback stops after the final step’s interval and supports discrete progression with reduced motion. Independent packaged and Vite Chromium verification covered forward and return geometry, the gateway denial, interval boundaries, cancellation, same-ID dataset replacement, instance isolation, unmounting, and reduced-motion changes. TypeScript and the production build passed, npm audit reported zero findings, and the backend and tools suites passed (54 and 22 tests respectively, one opt-in Docker lifecycle test skipped). C01 is next.

C01 closure: Defined the isolated Sandbox baseline, two allowlisted switches, acknowledgment and reset behavior, and expected outcome matrix. Reviewed the Lab 01 manifest, gateway, service observations, and host execution boundary against the contract. C04 uses a synthetic comparison beside the enforcing baseline. C02 is next.

C02 closure: Added a host-local Sandbox configuration API with an allowlisted pair of switches, revision checks, serialized writes, idempotent reset, and recovery status. The dedicated Sandbox database preserves acknowledged settings across restarts. Configuration acknowledgments report runtime availability separately. Verified 11 new tests, the existing dashboard and tools regressions, and a local HTTP apply/reset/restart smoke test. One opt-in Docker lifecycle test was skipped. C03 is next.

C03 closure: Connected the acknowledged Sandbox revision to a bounded experiment through the shared gateway handler. The isolated fixtures returned HTTP 200 for baseline read, 403 for policy denial, 503 for the injected OPA transport failure, and 200 for read after reset. Verified distinct outcomes, attribution, scoped locking, and rejected stale or unverified revisions. The backend and tools suites passed, with the opt-in Docker lifecycle test skipped. The Lab 01 service was checked with pinned dependencies and staged build inputs. Container build and live OPA integration remain unverified in this environment. C04 is next.

C04 closure: Added a revision-bound policy projection for a verified gateway denial of the fixed delete scenario. The observation preserves HTTP 403 and the protected operation stays unreached. Authentication rejection, an unavailable decision, and unverified outcomes suppress the projection. Verified separation from gateway execution and Autopilot evidence, allowed-read handling, stale revisions, and reset. The backend and tools suites and local HTTP smoke test passed, with one opt-in Docker lifecycle test skipped. C05 is next.

C05 closure: Enabled the Sandbox workspace with three scenario presets, separate draft and applied settings, explicit apply and reset, and revision-bound gateway results. Chromium verified packaged and development mode, baseline read, policy denial, simulated comparison, outage, delayed and missing acknowledgments, stale-tab reconciliation, reset, recovery, both themes, and a narrow viewport. The production build and TypeScript check passed, npm audit reported zero vulnerabilities, and 97 backend and tools tests passed with one opt-in Docker lifecycle test skipped. J08 implements Sandbox topology next and C06 verifies its observed and simulated paths.

J08/C06 closure: Reused the Components SVG renderer for Sandbox fixture observations. Baseline and applied settings are visible, and the overlay tracks the acknowledged revision. Registry and policy highlights follow the fixture checkpoints. Outage leaves the policy return unknown, and simulated reachability keeps the observed 403 and unreached record operation visible. Chromium verified packaged and development mode, partial and older responses, delayed acknowledgments, stale revisions and reset, keyboard interaction, both themes, narrow scrolling, and Components playback with reduced motion. The production build and TypeScript check passed, npm audit reported zero vulnerabilities, and 98 backend and tools tests passed with one opt-in Docker lifecycle test skipped. J05 is next.

J05 closure: Added the nine-step Lab 01 walkthrough in Labs and Runs. One manual supplies both shell variants and expected outcomes. Each step drives illustrative highlights in the shared SVG renderer. Chromium verified all nine steps in both shells, navigation boundaries, full-manual access, missing-section and API recovery, keyboard inspection, both themes, narrow scrolling, existing Components navigation, and packaged and Vite development modes. The production build and TypeScript check passed, npm audit reported zero vulnerabilities, and 98 backend and tools tests passed with one opt-in Docker lifecycle test skipped. F01 is next for evidence tracking.

F01 closure: Added a read-only coverage API for all 30 canonical controls using bounded validation of stored Lab 01 reports. Latest attempts and conclusive results retain their run IDs and timestamps. Manifest drift, unexecuted assertions, and invalid evidence cannot establish a current pass. Verified empty and mixed archives, limits, origin and host checks, exact-ID evidence compatibility, and unchanged coverage over a local HTTP restart. The full 512-report smoke scan returned complete coverage. Production build and TypeScript passed, npm audit found zero vulnerabilities, and 110 backend and tools tests passed with one opt-in Docker lifecycle test skipped. F02 is next.

F02 closure: Published the Controls scorecard with coverage totals, source counts, search, and coverage filtering. The drilldown shows scenario IDs, expected and actual HTTP statuses, timestamps, and exact-run evidence, with earlier results visible when the latest attempt is inconclusive. Chromium verified empty and mixed archives, error and retry states, evidence identity, keyboard and mobile scrolling, both themes, packaged and Vite development modes, and existing Runs evidence during polling. The production build and TypeScript check passed, npm audit found zero vulnerabilities, and 110 backend and tools tests passed with one opt-in Docker lifecycle test skipped. F03 is next.

F03 closure: Added saved-run history with lab, outcome, and inclusive UTC date filters. The evidence drilldown and JSON/Markdown downloads use exact run IDs and validated projections. Tests covered cursor ordering, concurrent insertion, invalid evidence, manifest drift, read-only API boundaries, and sanitized exports. Chromium verified both downloads, filters, pagination, themes, narrow layouts, error recovery, and Controls evidence reuse in packaged and Vite modes. Saved history remained visible after a local dashboard restart. The production build and TypeScript passed, npm audit found zero vulnerabilities, and 118 backend and tools tests passed with one opt-in Docker lifecycle test skipped. J06 is next.

F07 closure: Added the versioned Settings API and global retention preferences. SQLite persists acknowledged changes with revision checks. Retention defaults to disabled, with a 500-run target, no age limit, and failure and pin protection. Tests covered strict input validation, concurrent and stale updates, rollback, local request guards, and settings storage failures. Local packaged HTTP verification confirmed settings persistence after restart and byte-for-byte preservation of existing evidence. The production build and TypeScript passed, npm audit found zero vulnerabilities, and 127 backend and tools tests passed with one opt-in Docker lifecycle test skipped. F08 is next.

F08 closure: Added the local retention preview, persistent pins, revision-bound automatic activation, confirmed manual cleanup, and removal audit records. The runner marker serializes cleanup with dashboard runs. Validation covered expired and over-count reports, protections, stale previews, linked or changed files, recovery, archive limits, audit failures, and an interrupted batch. Local HTTP smoke tests with disposable reports and a simulated runner verified restart persistence and manual and post-run automatic cleanup. The production build and TypeScript passed, npm audit found zero vulnerabilities, and 140 backend and tools tests passed with one opt-in Docker lifecycle test skipped. F09 is next.

F09 closure: Added the Settings workspace for the saved retention policy, storage totals, preview, revision activation, and confirmed manual cleanup. Saved runs can be pinned in Evidence. Chromium verified defaults and validation, keyboard confirmation, cross-tab stale preview rejection, the run busy guard, exact reviewed removals, persistence of acknowledged outcomes when preview refresh fails, both themes, narrow scrolling, and packaged and Vite modes. Tests used disposable reports. The production build and TypeScript passed, npm audit found zero vulnerabilities, and 141 backend and tools tests passed with one opt-in Docker lifecycle test skipped. J06 is next.

J06 closure: Added a relationship diagram to each saved run in Evidence. It uses the run’s recorded assertion mappings, labels enforcement references from the current control catalog, and displays the recorded manifest hash and match status. Chromium verified run switching, manifest drift, skipped and unknown results, keyboard drilldown, both themes, narrow scrolling, and continued use of exports and other diagrams in packaged and Vite modes. The production build and TypeScript passed, npm audit found zero vulnerabilities, and 141 backend and tools tests passed with one opt-in Docker lifecycle test skipped. J07 is next.

Windows acceptance follow-up: The user reported that all prior validation checks passed. During acceptance, starting Docker Desktop and clearing the original marker after exact-project verification restored Lab 01 execution. The dashboard now checks Docker before provisioning and offers verified lock recovery while it can confirm the runner already exited.

J07 closure: Autopilot now displays phase checkpoints, assertion progress, and a service overlay from one run-scoped subscription. The final assertion table uses the exact validated evidence, including explicit unexecuted assertions. Chromium checked staged updates, reconnect cursors, deduplication, wrong-run rejection, exact-run switching, observation gaps, themes, and narrow scrolling with fixture events through the real SSE route and focused stream fault fixtures. Packaged and Vite modes passed. TypeScript, the production build, and 149 dashboard and tools tests passed. npm audit reported zero vulnerabilities. The opt-in Docker lifecycle test was skipped. H01 is next.

H01 closure: ADR-008 covers all seven services declared in the three Compose definitions and records their current and planned probe methods. The proposed project collector keeps OPA and SPIRE checks internal with a scoped snapshot handoff. Source review verified the pinned OPA, SPIRE, and OpenBao health references. Implementation and live validation are H02 deliverables. The production build and npm audit passed. The existing Settings concurrency test failed once on the first regression run and passed on rerun. The full rerun and tools suite yielded 149 passes and one opt-in Docker skip. C07 is next.

C07 closure: ADR-009 selects a fixed host helper and defines approved operations, verified Engine and project ownership, port reservations, durable coordination with Autopilot, and recovery. Reviewed the current launcher, runner, three Compose definitions, and published Compose lifecycle and scoping semantics. The production build and npm audit passed. The backend and tools suites yielded 149 passes and one opt-in Docker skip. Implementation and live lifecycle validation are I03 deliverables. I01 is next.

I01 closure: ADR-010 defines persistent Free Lab identity and ownership, the deployment lifecycle, the initial loopback port pool, network and workload boundaries, and recovery. Checked the port policy against existing Compose and dashboard bindings and reviewed Docker networking and loopback publication guidance. The minimum engine baseline applies to Free Lab adapters that publish ports. The production build and npm audit passed. The backend and tools suites yielded 149 passes and one opt-in Docker skip. I02 is next for catalog and plan resolution.

I02 closure: Published the versioned Free Lab catalog and read-only preview API. Four Lab 01 services are previewable and five experimental entries are pending. Plans resolve dependencies, show networks and logical volumes, check optional loopback bindings, and fingerprint the exact proposed configuration. Verified catalog, request, and origin guards, conflicts, exhausted port pools, and deterministic plans. A packaged HTTP smoke test skipped a real occupied port and confirmed previews left the data directory untouched. The production build and npm audit passed. The backend and tools suites yielded 161 passes and one opt-in Docker skip. I03 is next for reservations and the persistent lifecycle.

I03 implementation: Added durable environment and request records, port reservations, guarded Compose lifecycle operations, and verification retry after a known successful Compose exit against the original Engine. Backend and tools suites yielded 168 passes and one opt-in Docker skip. The production build and npm audit passed. The packaged HTTP check confirmed persistence across dashboard process restart and release of the marker when Docker is unavailable before mutation. Mocked Engine tests covered Apply, Stop, Resume, interrupted operations, identity changes, and refusal to change unowned resources. A live Docker Engine was unavailable in the development workspace. Live lifecycle validation remains open before I03 closure.

I03 live validation follow-up: Added a dedicated opt-in registry check that verifies Apply, Stop, Resume in a fresh process, and persistent data and resource identities. Its setup uses isolated state and cleans up only the verified test project on success. The harness passed against a simulated Docker CLI. The regular suites passed 168 tests with two opt-in skips. The live invocation stopped at preflight because Docker CLI is unavailable in the development workspace. Live acceptance remains pending.

I03 Windows Compose follow-up. The Free Lab host adapter now preserves the directory variables Docker uses to discover Windows CLI plugins. The opt-in check reports Engine and Compose preflight failures separately. The dashboard guide includes live validation commands for PowerShell and Bash/Zsh. The pinned backend and tools suites passed 169 tests with two opt-in Docker skips, and the frontend production build passed. Live lifecycle validation remains open.

I03 closure. The opt-in Free Lab integration test passed on Windows with Docker Desktop from PowerShell in 53.086 seconds. It verified registry Apply, Stop, and Resume from a fresh Python process, the same deployment generation and Docker resource identities, and the original value on the registry volume. It also checked execution lock release and removed the verified fixture resources. Live macOS and Linux results are pending under F04. I04 is next.

I04 implementation. Free Lab appears in navigation and Overview. The workspace separates selection, preview, plan reservation, and provisioning. It distinguishes observed Docker state from the last verified revision and exposes scoped recovery when the host allows it. Packaged and Vite Chromium checks passed with a fixture Engine, including both themes at 375px, stale previews, idempotent save after a lost response, Apply, Stop, Resume, recovery, and Docker-unavailable handling. The pinned backend and tools suites passed 169 tests with two opt-in Docker skips. The TypeScript check and production build passed, and npm audit found zero vulnerabilities. Live dashboard validation is pending.

I04 closure. The user confirmed the packaged registry-only workflow on Windows Docker Desktop. The live check covered preview, save, apply, stop, dashboard restart, and resume of the saved environment. Live macOS and Linux validation remains under F04. I05 is next.
