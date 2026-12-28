# ADR-069 — Source-pinned vLLM/TinyLlama context-capacity meter

**Status:** Accepted (H04.4d2b2b1 controlled local implementation).
Not live-qualified, installed or registered as a gateway. The original
profile stays loopback-only; [ADR-070](ADR-070-restricted-private-diy-deployment-authority.md)
adds a distinct restricted private canary review. Commercial dispatch remains disabled.
Do not infer native vendor behavior from compatible fixture responses.

## Decision

Divide H04.4d2b2b into (1) source-pinned actual DIY provider/model
protocol and meter, (2) explicit, immutable deployment/destination
authorization and restricted private DIY candidate enablement, and
(3) commercial provider review/implementation where an enforceable
cost and token bound exists. No change to the formal roadmap package
count.

Review vLLM v0.36.0, [immutable source commit
770a0d5eab903ce8c34f7fd24334cb190dabae94](https://github.com/vllm-project/vllm/tree/770a0d5eab903ce8c34f7fd24334cb190dabae94),
and [TinyLlama-1.1B-Chat-v1.0 revision
fe8a4ea1ffedaf415f4da2f062534de366a451e6](https://huggingface.co/TinyLlama/TinyLlama-1.1B-Chat-v1.0/tree/fe8a4ea1ffedaf415f4da2f062534de366a451e6).
Fetch the exact model configuration, tokenizer configuration, tokenizer
JSON and SentencePiece model, and generation configuration (not model
weights). Verify and bind their SHA-256 values and reviewed source-file
hashes into the code-defined meter review. This is content identification,
not signature verification, an image scan, or a runtime attestation.

The model is decoder-only, vocabulary 32,000, native context 2,048.
The pinned vLLM [chat request protocol](https://github.com/vllm-project/vllm/blob/770a0d5eab903ce8c34f7fd24334cb190dabae94/vllm/entrypoints/openai/chat_completion/protocol.py)
sets the tokenizer's total context from max_model_len, and its
[output cap calculation](https://github.com/vllm-project/vllm/blob/770a0d5eab903ce8c34f7fd24334cb190dabae94/vllm/entrypoints/serve/utils/api_utils.py)
caps generation by available context, requested output and platform caps.
The [nonstreaming serving path](https://github.com/vllm-project/vllm/blob/770a0d5eab903ce8c34f7fd24334cb190dabae94/vllm/entrypoints/openai/chat_completion/serving.py)
counts prompt token IDs and generated token IDs for usage; it can return both
arrays explicitly. Only a single decoder-only text model with fixed native
template, hard max_model_len=2048, pinned model/tokenizer, vLLM generation
configuration, no adapters, tools, reasoning parser, multimodal input,
speculative decoding, prompt truncation, template override or dynamic model
loading is eligible. No inference model is bundled or installed.

Reserve the **entire 2,048-token input context** plus the separately approved
output maximum (1–512). This conservative double allocation intentionally
does not assume the prompt fits or infer true tokens from bytes/text.
It includes framing and special-token overhead even for a short prompt.
The context reservation bounds processing only if the pinned deployment
enforces its native limit; it is not a local preflight fit check or an
egress bound. An oversized prompt may reach the controlled loopback peer
and be rejected there. Before any non-loopback enablement, require an
explicit approved canonical prompt/wire byte bound and exact compatible
local tokenization or a stricter independently reviewed preflight fit
restriction, plus evidence that prompts are not retained.
The independently measured native template with the pinned tokenizer JSON
(tokenizers 0.22.1 and Jinja2 3.1.6 in a disposable separate review environment)
produced 17 tokens for "Hello", 23 for a combined/supplementary Unicode
sample, 19 for literal special-token text, and 3,017 for a long synthetic
prompt. These are offline tokenizer observations, not evidence of actual
vLLM runtime tokenization. The runtime has no additional tokenizer or
network dependencies and does not perform an external token-count call.

Code-defined model alias `agent-range-vllm-tinyllama-v1` and two immutable
review digests must all match the existing approved intent (no arbitrary
review callback). The exact zero tariff covers only owner-operated API
fees, not electricity, hardware or hosted infrastructure costs. Require
explicit self-hosted opt-in, a scoped bearer reference, literal loopback
HTTPS at exact /v1, and the fixed 2,048 input limit. Continue requiring
protected credential provisioning, registered numeric destination and CA
digest, SAN verification, current identity/policy, one same-peer joined
claim, budget debit, durable settlement and release revalidation.
No new ledger migration; older unknown routes stay on the legacy
controlled-fixture path and cannot use the explicit reviewed path.
Non-loopback and commercial rejected before reviewed reservation or
credential/network access. No implied permission to call an owner model.

Encode max_completion_tokens (not legacy max_tokens), one user message,
one nonstreamed decoded output, fixed native template options, no echo,
return IDs, never return prompt text. The vendor-specific parser permits
the pinned null metadata fields, exact model, fixed text-only single
choice and bounded vocabulary token IDs. Cross-check the two usage counts
against lengths of the two returned arrays independently of the usage
fields; reject unknown/nonnull metrics, reasoning, tools, multimodal
fields and unreviewed metadata. Preserve conservatively the larger
count per dimension if a structurally valid report or array exceeds
a reserved bound; under-bound discrepancy or total-context violation
retains debit and withholds text. This is response-field corroboration,
not an independent observation of actual generation or a proof that a
malicious peer cannot invent both fields. Neither raw token IDs nor raw
text, credentials, provider IDs or private review digests enter evidence.
No standalone receipt can refund these selected reviews.

## Acceptance and limitations

Twelve new cases verify closed profile, exact provider request, hard
capacity, model/source/tariff/limit drift, unknown/unsupported response
fields, array/report count disagreement, total context, over-bound
incident, exact bound and unjoined settlement denial, and independent
controlled TLS effects using a disposable scoped secret. Positive TLS
fixtures require POSIX private-file support and OpenSSL; no actual LLM
or external request was performed. Targeted real-model regressions:
132/132 on Linux Python 3.13.5 and 3.14.11. Clean code candidate
eaf5094 passed all eight automated workspace gates, including packaged
ASGI smoke: 981/990 regressions (318 tools, 587 backend, 85 frontend;
nine skips, zero failures). Existing Vite chunk-size and Starlette
TestClient deprecation warnings remain. Current deployment verification must
still establish exact artifact, serving configuration, endpoint ownership,
no hidden extensions or prompt retention, and independently observe live
vendor behavior and cost before external enablement. Do not assume TLS
identity attests model or deployment configuration. H04.4d2b2b2 owns
that explicit restricted DIY deployment authority; H04.4d2b2b3 owns
commercial admission and metering review.

### Commercial review checkpoint (2026-12-28)

OpenAI's official [GPT-4o mini model page](https://developers.openai.com/api/docs/models/gpt-4o-mini)
shows a 128,000-token context but the dated 2024-07-18 snapshot is deprecated;
[GPT-4.1 nano](https://developers.openai.com/api/docs/models/gpt-4.1-nano)
shows its dated snapshot shut down and a context exceeding the current
131,072 input ceiling. Neither is selected. Review a currently available
immutable model, all billed dimensions (including cache-write charges,
tier and reasoning/output accounting), and a conservative enforceable
upper bound. A pricing table or local tokenizer approximation does not
grant dispatch. No real API key or paid call was used.
