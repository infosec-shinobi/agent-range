# H04 — Pluggable model gateway delivery plan

Owner approved staged delivery on 2026-12-24. The formal H04 roadmap package
remains Open; these increments do not increase the roadmap package total.
[H03 provider contract](../adr/ADR-039-model-gateway-provider-contract.md) is
implemented; subsequent hosted baseline includes its regression suite, while actual provider acceptance remains pending. H04.1 implements an explicitly invoked in-process synthetic fixture; no gateway service is enabled today.

## Ordering and prerequisites

- F05.2f implements the Python 3.13 minimum/3.14 preferred decision. Review the new hosted results, H03 hosted failures and remaining F05 acceptance separately.
- H02.1–H02.5 implementation is delivered and Awaiting validation. Actual Linux/Docker Desktop, D01-dependent SPIRE and desktop qualification remain open. Begin H04.1 independently without claiming live H02 acceptance; qualify each provider separately before marking it supported.
- Review pinned gateway releases and image dependencies before implementing each
  adapter. Do not infer identical behavior from their shared API style. Add scoped
  health observations as each adapter lands, respecting [ADR-008](../adr/ADR-008-service-observation-contract.md).
- Keep default no-model and all existing offline labs unchanged. No real keys
  or paid calls in baseline CI. H05 owns UI/settings/apply, I08 custom agent
  integration, and H04 runtime enforcement. Do not prematurely enable a Free Lab
  catalog adapter or expose provider administration interfaces.

| ID | Status | Deliverable | Acceptance |
| --- | --- | --- | --- |
| H04.1 | Implemented (local fixture) | [Offline synthetic provider and shared adapter](../adr/ADR-041-offline-synthetic-model-provider.md) | Actual deterministic fixture, exact H03 route admission, bounded byte-unit requests/responses, durable conservative atomic reservations, no network/credential resolution; positive/negative tests and independent fixture counts. No deployed service; H04.1 exact hosted run 51727453539 passed all six required jobs. |
| H04.2 | Implemented (awaiting live validation) | LiteLLM pinned optional profile and security assertions ([staged delivery below](#h042--litellm-staged-delivery)) | Confirm actual pinned version/config, synthetic upstream only; independently prove readiness, identity/policy denials, authorized routing, request/token budget enforcement, no bypass, sanitized telemetry, outage/recovery and cleanup. |
| H04.3 | Implemented (awaiting live validation) | Bifrost pinned optional profile and equivalent assertions ([staged delivery](#h043--bifrost-staged-delivery)) | Repeat same scoped assertion contract without assuming LiteLLM endpoint semantics; document observed differences, no synthetic-to-real fallback. |
| H04.4 | Implemented (awaiting live validation) | Commercial BYOK and DIY/self-hosted upstreams | Implement opt-in route consent, scoped server-side reference resolution, atomic budget reservations and reconciliation, TLS/destination restrictions, deadlines and sanitized results. Test with controlled local upstreams; actual commercial calls only with owner's scoped key, explicit cost approval and reviewed provider config. |
| H04.5 | Implemented (6/6; live validation pending) | Cross-provider security, failure-mode and isolation validation | Same scenario/evidence definitions against both pinned providers, independent actual effects, denial/outage/recovery, route and project separation, restart/concurrent budget checks, zero unintended outbound requests, evidence redaction and scoped cleanup; track unexecuted real-provider and Docker acceptance. |

Each increment gets targeted tests, full applicable regression review, ADR or
contract refinement as warranted, recorded validation limitations and an atomic
commit. H04 is not Complete until the parent criteria and required acceptance
are met; no implicit support for untested upstreams. No raw keys, prompts,
provider errors, billing records or raw upstream destinations in evidence.

## H04.2 — LiteLLM staged delivery

H04.2 is divided into reviewable increments without changing the formal
roadmap package count. Parent acceptance is unchanged.

| ID | Status | Scope |
| --- | --- | --- |
| H04.2a | Implemented (local fixture) | [ADR-042](../adr/ADR-042-litellm-release-and-synthetic-upstream.md): signature-verified immutable 1.115.1 candidate and actual scoped private synthetic HTTP facade; independent dispatch counts, no deployed gateway. |
| H04.2b1 | Implemented (local fixture) | [ADR-043](../adr/ADR-043-model-workload-admission-authority.md): scoped local workload credential, independent policy and lifecycle checks, transactional approval-generation and durable budget authority, fixed in-process fixture effects. |
| H04.2b2 | Implemented (local fixture) | [ADR-044](../adr/ADR-044-local-model-http-ingress.md): actual bounded loopback ingress and fixed LiteLLM-shaped transport using the authority; synthetic response validation, separate service credential, no retries, proxy or fallback. Actual LiteLLM and scoped OIDC/OPA remain unqualified. |
| H04.2c1 | Implemented (local staging) | [ADR-045](../adr/ADR-045-scoped-model-profile-staging.md): one scope/root-bound durable authority, exclusive per-generation role bundles, separate service credentials, explicit approval CAS and revocation. POSIX host-only; no deployment. |
| H04.2c2a | Implemented (candidate, not launchable via supported workflow) | [ADR-046](../adr/ADR-046-private-model-runtime-candidate.md): private fixed-address runtime and self-readiness, role-specific staged mounts, pinned candidate Dockerfiles and standalone three-internal-network Compose specification. No Docker or vendor runtime qualification. |
| H04.2c2b | Implemented (local orchestration fixture) | [ADR-047](../adr/ADR-047-registered-model-deployment.md): trusted registered scope/root/daemon, durable deployment lease, fixed preflight/launch/stop, exact-ID resource ownership, scoped readiness observations and preserved budget. No actual Docker or vendor runtime qualification. |
| H04.2d1 | Implemented (local inventory fixture) | [ADR-048](../adr/ADR-048-model-acceptance-inventory.md): read-only registered preflight/running/cleanup observations, exact pinned vendor config and runtime image relationship, sanitized stage evidence and manual signature/advisory procedure. Actual Docker and scans unavailable. |
| H04.2d2 | Implemented (local behavioral fixture) | [ADR-049](../adr/ADR-049-synthetic-workload-acceptance.md): dedicated no-mount workload slot, private upstream counter, explicit non-resettable trial, identity/policy/budget denial, guarded outage/recovery, retained authority; actual Docker and vendor runtime qualification pending. |

Do not expose the trusted adapter or ledger as agent ingress. Preserve
approval-generation ownership, identity and authorization before dispatch,
and keep fixture byte units separate from actual provider metering.


## H04.3 — Bifrost staged delivery

| ID | Status | Scope |
| --- | --- | --- |
| H04.3a | Implemented (metadata and private local fixture) | [ADR-050](../adr/ADR-050-bifrost-release-and-synthetic-route.md): hash-reviewed v2.9.2 OSS OCI candidate and explicit synthetic model naming and upstream fixture; no signature or deployed provider claim. |
| H04.3b | Implemented (local fixture) | [ADR-051](../adr/ADR-051-bifrost-local-transport-and-authority.md): fixed Bifrost gateway transport, response and health contract, explicit provider-bound workload authority reuse and controlled local HTTP/SQLite assertions; no vendor or Docker qualification. |
| H04.3c1 | Implemented (host-only staging) | [ADR-052](../adr/ADR-052-bifrost-protected-role-staging.md): explicit provider-bound protected role staging, distinct candidate keys, one scope/root authority and generation CAS; no deployment. |
| H04.3c2a1 | Implemented (private role runtime candidate) | [ADR-053](../adr/ADR-053-bifrost-private-role-runtime.md): Bifrost-specific fixed private Python role runtime, provider-bound authority and readiness, independent effects and separate pinned Python runtime image specification. No vendor config or Compose. |
| H04.3c2a2i | Implemented (host-only config candidate) | [ADR-054](../adr/ADR-054-bifrost-vendor-config-candidate.md): exact source/schema-checked vendor config, scoped virtual and upstream keys, separate admin authentication with intended ephemeral config store, corrected exact vendor health shape; no wrapper/Compose or vendor execution. |
| H04.3c2a2ii | Implemented (isolated startup candidate) | [ADR-055](../adr/ADR-055-bifrost-isolated-startup-candidate.md): pinned static native launcher derived from Bifrost Alpine image, private bounded tmpfs/local synthetic catalog configuration, distinct isolated standalone Compose candidate; no supported launch or vendor qualification. |
| H04.3c2b | Implemented (local orchestration fixture) | [ADR-056](../adr/ADR-056-bifrost-registered-deployment.md): explicit provider-bound registered start/status/stop, compatible registry v2 upgrade, shared lease and exact Bifrost candidate/inventory checks. Actual Docker/provider unqualified. |
| H04.3d1 | Implemented (read-only inventory fixture) | [ADR-057](../adr/ADR-057-bifrost-acceptance-inventory.md): independent vendor/Python base metadata and derived image relationship, explicit Bifrost preflight/running/cleanup and provenance/advisory procedure. Actual Docker and scans pending. |
| H04.3d2 | Implemented (local behavioral fixture) | [ADR-058](../adr/ADR-058-bifrost-workload-acceptance.md): explicit Bifrost trial, native vendor denial/storage observations, independent upstream attempts/dispatches, conservative budget, outage/recovery and retained authority; live Docker/vendor acceptance pending. |

H04.3c1 preserves one root/authority per registered scope across
provider changes; no second provider-specific ledger or same-generation
restaging. Keep existing LiteLLM bundle compatibility, exact role-file layout,
provider-specific key shape and emergency revocation. H04.3c2b implements the explicit registered candidate workflow.
Actual Docker, image, network and provider behavior must be independently
qualified in H04.3d; no raw Compose launch or real upstream support.

H04.3 must not inherit a LiteLLM acceptance result or enable real provider
fallback. Reuse the common boundary and acceptance methodology, not assumed
vendor settings or endpoint semantics.

H04.3d1 implements the read-only Bifrost-specific image/runtime inventory
and provenance/advisory procedure. H04.3d2 implements a separate Bifrost
controlled workload/effect trial; actual Docker/vendor, broader egress and
failed-upstream retry behavior remain queued independently of LiteLLM.
All nine Bifrost implementation milestones and all five H04.4 implementation milestones are delivered:
opt-in commercial BYOK and DIY APIs, preserving offline default and
independently scoped authority. Neither provider is live-qualified.

## H04.4 — Commercial BYOK and DIY/self-hosted staged delivery

Proposed implementation order (no real-provider support yet; no increase to
formal roadmap work-package count). Preserve the exact H03 contract and keep
each candidate behind explicit host approval; no implicit network access
or credential fallback. Reuse the security authority, not synthetic byte-unit
metering as a claim of real tokens or cost.

| ID | Status | Scope |
| --- | --- | --- |
| H04.4a | Implemented (local contract) | [ADR-059](../adr/ADR-059-real-route-approval-metering-contract.md): strict private real-route review envelope, domain-separated generation binding, request-bound trusted metering, integer rounded cost proposal and sanitized evidence; no active authority, reservation, tokenization or transport. |
| H04.4b | Implemented (3/3; local authority) | Durable shared approval, atomic request/token/cost reservations and conservative reconciliation. |
| H04.4b1 | Implemented (local authority) | [ADR-060](../adr/ADR-060-shared-real-model-authority.md): explicit additive migration, shared CAS rotation/revocation/tombstones, exact binding, scoped identity and independent route policy; observational planning only. |
| H04.4b2 | Implemented (local reservation) | [ADR-061](../adr/ADR-061-atomic-real-model-reservations.md): explicit v3 ledger migration, atomic request/token/cost reservations, concurrent caps and process-exit rollback/retention; no dispatch. |
| H04.4b3 | Implemented (local reconciliation) | [ADR-062](../adr/ADR-062-conservative-real-model-reconciliation.md): v4 exact usage settlement, uncertainty retention, independently charged request count and persistent scope-wide real-inference incident hold; no provider dispatch. |
| H04.4c | Implemented (2/2; local boundary) | Scoped secret resolver and fixed destination/TLS enforcement; no ambient keys, proxy, redirects, address rebinding or unauthorized private/metadata destinations. |
| H04.4c1 | Implemented (local resolver) | [ADR-063](../adr/ADR-063-scoped-real-model-credentials.md): explicit v5 claims, exclusive POSIX private file slots, exact pending authorized reservation and one-time resolution; plaintext bearer denied, Windows file backend fail-closed; no network. |
| H04.4c2 | Implemented (local peer boundary) | [ADR-064](../adr/ADR-064-fixed-real-model-destinations.md): explicit v6 review and attempt ledger, fixed numeric peer, reviewed CA and TLS SAN verification, controlled local TCP/TLS; no DNS/proxy/redirect or application bytes; no live provider. |
| H04.4d | Implemented (2/2; controlled adapters) | Explicit commercial and DIY protocol adapters; integrate approved routes separately from each gateway's synthetic profile, never via implicit fallback. |
| H04.4d1 | Implemented (pure protocol contract) | [ADR-065](../adr/ADR-065-reviewed-real-model-protocol.md): exact fixed text-only body, bound reviewed meter report, bounded strict response/usage, tariff candidate and over-bound withholding; no actual tokenizer, dispatch or settlement. |
| H04.4d2 | Implemented (2/2; controlled joined execution) | Reviewed meter and single authorized attempt on the same verified connection, bounded framing/deadline, durable settlement before text release; no implicit enablement. |
| H04.4d2a | Implemented (private transport component) | [ADR-066](../adr/ADR-066-bounded-real-model-http-exchange.md): fixed one-shot HTTP/1.1 exchange, exact bounded framing/deadline, controlled same-peer TCP/TLS fixtures; no durable execution or provider registration. |
| H04.4d2b | Implemented (2/2) | Join current scope/generation authorization, reviewed meter, credential and peer attempt with exact body; settle before text release, preserve debit and incident hold on failure. |
| H04.4d2b1 | Implemented (controlled local execution) | [ADR-067](../adr/ADR-067-joined-controlled-real-execution.md): explicit v7 joined claims, current authorization under write lock, one same-peer exchange and claim-bound settlement/release; actual loopback TCP/TLS fixtures only. |
| H04.4d2b2 | Implemented (2/2; reviewed candidates) | Independently reviewed actual meter/usage/pricing semantics and immutable adapter selection, explicitly opt-in commercial and non-loopback DIY enablement, no fallback; fail closed where review cannot establish conservative bounds. |
| H04.4d2b2a | Implemented (controlled reference) | [ADR-068](../adr/ADR-068-closed-reviewed-reference-meter.md): closed immutable reference meter/tariff selection, exact canonical request and independent response counting; no real LLM or external dispatch. |
| H04.4d2b2b | Implemented (3/3; controlled reviewed candidates) | Independent actual provider/model metering, usage and tariff review; explicit eligible commercial and non-loopback DIY opt-in only when conservative bounds are established. |
| H04.4d2b2b1 | Implemented (source-pinned controlled DIY candidate) | [ADR-069](../adr/ADR-069-source-pinned-vllm-context-meter.md): vLLM/TinyLlama pinned capacity, actual tokenizer source review, strict codec and ID/usage checks, zero-tariff scoped bearer over TLS loopback only. |
| H04.4d2b2b2 | Implemented (restricted canary candidate) | [ADR-070](../adr/ADR-070-restricted-private-diy-deployment-authority.md): explicit v8 immutable private review, distinct canary profile, numeric private TLS with leaf pin, fixed synthetic Hello and measured native IDs, bounded application wire, revocation/expiry and joined claims. Actual private runtime/egress and general-prompt preflight pending. |
| H04.4d2b2b3 | Implemented (2/2; controlled commercial candidate) | Independently reviewed commercial BYOK planning and explicit account authority; no real or paid call without owner consent. |
| H04.4d2b2b3a | Implemented (planning only) | [ADR-071](../adr/ADR-071-commercial-cohere-native-planning.md): closed dated Cohere native Chat V2 canary, public tariff, full capacity planning and dual usage parsing; all native commercial reservation/credential/peer/dispatch effects denied. |
| H04.4d2b2b3b | Implemented (2/2; controlled joined effects) | Fresh scoped commercial account review, verified destination and joined one-shot effects. |
| H04.4d2b2b3b1 | Implemented (local review authority only) | [ADR-072](../adr/ADR-072-commercial-account-review-authority.md): explicit v9 immutable one-canary consent, upper account tariff, exact request/agent/credential-reference/peer/ceiling, atomic destination registration, expiry/revocation/unique consent and scoped observational planning. No reservation, credential or network. |
| H04.4d2b2b3b2 | Implemented (controlled candidate) | [ADR-073](../adr/ADR-073-joined-commercial-canary-execution.md): explicit v10 immutable owner key slot, linked single debit/claim, native public peer and same-socket leaf, bounded request/response, retained/incident/settled outcomes and revalidated release. Actual loopback TLS substitution and independent effects; no public/vendor or account qualification. |
| H04.4e | Implemented (2/2; controlled acceptance) | General DIY prompt preflight and explicit data/egress consent; independent local and registered deployment/effect acceptance and operational documentation. |
| H04.4e1 | Implemented (2/2; controlled candidate) | Offline native fit and explicit data-egress consent/authority, separate from closed canaries. |
| H04.4e1a | Implemented (offline preflight-only) | [ADR-074](../adr/ADR-074-offline-native-diy-preflight.md): pinned artifact bytes and optional runtime, exact native template/ID self-check, bounded prompt/body/render and full output fit, private request-bound observation; no egress or ledger effects. Real native runtime acceptance pending. |
| H04.4e1b | Implemented (2/2; controlled candidate) | Exact owner review authority then joined one-shot effects. |
| H04.4e1b1 | Implemented (local review only) | [ADR-075](../adr/ADR-075-general-diy-data-egress-review.md): explicit v11 immutable deployment and request/data-owner consent, locally recomputed exact preflight/peer/agent binding, atomic destination registration, current authorization/freshness and permanent revocation. Nothing reserved or dispatched. |
| H04.4e1b2 | Implemented (2/2; controlled candidate) | Separate protected scoped credential / one-shot debit from claim and same-connection execution. |
| H04.4e1b2a | Implemented (local admission only) | [ADR-076](../adr/ADR-076-general-diy-sealed-admission.md): v12 sealed owner-bound POSIX key marker and exact independently recomputed preflight, current workload authority, atomic full-context one-shot debit and review/key link. No standalone key release, network or settlement. |
| H04.4e1b2b | Implemented (controlled candidate) | [ADR-077](../adr/ADR-077-general-diy-joined-execution.md): explicit v12 general DIY joined execution, exact locally recomputed report, current authorization and sealed slot, immutable review/key-bound claim, same-socket CA/IP SAN/leaf and bounded wire, native ID/usage corroboration, historical settlement and release revalidation. Actual loopback TLS, no vendor/deployment qualification. |
| H04.4e2 | Implemented (controlled acceptance) | [ADR-078](../adr/ADR-078-real-upstream-controlled-acceptance.md): independent registered-owner-review controlled trial, actual loopback TLS effects, independent ledger and protected slot observations, both profiles, incident and retained history. [Operator procedure](h04-real-upstream-operator-acceptance.md); actual provider, account, runtime, credential/egress and private deployment qualification pending. H04.5 next. |

Review whether any commercial adapters can establish a trustworthy upper bound
before issuing requests; do not enable them if pricing, tokenization or usage
semantics are insufficient. Host-loopback DIY is not a container-host
reachability guarantee. H04.5 owns cross-provider qualification; H05 owns
configuration UI, apply/revision management and management API. Never turn H04.4
into a dashboard credential upload or unchecked arbitrary URL proxy.

## H04.5 — Cross-provider validation staged delivery

The six increments below retain H04 as the formal work package. Compare
equivalent security outcomes across independently exercised implementations,
not identical vendor capabilities. Include the disabled default and offline
reference separately from the two gateway candidates and both real-upstream
profiles. Shared assertions compare scoped per-operation effects, not raw
provider response schemas, different metering units, or readiness as proof
of security effectiveness. Actual Docker/vendor and owner-approved upstream
qualification remain independent of controlled implementation.

| ID | Status | Scope |
| --- | --- | --- |
| H04.5a | Implemented (contract only) | [ADR-079](../adr/ADR-079-cross-provider-security-comparison-contract.md): closed six-profile capability/gap matrix and versioned controlled effect comparison; strict profile/case/source binding, unknown vs zero, no inherited qualification. Exercise existing independent controlled reports without changing runtime. |
| H04.5b | Implemented (2/2; controlled only) | Shared identity/lifecycle and policy denial, exact scope/generation/route/provider isolation, cross-profile rotation and retained authority. Verify no direct bypass and no effects for denied calls; preserve historical rows. |
| H04.5b1 | Implemented (controlled gateway trials) | [ADR-080](../adr/ADR-080-cross-gateway-authority-isolation.md): scope/route/generation/provider/epoch correlation, simultaneous neighbor, opposite provider rotation, stale/wrong credential and owner denials, actual local HTTP effects and retained durable authority. |
| H04.5b2 | Implemented (controlled only) | Synthetic/real and commercial/general DIY cross-profile authorization, owner review, one-shot claims, durable history and scope incident retention. |
| H04.5b2a | Implemented (controlled) | [ADR-081](../adr/ADR-081-cross-real-profile-retention.md): controlled opposite commercial/general DIY rotations, real incident through synthetic bridge, fresh owner-review denial; corrected observed triple assertion. |
| H04.5b2b | Implemented (controlled) | [ADR-082](../adr/ADR-082-cross-real-claim-isolation.md): Active stale bearer and cross-generation review/claim misuse, independent no-effect assertions and full history reconciliation. |
| H04.5c | Implemented (2/2; controlled only) | Concurrent/reopened budget windows, upper bounds, separate byte/token/cost meters, independent effects; distinguish failed admissions, retained reservations, settlement and incident holds. |
| H04.5c1 | Implemented (controlled) | [ADR-083](../adr/ADR-083-cross-synthetic-budget-windows.md): offline and both loopback gateway profiles, independent request/byte window exhaustion, writer-lock fail-closed, concurrent separate scopes, exact retained debit and effects after reopen. |
| H04.5c2 | Implemented (controlled) | [ADR-084](../adr/ADR-084-cross-real-budget-windows.md): real commercial/DIY simultaneous one-shot reservation, exact reviewed integer cost and full native context bounds, independent TLS application effects during claim race, settled/incident/retained charges and permanent replay denial after reopen. Cross-profile incident hold and neighboring scope settlement. |
| H04.5d | Implemented (2/2; controlled only) | Controlled outage/recovery and transport rejection, no implicit retries/fallback, independent attempt and application counts, explicit fresh real-provider review vs same-generation gateway recovery. |
| H04.5d1 | Implemented (controlled) | [ADR-085](../adr/ADR-085-cross-gateway-recovery.md): simultaneous scopes, swapped gateway outage/redirect/deadline/invalid usage, independent gateway HTTP attempts and upstream work, retained debits, no retry/fallback, reopened same-generation recovery and neighbor isolation. |
| H04.5d2 | Implemented (controlled) | [ADR-086](../adr/ADR-086-cross-real-recovery.md): swapped commercial/DIY refusal and wrong-leaf actual TLS, retained one-shot charges, restored listener/reopened authority replay denial, explicit fresh generation/review/key recovery, independent per-peer attempts/application counts and unaffected authorized neighbor. |
| H04.5e | Implemented (2/2; controlled only) | Scoped credential protection, revocation and evidence sanitization, provider-specific admin/native boundary and direct/egress gaps; no raw material or unjustified Windows ACL claims. |
| H04.5e1 | Implemented (controlled) | [ADR-087](../adr/ADR-087-cross-real-credential-boundary.md): cross/same-profile substitution of sealed sibling slots, exact review and scope binding, continuous pre-send sealed credential check (commercial gap fixed), revocation, retained charge, neighbor isolation and replay denial. |
| H04.5e2 | Implemented (controlled) | [ADR-088](../adr/ADR-088-cross-gateway-credential-and-portable-evidence.md): staged cross/same-provider role checks, independent direct/authorized effects, master vs virtual/admin candidate gaps, trusted owner coherent key substitution limitation, six-profile closed portable projection and actual report sanitization; native/egress/ACL remain unqualified. |
| H04.5f | Implemented (controlled) | [ADR-089](../adr/ADR-089-cross-provider-regression-report.md): [explicit controlled comparative report](h04-cross-provider-regression-report.md), fixed named regression witnesses, profile-specific capability/applicability, limited local revision provenance and non-inherited live qualification backlog. No unmeasured inferred passes or aggregate readiness/health score. |

H04.5a is not an execution or qualification feature. Its typed comparison
contract requires trustworthy independently collected observations; controlled
matches in a single case do not establish control effectiveness. H04.5b–f
must prove provenance/continuity, scope isolation and retained authority in
the trusted harnesses. H05 follows implementation of H04.5; do not obscure
the outstanding actual runtime gates when starting management work.

H04 implementation is delivered (H04.5 6/6); formal H04 remains awaiting
actual validation. H05 may proceed independently with no new default enabled.
