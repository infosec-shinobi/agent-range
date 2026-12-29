# H04.4 — real upstream controlled and operator acceptance

[Delivery plan](h04-model-gateway-delivery.md) · [ADR-078](../adr/ADR-078-real-upstream-controlled-acceptance.md) ·
[Validation backlog](../validation-todo.md)

## Repeatable controlled trial

Run from the repository root with the pinned project dependencies, Python
3.13+ (3.14 preferred), POSIX protected storage and OpenSSL on PATH:

```sh
python -m tools.run_real_model_acceptance --controlled --report ./real-upstream-controlled.json
```

Use a new report filename (the tool never overwrites existing files). Omit
`--report` to print only the sanitized JSON. Exit 0 means the two controlled
profiles and cross-profile retention passed; any failure or unavailable
backend is nonzero. On Windows the protected POSIX backend is unsupported,
so the trial cannot claim a pass. No live flag, endpoint, prompt, credentials,
external service or existing authority directory is accepted; no service is
started by default. A disposable loopback listener and local SQLite/slot
state are removed when the trial exits.

| Independent observation | Expected in both profiles |
| --- | --- |
| Pre-review/key, foreign scope, denied policy, direct credential/peer, repeated debit | No application effect; no additional debit or claim |
| Authorized | One request, one claim of each type; settlement and response release |
| Wrong leaf | TLS connection; zero application bytes; full debit retained |
| Outage | One connection attempt, no accepted connection/request; full debit retained |
| Fresh recovery | Fresh generation, review, key and debit; one request; old debit unchanged |
| Revocation before send | TLS connection, zero application bytes; full debit retained |
| Revocation after send | One request, validated settlement, response withheld |
| Missing key | Claims consumed, zero connections; full debit retained |
| Usage incident | One request, withheld result, conservative incident charge and scope hold after rotation |
| Replay and cross-profile effects | No extra request/debit; historical rows unchanged through all trials |

The commercial fixture uses only a fixed Cohere Chat V2 synthetic canary,
with a synthetic reviewed tariff and verified TLS peer substitution at the
test boundary. The DIY fixture uses the separate general vLLM profile,
literal loopback TLS and controlled tokenizer/artifact doubles. The independent
server validates exact application bytes, not only executor-reported effects.
Read-only queries inspect actual registered review/destination/debit/claim/
settlement rows; the protected key directory is inspected separately.
This is locally registered owner-review authority, not a Docker deployment
registry or actual gateway acceptance. The network tripwire covers exercised
Python socket calls, not host-wide egress enforcement. A passed report always
has `qualification: not_assessed` and all actual live checks not assessed.

## Owner-approved actual qualification (manual, currently outstanding)

Do not run a paid call, real owner-data request or deploy/enable a new route
as part of the controlled trial. This is a verification procedure for a
trusted operator using the existing explicit host-side APIs and reviewed
deployment, not an arbitrary live client. Each check needs separate explicit
owner consent, a dedicated scope and sanitized evidence; stop on unavailable,
ambiguous or inconsistent review. Never replace an unsupported control with
a weaker configuration.

1. Review exact pinned provider model, native API shape, host software,
   source/artifact revisions, runtime provenance, signatures and advisories.
   Verify the actual runtime's context, tokenization, native ID and usage
   semantics; fixture or public documentation is not deployed-runtime proof.
2. In a dedicated trusted host/authority, establish active scoped workload
   identity and independent allowed policy. Validate denial for another
   scope, no approved route, stale/revoked generation, and denied policy.
   Verify protected POSIX root and owner key permissions, exclusive
   nonce-sealed slot and separate administration. No raw keys in portable
   config, command-line args, browser, prompts, logs or evidence; Windows
   credential ACL remains unavailable until independently qualified.
3. Commercial: confirm actual owner account and native Cohere Chat V2 model,
   current terms, retention, approved fixed synthetic canary only, exact
   credential scope and independently evidenced conservative all-in upper
   tariff including taxes, rounding and any additional charges. Get explicit
   owner spend approval; reject unknown or unsupported cost semantics.
   DIY: validate exact pinned vLLM deployment, approved private network
   and separate owner data-egress consent for the exact non-sensitive request,
   exact native preflight and hard context bound, no prompt logging or
   unauthorized downstream egress. Require current exact artifact bytes.
4. Independently verify reviewed numeric peer, CA chain, appropriate
   DNS/IP SAN and exact leaf; review fixed authority, path, wire ceiling,
   request/body and deadline. Register the matching immutable owner review
   through the reviewed host-only authority (ADR-072/075). Provision the
   exact sealed scope/generation/route slot (ADR-073/076); no standalone
   key release. Use existing joined reserve/execute methods only
   (ADR-073/077). Do not create an ad hoc unreviewed HTTP client.
5. Record independent authorized and denied effects using approved
   server-side aggregate telemetry, actual account usage/charge receipts or
   private runtime evidence and protected ledger observations. Match actual
   debit, claims, reported usage and conservative settlement, not raw
   prompts or credentials. Missing or uncertain usage retains full debit;
   overage records incident and holds the scope. No automated retries or
   unapproved cost-generating scenarios.
6. With owner-approved isolated failure conditions, verify TLS rejection
   before application bytes, controlled outage and explicit fresh generation/
   review/key recovery, revocation before/after dispatch and no replay.
   Retain historical debit, charge, incident and authority across rotations
   and other scopes. A real sent effect cannot be undone by revocation.
   Prefer the local controlled fixture for fault injection; do not manipulate
   production or shared infrastructure.
7. Revoke dedicated review/credentials, verify isolated cleanup and no
   residual unintended service access; retain ledger history and redact
   evidence. Report exact approved version/platform, authorized scope
   pseudonym, normalized status and independent sanitized observed counts/
   charges; classify unavailable and failed checks rather than assuming pass.
   Never export credential material, raw prompts/responses, private
   identifiers, exact sensitive network details, or raw provider errors.

Actual provider, paid account and billing, native tokenizer/runtime,
production credential isolation, data-retention/egress, private deployment
and Windows ACL qualification remain in the validation backlog. H04.5
compares providers without assuming that this trial qualifies a live route.
