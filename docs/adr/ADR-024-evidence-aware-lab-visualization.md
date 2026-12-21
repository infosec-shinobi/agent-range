# ADR-024 — Evidence-aware lab visualization

**Status:** Accepted (E08.5a pilot); interactive desktop validation queued.

## Context

The existing typed SVG renderer and illustrative Lab 01 walkthrough already provide step navigation, node inspection, keyboard/reduced-motion and viewport behavior. Native lab assertions have report-pair validation and exact historical detail, but an HTTP status and aggregate assertion do not independently prove a node was contacted or a particular edge was traversed. Native fixture topology, observation schema and evidence semantics differ by lab.

## Decision

- Use a versioned code-owned visualization registry, one definition per admitted lab. Each definition pairs a typed topology with reviewed manifest SHA-256 byte pins and unique scenario-to-flow bindings. Scenario entries declare expected HTTP, ordered canonical control IDs and expected effect text; validate topology, IDs, flow continuity and coverage of authored flows. Explicitly support reviewed LF and CRLF bytes for local checkout parity, never normalize a saved digest or bypass backend current-manifest validation.
- Bind only a structurally validated run projection already fetched by the appropriate latest-run or composite historical detail client. Require exact lab/run identity, current manifest match and a reviewed manifest pin, one unambiguous exact assertion and matching expected HTTP and control mappings. Preserve the recorded outcome, reason, actual status (including null), timestamp and run outcome. Reject incompatible or missing evidence instead of attaching another run or assuming a passing path.
- Reuse the existing topology renderer for the selected authored logical flow. Give the scenario selector authority over the paired recorded assertion, expose only that flow to the topology renderer and reset its playback when switching scenarios. Keep the expected diagram and expected effect text distinct from the recorded assertion. A graph highlight, blocked edge or animated step does not imply actual traversal, node status or authorization. Do not infer effects or observations from HTTP equality.
- The first pilot supports only Lab 05 approved-read and restricted-record. Show it in validated run detail used by Autopilot and exact historical evidence; a supported Controls drilldown initially selects its own assertion. Unsupported labs and non-pilot Controls assertions receive no borrowed diagram. Standalone terminal manuals and the Lab 01 and Lab 08 specialized views retain existing behavior.
- No new API, new runtime dependency, raw native sidecar exposure, command execution, retention change, evidence migration or framework projection. The pilot uses an assertion-level observation; the raw numeric independent counters are not projected. Future lab-specific bounded fact projection must derive from the already validated exact report pair, add explicit provenance and distinguish missing/error/expected/unobserved facts, not mark each expected node observed by default.

## Consequences

The decision separates authored flow, expected effect, actual saved assertion and future observed component/effect facts. It is safe to compare an expected path against a failed or incomplete run without misrepresenting the graph as evidence. A changed manifest requires reviewed re-pinning and updated scenario bindings; unknown versions fail closed. The chart is not a trace capture or proof of production effectiveness.

E08.5b expands Lab 05 and Lab 06, then E08.5c–e address Lab 07, Lab 08 and Labs 09–10. E08.6 is the broader packaged/cross-platform execution review. See the [integration plan](../architecture/e08-lab-integration.md) and [validation queue](../validation-todo.md).
