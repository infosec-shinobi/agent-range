# ADR-072: Explicit account-specific commercial canary review authority

- Status: Accepted (local review authority; no paid reservation or dispatch)
- Date: 2026-12-28
- Work package: H04.4d2b2b3b1
- Extends: [ADR-059](ADR-059-real-route-approval-metering-contract.md),
  [ADR-064](ADR-064-fixed-real-model-destinations.md),
  [ADR-067](ADR-067-joined-controlled-real-execution.md),
  [ADR-070](ADR-070-restricted-private-diy-deployment-authority.md),
  [ADR-071](ADR-071-commercial-cohere-native-planning.md)

## Context

The public-list native Cohere candidate in ADR-071 is useful for planning but
not an account-specific spending guarantee. The
[Command R7B model page](https://docs.cohere.com/v2/docs/command-r7b),
[pricing explanation](https://docs.cohere.com/docs/how-does-cohere-pricing-work)
and [key and rate limits](https://docs.cohere.com/docs/rate-limits) were
rechecked 2026-12-28: the dated `command-r7b-12-2024` remains documented,
with 128,000 context, 4,000 maximum output tokens and public list prices
of USD 0.0375/0.15 per million input/output. Production keys are paid.
Public documentation is not the owner's contract, account balance, tax
or invoice evidence, current credential scope, or proof of account limits.
No actual account, key, invoice or paid network access was provided.

Split b3b into b3b1 (explicit durable account review and exact destination
binding) and b3b2 (joined reservation, one-shot credential/peer dispatch and
settlement). Neither a list-price plan nor an account review alone may enable
paid effects. The next increment must independently prove the joined boundary
with controlled fixtures. Only owner-approved H04.4e/H04.5 live acceptance may
exercise the actual commercial endpoint.

## Decision and scope

- Add a distinct reviewed account meter identity and deterministic account
  upper-tariff binding for the same closed native codec. The original
  list-price profile and identifiers remain planning-only.
- The tariff is an integer upper envelope (input/output micro-USD per million,
  fixed micro-USD per request, and upward billing quantum). Require rates at
  least as high as the public rates; no assumed discount. The private review
  must establish *all* charged categories, includes taxes/fees/rounding and
  minimum charges, and account/key-specific bounds. If those cannot be
  bounded with this formula, deny the review; no inference from metadata.
  The code checks the conservative arithmetic and exact binding, not the
  truth of an owner-supplied review or provider's actual charges.
- Restrict new account profile to one route, one agent, one request, fixed
  synthetic Hello, at most 512 output tokens, full 128,000 input capacity, and
  exact route token cap (input plus configured output). Route cost consent is
  at most 100 cents, and separately reviewed exact request ceiling in whole
  micro-USD is no higher than either the route consent or 1,000,000 micro-USD.
  These are code eligibility ceilings, **not** spending authorization for
  any actual account. The owner may set a smaller supported maximum. A
  test-only rate of 45,000/180,000, fixed 100 and quantum 10 yields a
  worst-case plan of 5,960 micro-USD; it is not an actual Cohere account quote.
- Explicit v8-to-v9 additive migration on the existing protected authority.
  Preserve synthetic, existing real-route and v8 private deployment state.
  No auto-migration, route activation, key, network request or provider
  registration. One immutable review per scope/generation/route. Private
  evidence digest references cover model, account, key scope, all-in tariff,
  destination and explicit owner consent. No raw account ID, invoice, key or
  prompt body is stored. The approval binding covers the exact configured
  credential reference and tariff; actual key provisioning and account
  ownership verification remain separate.
- Review binds the exact admitted agent, raw request SHA-256, canonical body
  SHA-256, approval, destination and reviewed TLS leaf digest, plus exact
  cost ceiling. Require all explicit flags: all charges bounded, account
  limit reviewed, synthetic data egress permitted, one paid canary permitted.
  Trust the protected host operator evidence, not agent/provider declarations.
- Only the canonical commercial HTTPS host `api.cohere.ai:443` and native
  `/v2/chat` path with reviewed fixed numeric public address and exact CA
  bundle are eligible. Deny loopback/private/metadata/ambiguous addresses.
  Register review and destination in one transaction; a preexisting standalone
  destination cannot be joined. Locally validate the CA context, store the
  expected leaf digest; no actual TCP/TLS handshake or ownership confirmation
  occurs. The subsequent joined boundary must verify the actual leaf after
  ordinary CA/SAN verification on the same connected socket before bytes.
- Review expires within one hour, checked at registration and current
  observational planning; expired or revoked review cannot be renewed,
  changed or deleted. Exact duplicate registration is idempotent only while
  active/fresh. The consent evidence digest is unique across all scopes and
  generations in this database, including revoked/rotated reviews. A new
  generation requires a distinct owner consent review, not reuse of a
  previous digest. Scope-wide historical incident hold prevents activation
  of a commercial review. Review does not manage vendor-wide account spend
  or other authority databases; the owner's external account safeguards
  must be reviewed independently.
- Account-profile observational planning revalidates identity, route policy,
  generation, exact raw and canonical body, current immutable review,
  ceiling, and destination row. No credential provisioning, secret
  resolution, reservation, standalone peer probe, dispatch, or settlement
  is enabled, even after registration. Sanitized observation contains no
  account/route/agent/destination/digest, price or secret; flags only report
  local review state, not runtime or billing qualification.

## Validation

Sixteen new tests exercise actual local database migration, immutable and
atomic registration, races between scopes over the same consent, native
tariff planning and pure candidate usage, wrong scope/policy/exact raw/body,
clock expiry, revocation/rotation/replay, inherited scope incident hold,
public address denial, invalid/digest-mismatched CA, local context creation
using an offline-generated test CA, denial of all paid effects, sanitization
and existing v8 private review compatibility. Mocked authority-only context
checks and the genuine local CA parser do not prove a public peer handshake.
No socket/DNS access or actual key in these fixtures. No new runtime
dependency.

Clean Linux Python 3.13.5 code candidate 9f4f7f1 passed all eight automated
workspace gates, including packaged ASGI smoke: 1023/1032 regressions (318
tools, 629 backend, 85 frontend; nine skips, zero failures). 174/174 targeted
real-model tests passed on each Linux Python 3.13.5 and 3.14.11. Existing
Vite large-chunk and Starlette TestClient deprecation warnings remain.

Previous exact hosted run
[52333843709](https://github.com/infosec-shinobi/agent-range/actions/runs/52333843709)
passed five of six required jobs (both Linux lanes, PowerShell 7,
isolated control API, dependency audit). Windows PowerShell 5.1 tools passed
318 run/55 skipped; backend failed one of 613 run/49 skipped:
`test_concurrent_token_and_cost_caps_independently_limit` commercial subtest
returned one rather than two reservations. The fixture already allowed
fail-closed authority-unavailable results under contention but also required
exactly two concurrent successes. Separate concurrency safety (at least one,
no more than two, durable rows match) from exact saturation after contention
using fresh independent local requests, and verify an additional request is
budget-denied. Do not change lock timeouts, production reservation behavior
or retry an ambiguous call. Root cause of the hosted result is unconfirmed;
recheck hosted CI. Historical Windows MCP/context/approval/retirement/
containment fixture issues remain open; macOS advisory unscheduled.

## Next

b3b2: only the distinct v9 account profile with verified current account
review may enter the joined one-shot reservation/credential/peer boundary.
Link reservation/dispatch to exact review, enforce one paid attempt
atomically including process interruption, owner-bound isolated key slot,
fresh consent before send and release, actual same-socket CA/SAN/leaf
verification, native framing, bounded wire and conservative receipt/incident
settlement after revocation. Never release text or reduce retained debit on
unknown or unpriced billing dimensions. Preserve historic holds; no
standalone credential or peer path, fallback, retries or default egress.
Independent controlled effects and real loopback TLS fixtures are not
qualification of Cohere; actual owned account price, key and consent, public
peer and invoice/usage verification are H04.4e/H04.5 live backlog.

[ADR-073](ADR-073-joined-commercial-canary-execution.md) implements the separate
explicit v10 key and joined reservation/dispatch boundary. A v9 review alone
still cannot provision a key, debit or dispatch.
