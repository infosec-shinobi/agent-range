# Agent Range — persistent development handoff

This is a living repository, not a prompt to recreate it. A new development
session can begin with:

> Continue development of infosec-shinobi/agent-range. Read the development
> handoff, roadmap, and latest session log. Begin the next work package.

## Source of truth and startup

Repository: [infosec-shinobi/agent-range](https://github.com/infosec-shinobi/agent-range),
branch `main`. Access the latest repository using GitHub or development tools,
check the current branch/head and local changes before editing, and treat
the current repository as authoritative over any earlier conversation or
handoff. Do not reconstruct from scratch or assume access to previous chats.

Read these first: [ROADMAP.md](../ROADMAP.md), [README.md](../README.md),
[session log](roadmap-session-log.md) (newest records first),
[validation to-do](validation-todo.md), applicable AGENTS.md and work-package
docs/ADRs. Verify the Next line, status, prerequisites and acceptance criteria
against the actual implementation. Continue from the current roadmap even if
earlier notes are stale.

## Current continuation checkpoint (2026-12-28)

Next implementation: [H04.4d2b2b3 — Commercial BYOK review](architecture/h04-model-gateway-delivery.md#h044--commercial-byok-and-diyself-hosted-staged-delivery). [ADR-070](adr/ADR-070-restricted-private-diy-deployment-authority.md): H04.4d2b2b2 implements explicit v8 immutable scoped private deployment review, distinct closed vLLM/TinyLlama canary profile, literal private/loopback TLS including exact leaf pin, 512-byte canonical body/8192-byte wire and measured 17-ID synthetic Hello preflight, freshness/revocation, atomic deployment-bound claims and independent prompt-ID correlation. Seventeen new tests; actual loopback TLS correct/wrong pin effects, controlled private-peer double only. No actual private-network/vendor qualification or general prompt egress. Clean Linux Python 3.13.5 code candidate 5a23aae: 998/1007 regressions (318 tools, 604 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed. Targeted real-model 149/149 each on Linux Python 3.13.5 and 3.14.11; repeated real TLS positive/wrong-pin 10/10 each. Existing Vite large-chunk and Starlette TestClient deprecation warnings remain. H04.4d2b2b1 exact hosted 52239525708: all six required jobs passed, including both Windows shells; historical intermittent failures remain open, macOS advisory unscheduled. [ADR-069](adr/ADR-069-source-pinned-vllm-context-meter.md): H04.4d2b2b1 implements source-pinned vLLM v0.36.0/TinyLlama revision, full 2,048 context reservation plus requested output, exact text-only codec and token-ID/usage corroboration, closed zero-tariff bearer/TLS literal-loopback profile; mismatches retain or hold scope. Twelve new tests; actual pinned tokenizer asset inspection and independent offline sample counts, controlled TLS effects only. No real LLM or remote/commercial dispatch enabled. Clean Linux Python 3.13.5 code candidate eaf5094: 981/990 regressions (318 tools, 587 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed. Targeted real-model 132/132 each on Linux Python 3.13.5 and 3.14.11. Existing Vite large-chunk and Starlette TestClient deprecation warnings remain. H04.4d2b2a exact hosted 52237281538: five of six required jobs passed; PS7 tools test_saved_observation_pair_rejects_counter_and_identity_drift returned code 2 instead of 0 (318 run, one failure, 55 skips), backend 575 run/44 skips passed; no root-cause claim or waiver. macOS advisory unscheduled. [ADR-068](adr/ADR-068-closed-reviewed-reference-meter.md): H04.4d2b2a implements closed code-defined reference meter and zero-tariff selection, exact Unicode scalar/framing metering before reservation and dispatch, independent response counting, claim-only settlement and scope hold on observed over-bound text; unknown and external adapters denied. Controlled fixture only; actual LLM tokenizer, vendor pricing and external enablement remain open. Clean Linux Python 3.13.5 code candidate a5c574c: 969/978 regressions (318 tools, 575 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed. Targeted real-model 120/120 on Linux Python 3.13.5 and 3.14.11 (ten new). Existing Vite large-chunk and Starlette TestClient deprecation warnings remain. Exact H04.4d2b1 hosted 52231441991 passed all six required jobs, including both Windows shells. Historical intermittent fixture failures remain open; macOS advisory unscheduled. H04.4d2b1 [ADR-067](adr/ADR-067-joined-controlled-real-execution.md) implements explicit v7 atomic joined credential/peer/body claims, exact reviewed host meter report and current identity/policy revalidation, one same-peer route-bounded send under the authority lock, durable claim-bound settlement and release revalidation. Actual independent loopback HTTP/TLS effects, over-bound scope hold, unavailable settlement and simulated interruption retention; explicit literal-loopback DIY only, no actual tokenizer, external commercial/private API enablement, registered gateway or vendor qualification. Clean Linux Python 3.13.5 code candidate: 959/968 regressions (318 tools, 565 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; existing Vite large-chunk and Starlette deprecation warnings remain. Targeted 135/135 each on Linux Python 3.13.5 and 3.14.11 (16 new). H04.4d2a exact hosted 52229626074 passed all six required jobs including both Windows shells; prior intermittent Windows MCP/context/approval/retirement/containment failures remain open, macOS advisory unscheduled. H04.4d2a [ADR-066](adr/ADR-066-bounded-real-model-http-exchange.md) implements a private fixed HTTP/1.1 POST on the same caller-owned verified peer, bounded unique response headers, exact Content-Length, JSON-only response, one absolute I/O deadline, TLS close notification and no redirects/retries/fallback. Actual controlled loopback HTTP/TLS byte effects observed; no durable joined dispatch, reviewed tokenizer, usage settlement, registered deployment or real provider enabled. Clean Linux Python 3.13.5 code candidate: 943/952 regressions (318 tools, 549 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; existing Vite large-chunk and Starlette deprecation warnings remain. Targeted 119/119 each on Linux Python 3.13.5 and 3.14.11 (11 new). H04.4d1 exact hosted 52221906203 passed five of six required jobs; Windows PS7 tools containment lifecycle authorization fixture WinError 10053 (backend passed), prior intermittent Windows MCP/context/approval/retirement failures remain open without root-cause claim; macOS advisory unscheduled. H04.4d1 [ADR-065](adr/ADR-065-reviewed-real-model-protocol.md) implements a pure, exact reviewed text-only chat request encoder, wire-body-bound meter report, strict bounded response schema and exact reservation/usage correlation; over-bound usage retains an incident candidate without returning text. No tokenization, HTTP dispatch, usage settlement, paid call or live qualification. Clean Linux Python 3.13.5 code candidate: 932/941 regressions (318 tools, 538 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain. Targeted 108/108 each on Linux Python 3.13.5 and 3.14.11 (12 new). H04.4c2 exact hosted 52220183568 passed all six required jobs including both Windows shells; prior intermittent MCP/context/approval/retirement failures remain open, macOS advisory unscheduled. H04.4c2 [ADR-064](adr/ADR-064-fixed-real-model-destinations.md) implements explicit v6 migration, immutable scope/generation/route-reviewed numeric peer and CA binding, current authorized pending reservation revalidation and one-time durable peer-only attempt, no DNS/proxy/redirect or credential transmission, explicit TLS trust and actual local TCP/TLS peer fixtures. H04.4c local implementation complete; no protocol dispatch or live vendor qualification. Clean Linux Python 3.13.5: 920/929 regressions (318 tools, 526 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain. Targeted 107/107 each on Linux Python 3.13.5 and 3.14.11 (11 new); disposable TLS fixture skips where OpenSSL unavailable. H04.4c1 exact hosted 52218346348 passed all six required jobs including both Windows shells; earlier intermittent MCP/context/approval/retirement failures remain open, macOS advisory unscheduled. H04.4c1 [ADR-063](adr/ADR-063-scoped-real-model-credentials.md) implements explicit v5 credential claim migration, exclusive scope/generation/route/review-bound private POSIX file provisioning, exact pending authorized reservation revalidation and one-time durable credential resolution, no ambient or plaintext bearer fallback; no destination/TLS qualification, provider dispatch or paid call. Clean Linux Python 3.13.5 candidate: 909/918 regressions (318 tools, 515 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; final same-directory alias hardening rechecked in 14/14 credential tests on both versions. Existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain. Targeted 96/96 each on Linux Python 3.13.5 and 3.14.11 (14 new); seven POSIX-only positive/file fixtures skip on Windows, portable deny and unauthenticated DIY remain. H04.4b3 exact hosted 52214210149 passed all six required jobs including both Windows shells; prior intermittent MCP/context/approval/retirement failures remain open, macOS advisory unscheduled. H04.4b3 [ADR-062](adr/ADR-062-conservative-real-model-reconciliation.md) implements explicit v4 migration, exact historic reservation/review-bound trusted usage settlement, conservative integer tariff floor, retained uncertainty, permanent request debit, idempotent duplicates and durable scope-wide real-inference incident hold across rotation. No provider usage/dispatch or billing qualification. Clean Linux Python 3.13.5: 895/904 regressions (318 tools, 501 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain. Targeted 82/82 each on Linux Python 3.13.5 and 3.14.11 (14 new). H04.4b2 exact hosted 52210916642 passed all six required jobs including both Windows shells; prior intermittent MCP/context/approval/retirement failures remain open, macOS advisory unscheduled. H04.4b2 [ADR-061](adr/ADR-061-atomic-real-model-reservations.md) implements explicit v3 ledger migration, transactional revalidation and aggregate request/token/cost budget enforcement, private exact reservation correlation and sanitized committed evidence; no reconciliation, key, dispatch or live provider qualification. Clean Linux Python 3.13.5: 881/890 regressions (318 tools, 487 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain. Targeted 68/68 each on Linux Python 3.13.5 and 3.14.11 (12 new). H04.4b1 exact hosted 52198799535 passed all six required jobs including both Windows shells; historical intermittent MCP/context/approval/retirement failures remain open, macOS advisory unscheduled. H04.4b1 [ADR-060](adr/ADR-060-shared-real-model-authority.md) implements explicit additive schema v2 migration, a shared synthetic/real active-generation CAS and permanent tombstones, exact real review binding, scoped opaque workload identity/lifecycle/policy and transactional non-reserving plan observation. No real budget debit, credential resolution or transport. Clean Linux Python 3.13.5: 869/878 regressions (318 tools, 475 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain. Targeted 56/56 each on Linux Python 3.13.5 and 3.14.11 (ten new). H04.4a exact hosted 52186231632 passed five of six required jobs; PS7 tools context private-backend capability/cross-task fixture WinError 10053 connection abort, no common root cause or waiver. macOS advisory unscheduled. H04.4b1–b3 local implementation complete; no dispatch or provider qualification. [ADR-059](adr/ADR-059-real-route-approval-metering-contract.md) H04.4a implements a strict private real-route review envelope around H03 v1, exact domain-separated generation/review binding, trusted request-bound input token upper bound, rounded integer micro-USD cost proposal and sanitized non-executed evidence; no actual approval, reservation, tokenization, key or network. Clean Linux Python 3.13.5: 859/868 regressions (318 tools, 465 backend, 85 frontend; nine skips, zero failures), all eight validation gates and packaged ASGI smoke passed; targeted 22/22 on Python 3.13.5 and 3.14.11 (ten new). H04.4b2 commits exact authorized reservations in the same transaction after authority, identity, policy and meter revalidation; b3 conservatively reconciles exact reservations, retains uncertainty and fails closed on over-bound usage. H04.4c1–c2 implement scoped credentials and fixed numeric peer/TLS observation; H04.4d must establish trusted meter/usage and a single actual dispatch attempt on the same verified socket, never reuse a closed probe. H04.3d2 exact hosted 52163810777 passed five of six required jobs; PS5.1 backend context-to-approval transition status error vs pass, no root-cause claim or waiver. macOS advisory unscheduled. [ADR-058](adr/ADR-058-bifrost-workload-acceptance.md) H04.3d2 implements the explicit independent Bifrost controlled workload/effect trial with native denial/storage observations, distinct independent attempts and dispatches, exact durable reservations, outage/recovery and retained authority. H04.3 implementation complete (9/9); actual Docker/vendor qualification remains pending. Full clean reconstructed Linux Python 3.13.5 candidate: 849/858 regressions (318 tools, 455 backend, 85 frontend; nine skips, zero failures), all eight validation gates and packaged ASGI smoke passed. Final targeted 24/24 on Python 3.13.5 and 3.14.11; seven new Python regression tests. Verified Go 1.27.4 native suite (seven top-level cases), static amd64/arm64 builds (arm64 unexecuted). H04.3d1 exact hosted 52159134950 passed all six required jobs, including both Windows lanes; intermittent failures remain unresolved, macOS advisory unscheduled. For H04.4 stage reviewed increments for explicit opt-in consent, scoped server-side credential references, bounded transport and destination policy, conservative reservations/reconciliation and sanitized provider-specific evidence. No paid or real provider call without owner approval; use controlled local fixtures. [ADR-057](adr/ADR-057-bifrost-acceptance-inventory.md) H04.3d1 implements independent read-only Bifrost preflight/running/cleanup, verified OCI metadata for exact vendor and Python base pins (amd64/arm64), derived role image relationships and sanitized observations; no live Docker, signature, scan or provider qualification. 191/191 targeted Linux Python 3.13.5/3.14.11 (eight new). Full pinned Linux Python 3.13.5: 842/851 regressions (311 tools, 455 backend, 85 frontend; nine skips), all eight gates and packaged ASGI smoke passed. H04.3c2b exact hosted 52152939434 all six required jobs passed; prior Windows MCP/context/approval/retirement failures remain open without root-cause claim; macOS advisory unscheduled. H04.3c2b [ADR-056](adr/ADR-056-bifrost-registered-deployment.md) implements explicit provider-bound registered deployment, v1-compatible registry upgrade, shared lease, exact Bifrost manifest/role/tmpfs/ownership checks; 183/183 targeted Linux Python 3.13.5/3.14.11 (nine new), separate CLI init/upgrade passed. Full pinned Linux Python 3.13.5 passed all eight gates, 834/843 regressions (303 tools, 455 backend, 85 frontend; nine skips), packaged smoke passed. No live qualification. H04.3c2a2ii exact hosted 52140434496 five required jobs passed; PS5.1 retirement transport WinError 10053, earlier approval/MCP/context failures remain open; macOS advisory unscheduled. H04.3c2a2ii [ADR-055](adr/ADR-055-bifrost-isolated-startup-candidate.md) implements pinned native startup, private bounded data tmpfs, local synthetic catalog inputs and isolated Compose candidate; 174/174 targeted Linux Python 3.13.5/3.14.11 (five new), native Go 1.27.4 six cases and 22 subtests passed, static amd64/arm64 builds and real staged-role interop passed. Full pinned Linux Python 3.13.5 passed all eight gates, 825/834 regressions (294 tools, 455 backend, 85 frontend; nine skips), packaged smoke passed. No supported launch or live qualification. H04.3c2a2i exact hosted 52050301902 five required jobs passed; PS5.1 approval guided-fixture setup error, earlier MCP/context failures remain open; macOS advisory unscheduled. H04.3c2a2i [ADR-054](adr/ADR-054-bifrost-vendor-config-candidate.md) implements exact source-schema validated host-only vendor config and corrected health handler shape, separate management auth and intended ephemeral config store; 169/169 targeted Linux Python 3.13.5/3.14.11 (ten new), exact pinned 2019-09 schema check passed on both. Full pinned Linux Python 3.13.5 passed all eight gates, 820/829 regressions (294 tools, 450 backend, 85 frontend; nine skips), packaged smoke passed. no startup or Compose. H04.3c2a1 exact hosted 52048725679 all six required jobs passed; previous Windows context/MCP failures remain open; macOS advisory unscheduled. H04.3c2a1 [ADR-053](adr/ADR-053-bifrost-private-role-runtime.md) implements the private Python role runtime and separate pinned Python image candidate; 159/159 targeted Linux Python 3.13.5/3.14.11 (ten new), both restricted runtime module subsets import. Full pinned Linux Python 3.13.5 passed all eight gates, 810/819 regressions (294 tools, 440 backend, 85 frontend; nine skips), packaged smoke passed. no vendor config, actual Docker or launch. H04.3c1 exact hosted 52041970003 all six required jobs passed; previous Windows context/MCP failures did not recur, no root-cause claim; macOS advisory unscheduled. H04.3c1 [ADR-052](adr/ADR-052-bifrost-protected-role-staging.md) implements explicit Bifrost role staging on the same scope/root ledger, distinct keys, generation CAS and emergency revocation; 149/149 targeted Linux Python 3.13.5/3.14.11 (nine new), restricted LiteLLM runtime subset imports. Full pinned Linux Python 3.13.5 passed all eight gates, 800/809 regressions (294 tools, 430 backend, 85 frontend; nine skips), packaged smoke passed. no launch. H04.3b exact hosted 52030059625 five required jobs passed; PS5.1 tools context fixture WinError 10053, separate earlier MCP setup failure remains open; macOS advisory unscheduled. H04.3b [ADR-051](adr/ADR-051-bifrost-local-transport-and-authority.md) implements explicit provider-bound authority, bounded Bifrost-shaped local HTTP and separate readiness; 140/140 targeted Linux Python 3.13.5/3.14.11 (11 new); Full pinned Linux Python 3.13.5 candidate passed all eight gates, 791/800 regressions (294 tools, 421 backend, 85 frontend; nine skips), packaged smoke passed. No deployment/provider qualification. H04.3a exact hosted 51917858137 passed all six required jobs; macOS advisory unscheduled. H04.3a [ADR-050](adr/ADR-050-bifrost-release-and-synthetic-route.md) implements the v2.9.2 hash-reviewed OCI candidate and explicit private local synthetic upstream/naming boundary; no signature or actual Bifrost runtime qualification. 129/129 targeted on Linux 3.13.5/3.14.11; Full pinned Linux Python 3.13.5 candidate passed all eight gates, 780/789 regressions (294 tools, 410 backend, 85 frontend; nine skips), packaged smoke passed. H04.2d2 exact hosted 51916474542 all six required jobs passed; prior PS5.1 MCP fixture error did not recur, no root-cause claim. H04.2 implementation complete, awaiting live validation; H04.2d2 [ADR-049](adr/ADR-049-synthetic-workload-acceptance.md) implements the controlled synthetic workload trial, private upstream effects and retained authority observations. Actual Docker, image scan, runtime and network acceptance remain open. H04.2d1 hosted 51895222357 five of six required jobs passed; Windows PS5.1 backend MCP fixture setup error, no waiver or root-cause claim. H04.2d1 implemented [read-only acceptance inventory](adr/ADR-048-model-acceptance-inventory.md) and a separate signature/advisory procedure; actual Docker/scan unavailable. H04.2c2b exact hosted run 51892402572 passed all six required jobs; macOS advisory unscheduled. H04.2c2b implemented [registered deployment orchestration](adr/ADR-047-registered-model-deployment.md), exact scope/root/daemon and generation, durable launch lease, isolated Docker 28+ network preflight, explicit fixed launch/stop and scoped readiness. Controlled local CLI/inventory fixture only; actual Docker unavailable. H04.2c2a implemented [private model runtime and standalone Compose candidate](adr/ADR-046-private-model-runtime-candidate.md), fixed literal private slots, role mounts, pinned image bases and self-readiness, with no supported launch path until preflight and no Docker or vendor qualification. H04.2c1 implemented [protected scoped profile staging](adr/ADR-045-scoped-model-profile-staging.md), one root-bound approval authority, separate role credential files, explicit approval CAS/revocation; POSIX only, no launch or deployment. H04.2b2 implemented [bounded loopback model ingress and fixed gateway transport](adr/ADR-044-local-model-http-ingress.md) with actual HTTP fixture effects, no registered dashboard route, Docker service or actual LiteLLM qualification. H04.2b1 implemented the [local workload admission authority](adr/ADR-043-model-workload-admission-authority.md) with explicit generation, lifecycle, independent route policy and atomic durable budget transaction. No live OIDC/OPA or deployed gateway. H04.2a verified the signed immutable 1.115.1 candidate and implemented the private synthetic HTTP upstream ([ADR-042](adr/ADR-042-litellm-release-and-synthetic-upstream.md)); no LiteLLM image or runtime qualified. H04.2c2b implements local registration/preflight for the opt-in profile and H04.2d is actual acceptance. H04.1 implemented the
[offline fixture and shared adapter](adr/ADR-041-offline-synthetic-model-provider.md),
with explicit scoped durable synthetic reservations; actual gateway, ingress
identity, transport and egress remain unqualified. H02.1–H02.5
implementation is delivered, with explicit [live acceptance backlog](validation-todo.md#h02--scoped-internal-monitoring):
H02 remains Awaiting validation, not Complete. Do not repeat H02 design or
treat the missing actual Docker/Desktop/SPIRE and browser checks as passed.
H03 provider contract is implemented; use [ADR-039](adr/ADR-039-model-gateway-provider-contract.md)
and ADR-041 with the H04 five-increment plan. H04.2 LiteLLM and H04.3 Bifrost are separate pinned
optional profiles, followed by H04.4 commercial BYOK/DIY APIs and H04.5
cross-provider validation. No LLM remains the default; no real credentials,
paid calls or external model egress in baseline. Preserve scope/generation,
identity, authorization, secret reference, budget and isolation boundaries.
Python 3.13 minimum, 3.14 preferred. Review the latest exact hosted CI; macOS
is temporarily nonblocking/manual advisory, revisit January–February 2027.
No required Linux/Windows/control API/audit gate is waived.

## Vision

Agent Range is a portable, interactive agent security laboratory and enterprise
security architecture assessment platform for security architects, engineers,
governance and other teams. It should enable users to:

- Understand agent security architecture, the lifecycle and enforcement points.
- Demonstrate protections using reproducible, hands-on labs.
- Evaluate and compare technology solutions and identify security capability gaps.
- Test control effectiveness within scoped experiments.
- Collect, visualize and export evidence without overstating its meaning.
- Develop custom control profiles and relate native controls to industry
  frameworks and threat taxonomies.

The project owner is a Principal Information Security Engineer/Architect.
Build for both education and practical architectural evaluation, not a
single-vendor demo or compliance attestation engine.

## Persistent implementation principles

- Python 3.13 minimum and 3.14 preferred for host lab runners and FastAPI backend; React, TypeScript and Vite frontend. The required CI baseline targets Linux/Windows 3.13 with a separate Linux 3.14 lane; macOS is temporarily manual/advisory until January–February 2027 review (see validation backlog; no macOS qualification claim); the control API, SPIRE bootstrap and Free Lab experiment images target digest-pinned Python 3.14. Check actual hosted and image acceptance separately. Recreate Python 3.12 or older venvs. See [ADR-040](adr/ADR-040-python313-floor-python314-preferred.md).
- Docker Compose where useful; lightweight, deterministic local fixtures when
  full infrastructure is unnecessary. Core labs require no paid LLM or
  external AI provider. Actual protected operations are synthetic and scoped.
- Optional model-backed agents (H03–H05/I08): synthetic default, commercial
  bring-your-own-key APIs and self-hosted/local model APIs by explicit opt-in.
  Separate gateway provider from upstream choice; use scoped server-side
  secret references, per-agent route authorization, egress/cost consent,
  bounded calls and redacted evidence. Never embed raw upstream keys in
  agents, exported settings or evidence; no real-provider calls in baseline CI.
- Bash on Linux/macOS and Windows PowerShell 5.1/7+; follow the
  [cross-platform standard](labs/cross-platform-standard.md).
- Manual guided exercises and automated assertions, Sandbox and Free Lab are
  distinct learning modes. Reuse existing manifest-driven scenario contracts,
  canonical control IDs, versioned evidence, ADRs and regression tests.
- Interactive diagrams as code: typed topology models and reusable SVG
  renderers; keep expected/illustrative flows separate from observations.
- Real observed responses and independently verified side effects, never
  fabricated successful outcomes. Distinguish expected behavior, observation,
  simulation, availability, policy enforcement, bounded control effectiveness,
  and framework alignment.
- Secure defaults: localhost bindings, synthetic data, scoped permissions,
  bounded operations, explicit failure/recovery, no unrestricted Docker socket
  or arbitrary dashboard command execution. Do not include real secrets or
  sensitive data in evidence. User-authored code runs in separately scoped
  experiment environments, not the privileged dashboard.
- Use the [native control catalog](controls/README.md), preserve existing IDs
  and historical evidence. Framework packs are versioned, source-linked and
  reviewed. MITRE ATLAS defensive labs are particularly important: keep
  technique-to-scenario design references distinct from actual observations.
  Do not imply synthetic fixtures prove prevention of real attacks, production
  readiness, comprehensive control effectiveness or framework compliance.
- Do not conflate native fixture validation with real infrastructure, cross-
  platform verification or human review. Scope work to the selected package;
  leave future integration and framework projection to their designated IDs.

## Definition of a work session

Implement one roadmap package at a time. Follow the roadmap's definition of
done and these steps. Large packages may be subdivided into explicit milestones in a linked work-package plan (see [E08](architecture/e08-lab-integration.md)); do not inflate the formal roadmap count or mark the parent complete until its acceptance criteria are met. For native dashboard adapters, preserve each lab's evidence scope and cleanup contract; never silently add native reports to a legacy archive or reuse another lab's topology.

1. Inspect the current code, acceptance criteria, dependencies and test patterns.
   Decide the smallest reviewable scope. Document any dependency substitution
   and remaining limitations explicitly.
2. Implement the changes and associated regression tests. Exercise real
   positive/negative cases, effects, failure paths and cleanup.
3. Run relevant assertions and regression suites, preserving actual output
   counts, platform, failures and skips. Never mark unexecuted checks passed.
4. Update manifest, README, ADRs, lab documentation and relevant architecture
   documentation. Queue unavailable Windows, macOS, Docker, browser or human
   validation in [validation-todo.md](validation-todo.md), including exact
   commands, expected results and scope. Continue native development when
   desktop validation is deferred, if dependencies permit. Consult the
   [platform validation matrix](platform-validation.md) for the shared F04
   automated baseline and explicit manual/runtime acceptance boundaries.
   The [CI and release checklist](release-checklist.md) defines separate
   regression and advisory gates; never release on an unresolved audit.
5. Update the roadmap package's **Status** and **Next build** line, leaving
   ID and Status separate. New records go at the top of the existing
   [session log table](roadmap-session-log.md), keeping its four columns.
6. Regenerate and verify the visual progress snapshot from repository root:
   `python tools/update_roadmap_snapshot.py` then
   `python tools/update_roadmap_snapshot.py --check`. Awaiting validation is
   not Complete and does not increase the completed-package count.
7. Review diff and commit/publish verified changes to GitHub when available.
   Confirm resulting remote state and report any uncommitted/unpublished
   changes or publication blocker. Never overwrite unrelated changes.

Preferred full baseline (from root, pinned environment, Bash or PowerShell):

```bash
python -m tools.validate_workspace
```

See [platform validation](platform-validation.md) for setup, shell labels and report semantics. Standard standalone Python suites:

```bash
python -m unittest discover -s tools -p "test_*.py"
python -m unittest discover -s dashboard/backend -p "test_*.py"
```

```powershell
python -m unittest discover -s tools -p "test_*.py"
python -m unittest discover -s dashboard/backend -p "test_*.py"
```

For relevant frontend changes, use the dashboard's pinned dependencies, inspect
its npm scripts and run frontend tests, TypeScript/production build, and
applicable browser checks. Do not claim live browser or Docker tests from
static builds or mocks. Follow repository instructions for opt-in integration
tests and do not deploy uncontrolled services.

## Session closeout

Summarize what changed, observed scenario outcomes, regression counts and
skips, security architecture implications, limitations and remaining validation,
commit/publication state, updated visual roadmap progress and recommended next
work package. Keep dynamic progress in ROADMAP.md and the session log rather
than hardcoding stale counts or next IDs in this persistent handoff.
