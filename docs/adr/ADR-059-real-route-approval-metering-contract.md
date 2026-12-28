# ADR-059 — Real-route approval and metering contract

**Status:** Accepted (H04.4a local contract implementation; no runtime
qualification). H04 remains Open. [ADR-060](ADR-060-shared-real-model-authority.md) implements H04.4b1 durable shared approval; [ADR-061](ADR-061-atomic-real-model-reservations.md) implements b2 atomic reservation; [ADR-062](ADR-062-conservative-real-model-reconciliation.md) implements b3 reconciliation. No model or network is enabled by this change.

## Decision

Preserve [ADR-039](ADR-039-model-gateway-provider-contract.md)'s exact
host-owned intent v1 and agent request shape. Add a separate, versioned,
bounded private **real approval intent** envelope in
`dashboard/backend/real_model_contract.py`. Only the trusted operator
boundary supplies the envelope; no dashboard, HTTP admin or agent route
parses it. Existing synthetic profile, store, ingress, and gateway adapters
continue to deny real configurations. It neither creates nor activates
a generation and does not resolve a credential, tokenize, contact a
provider or reserve money. The offline default is unchanged.

The envelope is strict UTF-8 JSON of at most 131072 bytes: exactly
`schema_version: 1`, `config` (unchanged strict H03 v1) and `reviews`
(one per route, no extras, duplicates or missing routes). Reject disabled,
synthetic or mixed real/synthetic configurations, all-zero generation, absent
real-call consent and unsupported protocols. Real-only configurations may
have multiple independently reviewed routes. A real gateway profile is
not a synthetic fallback.

Each private review binds:

- `route_id` — exact H03 route.
- `protocol` — initially only `openai_chat_completions_v1`, a proposed
  single bounded text chat request/response protocol; no claim of actual
  vendor support. Native non-compatible protocols, tools, streaming,
  multimodal inputs, alternate routing and retries are not implied.
- `authentication` — `bearer` required when H03 has an opaque credential
  reference; `none` only for explicitly reviewed unauthenticated DIY with
  no reference. Commercial must use a reference and HTTPS per H03.
- `meter_review_sha256` and `pricing_review_sha256` — nonzero exact 64
  lowercase hex content digests of operator-reviewed metering and tariff
  assumptions. They bind a review revision, not prove that a review occurred
  or automatically fetch/verify a vendor tariff. The operator and later
  adapter must establish trustworthy bounds including model/version,
  framing, hidden billed tokens, per-call charges and rounding; unsupported
  or unbounded charging semantics must fail closed.
- `pricing` — integer USD micro-units (1 cent = 10,000 micro-USD,
  1 USD = 1,000,000 micro-USD): input and output rates in micro-USD per
  million tokens, a fixed per-request micro-USD charge, and positive
  billing quantum in micro-USD. Rates and fixed charge are bounded;
  floats, bools, negative values, missing values and unknown fields deny.
  Commercial requires a positive reviewed tariff and H03 positive consent
  cost cap; DIY may explicitly declare a zero monetary tariff, with token
  and request limits still required. No live pricing lookup.

Domain-separated SHA-256 binding covers the complete parsed H03
configuration (scope, generation, gateway, route order, exact endpoint,
opaque reference, model, agent list, limits, consent) and canonical review
inventory. Review order is normalized to route order. Any change to
configuration, destination, reference, model, tariff, review revision,
or agent membership requires a different binding and future new approval.
A digest is not a credential or signature. The H04.4b durable store must
enforce compare-and-swap rotation, one active generation per scope across
synthetic/real paths, permanent generation tombstones, revocation and no
automatic restart renewal. Do not create a parallel independently
activatable real ledger. A's pure planner cannot enforce these durable
properties itself.

## Reservation planning

Trusted code supplies the exact current approval binding, fresh H03
verified identity and route policy, and a `TrustedInputBound` from the
reviewed server-side meter. The latter binds approval digest, route ID,
review digest and SHA-256 of the exact bounded raw request, plus a positive
integer upper bound covering all billed input including protocol overhead.
No caller-provided token estimate, byte-unit fallback or guessed tokenizer
is accepted. This is a typed trusted boundary, not a verified identity,
meter or active-approval lookup. Revalidate the parsed intent, check active
binding, parse the existing fixed request, check identity/policy first,
then metering binding and actual configured per-call limits. An incompatible
or missing review/bound denies. Model aliases and destinations are selected
only from the reviewed configuration later.

Propose one request, the trusted input token upper bound and the requested
output cap. The private plan retains the exact approval digest, authenticated
agent ID and raw request digest for transactional reservation correlation;
none is emitted in public evidence. For each token category, multiply tokens by its integer rate
and round upwards to the reviewed billing quantum:

```text
q = billing_quantum_microusd
input_reservation  = q * ceil(input_tokens  * input_rate  / (1_000_000 * q))
output_reservation = q * ceil(output_tokens * output_rate / (1_000_000 * q))
fixed_reservation  = q * ceil(fixed_microusd_per_request / q)
cost_reservation   = input_reservation + output_reservation + fixed_reservation
```

Perform integer arithmetic only, rounding each category independently to
avoid under-reservation. Require at least a minimal call can fit the
consent cap at parse time and each actual proposal fits the full
per-generation cost cap. Example fixture: 11 input at 3 micro-USD/token,
7 output at 10 micro-USD/token, 1 fixed, 10 micro-USD quantum -> 40 +
70 + 10 = 120 micro-USD upper bound. It is a fictional test tariff, not
a real provider price. The reviewed tariff must bound all billed usage,
including any reasoning/output overhead; if this is not supportable do
not run that adapter. The actual metering implementation must ensure
provider output cap is an upper bound on all billed output, not just
visible output.

This is a **proposal** only. It neither inspects nor reduces the remaining
aggregate budget; H04.4b must revalidate current authority/identity/policy
and bind the exact private agent/request digest in the same transaction
that commits request, token and cost reservations,
before resolving a key or opening a connection. Ambiguous calls retain the
full reservation; reconciliation requires validated exact reservation
identity and trustworthy provider usage, never replenishes the request
counter, and cannot exceed the reviewed upper bound without a fail-closed
incident state. No implicit retries.

## Sanitized evidence

Version 1 projection emits only fixed event/reason, `budget_state:
not_reserved`, `dispatch_state: not_executed`, `qualification:
not_assessed`. A successful plan also emits validated scope, generation,
route ID and proposed request/input/output/cost bounds. The private
config, route review, meter proof and plan binding are excluded from public
serialization. No endpoint, model alias, prompt, response, credential
reference, key, request hash, review hash, rate or raw diagnostic.
A proposal cannot count as an actual invocation, budget debit or effective
control. H04.4b/d must extend evidence with independently observed
reservation and dispatch/reconciliation facts; don't silently reinterpret
this schema.

## Validation and next steps

`python -m unittest dashboard.backend.test_real_model_contract
dashboard.backend.test_model_gateway_contract -v` checks both gateway
intents, commercial and DIY (including explicit optional authentication),
exact binding, review inventory, malformed/unsupported routes, exact
request metering proof, per-call and cost arithmetic/limits, denied
identities and policies, safe evidence, no socket/DB effects and existing
synthetic path denial. No live key, provider, DNS or token metering
qualification. H04.4b is next; H04.4c supplies destination and scoped
credential enforcement, H04.4d implements reviewed protocol-specific
meter/transport, H04.4e independent live acceptance. H04.5 and H05 remain
separate. Existing H02, LiteLLM and Bifrost live acceptance stays open.
