# ADR-074 — Offline native DIY prompt preflight

- Status: Accepted (preflight-only implementation; native runtime acceptance pending)
- Date: 2026-12-28
- Work package: H04.4e1a
- Extends: [ADR-065](ADR-065-reviewed-real-model-protocol.md),
  [ADR-069](ADR-069-source-pinned-vllm-context-meter.md),
  [ADR-070](ADR-070-restricted-private-diy-deployment-authority.md),
  [ADR-073](ADR-073-joined-commercial-canary-execution.md)

## Context and decision

Divide H04.4e1 into (a) offline native preflight and (b) owner-reviewed
data-egress consent and durable authority join. A context-capacity
reservation alone does not establish input fit; a fixed canary is not
permission to transmit arbitrary agent data. Preserve all existing closed
profiles and default offline/no-model behavior. No new formal roadmap
work-package count or schema migration in (a).

Add a separate, closed code-defined `vllm_general_preflight` meter and
pricing review for the ADR-069 vLLM/TinyLlama revision. It binds the
previous source and artifact review, expected optional runtime versions,
native template/encode rules, previously measured exact Hello token IDs,
and local byte caps. Eligibility requires the same model alias, self-hosted
explicit opt-in, scoped bearer reference, zero owner-operated API tariff,
2,048-token input limit and 1–512 output cap, literal loopback or RFC1918/ULA
HTTPS /v1. No DNS, remote preflight/token-count endpoint, model loading,
template override, additional messages or provider fallback. Address
eligibility is not authorization to connect; actual destination/special
address and deployment checks belong to (b). No commercial profile is
changed.

Use the existing exact canonical request encoder, with decoded UTF-8
prompt capped at 4,096 bytes, canonical JSON body at 8,192 bytes and
rendered native prompt at 16,384 bytes. These are local preflight ceilings,
not wire/egress authorization. Measure the entire native user/assistant
generation framing before checking exact input length plus **full requested
output** against the hard 2,048 context. Never clip input or output to
achieve fit. Text, including Unicode and special-token-like text, remains
untrusted data; tokenization is not prompt-injection detection or data
classification.

## Local artifact and runtime boundary

Trusted host code calls
`dashboard.backend.real_model_preflight.preflight(intent, raw, tokenizer_json=..., tokenizer_config=...)`.
Pass already acquired local bytes, never an agent-supplied file path or URL.
Verify each exact byte sequence against the committed ADR-069 SHA-256
inventory before parsing/loading; size limits are 8 MiB and 64 KiB
respectively. No model weights, remote code, network, ambient credentials,
automatic installation or default dependency changes. Other model/runtime
artifacts require independent deployment review in (b).

Lazy-load only the previously reviewed `tokenizers==0.22.1` and
`Jinja2==3.1.6` when explicitly invoked. Check distribution versions,
use Tokenizer.from_str on the verified JSON and the immutable Jinja
sandbox with strict undefined and reviewed trim/lstrip semantics on the
verified native template. Require full vocabulary size 32,000, no
tokenizer truncation/padding, one exact user message, generation prompt,
native special token variables, no added tokens after rendering. Validate
all returned token IDs and independently require the exact previous
17-ID Hello reference before measuring the requested text. Use the
[Tokenizer API](https://huggingface.co/docs/tokenizers/api/python/tokenizer);
the pinned ADR-069 source review, not an arbitrary installed model, is
the compatibility target. The optional runtime must be separately
provisioned in a trusted environment with independently verified package
provenance and current advisories; version metadata alone is not proof of
package integrity. No new dependencies in the baseline lock, no claim
that the optional packages are qualified on all platforms/Python versions.

Return private immutable NativePreflight with exact approval, route,
raw request hash, canonical body hash, review digest, complete framed
IDs and requested output. Never persist or expose raw text, rendered
prompt, token IDs, hashes, file paths or exception data in evidence.
Evidence exposes a fixed preflight outcome, with egress, budget, dispatch
and qualification all not_assessed. A fit provides no proof of identity,
current approval, provider behavior, account cost, egress consent or
deployed tokenizer equivalence.

## Explicit no-effect boundary

Reserve both new review identifiers even if partially mixed into another
model/profile. The ordinary trusted meter and pure meter binder refuse
the new profile; manually constructing a TrustedInputBound does not
bypass the existing transactional authority. Explicitly deny normal
credential provisioning/resolution, all peer registration/probing and
joined execution; no successful response parsing for this profile.
No migration, new secret file, destination row, reservation, claim,
dispatch, model ingress or runtime qualification. The preflight report
is deliberately not a MeterReport, a reservation, a consent record or
a reusable receipt. Existing local canary, private canary and commercial
canary identities and semantics remain independent.

## Validation and next

Twelve new tests cover exact canonical/body/raw binding, context fit and
one-token excess, full output, native invocation framing, byte and
artifact hash limits, absent/incorrect runtime, wrong Hello IDs, invalid
vocabulary/IDs/padding/truncation, wrong profile/mixed selection, Unicode
and sanitized evidence. Controlled tokenizer/template doubles exercise
the boundary only; they are not real native tokenizer effects. The actual
local SQLite authority tests assert no reservation, peer, credential
file or attempt even with a forged report/bound/receipt and unauthorized
effect methods. No actual tokenizer package/assets or vLLM service were
available in this execution environment. The real pinned artifact/runtime
compatibility must be independently verified with multilingual, special
token-like and context boundary samples (including actual server token ID
correlation), before egress can be qualified. No actual provider calls.

Clean Linux Python 3.13.5 code candidate e4b743e: 1061/1070 regressions (318 tools, 667 backend, 85 frontend; nine skips, zero failures), all eight automated non-Docker validation gates passed; targeted real-model suite 212/212 on Python 3.13.5. A separate actual Jinja2 3.1.6 sandbox fixture rendered template-like prompt data literally with a synthetic tokenizer (not native qualification). Local Python 3.14 interpreter unavailable; required hosted gate retained. Existing Vite chunk-size and Starlette TestClient deprecation warnings remain.

Previous exact hosted [52389073155](https://github.com/infosec-shinobi/agent-range/actions/runs/52389073155)
passed five of six required jobs. Windows PowerShell 5.1 failed
`test_real_retirement_run_and_switch_to_containment` in
`test_retirement_adapter`: expected (pass, 0, False), observed
(error, 2, False). Linux 3.13/3.14, PS7, isolated API and audit passed.
Historical intermittents remain open; no required gate waived; macOS
advisory unscheduled through the January–February 2027 review.

Next H04.4e1b: explicit owner-reviewed per-request data classification,
scope/generation/agent/route/peer/deployment and exact preflight/body
consent, bounded wire, protected credential and current authorization
join, durable one-shot reservation/claim/reconciliation and revalidation.
Do not enable a generalized network path just because a prompt fits.
Then H04.4e2 independent registered/controlled effects and operator/live
acceptance; H04.5 cross-provider qualification, H05 management.

[ADR-075](ADR-075-general-diy-data-egress-review.md) implements b1 owner
review authority with a separate atomic destination registration. Ordinary
preflight-only use and standalone effect paths remain denied; [ADR-076](ADR-076-general-diy-sealed-admission.md) and [ADR-077](ADR-077-general-diy-joined-execution.md) implement the separate explicit v12 admission and joined execution path.
