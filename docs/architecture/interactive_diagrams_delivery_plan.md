# Interactive diagrams delivery plan

The [interactive diagrams specification](interactive_diagrams_as_code.md) remains normative. This plan stages delivery and records integration conventions for each iteration.

## Existing frontend integration

React 19.1, TypeScript 5.8.3, Vite 6.4.6; main.tsx uses local Page state, native buttons and conditional workspace rendering, StrictMode, and persistent light/dark theme. Labs, Services and Runs are standalone components. style.css provides --bg, --panel, --line, --text, --muted, --accent, --good and --bad, lab-card and responsive shell. Reuse these conventions. Add Components as a navigation destination without replacing Services (actual health). No existing frontend lint or test script in package.json; build runs tsc --noEmit && vite build. Reinspect before implementation.

## J01 first iteration

- Add src/features/topology/model/topology.types.ts and topology.utils.ts (or equivalent): specification types, validation, derived bounds/path/lookups and flow membership. Validate finite positive rectangles, finite points, unique IDs, references, acyclic nesting and ordered directed continuity; report actionable IDs. Include intermediate nodes and repeated visits. Keep authored absolute coordinates and edge routing in data only.
- Add generic Topology root, SVG layers, node/edge/container components, controls and inspector; local interaction hook or reducer. Native SVG with per-instance useId marker/accessibility IDs, parent-first containers, directed paths, noninteractive overlays, numbered visits, semantic dash/label legend. No graph library.
- Add separate data/lab01Topology.ts: synthetic agent, Keycloak, gateway, registry, OPA and protected record operation; confirm exact relationships against reference architecture and Lab 01 implementation. One representative allowed request flow with explicit directed edges; no claim of network trace. Keep control-plane policy evaluation distinct from data-plane operation. Do not invent a separate deployed API if operation is implemented in gateway.
- Embed in Components workspace, using existing shell and theme tokens. Default unfiltered topology; select representative flow, Back/Next bounded, current node and incoming edges emphasized, narrative with step position. Node selection clears flow and highlights neighborhood; inspector with metadata and clear. Keyboard Enter/Space, scoped arrows/Escape, focus visibility and no focus theft. Responsive derived viewBox, readable minimum width and horizontal scroll, stacked panels.
- Topology replacement clears state; two instances independent. No playback, packet animation, live discovery, editor, backend persistence or external links in J01. J02 adds remaining flow modes and blocked/return examples; J03 animation and reduced-motion lifecycle.
- Add model and interaction tests using existing tooling if available; otherwise propose minimal pinned frontend test setup and commit resolved lockfile, or document manual browser coverage and explicit gap. Test invalid fixtures, bounds, path generation, intermediate nodes, repeated visits, step bounds, selection precedence, dataset replacement and independent instances. Browser checks for SVG IDs, keyboard, scroll, themes, narrow screen and zoom. Run existing typecheck, lint, test and build commands as available; currently npm run build includes typecheck, lint/test scripts absent. Run npm ci, npm run build, npm audit; report actual outputs and fix introduced failures. Verify packaged UI and existing backend regressions if integration changes affect them. Do not mark complete until validated.

## J02 flow interaction

- Use **Whole path** to highlight all resources and edges in the selected flow. It retains the last step for resuming step mode. Back and Next move relative to that step, and Reset returns to step one while keeping the selected flow.
- Use three illustrative Lab 01 examples with one SVG renderer. Allowed read reaches the protected operation, Credential return terminates at the originating client, and Blocked delete ends at the tool gateway with an expected HTTP 403.
- Verify direction and dash styles, repeated visits, parent-first boundaries, keyboard focus, and selection precedence. Include a pair of diagrams and replace one dataset with reused IDs to verify mode, step, and inspector state stay independent.

## J03 playback

- Use one elapsed-time interval per step. During motion, sample SVG path length in the authored edge order and allocate the interval proportionally to the lengths of those segments.
- Empty, zero-length, or unavailable paths use the same step interval. With reduced motion, advance discretely and retain elapsed time if the preference changes during the step.
- Verify Play at the final step, the final interval, pause and speed changes, plus cancellation on navigation, inspection, mode changes, dataset replacement, and unmount. Check two active diagram instances to verify isolated timing and markers.

## J04 reference component catalog

Components defaults to **Catalog & health**. The reference catalog is authored separately from the shared renderer and covers the seven ADR-008 monitored service definitions plus the SPIRE one-shot bootstrap helper. It depicts the default Compose network when the profiles are combined, the internal identity network, and the helper with no network attachment. Directed edges describe declared dependencies, including setup dependencies across boundaries; they are not live traffic. **Lab 01 flows** preserves the existing illustrative diagrams and playback.

The adapter consumes the unchanged B03 API on entry and explicit refresh. It accepts only unambiguous canonical service IDs with their fixed probe endpoints, rejects implausible timestamps, and uses a monotonic client clock to expire observations after 30 seconds. Duplicate or older samples do not reset accepted expiry. A failed refresh keeps last accepted observations and their original age, and a missing or invalid row is unknown. The helper is not a long-running probe target. The renderer's node-only annotation slot preserves geometry, dependency semantics and selected-node state as health changes. No data from this snapshot is used to infer project ownership, deployment, enabled state or control effectiveness.

The inspector provides source, declared dependencies, scope, reason, capture time and HTTP result. Native console links are constants for the Keycloak and OpenBao loopback defaults; they appear only after a fresh available check and open on explicit user action. The observed endpoint is unscoped, and a matching check does not establish project identity. The link is a convenience, not an authentication or authorization assertion. No arbitrary endpoint requests are made. H02 adds internal and generation-scoped observations through its separate contract; J10 and I06 address saved Free Lab environments.

## J05 guided walkthrough

The walkthrough model binds ordered instruction steps to stable `<!-- walkthrough:section-id -->` markers in the lab manual and to node and edge IDs in its topology. Keep each marker directly after a level-three step heading, with the Bash and PowerShell fences inside that section. Step titles, explanations, and illustrative highlights belong in the walkthrough model. Commands and detailed expectations belong in the manual. If a marker or requested shell block is missing, the guided view displays an unavailable message and the full manual remains accessible.

Labs and Autopilot share the manual fetch and Markdown renderer. The guided view controls the selected instruction and shell while the reusable SVG renders the step's authored highlights. Several commands can belong to one instruction and a step can highlight several paths. The SVG represents an illustration and displays neither run evidence nor packet playback in this view.

## J06 saved evidence relationships

The Evidence workspace projects each validated saved run into three columns for assertions, canonical controls, and enforcement points. The adapter takes assertion mappings from that run and uses current catalog records for control descriptions and enforcement references. It supplies safe display metadata to the shared SVG renderer. The panel displays the exact run ID, recorded manifest hash, and current match status above the diagram.

The renderer highlights upstream and downstream paths from the selected record without following unrelated branches. Distinct legend entries identify saved mappings and catalog references. The inspector shows expected and actual HTTP results, recorded completion time, and the status of each assertion. **Not run** and **Unknown** remain distinct. Runtime state and control effectiveness stay unknown or unassessed. The diagram supports keyboard selection and horizontal scrolling on narrow screens, and the assertion table stays available.

## J07 Autopilot execution progress

Autopilot uses one run-scoped B05 event subscription for the phase projection, the service diagram, and the raw timeline. The client verifies schema version, run identity, mode, sequence continuity, and assertion fields before accepting an observation. EventSource resumes from its last ID after a temporary disconnect. Duplicate rows are discarded, and an invalid or interrupted stream retains the observations already received until the user replays. A new run creates a separate subscription and view.

The Lab 01 adapter maps readiness to health checks for the registry and gateway, authentication to token acquisition from Keycloak, and an assertion with an HTTP status to a gateway response. Every edge remains unknown as observed traffic. The checkpoint cards report runner milestones, while the assertion table switches from reported events to the same validated report shown in Evidence details when available. Only explicit evidence can label an assertion **NOT RUN**.

## J10 Free Lab deployment topology

The Free Lab adapter consumes the existing resolved preview or an immutable saved plan. It derives two selectable read-only projections: directed service dependencies and undirected network attachments/published bindings. There is one node per resolved service, including automatically added dependencies. Volumes, network membership, dependency/conflict lists and endpoint mappings appear in the inspector and remain available through the deployment table. The network graph adds the ingress bridge only for the existing reviewed gateway-loopback publication adapter and distinguishes the isolated experiment bridge from the control and workload bridges. It never invents traffic or relay authorization edges. Pending catalog entries are not deployed nodes; declared conflicts are named, and a rejected preview does not produce a graph.

The saved diagram identifies its exact environment ID, revision, assigned generation, catalog version and plan digest. The existing lifecycle API supplies aggregate inventory state from the recorded Docker Engine and project. A matched running or stopped inventory can annotate the recorded service nodes and bindings. A partial, unknown, unavailable, pending, recovery or mismatched observation never establishes a service's actual state. Prior verified lifecycle state remains visible as history only. Refresh is an explicit on-demand inspection; there are no timestamps or independent health claims in this contract. The diagram cannot execute a lifecycle operation, reserve ports, reach a service, or publish an endpoint. No new API, Docker privileges or native tool links are introduced; I06 and H02 retain responsibility for environment-specific health, endpoints and log integration.

## J12 Architecture comparison and visualization regression

The shared comparison layout renders two independent instances of the existing typed SVG renderer. Each panel owns its selection, inspector, flow, playback speed and step, and fit/readable/enlarged viewport. Side-by-side panels stack on narrow layouts; only the diagram scrolls horizontally. SVG marker and accessibility IDs remain instance-scoped. Components compares authored illustrative Lab 01 paths (allowed read and blocked delete by default), not evidence of identical requests or changed control effectiveness.

Sandbox compares a same-scenario authored baseline (both switches off) with the current acknowledged configuration and its matched isolated fixture result. Baseline steps describe expected behavior, not observed events, and do not include a live identity-provider request. The applied graph accepts only an observation matching environment, configuration revision, scenario, source and switch settings. A new experiment or unverified acknowledgment clears the displayed observation; changing a draft alone cannot relabel the applied graph. The provenance expansion exposes scope, revision, exact operation ID and capture time.

The enforcing-versus-permissive view is available only for a conclusive passing HTTP 403 delete denial with policy comparison enabled, the OPA fault off, registry response and deny checkpoint present, and no protected operation or fault reached. Both panels derive from that one operation. The actual denial stays observed; the hypothetical allow edge and reachability are simulated only. No separate request, permissive policy application, HTTP status, assertion, or live service health is inferred for the projection. Viewing, zooming, and inspecting do not run an experiment or mutate infrastructure. Historical/versioned observation pairing is deliberately not supported by the current Sandbox contract; future comparisons of saved results require separately validated versioned evidence identities and comparability rules.

The frontend regression suite verifies fixture provenance, projection eligibility, model references, continuity, geometry and navigation bounds. Packaged and development Chromium checks exercise actual rendering, independent playback, keyboard/focus, reduced motion, responsive layout and Sandbox configuration transitions using the existing isolated gateway fixture. Desktop smoke checks are in [the validation queue](../validation-todo.md#j12--architecture-comparison).

## Domain separation

Use shared TopologyDefinition as a presentation contract, not a replacement for domain data. Each adapter is a pure projection from a domain-specific typed model plus explicit layout/flow definitions. Keep renderer independent of lab IDs, endpoints, controls, evidence and event schemas. Keep semantic relationship types separate from visual edge styling; evidence links are relationships, not packets. Use stable domain IDs and namespaced view IDs. Preserve source IDs, provenance, timestamps, manifest version and observation status in typed domain records; only safe display metadata reaches renderer. No raw credentials, payloads or arbitrary HTML.

| Domain | Source/model | Projection |
| --- | --- | --- |
| Components | component catalog, dependency and boundary definitions; H01 observations | nodes/boundaries/dependencies with separate observed status |
| Walkthrough | lab-specific steps, manual section IDs, shell instructions, expected outcomes | ordered educational flows and narrative |
| Evidence | validated run/scenario/control mappings, manifest hash, F01/F03 index | run-scoped relationship graph; no packet animation |
| Autopilot | B05 structured operation events | observed phase/assertion overlays; no invented network traversal |
| Sandbox | acknowledged configuration and actual assertions | baseline/variant with explicit simulated vs observed state |
| Identity/IR | credential/lifecycle/containment steps and actual results when available | issuance, delegation, revocation and containment flows |
| Free Lab | environment ID, catalog and dependency plan, deployment observations | planned/deployed graph with conflicts |
| Framework/threat | versioned crosswalk and threat relationships | traceability graph; no compliance or actual attack inference |

Later link native tools only through approved local endpoint directory; never open automatically, expose tokens, or accept arbitrary probe URLs. Keep evidence table and textual narrative as accessible alternatives. Distinguish expected, simulated, configured, observed, unknown and stale. Visual status must not imply control effectiveness. No unrestricted Docker socket or new execution API.

## Scheduling

J01–J03 foundation, J04 components, J05 walkthroughs, J06 evidence, J07 Autopilot, J08 Sandbox (C06 acceptance), J09 identity/lifecycle/IR, J10 Free Lab, J11 framework/threat, J12 comparisons and regression. See [ROADMAP](../../ROADMAP.md) for dependencies, completion status, and validation.
