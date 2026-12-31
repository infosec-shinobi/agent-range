# ADR-090 — Closed scope-bound model management intent

- Status: Implemented (H05a1; pure contract only)
- Date: 2026-12-30
- Extends ADR-008, ADR-009, ADR-039, ADR-047, ADR-056, ADR-088 and ADR-089.

## Decision

Use a separate desired selection contract, not the global application
settings or runtime approval config. The trusted host supplies the expected
scope; the input cannot choose its authority. A closed JSON schema rejects
unknown/duplicate fields, nonfinite numbers, oversized documents, wrong
scope, invalid revision and contradictory selection/consent. The explicit
choices are none (no model) or an opted-in LiteLLM/Bifrost synthetic
candidate. H04 real profiles are not interchangeable gateway routes and
remain separately reviewed host-only paths. No raw key, endpoint, model
route, approval generation, Docker selector or arbitrary settings are
accepted. The future edit CAS revision is not a runtime generation.

The pure default does not assert stopped/absent deployment. Closed summary
states desired_only and runtime qualification not_assessed; it is not portable
control evidence. No storage, authorization, network, approval, credential
or process effects. H05a2 supplies owner authorization and persistent CAS;
H05a3 reviews exact H03/H04 staging and integrity before managed apply.
See the [staged delivery plan](../architecture/h05-model-gateway-management.md).

ADR-088's matched-copy replacement gap remains open. Explicit fresh
generation-bound sealed staging and review are prerequisites for managed
apply/restart, not silently inferred from existing matching copies. Preserve
existing owner-led H04 workflows and report their limits; no change to
approval/budget history, existing registry format, live leases or bundle
bytes in H05a1.

## Validation

Eight focused pure tests passed on Linux Python 3.13.5, covering exact
choices, independent scope, strict bounded revision, malformed/duplicate
JSON, forbidden real upstreams and unknown fields, direct construction,
redaction and no socket/process/SQLite effects. No Docker, provider or live
qualification. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 1ad9907: 1187/1196 regressions (371 tools, 740 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run, including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.

Combined existing H03 and new H05a1 contract suite: 20/20 passed. Exact
H04.5f hosted run 52814745928 passed all six required jobs. Both Windows
shells ran 371 tools (74 skips) and 732 backend (116 skips), zero
failures/errors; historical fixture causes remain open. macOS advisory
unscheduled. New exact hosted CI and local 3.14/Windows/macOS qualification
remain pending. H05a2 next.

Exact H05a1 hosted run 52856956275 at f01928d: five of six required jobs
passed, including Linux 3.13/3.14, PS7, isolated API and audit. PS5.1 tools
371 run/74 skips passed; backend 740 run/116 skips, one failure in
`test_retirement_adapter.RetirementAdapterTests.test_real_retirement_run_and_switch_to_containment`
(line 72, latest status error/exit 2 instead of pass). All eight H05a1 cases
passed in that lane. PS7 tools 371/74 skips and backend 740/116 skips
passed; the retirement adapter case passed there. Root cause unverified; no gate waiver. H05a2 follows in
[ADR-091](ADR-091-protected-model-selection-store.md).
