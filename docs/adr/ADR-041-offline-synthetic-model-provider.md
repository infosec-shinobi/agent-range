# ADR-041 — Offline synthetic model provider and dispatch boundary

**Status** · H04.1 implemented, local fixture qualified; actual gateway and
cross-platform acceptance tracked separately. Extends
[ADR-039](ADR-039-model-gateway-provider-contract.md).

## Decision

Introduce a dependency-free [provider boundary](../../dashboard/backend/model_provider.py)
without enabling a gateway, a network service, an API, or an LLM. The core
range still runs with no model. This is a trusted-host fixture for later
provider adapters, not an ingress interface or a production isolation boundary.

- A request is a strict UTF-8 JSON object containing only `route_id`, `prompt`,
  and `max_output_tokens`. Duplicate/extra fields, invalid UTF-8/JSON,
  empty prompts, non-integer limits and bodies over 64 KiB are denied.
  There is no agent-provided model, provider, endpoint, identity, credential,
  header, tool, retry or streaming override.
- Trusted callers supply fresh, independently obtained `TrustedAgent` and
  `RoutePolicyDecision` objects. H03 `admit` checks exact scope, generation,
  agent, route, active lifecycle and per-call bounds before reserving anything.
  This fixture does not authenticate or query a policy authority. Neither
  the low-level adapter nor the ledger is an agent-facing API.
- A typed `ProviderAdapter.dispatch(ProviderRequest) -> ProviderResponse`
  receives only the server-resolved scope, generation, route, model alias,
  prompt and output/deadline limits. The synthetic runner selects the fixed
  local adapter, never dynamically loads a provider. Both gateway intents
  can exercise the same fixture; neither is a compatibility claim. Any
  real-upstream configuration fails closed, with no credential resolution,
  client initialization, socket, DNS, proxy or provider fallback.
- The fixture emits a fixed ASCII response, truncated to the approved output
  bound. It does not interpret or echo the prompt, call tools, or simulate
  semantic intelligence. Metering is explicitly UTF-8 byte units, **not**
  provider tokenizer counts. Output is bounded independently (32 KiB ceiling).
  This fixed computation is local; live transport timeouts are future work.
- Budget storage is an explicitly provisioned SQLite file in a trusted,
  private host directory for one approval generation. Exclusive creation
  refuses existing paths. A fingerprint binds the entire synthetic config;
  each route has a separate request and token window. Reopening uses
  read/write-existing mode, not auto-creation. A transaction reserves one
  request and input + maximum output units before dispatch; concurrent calls
  cannot exceed configured windows. Missing, corrupt, locked or differently
  bound storage denies. The full reservation remains charged on success
  or failure (no refunds, replenishment, ambiguous retry or paid calls).
  Reconciliation and priced usage are not implemented. Restart means reopen
  the same owned ledger, not provision a new one. The trusted owner must
  protect the path and retain it; deletion, rollback, copying or deliberate
  re-provisioning by that owner is not a security boundary in H04.1.
- The adapter independently counts actual fixture dispatches per route in
  memory (not durable evidence); tests compare those counts with SQLite
  effects and outcomes. No prompt/output, secret, URL or raw error is stored
  in the ledger. Result representations suppress response content; structured
  fixture usage is distinct from a persisted evidence schema. Do not persist
  the response object as evidence. No health probe is appropriate for this
  non-deployed, non-networked fixture.

## Acceptance and next work

Run from the repository root with Python 3.13+ (3.14 preferred):

```bash
python -m unittest dashboard.backend.test_model_gateway_contract dashboard.backend.test_model_provider -v
```

Actual fixture calls exercise deterministic bounded output, positive exact
admission, inactive/mismatched identity and policy denials, strict payloads,
byte metering, disabled model, real-upstream rejection, durable request and
token bounds, concurrent connections, storage failure and recovery, separate
scope/generation/route windows, no retry/refund on failure and no prompt in
the ledger. Socket creation and DNS are prohibited by tests. The typed
adapter/ledger are private trusted-host components, not security controls
against code running in the same interpreter.

H04.2 owns the first pinned LiteLLM profile, local synthetic HTTP facade
and actual identity/policy ingress, protected generation lifecycle and
network isolation, readiness, transport deadlines and bounded telemetry.
H04.3 qualifies Bifrost separately; H04.4 owns real credentials, transport,
cost/reconciliation and external egress; H04.5 owns cross-provider acceptance.
No provider is enabled or supported by these fixture tests. See the
[delivery plan](../architecture/h04-model-gateway-delivery.md) and
[validation backlog](../validation-todo.md#h03h05--i08--optional-live-model-provider-acceptance).
