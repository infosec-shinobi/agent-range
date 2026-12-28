# ADR-068 — Closed reviewed reference meter selection

**Status:** Accepted (H04.4d2b2a, controlled local reference only).
[ADR-069](ADR-069-source-pinned-vllm-context-meter.md) starts H04.4d2b2b1 using a source-pinned controlled DIY candidate. H04.4d2b2b must independently review and qualify actual commercial and DIY
provider tokenization, overhead, usage and pricing before external enablement.
No model or real gateway is enabled by this ADR.

## Decision

Split H04.4d2b2 into a closed executable meter-selection boundary (b2a)
and provider-specific review/enablement (b2b). A syntactically valid
operator-provided meter/pricing digest is not a trusted executable meter.
Use the existing exact generation-bound intent and route review digest;
no new authority table, reset, dynamic imports of provider adapters,
agent-selected tokenizer or acceptance of an arbitrary meter callback.
A code-defined, immutable reference profile binds the model identifier,
protocol, actual counting rules, authentication, destination eligibility
and exact zero tariff via two domain-separated review digests. A route
that claims any reserved reference identifier must match the entire
profile. Unknown reviews cannot use the explicit reviewed path.
The pre-existing H04.4d2b1 host-only controlled-fixture entry remains
compatible; it can neither bypass the selected reference meter nor
send to external peers. The host operator, code and protected storage
remain trusted.

Reference model identifier: `agent-range-scalar-reference-v1`.
This is not a production model or a general UTF-8/token approximation.
For this independent local reference protocol only, each Unicode scalar in
the one decoded canonical user message is a token, plus four explicit
framing tokens (BOS, USER, EOT, ASSISTANT); output is one token per
Unicode scalar, with no billed EOS. No normalization or truncation.
Count supplementary and combining code points independently, reject
surrogates, include all fixed framing and reject the whole request above
the approved input cap. The exact zero-price tariff has no fixed fee
and a one-micro-USD quantum. Only unauthenticated, zero-cost,
literal-loopback self-hosted destinations are eligible, subject to all
existing peer, TLS, authorization and reservation restrictions.

The trusted host can call `reserve_reviewed` and then `execute_reviewed`
on the existing joined executor. No token report is supplied by the
caller in either method. Other routes are denied in these methods.
Independently recompute the bound for any selected reference route after
identity and policy admission inside the authority transaction, including
legacy reservation calls, and again before the joined claim and send.
Use the existing v7 authority, exact persisted reservation, one same-peer
exchange and claim-bound settlement; no new migration. Reference usage
cannot refund a reservation through standalone trusted receipt
reconciliation. A valid observed under-bound response must additionally
match the independently counted input and text output and zero cost
before promotion to trusted usage. An inconsistent in-bound report
retains the full debit and withholds text. If reported usage is over-bound,
preserve the incident; if independently counted text is over-bound despite
a smaller usage claim, conservatively create the same scope-wide incident.
No raw prompt, text, model, review digest or provider ID is added to public
evidence.

## Acceptance and remaining work

Ten new local regression cases cover canonical Unicode/framing metering,
partial review selection, unknown and external denial, price/model/limit
drift, forged legacy meter/reservation, unjoined refund denial, policy and
request-budget enforcement, and actual independent loopback HTTP effects
with correct usage, under-reported usage, reported over-bound usage and
independently observed over-bound text. These are controlled behavioral
observations, not a real LLM tokenizer or live provider guarantee.
No Docker, external model traffic, paid calls or real credentials.

Clean Linux Python 3.13.5 code candidate a5c574c: 969/978 regressions (318 tools, 575 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed. Targeted real-model 120/120 on Linux Python 3.13.5 and 3.14.11 (ten new). Existing Vite large-chunk and Starlette TestClient deprecation warnings remain.

H04.4d2b2b must review versioned actual provider/model/encoding and chat
template, all billed overhead and hidden/reasoning tokens, hard output
limits, exact usage contract and conservative tariff, then implement
explicit immutable adapter registration and restricted commercial/private
DIY opt-in. Do not enable any adapter whose upper bound cannot be
established. H04.4e retains registered deployment and independent live
effects and owner-approved cost qualification; H04.5 retains cross-provider
acceptance. Offline default and both synthetic gateways remain unchanged.

### Initial primary-source review for H04.4d2b2b (2026-12-28)

- [OpenAI Chat Completions API](https://developers.openai.com/api/reference/python/resources/chat/subresources/completions/methods/create):
  legacy max_tokens is deprecated and rejected by certain reasoning models;
  max_completion_tokens bounds both visible and reasoning tokens. The
  existing generic text-only request encoder therefore is not a universal
  commercial protocol implementation.
- [OpenAI token counting](https://developers.openai.com/api/docs/guides/token-counting):
  exact provider-side input counting uses the Responses API request format
  and includes hidden formatting tokens. Do not assume that a plain-text
  local token count or a different API's counting endpoint bounds Chat
  Completions, or send prompts to a counting endpoint without separate
  approved data-egress/credential/cost authority.
- [vLLM OpenAI-compatible server](https://docs.vllm.ai/en/latest/serving/openai_compatible_server/):
  chat encoding depends on the deployed chat template and tokenizer; an
  operator can change the template. Review a specific immutable deployment
  revision, tokenizer assets, chat template, generation configuration and
  exact response usage before registering it.

These are preliminary documentation observations, not a completed provider
review. Pin exact vendor source and model/encoding or verified contract in the
next increment; check current tariff and all billed dimensions before any
owner-approved call. No external provider enabled on the strength of these
documentation observations.
