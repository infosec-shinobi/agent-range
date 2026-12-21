# ADR-028 — Correlated telemetry walkthrough and exact delivery/effect facts

**Status:** Accepted (E08.5d implementation; interactive validation queued)

## Decision

Extend the manifest-pinned scenario registry to all eight Lab 08 checkpoints. Author operational paths for the fixture agent, gateway, policy/approval and tool. Add a logical OTLP delivery checkpoint, not a span tree, observed network path or chronology of exporter activity. A legitimate denial is a complete trace without tool dispatch; an expected telemetry gap is an incomplete trace with a verified independent tool effect.

Reuse the exact scenario-facts route, validated native pair, current manifest and manager/file gates. Project the selected assertion and fixed decision/effect labels, expected/observed independent fixture state, full expected and received span counts, expected/actual missing names and allowlisted trace problems, delivery counters/rejections and verification flags. Retain recorded native or native-with-Collector-mirror mode and guided flag. Omit raw spans, identities, attributes, events, identifiers and timing from this summary; null means unavailable observation, not zero.

The client verifies run, mode, manifest, assertion, expected design and verification consistency. A scoped navigation action opens the existing Trace Explorer for the exact run and selected scenario. It re-reads the native pair and refuses a missing or ambiguous requested scenario rather than substituting the first assertion. Standalone run selection and audit exports remain unchanged.

## Consequences

Complete telemetry is not proof of a successful protected operation; a successful operation is not proof of complete telemetry. Intentional expected drops or partial-success receiver rejections may pass; an unexpected drop with an otherwise successful read must fail the trace assertion. Mirror acknowledgement is not actual Collector debug verification, and the graph is not a service reachability overlay. No new runner, telemetry transport, persistence, authenticated evidence or production control-effectiveness claims.

Next: split E08.5e into reviewable E08.5e1 containment (Lab 09, 23 scenarios) and E08.5e2 retirement (Lab 10, 42 scenarios); then E08.6.
