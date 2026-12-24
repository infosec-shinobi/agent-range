# H04 — Pluggable model gateway delivery plan

Owner approved staged delivery on 2026-12-24. The formal H04 roadmap package
remains Open; these increments do not increase the roadmap package total.
[H03 provider contract](../adr/ADR-039-model-gateway-provider-contract.md) is
implemented but awaits hosted acceptance. No gateway backend is enabled today.

## Ordering and prerequisites

- Follow up F05 runtime policy (owner requests retiring Python 3.12; replacement
  floor to confirm), H03 hosted failures and remaining F05 acceptance separately.
- Prioritize H02 scoped internal collection and OPA health. SPIRE server/agent
  live checks depend on D01 acceptance, but do not delay collector/OPA or
  independent H04.1 offline work waiting for Docker. H02 is not complete until
  scoped internal health/freshness, outage and recovery are validated.
- Review pinned gateway releases and image dependencies before implementing each
  adapter. Do not infer identical behavior from their shared API style. Add scoped
  health observations as each adapter lands, respecting [ADR-008](../adr/ADR-008-service-observation-contract.md).
- Keep default no-model and all existing offline labs unchanged. No real keys
  or paid calls in baseline CI. H05 owns UI/settings/apply, I08 custom agent
  integration, and H04 runtime enforcement. Do not prematurely enable a Free Lab
  catalog adapter or expose provider administration interfaces.

| ID | Status | Deliverable | Acceptance |
| --- | --- | --- | --- |
| H04.1 | Open | Deterministic synthetic model backend and shared provider adapter interface | Local scoped fixture, deterministic output without an LLM, explicit route, bounded requests, no credential/network egress; positive and negative real local assertions and independent request counts. |
| H04.2 | Open | LiteLLM pinned optional profile and security assertions | Confirm actual pinned version/config, synthetic upstream only; independently prove readiness, identity/policy denials, authorized routing, request/token budget enforcement, no bypass, sanitized telemetry, outage/recovery and cleanup. |
| H04.3 | Open | Bifrost pinned optional profile and equivalent assertions | Repeat same scoped assertion contract without assuming LiteLLM endpoint semantics; document observed differences, no synthetic-to-real fallback. |
| H04.4 | Open | Commercial BYOK and DIY/self-hosted upstreams | Implement opt-in route consent, scoped server-side reference resolution, atomic budget reservations and reconciliation, TLS/destination restrictions, deadlines and sanitized results. Test with controlled local upstreams; actual commercial calls only with owner's scoped key, explicit cost approval and reviewed provider config. |
| H04.5 | Open | Cross-provider security, failure-mode and isolation validation | Same scenario/evidence definitions against both pinned providers, independent actual effects, denial/outage/recovery, route and project separation, restart/concurrent budget checks, zero unintended outbound requests, evidence redaction and scoped cleanup; track unexecuted real-provider and Docker acceptance. |

Each increment gets targeted tests, full applicable regression review, ADR or
contract refinement as warranted, recorded validation limitations and an atomic
commit. H04 is not Complete until the parent criteria and required acceptance
are met; no implicit support for untested upstreams. No raw keys, prompts,
provider errors, billing records or raw upstream destinations in evidence.
