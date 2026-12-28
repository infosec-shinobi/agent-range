# ADR-071: Closed commercial Cohere Chat V2 planning candidate

- Status: Accepted for restricted offline planning; commercial execution and qualification not implemented
- Date: 2026-12-28
- Work package: H04.4d2b2b3a
- Extends: [ADR-059](ADR-059-real-route-approval-metering-contract.md),
  [ADR-065](ADR-065-reviewed-real-model-protocol.md),
  [ADR-067](ADR-067-joined-controlled-real-execution.md),
  [ADR-068](ADR-068-closed-reviewed-reference-meter.md);
  follows [ADR-070](ADR-070-restricted-private-diy-deployment-authority.md)

## Context and decision

The previous bounded private DIY candidate does not confer commercial spending
authority. Independently review a dated active commercial model before enabling
any external route. As reviewed 2026-12-28, Cohere's
[model inventory](https://docs.cohere.com/docs/models) lists
`command-r7b-12-2024` as live. The
[model documentation](https://docs.cohere.com/v2/docs/command-r7b) specifies
128,000 context tokens, 4,000 maximum output tokens, USD 0.0375 per million
input and USD 0.15 per million output tokens.
Do not treat dated identifiers that have been retired as eligible, and do not
replace this dated model with a moving alias or another provider.

The [Chat V2 API reference](https://docs.cohere.com/v2/reference/chat),
[native Chat example](https://docs.cohere.com/v2/docs/retrieval-augmented-generation-rag)
and [pricing explanation](https://docs.cohere.com/v2/docs/how-does-cohere-pricing-work)
establish a different contract from OpenAI-compatible Chat Completions:
HTTPS POST to `https://api.cohere.ai/v2/chat`, bearer authentication, one
nonstreaming text message, explicit `max_tokens`, strict safety mode and no
tools (`tool_choice: NONE`), no documents, citations, retrieval, multimodal
data, logprobs or reasoning fields. Some guide examples use older response
shapes; the reviewed native response is `usage.billed_units` and
`usage.tokens`, each with input/output counts, not legacy `meta`.
Only the exact native shape is accepted; unfamiliar fields, missing counts,
noninteger counts and unexpected finish reasons are denied. The native
response does not echo the model; fixed request association is not provider
attestation of the served model.

Split commercial work into a **planning-only** increment (b3a) and an explicit
account authority/joined-effect increment (b3b). The latter must establish
fresh account tariff, data consent, billing/rounding/fees, all hidden/billable
dimensions, owner's spending policy and fixed verified public peer prior to
allowing a reservation. The provider's
[spending limit FAQ](https://docs.cohere.com/docs/cohere-faqs) describes a
monthly account control, not a per-request cost guarantee. Do not assume
account pricing, minimum fees, tax, cached-token discounts, emergency
shutdown, key scope or financial liability from public-list prices.
If a safe upper bound cannot be established, leave dispatch disabled.

## Implementation

- Closed native protocol and reserved model/meter/pricing identifiers require
  complete exact matching: one commercial bearer route, canonical HTTPS base
  endpoint, versioned dated model, immutable review digests and explicit opt-in.
  Partial or mixed identifiers cannot downgrade to the generic fixture codec.
- Fixed synthetic `Hello` only, 512-byte canonical request, at most 512
  requested output tokens (deliberately below the documented 4,000), 16 KiB
  native response limit. Full 128,000 context reserved in the **plan** plus
  requested output to conservatively include framing/hidden provider-added
  input; not an independently proven tokenizer or actual provider cap.
- Public-list tariff is 37,500/150,000 micro-USD per million input/output,
  zero fixed fee assumption and upward rounding of each dimension to one
  micro-USD (internal accounting unit, not asserted vendor rounding).
  A 512-output plan totals 128,512 tokens and 4,877 micro-USD ($0.004877).
  The existing host approval, identity, route policy, scope and cost checks
  still apply. A smaller metering bound or alternate prompt is denied.
- Parse native single assistant text with COMPLETE/MAX_TOKENS. Conservative
  candidate charges the maximum of billed and total counts per dimension at
  full list rate; no cache discount. Known cached count must be nonnegative
  and no greater than total input. Inconsistency, context overflow within
  individual bounds or invalid/unknown usage retain uncertainty; valid
  per-dimension overage is an incident *candidate*, never released text.
  Strictly reject alternative or unpriced dimensions (e.g. cache writes,
  reasoning, tool usage), duplicate JSON keys, non-finite numbers, malformed
  or oversized wire and mismatched request/reservation. Provider-reported
  counts are not independent token validation or actual billed cost.
- Keep planning observational. Durable reserve, credential provisioning and
  standalone resolution, peer registration/probe and the controlled executor
  deny this candidate. No new schema migration, default route, management
  endpoint, network request, external credential or direct commercial
  authority is introduced. Synthetic, reference and vLLM paths are unchanged.
  Parsed response candidates/evidence do not establish persisted authority,
  settlement, incident effects or live qualification.

## Validation and remaining work

Nine new deterministic tests cover native wire, tariff/cap, fixed canary,
partial review, scope/policy, underbound, native usage and cache treatment,
over-bound/uncertain/unknown usage, request/reservation correlation, evidence
sanitization and persistent denial effects. Network and DNS are forbidden
during these fixtures. A real temporary authority database verifies planning
does not create reservation, settlement, credential, destination, peer or
dispatch rows; no actual credential is provisioned.

Clean Linux Python 3.13.5 code candidate 85c4b87 passed all eight automated
workspace gates, including packaged ASGI smoke: 1007/1016 regressions
(318 tools, 613 backend, 85 frontend; nine skips, zero failures).
158/158 targeted real-model tests passed on both Linux Python 3.13.5 and
3.14.11. Existing Vite large-chunk and Starlette TestClient deprecation
warnings remain. No new runtime dependency. Previous exact hosted
52329947807 passed all six required jobs, including Linux 3.13/3.14,
Windows PS5.1/PS7, isolated control API and dependency audit. Intermittent
Windows fixture failures remain open; macOS advisory unscheduled.
No live commercial calls.

Next b3b: independently verify current model and account-specific price,
fees and token semantics; implement immutable fresh scoped account/destination
review, explicit one-shot consent, verified public peer and joined
credential/dispatch/settlement effects with independent controlled fixtures.
H04.4e/H04.5 own registered and actual acceptance. Record any unavailable
owner/account/network/live test rather than treating source review or a
fixture as real runtime qualification. No paid call without explicit owner
consent and key. General DIY prompt preflight and data/egress consent remain
separate work.

[ADR-072](ADR-072-commercial-account-review-authority.md) implements the first
account authority increment, with a distinct v9 profile. Neither review
confers credential, budget or dispatch authority.
