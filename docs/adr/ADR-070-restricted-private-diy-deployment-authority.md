# ADR-070 — Restricted private DIY deployment authority

**Status:** Accepted (H04.4d2b2b2 controlled implementation).
Not registered, live-qualified, or enabled by default. No commercial calls,
remote vendor traffic, model weights, GPU or general private prompt egress.

## Decision

Add a distinct closed vLLM/TinyLlama private-canary meter/pricing profile on
top of [ADR-069](ADR-069-source-pinned-vllm-context-meter.md). It cannot be
selected with the old loopback-only review, an unknown/mixed digest, an
arbitrary model or nonzero API tariff. Preserve the original profile and
H03 contract. The only eligible destinations are exact literal loopback,
RFC1918 or ULA HTTPS at /v1, subject to the independent [ADR-064](ADR-064-fixed-real-model-destinations.md)
numeric destination and metadata/special-address checks. No public IP,
DNS, proxy, HTTP bearer, redirect, retry, automatic provider fallback or
dynamic endpoint discovery. Actual OS/network egress policy is a further
deployment qualification, not established by this application check.

### A small, independently reviewed data-egress envelope

The previous capacity reservation bounds processing, not the prompt's
fit or egress. Choose the strict alternative to installing another
tokenizer: only one exact synthetic canary, decoded text `Hello`, whose
17 prompt IDs including native template framing were independently
measured with the pinned tokenizer in ADR-069. The private review
digests bind that exact prompt and ID sequence, canonical body cap
512 bytes and total HTTP application-wire cap 8192 bytes (including
headers and bounded bearer). The route retains the full 2048 input
reservation plus requested output (1–512). Independently ensure the
known framed input and output fit the hard context. Reject arbitrary,
long, Unicode-lookalike, whitespace-altered or prefix/suffix prompts
before debit; JSON equivalent escapes/whitespace produce the identical
canonical body. No external preflight count endpoint. Require the
returned exact prompt token ID sequence in addition to existing
usage/ID-length/schema and budget correlation. Wrong in-bound sequence
retains full reservation and withholds text; an observed over-bound
report still holds the scope. This does not independently prove output
tokenization or that a dishonest peer actually ran inference.

This is a deliberately canary-only candidate, not general BYOK/DIY agent
inference. Before broadening it, independently review and implement an
exact local pinned tokenizer/template fit check or a proven conservative
restriction, explicit per-route data classification/egress consent and
actual deployment/runtime evidence. Do not interpret a fixed canary
as permission to send personal, enterprise, agent or retrieved data.

### One active, immutable host deployment review

Explicit additive v7 to v8 migration adds two strict tables to the
shared protected authority: per-scope/generation/route immutable private
deployment review, and per-reservation deployment binding for joined
attempts. No automatic migration, active review, reset or renewal.
Version and table inventories fail closed on missing/downgraded state.
Existing v1–v7 approval/reservation/credential/peer/dispatch rows and
legacy loopback execution remain valid; v8 does not change default
offline or synthetic behavior.

Host-only `PrivateDeploymentStore.register` requires an active exact
intent and previously registered matching destination/CA; the code
compares the exact pinned vLLM/TinyLlama source/model revisions and
reviewed artifact inventories and the fixed deployment rules digest.
The trusted owner explicitly consents to the canary and identifies
independently inspected runtime artifact, weights inventory, provenance,
advisory and effects review evidence by separate nonzero SHA-256
references. The deployment rules require fixed native template,
2048 hard context, pinned generation config, one model, no runtime
extensions/remote code/dynamic loading, no prompt logging/retention or
unapproved egress. The operator must verify those facts outside the
workload/peer response and retain private evidence. Registration checks
the reviewed inventory **not** the actual remote process; digests and
TLS are not proof of provenance, runtime configuration or effectiveness.
The controlled test reviews use synthetic evidence references, not actual
vendor attestations. No operator UI, API or CLI accepts this object from
an agent/browser. H04.4e owns operational workflow and qualification.

Bind the exact approval, destination, review fields, separately
reviewed TLS leaf DER SHA-256 and review time/expiry to one immutable
review digest. Require a fresh review for at most 24 hours using the
trusted host clock, no future timestamp, no same-generation mutation
or renewal, and a new generation for review/certificate/endpoint
changes. Emergency revoke sets an irreversible tombstone independently
of expiry or secret availability. Scope incident holds and shared
generation/lifecycle/policy still apply. Protected database retains only
binding, destination binding, leaf digest, scope/generation/route,
freshness and active state, not raw reviews, prompts, CA, credentials,
artifact inventory or evidence. `observe` reports fixed sanitized
review status, not runtime readiness or qualification.

### Joined execution

Check current deployment authority under the same lock as identity/policy
and exact reservation before debit, then again before durable joined
claim and pre-send. No standalone credential resolution or peer probe
for the new private profile; credential provisioning remains host-only.
One immutable private dispatch binding is committed atomically with
existing credential/peer/body claims. Connect once to the reviewed
numeric peer using reviewed CA and SAN verification; compare actual
TLS leaf digest on the same socket **before any application bytes**.
No credential fallback, independent reconnect or retries. Revalidate
freshness, review binding, destination, claim, policy, lifecycle and
scope hold under the authority send lock. Revocation after a claim may
allow a bounded handshake but no new application bytes if it wins the
send linearization. After send, historical matching deployment binding
and ephemeral claim permit exact settlement after expiry/revocation;
release still requires current authority. No response is released or
debit refunded on uncertain response, pin mismatch, outage or lost
claim. Over-bound usage retains charges and freezes the scope.
No raw response content, private review details, token IDs or keys in
evidence. The zero tariff covers API fees only, not compute/power.

## Acceptance

Seventeen new regressions cover profile distinction, canonical preflight,
public/special destination denial, explicit schema migration and
downgrade refusal, immutable review inventory, missing review, scope and
generation isolation, expiry/revocation, standalone path refusal, joined
binding, bounded wire, exact prompt IDs, incident hold, outage and
pre/post-send revocation. Actual loopback TLS with disposable scoped
bearer independently observes exact body and matched leaf; an otherwise
CA/SAN-valid mismatched leaf yields zero application bytes. Positive
TLS credential fixtures require POSIX and OpenSSL; private IP execution
uses an isolated controlled peer double with exact requested IP/port/path
assertions, no actual private network interface was available. Neither
fixture demonstrates an actual vLLM server, runtime provenance, actual
private network egress, or vendor usage. See validation backlog for
live acceptance and general prompt preflight.

Clean Linux Python 3.13.5 code candidate 5a23aae passed all eight automated
workspace gates, including packaged ASGI smoke: 998/1007 regressions
(318 tools, 604 backend, 85 frontend; nine skips, zero failures).
149/149 targeted real-model tests on both Linux Python 3.13.5 and
3.14.11, plus five repeated matching/wrong-leaf fixture pairs (10/10)
on each. Existing Vite large-chunk and Starlette TestClient deprecation
warnings remain. No new runtime dependency.

H04.4d2b2b1 exact hosted run 52239525708 passed all six required jobs,
including Linux 3.13/3.14, Windows PS5.1 and PS7, isolated control API
and dependency audit. The earlier intermittent Windows MCP, context,
approval, retirement and containment issues remain open; macOS advisory
unscheduled. H04.4d2b2b3 independently reviews eligible commercial
model/tariff/usage bounds; nothing here implies commercial consent.

[ADR-071](ADR-071-commercial-cohere-native-planning.md) defines the separate
closed native commercial planning candidate; the private deployment review
confers no account-level spending or external consent.

[ADR-074](ADR-074-offline-native-diy-preflight.md) adds a distinct offline
native preflight-only profile; it does not expand the fixed-canary consent.
