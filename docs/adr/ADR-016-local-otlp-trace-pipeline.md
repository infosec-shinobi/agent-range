# ADR-016 — Local OTLP trace pipeline and independent completeness checks

**Status:** Accepted for E04 lab design; Collector runtime validation pending.

## Context

Labs 05–07 demonstrate independently enforced tool, approval and context controls. E04 needs an actual correlated multi-hop workflow, without replacing prior manifest/evidence contracts or requiring Docker to learn. ATLAS-L09 motivates bounded trace continuity and explicit trace loss rather than equating missing telemetry with no effect.

## Decision

Use a separate representative agent/approval-policy/gateway/tool workflow over disposable loopback HTTP. Distinct capabilities authenticate roles; a narrow validated W3C sampled traceparent propagates through real client/server hops but is not authorization. Record only approved synthetic attributes/events and independently measured record effects. Export one valid bounded OTLP/HTTP JSON span to a separate local receiver; check the OTLP response body and compare actual received parent topology, time nesting, decision/events and effect counts to a fixed case contract. Explicit omission and receiver partial rejection must yield incomplete trace status while authorization/effects are evaluated independently.

Provide an optional version-tag-pinned OpenTelemetry Collector core Compose project (loopback HTTP receiver, local debug exporter only). Mirror just the locally accepted bounded span subset, track transport acknowledgements, and separately compare captured detailed debug span IDs/parents/names with the native run. Core validation needs no new dependencies. Preserve exact ATLAS-L09 draft design links separately from local observations.

## Consequences

The native receiver is not the Collector or a general SDK. The optional Collector configuration and live output remain desktop validation work; native HTTP and mirror semantics have fixture tests. No durable or signed evidence, production IAM, real human consent, remote telemetry backend, actual model instrumentation or distributed guarantee. E05 adds visual trace/audit assurance; E08 integrates dashboard execution and history.

E08.2c follow-up: the dashboard-owned runner uses the native receiver only, with guided false, exact run identity and bounded lifecycle events. The optional Collector route remains a CLI experiment; its acknowledgements are not verified debug delivery. See [ADR-020](ADR-020-dashboard-native-run-adapters.md).
