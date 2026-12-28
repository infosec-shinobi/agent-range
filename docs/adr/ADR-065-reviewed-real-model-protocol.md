# ADR-065 — Reviewed real-model text protocol contract

**Status:** Accepted (H04.4d1 pure local implementation). No real provider
enabled or qualified; [ADR-066](ADR-066-bounded-real-model-http-exchange.md) covers the private transport component; [ADR-067](ADR-067-joined-controlled-real-execution.md) covers joined controlled local execution. Actual provider meter and usage semantics remain outstanding.

## Decision

Reuse the private real approval, exact H03 agent payload, and durable budget
contracts of ADR-059–064. Introduce a private deterministic OpenAI-compatible
chat-completions subset rather than a generic provider proxy. Explicitly encode
the approved model, one user message, max_tokens, stream=false and n=1.
No agent-selected headers, model, URL, tools, system messages or options.
Canonical UTF-8 body and original request have separate SHA-256 digests;
the reviewed meter report must match both, the approval, route and reviewed
meter digest. No byte or claimed-token fallback; no actual meter is registered.
A meter must bound all billed input overhead, not simply prompt tokens.

Accept only bounded UTF-8 JSON (128 KiB wire; 32 KiB text), unique keys, exact
approved response model, one assistant text choice, stop/length finish reason,
and integer prompt/completion/total usage with consistent arithmetic.
Optional null refusal/logprobs are allowed; unknown fields, tool calls,
streaming, nonfinite data, invalid UTF-8 and unsupported response extensions
are denied. This deliberately strict subset may reject actual vendor envelopes
(including optional metadata); qualify separately rather than silently discard
unknown billing/feature semantics. Request and response shapes are independent
of synthetic LiteLLM/Bifrost fixtures.

Verify the candidate against the exact request and reservation plan (including
reviewed rounded tariff). An under-bound valid response contains private text
and an untrusted usage candidate. A structurally valid over-bound usage
observation retains reported counts and bounded tariff arithmetic but suppresses
text. Unknown or malformed response gives no candidate; uncertain settlement
must retain the full debit. Neither candidate is TrustedUsage, proof of
provider authenticity, or actual billed cost. No public response release,
durable authority change, network, secret resolution or real tokenizer occurs.
Sanitized fixed evidence omits payloads, provider identifiers and review hashes
and claims neither dispatch, budget settlement nor qualification.

## Consequences and acceptance

H04.4d2 must independently verify actual reviewed meter and tariff semantics,
bind the exact bytes to the durable reservation and one-attempt authority,
send only on the same verified peer, bound HTTP framing and deadlines, and
reconcile before releasing any output. Never reuse a peer-only probe or retry
uncertain requests; fail closed and retain authority across failures. Actual
commercial/self-hosted adapter compatibility, independent effect evidence,
registered deployment and paid acceptance remain outstanding. Do not expose
this pure contract through agent ingress. Core offline operation is unchanged.

Twelve deterministic tests cover both gateways and both upstream classes,
canonical bytes, meter/reservation binding, malformed responses and usage,
over-bound withholding and sanitized evidence, including no socket or database
access. See the session log for regression counts and exact CI status.
