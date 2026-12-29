# ADR-080 — Cross-gateway authority isolation and retained generations

- Status: Implemented (H04.5b1 controlled trials; live qualification pending)
- Date: 2026-12-29
- Extends [ADR-043](ADR-043-model-workload-admission-authority.md),
  [ADR-051](ADR-051-bifrost-local-transport-and-authority.md),
  [ADR-079](ADR-079-cross-provider-security-comparison-contract.md).

## Decision

H04.5b is split into gateway-candidate authority isolation (b1) and
real-upstream cross-profile authority isolation (b2). Reuse the production
admission and lifecycle boundaries, the independently authored protocol
stand-ins and the existing SQLite authority. Do not add another admission
authority, provider selection interface or live/network configuration.

[Counter correlation](../../tools/model_security_comparison.py) adds a
private typed sample with profile, scope, generation, route, fixed effect
source, counter-instance epoch and authority-instance witness. Compare exact
matching samples around one operation; a change of binding, source or epoch,
malformed or backwards counter, or unexpected nonapplicable observation is
invalid. Missing values remain unavailable. Independent trusted sampling
and continuity are still harness responsibilities, not authenticated by
the type. The fixture epochs identify test instances; they do not attest
to database identity, vendor processes, containers or deployments. No
raw binding fields appear in the result. Static catalog and existing narrow
evaluation remain compatible and runtime paths are unchanged.

## Independent controlled trial

The [regression harness](../../tools/test_cross_gateway_authority.py)
uses a disposable authority with independent read-only SQLite transactions,
three separately owned fixed local HTTP ingress/gateway fixtures (and
Bifrost's independent upstream HTTP fixture), and independently sampled
upstream dispatch and gateway attempt counts. Exercise LiteLLM to Bifrost
and Bifrost to LiteLLM in separate fresh trials.

1. Establish two concurrent authorized scopes using the same generation,
   route and agent identifiers but different provider implementations.
   Draft/denied policy, wrong route, foreign workload credentials and
   suspension/retirement deny as appropriate; the neighbor continues
   to execute. Probe the gateway directly with a workload credential
   (own and foreign) and Bifrost's separate upstream with the same
   credentials. Direct probes are deliberately observed *attempts*, not
   evidence of zero network effects; they cannot dispatch or debit.
2. Exercise an authorized call in each scope and independently check
   exact single request/15 byte-unit increments and one upstream
   dispatch. Every ingress denial leaves all four authority tables and
   all fixture counts unchanged, including unrelated scopes and history.
3. Retire the old identity, deny reactivation, wrong provider owner
   action, same-generation provider replacement and stale compare-and-swap.
   Explicitly approve a fresh generation with the opposite provider.
   Verify the old approval's inactive flag, exact retained bindings,
   credentials, policy and usage, unchanged neighbor and a fresh draft
   and zero usage for the new generation.
4. Reject old ingress, retained old bearer, fresh draft bearer, denied
   policy and foreign scope bearer. A fresh active identity and
   explicit policy authorize only the new generation. Revoke approval;
   deny further calls without effects and reject replayed approval.
   Read the historical rows from a fresh read-only connection: exact
   reservations remain one/15 each for both generations of the rotated
   scope and three/45 for the uninterrupted neighbor.

Run from repository root with Python 3.13+:

```bash
python -m unittest tools.test_cross_gateway_authority tools.test_model_security_comparison -v
```

## Validation

Sixteen targeted tests passed (four new). Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate working tree based on 9950669: 1148/1157 regressions (340 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run, including packaged ASGI smoke. Six additional repeated bidirectional trials passed. Existing Vite chunk-size and Starlette TestClient warnings remain. Local Python 3.14, actual Docker/vendor/host egress and Windows ACL qualification unavailable; hosted baseline retained.

## Evidence boundary

This is a controlled local HTTP/SQLite trial, not a verified process
isolation, egress or native-vendor trial. The test holds private snapshots
in memory (not an export), never serializes bindings, raw workload tokens,
service keys, policy records or prompts, and uses only fixture data.
The stand-ins deliberately use fixed test service keys; tenant-specific vendor key isolation is not assessed here. No gateway deployment, external endpoint, real key or paid inference is
enabled. Do not infer equal metering or provider-native privileges from
a successful comparison. Same-generation restart and concurrent budget
windows beyond these operations belong to H04.5c. Actual vendor admin
interfaces, egress, host/Docker isolation, Windows credential ACLs and
the broader direct-bypass paths remain live qualification items.

H04.5b2 must compare real-upstream owner-review and joined execution
authority across profile/generation changes and synthetic-real transitions,
including retained claim, charge and incident history; earlier independent
H04.4 acceptance is not a substitute for these joint trials.
