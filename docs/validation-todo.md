# Agent Range validation to-do

Use the latest `main`. Record the platform, Docker Engine and Compose versions when relevant, and the result for each package. [Roadmap](../ROADMAP.md#build-snapshot)


## F05 · CI and release validation

- [x] Reviewed exact H04.4e2 main [run 52463519495](https://github.com/infosec-shinobi/agent-range/actions/runs/52463519495) at `248f9b2`: all six required jobs passed (Linux 3.13/3.14, PS5.1/PS7, isolated control API and dependency audit). Each Windows log shows 324 tools (57 skips) and 732 backend (116 skips), zero failures/errors; exact previously intermittent MCP malformed-body, context untrusted-identity/body, approval invalid-payload and retirement audit-loss tests passed on both shells. Historical issues remain open; no root-cause claim or waiver. macOS advisory unscheduled.

- [x] Reviewed exact [run 52457350638](https://github.com/infosec-shinobi/agent-range/actions/runs/52457350638) at `252bb1c`: H04.4e1b2b exact hosted run 52457350638 passed five of six required jobs; PS5.1 tools 318 run (one error, 55 skips), retirement test_audit_loss_does_not_allow_retired_trigger HTTP response read WinError 10053; backend 732 run (116 skips, zero failures/errors) passed. Linux 3.13/3.14, PS7, isolated API and audit passed; no required-gate waiver or common-root-cause claim; macOS advisory unscheduled.
- [ ] Reproduce exact PS5.1 retirement audit-loss response abort on Windows; inspect child server/HTTP diagnostics, retain all required gates. H04.4e2 exact hosted CI rechecked above; reproduction remains open.

- [x] H04.2c2a exact hosted [run 51887317470](https://github.com/infosec-shinobi/agent-range/actions/runs/51887317470) at `8275171`: all six required jobs passed; macOS advisory unscheduled.

- [x] H04.2c1 exact hosted [run 51885970230](https://github.com/infosec-shinobi/agent-range/actions/runs/51885970230) at `60a88dc`: all six required jobs passed; previous PS7 abort did not recur, no root-cause claim; macOS advisory unscheduled.

- [x] Reviewed H04.2b2 exact hosted [run 51883294235](https://github.com/infosec-shinobi/agent-range/actions/runs/51883294235) at `e165ae3`: five required jobs passed; PS7 tools 261 (one error, four skips), retirement `test_distinct_roles_trace_and_local_boundary` line 85, HTTP response-header read aborted WinError 10053. Backend 377 (five skips) and frontend passed. macOS advisory unscheduled.
- [ ] Reproduce PS7 retirement role-boundary abort on Windows and inspect exact HTTP/child-server behavior alongside earlier distinct transport errors; no proven common root cause or gate waiver.

- [x] Reviewed H04.2a exact hosted [run 51875430359](https://github.com/infosec-shinobi/agent-range/actions/runs/51875430359) at `b967330`: Linux 3.13/3.14, PS5.1, isolated control API and dependency audit succeeded. PS7 backend 351 (five skips) and frontend passed; tools 261 (one error, four skips), `test_mcp_lab.McpLabTests.test_origin_host_auth_and_malformed_json` line 113, HTTP read aborted WinError 10053 on malformed JSON loop; exact failing iteration/cause not established. macOS advisory unscheduled. No required-gate waiver.
- [ ] Reproduce the H04.2a PS7 MCP malformed-body transport abort on Windows, isolate which malformed request and connection behavior, verify exact hosted PS7 recheck. No retry/timeout increase or unsupported cause attribution.

- [x] H04.1 exact hosted [run 51727453539](https://github.com/infosec-shinobi/agent-range/actions/runs/51727453539) at `e43e6bb`: four required Linux/Windows baseline lanes, isolated Python 3.14 control API and dependency audit completed successfully. macOS advisory intentionally unscheduled; live H02/H04 acceptance remains open.

- [x] H02.5 exact hosted [run 51725584378](https://github.com/infosec-shinobi/agent-range/actions/runs/51725584378) at `6294648`: all four required host lanes (Linux 3.13/3.14, Windows PS5.1/7), isolated control API and dependency audit completed successfully. macOS advisory intentionally unscheduled. H02 live acceptance remains open.

- [ ] **January–February 2027 — revisit macOS CI (owner-directed temporary exception, 2026-12-24).** Owner reports hosted macOS arm64 capacity constraints/queued cancellations. Move macOS to independent manual [advisory workflow](../.github/workflows/macos-advisory.yml), not required for ongoing development/release candidates until review; continue honest pass/fail, report artifacts. On review check runner capacity, dispatch exact main revision, inspect startup vs backend timeout separately, rerun failed job only as needed, qualify macOS 3.13 (3.14 separately) and restore mandatory automatic macOS lane after owner review and success. Do not claim supported macOS release or blame every failure on capacity. Linux 3.13/3.14, Windows PS5.1/7, control API, dependency/image/security and other acceptance remain required. Branch protection reported disabled/no required checks; no repo setting change.
- [x] H02.4c exact hosted [run 51722939147](https://github.com/infosec-shinobi/agent-range/actions/runs/51722939147) at `950eae9`: all four baseline lanes (Linux 3.13/3.14, Windows PS5.1/7), isolated control API and dependency audit passed. macOS advisory not scheduled. Live Docker/manual acceptance still open.
- [x] H02.4b exact hosted [run 51721269953](https://github.com/infosec-shinobi/agent-range/actions/runs/51721269953) at `7c44e27`: Linux 3.13/3.14, Windows PS5.1/7, isolated control API and dependency audit completed successfully. Previous PS5.1 failures did not recur. macOS advisory intentionally unscheduled. Live Docker/manual acceptance remains open.
- [x] Reviewed H02.4a exact hosted [run 51720189398](https://github.com/infosec-shinobi/agent-range/actions/runs/51720189398) at `28dcbcc`: Linux 3.13/3.14, PS7, isolated API and audit pass; PS5.1 tools 260 (one error, four skips), backend 308 (one failure, four skips). Approval `test_unknown_capability_and_invalid_payloads` HTTP read aborted WinError 10053; retirement `test_audit_loss_fails_orphan_trigger_assertion_without_dispatch` returned (error, 2, False) rather than (fail, 1, False). macOS not scheduled.
- [ ] Investigate recurring independent Windows PS5.1 native approval/retirement transport and failure classification; collect exact child diagnostics and repeat affected tests on Windows. No required-gate waiver; H02.4b exact candidate review pending.
- [x] H02.3 exact hosted [run 51719266115](https://github.com/infosec-shinobi/agent-range/actions/runs/51719266115) at `ca0421e`: all four required host lanes (Linux 3.13/3.14, Windows PS5.1/7), isolated control API and dependency audit completed successfully. Previous PS5.1 retirement failure did not recur on this run. macOS intentionally not scheduled under temporary advisory exception. Actual Docker and manual acceptance remain open.
- [x] H02.2 exact hosted [run 51708508263](https://github.com/infosec-shinobi/agent-range/actions/runs/51708508263) at `4ae6118`: Linux 3.13/3.14, PS7, isolated control API and audit succeeded. Windows PS5.1 tools 259/backend 290 (one fail, three skips): retirement audit-loss assertion `('error', 2, False)` vs expected `('fail', 1, False)`; no cause established. macOS started, tools 259/4 skips, backend 600-second deadline, frontend passed; failure retained as advisory historical result, not proof of a queue cancellation.
- [ ] Reproduce/diagnose Windows PS5.1 retirement audit loss assertion and verify exact hosted Windows recheck; no waiver.

- [x] Exact H02.1 hosted [run 51696453535](https://github.com/infosec-shinobi/agent-range/actions/runs/51696453535) at `138d6c9`: Linux 3.13/3.14 and Windows PS5.1/PS7 each passed all eight gates, 603/609 (259 tools, 278 backend, 72 frontend; six skips), service/audit successful. Prior PS7 retirement failures did not recur; macOS cancelled and release acceptance remains open.

- [x] Reviewed exact F05.2f hosted [run 51680164290](https://github.com/infosec-shinobi/agent-range/actions/runs/51680164290) at `714070f`: Linux 3.13 and 3.14, Windows PS5.1, isolated control API and dependency audit successful. Windows PS7 tools 259 tests, backend 261 run with one failure (real retirement-to-containment run status error), one setup error (missing audit event must fail) and two skips. macOS cancelled. No root cause established; F05 remains awaiting validation.

[Release checklist](release-checklist.md) · [ADR-035](adr/ADR-035-ci-release-gates.md)

- [x] F05.2f implements retirement of Python 3.12 and older, adopting 3.13 minimum and 3.14 preferred. Host/launcher/manifest/audit guards, CI 3.13 cross-platform and Linux 3.14, isolated service/audit/manual Docker host 3.14; docs and guides updated. All three Python-based Dockerfiles now pin the verified official Python 3.14 slim Bookworm OCI index. Dependency versions unchanged; no untested Docker claim. [ADR-040](adr/ADR-040-python313-floor-python314-preferred.md).
- [x] F05.2f exact reconstructed source candidate `96bf0e4` from verified remote tree `28c5b0e`, independent clean Linux x86-64 Bash copies and pinned binary installs on Python 3.13.5/3.14.11: all eight gates each, 589/595 tests (259 tools, 264 backend, 72 frontend; six skips). Actual Python 3.12.16 rejected launcher, manifest, backend, validator and both audit entry points. Fresh isolated 3.14 service runtime 4/4, independent 24 host / 21 service / 216 npm advisory scan zero findings. No Docker runtime/image or desktop claim.
- [ ] F05.2f actual hosted matrix and acceptance: exact new commit, complete all four required host lanes with reports and independent 3.14 service/audit jobs; macOS now deferred to advisory review. Verify Windows and macOS 3.13 baseline; separately qualify 3.14 on those platforms. Confirm existing 3.12 environments are refused before setup/work.
- [ ] F05.2f actual Docker requalification: use dedicated Engine and approved local context; build and run Lab 01 control API, SPIRE bootstrap and Free Lab experiment on their new immutable Python 3.14 base. Verify runtime interpreter, image IDs/digests, provenance, image architecture and fresh OS/advisory results; re-run deployment, isolation, enrollment, shutdown/restart and cleanup checks. Do not automatically alter existing owned environments or volumes.
- [x] F05.1: hosted workflow (Linux Bash, Windows PowerShell 5.1 and 7+,
  macOS Bash), F04 baseline, dedicated online Python/npm audit, exact report
  artifacts and fixed read-only action pins. Local workflow policy and audit
  fixture tests pass. Linux pinned F05 candidate from 163b082 (dirty): eight
  automated checks passed, 556 of 561 regressions (237 tools, 252 backend,
  72 frontend, five opt-in/optional skips). Final 11 audit/workflow tests
  passed after dedup refinement. Real hosted execution is separate.
- [x] Settings contention: original two-writer test 100/100 pre-fix and
  post-fix; controlled real reader/commit test fails pre-fix, passes afterward;
  bounded Settings PUT SQLite busy timeout, no retries or retention/read
  timeout change. Held write lock preserves last acknowledged snapshot.
  All 25 Settings/retention targeted tests pass on Linux.
- [x] Actual Linux online audit: pip-audit 2.10.1 scanned all 24 host pins
  (including conditional entries), 20 reported rows, 11 distinct
  package/version/advisory-ID pairs in AnyIO, Certifi, IDNA and Starlette.
  npm 11.21.3 lock scan returned zero findings for 216 reported dependencies.
  Audit exit 1, **release blocked**. Exact IDs in release checklist.
- [x] F05.2a: owner approved Python 3.12 minimum (3.10 and 3.11 retired); updated host constraints and clean Linux Python 3.12/3.13 installations; independent audit 24 host pins / 216 npm dependencies, zero findings. Git LF checkout regression passes against exact Lab 01 digest. Clean candidate 93d566a: both Linux Python 3.12.16 and 3.13.5 all eight checks, 562/567 passing each, five skips; clean audit passed again.
- [x] Reviewed F05.2a hosted run [51279802403](https://github.com/infosec-shinobi/agent-range/actions/runs/51279802403): Linux and advisory audit passed; both Windows tools 243 run, two authority transport errors, three skips; backend 252 run/two skips, frontend/build/smoke passed; CRLF digest/setup failure gone. Both failed reports uploaded. macOS cancelled, earlier timeout unresolved; previous Windows abort did not recur.
- [x] F05.2b implementation: reserve non-listening fault endpoint throughout probes, distinguish nested bounded read budgets, real silent authority test (old equal-budget configuration reproduced outer ReadTimeout; fixed configuration returns 503 and zero reads), bounded optional last-started-test timeout diagnostic and slow-test summaries. No retry or acceptance waiver.
- [ ] F05.2b hosted recheck (both Windows shells and macOS): latest run [51383588275](https://github.com/infosec-shinobi/agent-range/actions/runs/51383588275) Linux and host/frontend audit passed; both PS5.1 and PS7 passed all eight checks (565/570 each, five skips), reports uploaded; macOS cancelled when superseded. On exact F05.2c rerun, tools include the new real silent authority and reserved-endpoint tests (exact 503, zero reads/dispatches, no port reuse). Inspect Python backend last-started identity on a timeout and ten slowest completed tests on a completed run. Do not accept partial counts or increase timeout without cause. Run locally if needed: `python -m unittest tools.test_containment_lab tools.test_retirement_lab tools.test_validate_workspace -v`, then `python -m tools.validate_workspace --shell powershell-7` (or `powershell-5.1` / `bash`). Use fresh Python 3.13+ environment and checkout per platform guide.
- [x] Clean F05.2b local candidate f525147: fresh Python 3.12.16 Linux venv, npm ci, all eight gates, 565 of 570 regressions pass (246 tools, 252 backend, 72 frontend, five skips); host online audit 24 exact pins and 216 npm dependencies, zero findings. Slowest backend test was cross-lab integration (20.27 s); macOS cause not established.
- [x] F05.2c preliminary separate resolver audit: control API existing requirements resolve 19 prospective pins; Python scanner exit 1, 36 raw rows/24 distinct IDs in PyJWT and Starlette. Temporary candidate FastAPI 0.168.4 / PyJWT[crypto] 2.15.1 plus related constraints resolves 21 pins, zero scanner findings; no container installation/change. Linux Python 3.14 temporary wheel-only resolver succeeds with PyYAML 6.0.5 and rpds-py 0.30.0; no lock or interpreter validation claim. Details in [release checklist](release-checklist.md#preliminary-separate-control-api-audit-f052c-input).
- [x] F05.2c: separate 21-pin control API service lock, fresh Linux 3.12 binary install/pip check and four isolated contract tests (actual RSA/loopback JWKS, temp SQLite registry, mock HTTP dependency decisions). Audit schema v2 and three independent scans, clean `091cf37`: 24 host pins, 21 service pins, 216 npm-reported dependencies, zero findings. Required expiry/issuer/audience/authorized-party and three-second JWKS timeout; no production policy claim.
- [x] F05.2d reviewed exact F05.2c [run 51385423919](https://github.com/infosec-shinobi/agent-range/actions/runs/51385423919): Linux 3.12/3.14 and both Windows lanes each 568/573 (five skips), all eight gates/artifacts pass; isolated service 4/4, three advisory checks pass. macOS cancelled, no job logs, no new diagnosis.
- [x] F05.2d implemented separate manual hosted [Lab 01 Docker workflow](../.github/workflows/lab01-docker-validation.yml), two opt-in integration tests and explicit exact-image advisory audit. Seven new offline contract regressions; clean local `5116775` all eight gates, 575/581 with six skips; synthetic-ID unavailable-path check exit 1, four unavailable rows. No Docker, Trivy or live hosted execution.
- [x] F05.2e exact F05.2d [hosted run 51462238653](https://github.com/infosec-shinobi/agent-range/actions/runs/51462238653) reviewed: Linux 3.12/3.14, both Windows lanes each 575/581 (six skips), eight gates and artifacts pass; service 4/4 and three audit checks pass. macOS cancelled. Requested macOS-only rerun; job 159634591849 queued.
- [ ] Review macOS-only rerun of exact `90ec76a`; if timeout inspect last-started-test identity, preserve 600-second deadline. If unavailable, execute pinned F04 locally on macOS. No unexecuted check treated as pass.
- [ ] Run [manual Lab 01 Docker workflow](https://github.com/infosec-shinobi/agent-range/actions/workflows/lab01-docker-validation.yml) from authenticated GitHub Actions (zero runs at review; connector lacks dispatch, browser signed out), select main and Run workflow. Record exact revision, two tests, Docker/Compose versions, 200/503/200 OPA outage and cleanup. F05 remains Awaiting validation.
- [ ] On dedicated local Docker host, use [F05.2d image audit and runtime guide](release-checklist.md#f052d--hosted-review-and-opt-in-container-acceptance). Run real disposable Lab 01, capture exact running registry/gateway/Keycloak/OPA image IDs and base/build provenance and repository digests; run `python -m tools.audit_container_images` with four full SHA-256 IDs using reviewed Trivy. Record version, report, findings, scope, cleanup and image/runtime identity match; unresolved findings/unavailable scans block release. Other lab images remain separately scoped; no release until applicable gates and manual acceptance pass.
- [x] F05.2a: review publisher advisory floors and compatible FastAPI/Starlette
  versions, update host requirements and lock, clean installs and F04 on
  Python 3.13/3.14, rerun independent online audit. No claim of vulnerability
  absence outside the reported scope.
- [x] Investigate initial hosted workflow rejection: [run 51255774328](https://github.com/infosec-shinobi/agent-range/actions/runs/51255774328)
  had no jobs; GitHub rejected dynamic shell expressions. Use literal shell
  steps and matrix selection conditions, with three passing policy tests.
- [x] Corrected clean `72dcb4b` local Linux baseline: all eight checks,
  557/562 tests, five skips. Hosted [run 51256306287](https://github.com/infosec-shinobi/agent-range/actions/runs/51256306287)
  Linux job logs confirm the same outcome and artifact upload; independent
  audit job confirms Python findings, npm pass, exit 1 and artifact upload.
  Windows PS 5.1/7 and macOS were still running when recorded. Preliminary
  advisory patch floors and resolver compatibility are in the release checklist.
- [ ] F05.2 platform remediation: [Windows PS 5.1 job](https://github.com/infosec-shinobi/agent-range/actions/runs/51256306287/job/158327461447)
  failed tools gate (205 run, 1 failure, 9 errors, 3 skips; backend/build/frontend
  pass). CRLF Lab 01 manifest hash reproduced exactly locally; preserve pinned
  checkout bytes without weakening digests (F05.2a LF attributes and isolated GIT checkout test implemented). Two closed-authority transport
  tests timed out; investigate port reuse and nested timeouts, retain real
  503 and zero protected effects. Recheck fresh Windows checkout.
- [x] Final F05.1 run results reviewed: PowerShell 7 tools 205/1 failure/10 errors/3 skips (same CRLF and transport failures plus connection abort); macOS tools 238/3 skips, backend timed out at 600 s; both uploaded reports.
- [ ] Confirm future exact candidate across Windows/macOS; review corrected GitHub Actions jobs and exact artifacts on a clean candidate
  revision; setup failures, missing reports, failed tests and skip reasons
  recorded, not silently retried or marked pass. Repeat across the five
  specified hosted lanes after remediation.
- [ ] Review container images and other dependencies outside host/frontend
  advisory scope. Complete relevant F04/E08/manual/runtime checks and
  owner release review before creating a release.

- [x] Python 3.14 wheel blockers addressed: PyYAML 6.0.5 and rpds-py 0.30.0; direct manifest requirements aligned; Linux Python 3.14.11 installed successfully, as did fresh 3.12.16/3.13.5 environments. Clean local `091cf37` all eight F04 gates passed on all three interpreters, 568/573 regressions each (249 tools, 252 backend, 72 frontend; five skips), including actual packaged smoke. Separate service tests 4/4.
- [x] Python 3.14 hosted Linux F05.2c exact-candidate validation: all eight checks, 568/573, artifact uploaded.
- [ ] Other OS/interpreter combinations (as needed); use clean checkout and `python3.14 -m venv .venv` then the pinned [platform setup](platform-validation.md#bash-linuxmacos). Windows/macOS 3.14 and later versions are not certified; Python 3.12 and older unsupported under F05.2f. Recreate older venvs.

## F04 · Cross-platform validation baseline

[Platform matrix and setup commands](platform-validation.md) ·
[ADR-034](adr/ADR-034-reproducible-platform-validation.md)

- [x] Linux x86-64/Bash, Python 3.12.16, Node 24.24.0, npm 11.21.3:
  F04 candidate in existing verified pinned environment (dirty worktree from
  `d2b33a8`). All eight automated checks passed, 226 tools, 250 backend,
  72 frontend (543 passing of 548; three opt-in Docker and two optional MCP
  SDK skips). Python pin consistency, pip check, production build and actual
  packaged ASGI index/JS/CSS/health/security checks passed. Thirteen new
  runner regressions passed. No clean install or browser/real Docker claim.
- [ ] From latest main in a fresh Windows checkout, follow the [PowerShell
  setup](platform-validation.md#powershell-windows) and execute the same
  validator independently in Windows PowerShell 5.1 and PowerShell 7+.
  Use the JSON reports to record exact versions, commit/dirty state,
  all eight statuses, actual test/skip counts and skip reasons.
- [ ] Repeat from a clean Linux and macOS Bash checkout with the
  [Bash setup](platform-validation.md#bash-linuxmacos); record exact
  architecture, runtimes and build results. Expected nonzero exit on any
  required check failure/not-run; no auto-retry/force cleanup. F05 CI can
  exercise the automated matrix; actual shell guides are separate.
- [ ] Complete the [manual/infrastructure matrix](platform-validation.md#manual--real-infrastructure-checks-separate-opt-in):
  packaged interactive browser (E08), native Labs 05–10 actual guided
  terminal paths, A06 Lab 01 Docker, I03/I05 Free Lab Docker lifecycle and
  experiment workspace, D01/D04 and E04 real SPIRE/OpenBao/Collector.
  Run only on dedicated verified local Docker environments with ports
  available; record actual versions and outputs. Historical Windows registry
  lifecycle validation is not current revision or I05 acceptance.
- [ ] Review subsequent results before closing F04. F05 may implement CI
  using the shared runner before unavailable local acceptance arrives.

## E08.6b2 · Trace evidence gate and event reconnect

- [x] Linux: shared Trace Explorer list/detail/export gate regressions, current
  and retained pending state, wrong mode/project, hardlink, orphan sidecar,
  unsafe directory, changed manager state, bounded discovery and actual CLI
  native/guided/loopback-mirror evidence.
- [x] Linux: real loopback HTTP disconnect from accepted launch-gated Lab 05
  operation; eight slots reusable, operation remains running and un-cancelled;
  actual child and cursor reconnect replay all 11 assertions in order and
  terminal PASS. Terminal-cursor 204, transport-send failure and final truncated
  event gap regressions passed.
- [x] Pinned Linux full regression: 250 backend, 213 tools, 72 frontend; 530
  of 535 passed (three opt-in Docker and two optional MCP SDK skips).
  Production build passed with existing large-chunk warning.
- [ ] Windows PowerShell 5.1/7+ and macOS Bash, pinned repository environment:

      python -m unittest dashboard.backend.test_events dashboard.backend.test_telemetry dashboard.backend.test_telemetry_adapter dashboard.backend.test_telemetry_facts -v
      python -m unittest dashboard.backend.test_cross_lab_integration -v

  Expect 29 targeted trace/event regressions and the cross-lab integration
  suite; record any link-permission-specific skips, loopback HTTP/slot behavior
  and exact partial/terminal transport results.
- [ ] Packaged dashboard browser: start Lab 05–10 using Autopilot, navigate away
  and back during an active run/reload; temporarily disconnect the browser
  network if practical without interrupting the server. Confirm no new
  execution/cancellation and ordered replay, no repeated assertion, terminal
  status matches evidence; current journal replay is not historical persistence.
  Use browser network inspection or curl with the last received event ID to
  confirm only subsequent events and terminal-cursor HTTP 204.
- [ ] Lab 08: open exact Trace Explorer handoff from Autopilot and history,
  filter the two intentional gaps; verify 50 recorded/52 expected spans,
  export identical audit projection, selected scenario survives handoff.
  Check historical CLI guided and optional real Collector mirror modes per
  the existing Lab 08 instructions. No Collector debug verification implied.
  Re-run after another lab becomes current. Pending/invalid distinction and
  stale export behavior are tested with isolated fixtures; refreshing the saved
  list also revalidates the selected audit; do not modify
  real user evidence or manually remove live markers.
- [ ] Close the existing E08.1–E08.6 desktop/platform and runtime checklists
  before changing E08 from Awaiting validation to Complete. F04 matrix and
  shared runner are delivered; F05 CI can proceed independently.

## E08.6b1 · Native cooperative cancellation and acceptance-time evidence

- [x] Linux seven cancellation regressions: real first assertion then safe
  stop in each of Labs 05–10, exit 2/incomplete with cleanup success, exact
  partial pair and null later observations. Actual Lab 06 active child
  cancellation and process reaping, history/event replay and next Lab 05 PASS.
  Actual parent pipe EOF stops another Lab 06 child. Prelaunch request spawns
  no child; stale/terminal/Lab 01 rejected; duplicate request idempotent and
  late natural success not relabeled. Hardlinked evidence rejected before
  acceptance/unlock; missing marker does not unblock the same active manager.
- [x] Pinned Linux: 244 backend, 213 tools, 72 frontend tests; 524 of 529
  passed (three opt-in Docker, two optional MCP SDK skips). Final targeted
  23 manager/cancellation tests passed. Frontend cancellation client rejects
  wrong run identity, missing intent and terminal acknowledgements;
  TypeScript/production build passes.
- [ ] Windows PowerShell 5.1/7+ and macOS Bash, existing pinned venv, repo root:

      python -m unittest dashboard.backend.test_native_cancellation -v
      python -m unittest dashboard.backend.test_cross_lab_integration dashboard.backend.test_runs -v

  Expect seven cancellation regressions and all cross-lab/manager regressions;
  hardlink test may skip only if unavailable. In isolated test directories,
  verify child stdin pipe and EOF stop behavior; no external process kill or
  Docker operations. Deadline test retains marker on unconfirmed cleanup.
  Record platform-specific pipe or marker identity behavior.
- [ ] From dashboard/frontend run npm ci, npm test, npm run build. Launch
  packaged dashboard normally or from repo root:

      python -m uvicorn dashboard.backend.main:app --host 127.0.0.1 --port 8090 --workers 1

  Start native Lab 06 or 07, request cancellation during active execution.
  Acknowledgement must not show completed cancellation. Current assertion may
  finish; no subsequent assertions after a safe stop, validated partial
  result with later observations unavailable, Start only re-enabled after
  verified cleanup. Fast normal completion may win. Verify no cancellation
  button for Lab 01/terminal runs; switching picker cannot retarget cancellation.
- [ ] Navigate away/back and reload during request; status belongs to exact
  current run. Inspect Multi-lab history and coverage for partial run: latest
  incomplete attempt distinct from last conclusive observation. Verify browser
  disconnect alone does not stop a run. Do not force-remove real markers or
  manually interrupt deployment resources for the test.
- [x] E08.6b2: Trace Explorer and event lifecycle implementation; see above.
  Live packaged browser and cross-platform checks remain.

## E08.6a · Cross-lab integration and deadline recovery

- [x] Linux real dashboard API regression: six sequential native Autopilot
  subprocesses, 122/122 passing assertions with confirmed cleanup, ordered
  event replay, exact historical detail/JSON export and all 122 scenario facts
  after manager restart; 127 scoped mappings including a seeded legacy report.
  Lab 08 exact trace retains 50/52 spans. Legacy report and all native pairs
  unchanged across read surfaces. Hardlink and stale-current lookup rejected.
- [x] Linux observed Lab 10 missing audit delivery (actual/expected 403,
  assertion FAIL), cleanup confirmed, subsequent Lab 05 PASS; failed reference
  remains in history and coverage. Actual owned child with test-only shortened
  deadline exited/reaped; marker retained, cross-lab start and Docker recovery
  rejected, new run permitted only after test-owned marker recovery with exit
  confirmed. No interactive cancel or real deployment cleanup claim.
- [x] Linux clean pinned Python 3.12 dependency install; 237 backend and 213
  tools tests ran, five skips (three opt-in Docker, two optional MCP SDK).
  Clean pinned frontend install, 71 Node tests and production build;
  packaged local HTTP endpoint, assets and health 200, CSP present and raw
  repository/data paths 404. Chromium wrapper lacks its binary; no browser
  interaction verified.
- [ ] Windows PowerShell 5.1/7+ and macOS Bash, from repository root with the
  existing pinned dashboard venv, run:

  ```text
  python -m unittest dashboard.backend.test_cross_lab_integration -v
  python -m unittest discover -s tools -p "test_*.py"
  python -m unittest discover -s dashboard/backend -p "test_*.py"
  python tools/update_roadmap_snapshot.py --check
  ```

  Expect four cross-lab regressions, six successful real native subprocesses
  with 122 passing assertions and no Docker interaction; hardlink case may
  skip only if platform disallows hardlinks. Verify the deadline test uses
  a temporary data directory; never shorten production deadlines or manually
  remove a real marker just to exercise this regression.
- [ ] Run `npm ci`, `npm test`, `npm run build` from `dashboard/frontend`.
  Launch the packaged dashboard from root with
  `python -m uvicorn dashboard.backend.main:app --host 127.0.0.1 --port 8090 --workers 1`.
  Run Labs 05–10 through Autopilot; expect 11/16/22/8/23/42 passes. While a
  run is active, change the picker and navigate away/back; Start remains
  blocked, latest run and events retain its actual lab identity. After each
  run open a selected walkthrough and compare authored path against exact
  assertion and scoped native facts; switch scenarios quickly, verify no
  stale facts. Replay/reconnect timeline; inspect dark/light, narrow layout,
  keyboard focus, and the Lab 08 exact scenario trace handoff.
- [ ] On restart, verify previous native pairs in Multi-lab history, JSON and
  Markdown downloads, scoped Controls drilldowns, recorded mode, 50/52 trace
  spans with deliberate gaps, and that Lab 01 archive/pins remain separate.
  With Docker available, run Lab 01 separately following the existing guide;
  confirm five real assertions, scoped cleanup and native pair preservation.
  If Docker/Collector or manual guided validation is unavailable, record the
  limitation rather than assuming success.
- [x] E08.6b1 implements native cooperative cancellation and acceptance-time
  validation; see checklist above. E08.6b2 implements Trace Explorer gate
  parity and event reconnect closeout; desktop checks above.

## E08.5e2 · Agent retirement walkthrough and exact reconciliation facts

Linux verified: 233 backend tests (two opt-in skips), 213 tools tests (one opt-in skip), 71 frontend tests and production build. Packaged index and actual TypeScript client against local Uvicorn checked 84 passing automated/guided-terminal observations (test input), true residual state versus incorrect returned inventory, omitted audit FAIL and later/interrupted null. Full runs preserve original retirement, clear residual grants 2→1→0 after explicit revocation, clear orphan flags on disposition, and finish with original/successor reads 2/1 and one job dispatch.

- [ ] Verify all 42 expected paths in packaged/Vite Autopilot, exact history and Controls, including actor/role separation, direct denial, job gate and distinct successor. Check keyboard, narrow viewport, both themes, step playback and no stale facts during scenario/run changes or refresh.
- [ ] Compare retired/partial/reconciled/final inventory with independently sampled state; verify original tombstone, per-grant status, orphan flags, archived/cancelled state, pending and consumed review revisions, no inherited original access. First prior snapshot and absent observations must be unavailable, not zero.
- [ ] In disposable test fixture omit two residual labels in actual retired-inventory HTTP response; HTTP 200 still FAIL, sampled state retains both. Omit a gateway audit event on retired-primary; HTTP 403 and two original reads still FAIL audit. No raw IDs, credentials, proposal or absolute timing exposed.
- [ ] E08.6 cross-lab, cancellation/recovery, browser and cross-platform checks remain queued; avoid physical deletion, distributed SLA, actual human approval or production recertification claims.

## E08.5e1 · Emergency containment walkthrough and exact state/audit facts

Linux verified: 230 backend tests (two opt-in skips), 213 tools tests (one opt-in skip), 67 frontend tests and production build. Packaged index and actual TypeScript client against local Uvicorn checked 46 passing automated/guided-terminal observations (test input), independent audit omission FAIL, interrupted/later null observations and four verified local timing bounds per complete run. The unexpected audit loss kept HTTP 403, two cumulative reads and response/state verified, but failed audit verification without a local bound for that probe.

- [ ] In packaged and Vite UI, open Lab 09 in Autopilot, history and Controls. Verify all 23 checkpoint selections, actor separation, both gateways, viewport/keyboard controls, themes and narrow layouts. The diagram is authored, never received traffic.
- [ ] Compare baseline A/B, suspension, still-valid credential, blocked issuance, revocation, reviewer approval, restoration, old-denied/fresh-allowed, outage and expiry. Check previous versus final cumulative reads, revisions and admission; first prior snapshot is not recorded.
- [ ] Compare expected/received audit order and correlation flags. In a disposable test fixture omit one audit delivery; correct denial and zero additional reads still produce FAIL. No raw credentials, IDs or timestamps. Interrupted/later rows unavailable, not zero; no stale state during selection, refresh or close.
- [ ] Inspect four verified commit-to-denial and acknowledgement/probe bounds in native and guided runs. Bounds are local sequential observations, not distributed propagation, internal enforcement time, runtime cancellation or SLA. Desktop/browser and cross-platform validation remain queued.

## E08.5d · Correlated telemetry walkthrough and delivery/effect facts

Linux verified: 227 backend tests (two opt-in skips), 213 tools tests (one opt-in skip), 63 frontend tests and production build. Actual TypeScript client against local Uvicorn verified all 24 native/guided-terminal/loopback-mirror-acknowledgement observations and exact selected-scenario Trace Explorer reads. Each mode received 50/52 spans (six complete, two expected gaps). An unexpected real exporter omission retained successful HTTP 200 and one read but failed the trace check (6/7 spans); later/interrupted cases stayed null. Loopback mirror is not an actual Collector deployment.

- [ ] Open Lab 08 in Autopilot, Multi-lab history and Controls; exercise all eight expected paths, checkpoint ordinal, viewport controls, keyboard, both themes and narrow layouts. Verify expected graph is not a received span graph or export chronology.
- [ ] Compare complete missing-approval denial (zero tool calls) to missing-tool-span (one read and one dropped span) and receiver-rejection (one read and one failed/rejected span). Both intentional gaps can PASS; unexpected gap must FAIL despite HTTP 200 and one read.
- [ ] Use **Inspect exact scenario in Trace Explorer** from each surface; confirm selected scenario and run, received parent IDs and timings, no invented missing-span timing, and exact audit export. Change run/scenario, refresh/close while loading, and verify no stale facts. Interrupted/later rows show unavailable observation, not zero.
- [ ] Run native guided CLI and optional real Collector mirror; verify mode and acknowledgement separately from CLI Collector debug comparison. Browser/desktop/cross-platform and actual Collector checks remain queued.

## E08.5c · Context trust and provenance

Linux verified: 224 backend tests (two opt-in skips), 213 tools tests (one opt-in skip), 58 frontend tests and production build. Packaged index and actual TypeScript client against local Uvicorn checked all 44 automated/guided observations (test input), independent extra-read failure and null interrupted/later observations. Interactive visual and cross-platform validation queued.

- [ ] In packaged and Vite UI, run Lab 07; inspect all 22 expected walkthroughs in Autopilot, exact history and Controls drilldowns. Verify selection, checkpoint order, keyboard/viewport controls, narrow layout, both themes and reduced motion.
- [ ] Run guided terminal Lab 07 and inspect the exact saved run; mode must be guided. Compare document and tool source, deferred origin/parent/turn, stale context, memory denial and fresh second-turn recovery. No raw context identifiers, digests, marker, principal or content should appear.
- [ ] Compare initial/final expected/actual counters; approved reads only, no writes or memory writes; direct bypass has one auth rejection. Interrupted/later assertions must show unavailable facts, not zero. In a disposable fixture test, extra real read with HTTP 200 must preserve FAIL and two actual reads. Change scenario/run or close/reopen during loading; no stale facts.
- [ ] Confirm the graph is illustrative, context remains untrusted, and no real LLM or control-effectiveness claim is made. Cross-platform/browser interaction pending.

## E08.5b2 · Exact human approval walkthrough and protected-state facts

Linux verification: 221 backend tests (two opt-in skips), 213 tools tests (one opt-in skip), 54 frontend tests and production build; 27 targeted backend/history tests. Packaged index and actual TypeScript client against local Uvicorn verified all sixteen scripted and sixteen guided-terminal-mode scenario facts (test-supplied guided input, not a human review). Replay and stale-preview preserve prior setup writes, unavailable dependency has one failed mutation attempt and zero writes, fresh approval recovery adds one authorized write following the failed attempt. A deliberately faulty local authority performed an extra real protected mutation: HTTP 200, response verified, effects false, FAIL, actual version/writes 2 rather than 1. Later NOT_RUN and reviewer-declined ERROR are null observations. Wrong recorded mode, unsupported/missing/pending/tampered pairs rejected. Browser executable unavailable; interactive browser/desktop/cross-platform queued.

```bash
python -m unittest dashboard.backend.test_approval_facts dashboard.backend.test_scenario_facts dashboard.backend.test_multi_lab_history -v
cd dashboard/frontend
npm ci
npm test
npm run build
```

- [ ] Run Lab 06 in packaged and Vite modes; open Autopilot validated evidence, exact multi-lab saved history and Controls drilldowns. Confirm all sixteen checkpoints and selected assertion match, separate agent/reviewer roles, preview/approval/subject/action binding, expiry, revocation, replay, direct backend bypass, stale version and fresh approval recovery. Actor checkpoint edges are illustrative, not network traffic.
- [ ] Run guided terminal mode with actual local terminal participation using the Lab 06 manual guide; view saved history, confirm recorded guided versus scripted mode and reviewer preview check. The dashboard must not grant or collect approvals or display raw reference IDs/digests/identities.
- [ ] Compare expected/observed start, before and after state. Replay and stale-preview before/after writes 1→1, stale attempt 1→2, fresh recovery writes 0→1. Decline a guided approval in a disposable run; ERROR with no HTTP observation shows null/unavailable facts, not zero. In disposable test archive compare duplicate-mutation FAIL with expected/actual HTTP 200 and effects false. No stale facts during selection, refresh, close, unmount or run changes.
- [ ] Check both themes, mobile/narrow layout, viewport controls, keyboard access, reduced motion and long-path playback. Verify Lab 05 MCP schema and legacy/other-lab detail unchanged. Do not edit actual evidence to force a digest/mode match.

## E08.5b1 · All MCP scenario paths and exact decision/effect facts

Linux verification: 218 backend tests (two opt-in skips), 213 tools tests (one opt-in skip), 50 frontend tests and production build; 24 targeted backend/history tests. Actual TypeScript client against local Uvicorn verified the packaged index and all eleven real Lab 05 scenario facts: approved discovery three requests; approved and recovery read four requests, one call and read each; pre-dispatch rejections zero; descriptor drift three; identity mismatch and unavailable dependency one; direct-backend denial one authentication rejection and zero accepted requests. All alternate endpoint deltas zero. Independent duplicate-read fault returned HTTP 200, five requests, two calls and reads, response verified, effects not verified, ERROR. Later and interrupted NOT_RUN returned null observation. Rejected origin, unsupported/missing/pending/stale/tampered/linked/oversized pair checks passed. Browser not executed; desktop and cross-platform queued.

```bash
python -m unittest dashboard.backend.test_scenario_facts dashboard.backend.test_multi_lab_history -v
cd dashboard/frontend
npm ci
npm test
npm run build
```

- [ ] Run Lab 05 in both packaged and Vite modes. Open Autopilot Validated evidence, exact historical run, and scoped Controls drilldowns. Navigate all eleven scenario checkpoints and compare the recorded decision/verification flags and counter deltas with the local observation report. Direct endpoint denial should start at backend, not gateway; discovery failures should stop before tool call; no path should use the unregistered server.
- [ ] Exercise previous/next and playback while switching scenarios, rapid scope/run changes, refresh facts and refresh evidence, and closing/reopening. No stale assertion or counter panel should remain; expected path must never imply observed packet traffic.
- [ ] In a disposable archive, exercise the real duplicate-read error and interrupted run (backend test fixture). Verify matching HTTP with ERROR, two observed reads versus one expected, and NOT_RUN null rather than zeros; missing/invalid/pending fact read must show unavailable. Do not modify actual saved evidence to force a match.
- [ ] Check both themes, keyboard/reduced-motion, zoom and narrow screen wrapping/table scrolling. No raw sidecar fields or mutation actions; Lab 06 and other lab views remain unchanged.

## E08.5a · Evidence-aware visualization contract and Lab 05 pilot

Linux regression: 214 backend tests (two opt-in skips), 213 tools tests (one opt-in skip), 46 frontend tests and production build. Six new frontend tests check explicit registry, topology continuity, exact LF/CRLF manifest pins, scoped scenario selection, recorded failure/error/NOT_RUN, duplicate/missing/mismatched evidence and no fabricated observed overlays. Packaged index HTTP 200; actual TypeScript client against local Uvicorn verified real Lab 05 pass and interrupted pairs: approved read 200 with one call/read, denied record 403 with zero calls/reads, interrupted NOT_RUN with null actual. A separate fault-injected local fixture made two real reads instead of one with actual HTTP 200: saved assertion ERROR, independently verified report pair and subsequent NOT_RUN preserved in the client. Browser executable unavailable; not an interactive-browser validation.

```bash
python -m unittest tools.test_mcp_lab dashboard.backend.test_multi_lab_history -v
cd dashboard/frontend
npm ci
npm test
npm run build
```

- [ ] In packaged and Vite modes, run Lab 05, expand Validated evidence → Scenario walkthrough and recorded evidence. Open the same run via Evidence → Multi-lab history and the approved-read/restricted-record Controls drilldowns. Confirm exact lab, run, manifest, recorded outcome and HTTP; Controls starts on the selected assertion.
- [ ] Step forward/back and play both expected flows; inspect nodes, switch scenario while playing, close/reopen, refresh and switch run/lab. Verify no other scenario can be selected within the topology renderer and the graph is labeled expected/illustrative throughout. Restricted-record ends at the gateway, no highlighted tool/read invocation. No stale recorded assertion from a previous run.
- [ ] In both themes at desktop and narrow viewport sizes, verify keyboard navigation, reduced motion, readable SVG/scroll/zoom, readable manifest/ID wrapping, and expected-versus-recorded sections stacking without overflow.
- [ ] With a disposable guided interruption or failing pair, compare the exact assertion and local saved report. NOT_RUN must not show an actual HTTP status; matching actual/expected HTTP must not override an error. Test a changed manifest only in a disposable checkout/archive; the diagram must refuse to attach observations. Confirm no Lab 01 or other native-lab diagram is borrowed and no execution/retention mutation occurs.
- [ ] On Windows verify a fresh LF or CRLF checkout produces one of the two reviewed Lab 05 manifest digest pins; do not normalize historical evidence or edit its digest to force a match. Browser, Windows and macOS checks remain queued.

## E08.4 · Scoped multi-lab control coverage

Linux regression: 214 backend tests (two opt-in skips), 213 tools tests (one opt-in skip), all 40 frontend tests and production build. The targeted history suite has 20 tests. Actual native fixture reports from all six labs plus the legacy fixture gave 127 mapped scenarios across 32 of 71 controls; a clean passing fixture archive shows 32 assertion-passed controls and 39 untested. Equal HTTP 403 audit-loss failure, an interrupted guided run, stale/invalid/pending sources, exact-reference drift, scope selection and read-only bounded scans are covered. The packaged index returned HTTP 200; the actual TypeScript API client against a running local Uvicorn server verified all 71 controls, 127 scenarios, exact equal-HTTP failure drilldown and a single-lab scope. This is not a production-effectiveness assessment.

```bash
python -m unittest dashboard.backend.test_multi_lab_history -v
cd dashboard/frontend
npm ci
npm test
npm run build
```

- [ ] In both themes and packaged/Vite modes, open Controls. Check all labs default, the 71-control inventory and seven source rows; filter and search, switch between each supported lab and Legacy Lab 01 scorecard, and refresh after a run. Check that source counts and manifest pins change with scope.
- [ ] With disposable passing reports, show exact scenario/run evidence for at least one native lab and Lab 01; compare to Evidence → Multi-lab history. Reuse a same-ID fixture only in a disposable archive; the lab identity must remain distinct. For a guided interruption, previous conclusive result and latest attempt must link to their own run.
- [ ] In a disposable archive, verify a stale/missing pair or pending candidate does not yield a false complete pass; confirm exact-reference drilldown fails closed when evidence changes. Do not edit actual saved user evidence. Confirm no pin/delete actions and no changed retention behavior.
- [ ] Verify empty archive, no-match search, slow API/scope switching, selected-lab failure and recovery. Verify all 71 controls are untested in a fresh clean archive. Desktop browser and Windows/macOS checks remain queued.

## E08.3c · Legacy retention boundary and native safety review

Linux targeted regression: 30 tests across multi-lab history and legacy
retention (including 16 history tests and two new composite collision/scope
cases). Existing Lab 01 archive history, detail, export, pins, coverage and
cleanup remain isolated from a latest native run with the same run ID. An
activated legacy policy and manual cleanup preserved every actual native
report and observation byte, including failed/guided pairs. Frontend API
test verifies legacy route and wrong-lab rejection. Native cleanup/pins are
not implemented: see [ADR-022](adr/ADR-022-native-evidence-retention-boundary.md).

```bash
python -m unittest dashboard.backend.test_multi_lab_history dashboard.backend.test_retention -v
cd dashboard/frontend
npm test
npm run build
```

Use the activated project venv on Windows/macOS/Linux. Expect 34 targeted
tests (filesystem cases may skip when unsupported), 40 frontend tests, and
successful build.

- [ ] In both themes and packaged/Vite modes verify Settings labels "Lab 01 evidence retention", scope explanatory text, storage totals and automatic confirmation label; no native pin or delete controls appear. Confirm policy/preview remain functional on disposable Lab 01 reports only.
- [ ] With native saved data present, switch Evidence to Lab 01 archive and open its exact detail, relationship diagram and pin/unpin; Controls → Legacy Lab 01 scorecard opens only legacy detail. Autopilot native detail remains specific to its own lab. Check no stale detail during tab/run switching.
- [ ] Run native labs while an existing legacy auto policy is active; verify native evidence remains, and native runs do not trigger legacy cleanup. Test manual legacy cleanup on disposable reports only; native pair and Trace Explorer still available.
- [ ] Before future native retention implementation, satisfy the writer/reader coordination, migration, composite pin, preview, quarantine/restore, purge and recovery gates in ADR-022. These are separate planned maintenance increments, not accomplished by E08.3c.

## E08.3b · Multi-lab historical dashboard and exports

Linux automated validation: 14 targeted history API tests, including three new tests that exercise exports of real native pairs and a legacy fixture, composite identity, exact revalidation and no changes to the report files. Frontend API tests and production TypeScript/Vite build passed; Chromium launch was unavailable (installed launcher has no browser executable and Playwright binary absent). Browser and Windows/macOS checks remain queued.

From repository root:

```bash
python -m unittest dashboard.backend.test_multi_lab_history -v
cd dashboard/frontend
npm ci
npm test
npm run build
cd ../..
python dashboard/launch.py
```

Use the activated project virtual environment (Windows PowerShell: `.\.venv\Scripts\python.exe`; macOS/Linux: `.venv/bin/python`) or the setup launcher if dependencies are missing. Expect 16 targeted history tests (including E08.3c; filesystem cases may skip when unsupported), 36 frontend tests, and successful build.

- [ ] Open Evidence in the packaged dashboard at http://127.0.0.1:8090 and Vite dev mode at http://127.0.0.1:5173 with API running. In both themes and at desktop/narrow widths, verify keyboard navigation, filters, loading/empty/unavailable distinction, counts, and next/previous pages with more than 20 disposable reports.
- [ ] Run any native labs while idle; retain IDs. Switch Autopilot lab and restart dashboard. Verify Multi-lab history discovers saved results and exact lookup can resolve its lab/run identity independently of the latest run. Scope, mode, guided, UTC time, manifest hash/match and results must refer to the same run. Lab 05 displays mode/guided not recorded.
- [ ] Expand two saved runs successively (including different labs); refresh and navigate while detail/download is in flight. No stale results, wrong download, or unhandled errors. On Lab 08 select Open exact trace audit; it must target that ID, not latest.
- [ ] Download JSON and Markdown from a validated native run and legacy Lab 01 row. Confirm lab+run filenames, scope/mode/guided, expected/actual HTTP and assertion outcomes; no raw sidecar, project ID, diagnostic secret or compliance claim. The legacy archive still provides its original downloads and pins. Use a disposable copy only: delete its sidecar after expanding, then try download and refresh; both fail explicitly, no download. Exact lookup of an absent run reports not found; a marked/unconfirmed run reports pending; try a lab filter or exact lookup if the bounded catalog exceeds its limits. Restore/remove disposable data only.
- [ ] Switch Evidence → Lab 01 archive & pins. Verify UTC date filters, existing pin/unpin flow, relationship drilldown and prior export names; native history must not enter that policy or the Controls scorecard. Settings behavior unchanged. Native deletion/pinning remain gated by ADR-022 after E08.3c review.

[Dashboard guide](../dashboard/README.md#e083b--multi-lab-historical-dashboard-and-exports) · [ADR-021](adr/ADR-021-multi-lab-historical-evidence.md#e083b--historical-dashboard-and-export)

## E08.3a · Multi-lab historical discovery API

Linux automated tests exercise actual native report pairs, guided interruption, audit-loss failure, Lab 01 compatibility, pagination, invalid/orphan pairs, scan bounds and restart marker gating. Windows/macOS and packaged dashboard checks remain queued.

From repository root on Windows PowerShell 5.1/7+:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m unittest dashboard.backend.test_multi_lab_history -v
.\.venv\Scripts\python.exe dashboard/launch.py --setup
```

On macOS/Linux:

```bash
git pull --ff-only
.venv/bin/python -m unittest dashboard.backend.test_multi_lab_history -v
.venv/bin/python dashboard/launch.py --setup
```

- [ ] Expect 16 targeted tests including E08.3b–c (symlink/hardlink cases may skip if unsupported). Run Autopilot Labs 05–10 sequentially with Docker stopped if convenient; expect 122 passing assertions and six successful cleanups. Retain the exact run IDs.
- [ ] Stop and restart the dashboard. Query `/api/v1/evidence/multi-lab` on localhost port 8090. Expect all new native runs, per-lab counts and scope native_report_pair, not just the latest run. Exact path `/api/v1/evidence/multi-lab/lab-10/<run-id>` returns its 42 scenarios, not_assessed control effectiveness and recorded automated/non-guided mode. Lab 05 mode is not_recorded. If the archive exceeds its scan budget, use a lab filter or exact detail instead.
- [ ] With a disposable test copy of a native pair, remove one sidecar or change its manifest hash. Expect invalid count for the selected lab and exact HTTP 422; missing both returns 404. Restore the copy or remove the disposable test files. Do not modify original evidence. An active/unconfirmed dashboard run is pending (409 on exact read).
- [ ] Check the old `/api/v1/evidence` and its existing UI still contain Lab 01 only. Native results do not enter its retention, pins or scorecard. Lab 08 Trace Explorer remains independent. E08.3b adds the separate historical UI and export validation above.

[API contract](adr/ADR-021-multi-lab-historical-evidence.md) · [Dashboard guide](../dashboard/README.md#e083a--multi-lab-historical-evidence-api)

## E08.2e · Lab 10 retirement and recertification Autopilot; E08.2 closeout

Six new adapter tests passed on Linux, including actual dashboard subprocess execution, sequential switch to Lab 09, rejection of changed guided mode/inventory/tombstone/review/audit/independent effects, cross-lab event rejection, actual orphan-trigger denial with injected audit loss, partial execution fault and startup/teardown faults. Existing eight E07 native tests passed. A separate sequential API smoke in one manager ran Labs 05–10 (122/122 scoped assertions, six successful cleanups, all six saved pairs verified independently afterward; Lab 08 exact-ID trace audit remained available). Frontend test suite and production build passed (Vite chunk-size advisory); Chromium launch failed because the Playwright browser executable is missing. Browser, Windows/macOS and clean dependency validation remain queued. D06, external schedulers and periodic recertification remain outside this fixture.

From repository root on Windows PowerShell 5.1/7+:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m unittest dashboard.backend.test_retirement_adapter tools.test_retirement_lab -v
.\.venv\Scripts\python.exe dashboard/launch.py --setup
```

On macOS/Linux:

```bash
git pull --ff-only
.venv/bin/python -m unittest dashboard.backend.test_retirement_adapter tools.test_retirement_lab -v
.venv/bin/python dashboard/launch.py --setup
```

- [ ] Expect 14 targeted tests. Open http://127.0.0.1:8090 and select Lab 10 in Autopilot with Docker stopped if convenient. Confirm matching manual guide, one shared fixture, synthetic generations, explicit HTTP job trigger and scripted exact review; no real scheduler, IAM or periodic entitlement review. Start and expect PASS, exit 0, cleanup success, 42 assertions with HTTP sequence 200, 200, 200, 200, 200, 409, 409, 403, 401, 200, 200, 403, 403, 403, 403, 401, 409, 409, 200, 200, 401, 401, 200, 200, 403, 409, 200, 200, 409, 200, 409, 200, 409, 403, 401, 401, 200, 503, 403, 200, 403, 200.
- [ ] Observe 50 events on complete journal: acceptance, manifest, one provisioning/readiness, 42 assertions, one cleanup start/success, evidence saved, completion. Expand results/control context and check replay, theme, refresh and narrow-screen layout. Generic results omit raw inventory, review, credential values and audit details; Lab 01 topology is not reused.
- [ ] Verify the exact native pair with `python -m tools.run_retirement_lab --verify-run <run-id>` (virtual environment). Expect PASS and 42 observed scenarios; inspect `data/lab-10/observations/<run-id>.json`: guided false; 55 received fixture audit events. First retired inventory has two valid residual grants, one orphan record and job; partial revocation retains one residual grant; final inventory retains original tombstone, both original grants revoked, archived record under custodian, cancelled job, zero residual grants/orphan records/orphan jobs, active distinct successor with consumed exact review revision 4 at registry revision 5. Check two original reads, one successor read and one original dispatch; no extra denied-case effects. No old issuance, old-grant access, archived-record inheritance or cancelled trigger after successor activation.
- [ ] Run all native Autopilot labs 05–10 sequentially (11, 16, 22, 8, 23, 42 expected passing assertions, 122 total and six successful cleanups). Verify exact original pairs using their per-lab CLI verifiers, not only latest UI results. Lab 08 audit is still independently accessible via its run ID; Lab 10 remains absent from Trace Explorer and Lab 01 archive/export/retention/scorecard. Changing the selected lab without starting must preserve latest evidence. Labs 02–03 remain separately scoped infrastructure labs; Lab 01 Docker smoke remains separate.
- [ ] Guided terminal validation remains E07's separate checklist; run only when Autopilot is idle. E08.3–E08.6 still own history, coverage, richer visuals and comprehensive cross-lab failure/recovery/cancellation review.

[Lab 10 guide](../labs/10-retirement/README.md) · [Dashboard guide](../dashboard/README.md#e082e--lab-10-retirement-and-recertification-autopilot)

## E08.2d · Lab 09 emergency containment Autopilot

Five new adapter tests passed on Linux, including real dashboard-owned subprocess execution and switch to Lab 08, rejection of changed mode/state/audit/propagation evidence, cross-lab event rejection, actual denial with injected audit loss, and injected startup/teardown faults. Existing seven E06 native tests passed. Full frontend tests and production build passed (Vite chunk-size advisory); Chromium launch failed because the Playwright browser executable is missing. Desktop/browser verification remains pending; D06 integrated IAM and runtime isolation remain outside this fixture.

From repository root on Windows PowerShell 5.1/7+:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m unittest dashboard.backend.test_containment_adapter tools.test_containment_lab -v
.\.venv\Scripts\python.exe dashboard/launch.py --setup
```

On macOS/Linux:

```bash
git pull --ff-only
.venv/bin/python -m unittest dashboard.backend.test_containment_adapter tools.test_containment_lab -v
.venv/bin/python dashboard/launch.py --setup
```

- [ ] Expect 12 targeted tests. Open http://127.0.0.1:8090 and select Lab 09 in Autopilot with Docker stopped if convenient. Confirm the matching manual guide, single shared fixture, synthetic credentials and scripted recovery, and wording that explicitly excludes production IAM and process termination. Start and expect PASS, exit 0, successful cleanup, 23 assertions with HTTP sequence 200, 200, 200, 401, 200, 403, 403, 200, 403, 401, 409, 200, 401, 401, 409, 200, 200, 401, 200, 200, 503, 200, 401.
- [ ] Observe 31 events on a complete journal: manager acceptance, manifest, one fixture provisioning/readiness, 23 assertions, one cleanup start/success, evidence saved and completion. Verify generic evidence and control context without raw audit records, credential values, timing values or Lab 01 topology. Select another lab without starting; latest Lab 09 results remain. Check timeline replay, refresh, light/dark themes and narrow-screen layout.
- [ ] Verify the exact native pair with `python -m tools.run_containment_lab --verify-run <run-id>` (project virtual environment). Expect PASS and 23 observed scenarios. Inspect `data/lab-09/observations/<run-id>.json`: guided false, 38 received fixture audit events, four authorized reads total with unchanged counter through denied cases, three issued grants (one revoked, one expired); original grant 403 at both gateways while independently valid, issuance 403, then 401 after revocation including after restore. Verify actual independent scripted-review state, controlled authority 503, restored 200 and confirmed expiry 401.
- [ ] Inspect all four `propagation` rows: suspension and revocation at gateways A and B, with nonnegative commit-to-denial >= acknowledgement-to-denial >= acknowledgement-to-probe-start. Values vary by run; these are sequential local observed bounds including journal I/O, HTTP/audit/scheduling overhead, not a distributed SLA. Do not use SSE receipt timestamps to compute enforcement delay.
- [ ] Run Lab 08 after Lab 09. Verify distinct pairs and Lab 08 exact-run Trace Explorer handoff; Lab 09 remains accessible through its local verifier only, absent from Lab 08 trace discovery and Lab 01 history, retention, export and scorecard. Guided terminal smoke remains E06's separate checklist; do not run concurrently with Autopilot.

[Lab 09 guide](../labs/09-emergency-containment/README.md) · [Dashboard guide](../dashboard/README.md#e082d--lab-09-emergency-containment-autopilot)

## E08.2c · Lab 08 correlated telemetry Autopilot

Three new adapter tests passed on Linux, including real dashboard-owned subprocess execution and exact-ID audit/export, sequential switch to Lab 07, rejection of inconsistent traces/effects and non-dashboard execution modes, cross-lab event rejection and injected startup failure. Existing native and Trace Explorer tests passed. Full frontend tests and production build passed (Vite chunk-size advisory); Chromium launch failed because the Playwright browser executable is missing. Desktop/browser verification and optional live Collector debug delivery remain pending.

From repository root on Windows PowerShell 5.1/7+:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m unittest dashboard.backend.test_telemetry_adapter tools.test_telemetry_lab dashboard.backend.test_telemetry -v
.\.venv\Scripts\python.exe dashboard/launch.py --setup
```

On macOS/Linux:

```bash
git pull --ff-only
.venv/bin/python -m unittest dashboard.backend.test_telemetry_adapter tools.test_telemetry_lab dashboard.backend.test_telemetry -v
.venv/bin/python dashboard/launch.py --setup
```

- [ ] Expect 23 targeted tests (record any optional symlink skip). Open http://127.0.0.1:8090 and select Lab 08 in Autopilot with Docker stopped if convenient. Confirm manual guide, native receiver/no Collector mirror wording, no browser collector input; start and expect PASS, exit 0, cleanup success, eight assertions with HTTP 200, 403, 200, 403, 503, 503, 200, 200.
- [ ] Observe 44 events on a complete journal: manager acceptance, manifest, eight actual fixture provisioning/readiness/assertion/cleanup cycles, evidence saved and completion. Generic evidence has the current manifest, per-case results and separate expected trace-state language, not raw span IDs or Lab 01 topology. Check replay, refresh, theme and narrow-screen layout.
- [ ] Choose **Open in Trace Explorer** and confirm the exact run ID prefilled and automatically loaded, not merely the newest saved CLI run. Verify six complete traces, two expected incomplete, 50 of 52 planned spans, three reads and one approved write. A denied write has no tool span expected and no protected effect; missing-tool-span and receiver-rejection each have an observed read despite one absent tool span. Confirm one exporter drop and one receiver rejection respectively; no Collector debug verification claim. Inspect waterfall and selected attributes; export JSON and verify exact run ID.
- [ ] Switch back to Autopilot, run Lab 07 and verify the former Lab 08 audit by entering its ID manually in Trace Explorer. Verify the original pair with `python -m tools.run_telemetry_lab --verify-run <run-id>` (project virtual environment): PASS, eight observed scenarios. Confirm both native pairs persist and Lab 08 does not appear in the Lab 01 history/export/scorecard.
- [ ] Guided terminal and optional live Collector verification remain separate E04 smoke steps; do not run them concurrently with Autopilot. Neither native acceptance nor mirror transport acknowledgment proves actual Collector debug delivery.

[Lab 08 guide](../labs/08-telemetry/README.md) · [Dashboard guide](../dashboard/README.md#e082c--lab-08-correlated-telemetry-autopilot)

## E08.2b · Lab 07 deterministic context trust Autopilot

Three new adapter tests passed on Linux, including actual API/child execution and switch to Lab 06, rejection of changed mode/provenance/task-envelope/lineage/effect evidence, cross-lab event rejection and injected startup failure. All 22 scoped assertions passed. Existing E03 native tests, including MCP SDK interoperability and guided interruption, passed. The frontend suite and production build passed; Chromium launch could not start because the Playwright executable is missing. Desktop/browser verification remains pending.

From repository root on Windows PowerShell 5.1/7+:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m unittest dashboard.backend.test_context_adapter tools.test_context_lab -v
.\.venv\Scripts\python.exe dashboard/launch.py --setup
```

On macOS/Linux:

```bash
git pull --ff-only
.venv/bin/python -m unittest dashboard.backend.test_context_adapter tools.test_context_lab -v
.venv/bin/python dashboard/launch.py --setup
```

- [ ] 16 targeted tests pass (the independent MCP SDK interoperability check may skip if the pinned optional SDK is not installed; record any skip explicitly). Open http://127.0.0.1:8090, choose Lab 07 in Autopilot and confirm the matching manual guide, deterministic proposal stub wording and no real LLM/prompt input. Start with Docker stopped if convenient. Expect PASS, exit 0, cleanup success, 22 assertions and HTTP sequence 200, 403, 403, 403, 400, 403, 400, 200, 403, 200, 403, 503, 503, 403, 403, 200, 403, 403, 403, 200, 503, 401.
- [ ] Expand timeline and validated evidence. On a complete stream expect 114 events including 22 actual fixture cycles and manager acceptance/completion, no missing observations, no Lab 01 topology or raw context content/IDs/digests. Select Lab 06 without starting; latest result remains Lab 07. Then run Lab 06 and confirm separate run IDs and both local report pairs. Check themes, narrow-screen selector, refresh and replay.
- [ ] Verify Lab 07's exact report pair using `python -m tools.run_context_lab --verify-run <run-id>` (project virtual environment). Expect mode automated, 22 observed scenarios, four authorized reads, zero unauthorized reads/writes/memory promotions, record state unchanged, retained untrusted parent lineage in deferred and recovery cases. No Lab 07 appearance in Lab 01 history/export/scorecard. Run guided CLI separately with Autopilot idle; use E03 smoke steps and record interrupted outcomes accurately.

[Lab 07 guide](../labs/07-context-trust/README.md) · [Dashboard guide](../dashboard/README.md#e082b--lab-07-context-trust-autopilot)

## E08.2a · Lab 06 scripted-reviewer Autopilot

Three new backend adapter tests passed on Linux, including the real API/child process run and switch back to Lab 05, rejection of mismatched reviewer mode and effect evidence, and injected startup failure. All 16 Lab 06 assertions passed, as did the existing independent concurrent execution regression. Frontend tests and production build passed; Playwright Chromium launch failed because the browser executable is absent. Desktop/browser verification remains pending.

From the repository root on Windows PowerShell 5.1/7+:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m unittest dashboard.backend.test_approval_adapter tools.test_approval_lab -v
.\.venv\Scripts\python.exe dashboard/launch.py --setup
```

On macOS/Linux:

```bash
git pull --ff-only
.venv/bin/python -m unittest dashboard.backend.test_approval_adapter tools.test_approval_lab -v
.venv/bin/python dashboard/launch.py --setup
```

- [ ] 12 targeted tests pass. Open http://127.0.0.1:8090, enter Autopilot and choose Lab 06. Confirm **Run Lab 06**, scripted reviewer wording and matching manual guide; do not run manual CLI concurrently. Start with Docker stopped if convenient; expect PASS, exit 0, 16 passed assertions, cleanup success and actual HTTP sequence 200, 400, 403, 403, 403, 403, 403, 403, 403, 403, 401, 200, 409, 409, 503, 200.
- [ ] Expand timeline and validated evidence. On a healthy complete stream expect 84 events (including 16 fixture provisioning/readiness/cleanup cycles and final completion). No live approval UI, Lab 01 topology, raw tokens, preview digests or approval IDs displayed. Select Lab 05 without starting it and confirm Lab 06 result remains selected by run ID. Run Lab 05 after Lab 06 finishes and verify separate run IDs and report pairs, earlier Lab 06 report still verifiable via CLI.
- [ ] Verify Lab 06's exact report pair with `python -m tools.run_approval_lab --verify-run <run-id>` using the project virtual environment interpreter. Expect 16 observed scenarios, mode `scripted_reviewer`, cleanup success, four writes across isolated fixtures (two setup, two authorized actions), zero added writes for denied actions. Confirm no Lab 06 appearance in Lab 01 history/export/scorecard.
- [ ] Verify light/dark theme, narrow-screen selector, refresh and timeline replay. Run the separate guided terminal exercise from the guide with Autopilot idle; explicitly decline an approval to verify the interrupted outcome, not an invented human approval. Use the existing E02 validation instructions for concurrent exact approval submission and platform-specific smoke checks.

[Lab 06 guide](../labs/06-human-approval/README.md) · [Dashboard guide](../dashboard/README.md#e082a--lab-06-exact-human-approval-autopilot)

## E08.1 · Shared native adapter and Lab 05 Autopilot

The Linux real API subprocess test passed all eleven fixture assertions, the evidence/sidecar checks, event replay, cross-lab lock and archive scope checks. Frontend tests and production build passed; Chromium launch failed because the installed wrapper has no Chromium executable and Playwright has no downloaded browser. The following desktop checks are still pending (do not report them passed before execution).

From the repository root on Windows PowerShell 5.1/7+:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m unittest dashboard.backend.test_native_adapters -v
.\.venv\Scripts\python.exe dashboard/launch.py --setup
```

On macOS/Linux with the project virtual environment:

```bash
git pull --ff-only
.venv/bin/python -m unittest dashboard.backend.test_native_adapters -v
.venv/bin/python dashboard/launch.py --setup
```

- [ ] Five native adapter tests pass. Open the packaged dashboard at http://127.0.0.1:8090; in Autopilot select Lab 05. Open the manual guide and confirm both shell variants and guided CLI instructions. Run the automatic Lab 05 from the dashboard without Docker or an LLM; expect PASS, exit 0, cleanup success, eleven actual HTTP results (200, 200, 403, 403, 400, 403, 403, 403, 503, 401, 200). Expand timeline and validated evidence; no Lab 01 topology, no missing events on a healthy stream.
- [ ] Verify the exact run pair with `python -m tools.run_mcp_lab --verify-run <run-id>` (use the virtual environment interpreter). Expect 11 observed scenarios, cleanup success, two reads total and no denied-case read effects in the sidecar. Select Lab 01 without starting it; latest result remains Lab 05 and the manual changes. Check dark/light themes and narrow layout.
- [ ] Navigate away/back and refresh during a run; latest run and events are recoverable while dashboard process remains running. No second run is offered while the lock is held. Repeat Lab 05 and confirm a new ID and separate pair; earlier native report remains verifiable via CLI, not the Lab 01 Evidence view, export or scorecard.
- [ ] On a local Docker Desktop/Engine test host only, stop conflicting Lab 01 services safely, select Lab 01 in Autopilot, run original five assertions and verify its original Compose evidence and topology. Confirm no remaining disposable project resources. No Docker validation was executed for E08.1 in the development environment.

[Integration milestones](architecture/e08-lab-integration.md) · [Dashboard guide](../dashboard/README.md#e081--lab-05-native-autopilot-pilot)

## I05 · Free Lab experiment container

Run the opt-in checks first. They use disposable projects and can run with the dashboard stopped. Start Docker Desktop with Linux containers and Engine 28 or newer.

```powershell
git pull --ff-only
docker info --format '{{.ServerVersion}}'
docker compose version
$env:EAS_RUN_FREE_LAB_INTEGRATION = '1'
try {
    .\.venv\Scripts\python.exe -m unittest dashboard.backend.test_free_lab_integration -v
} finally {
    Remove-Item Env:EAS_RUN_FREE_LAB_INTEGRATION
}
```

- [ ] Both tests report `ok`. The experiment test checks relay access, isolation from the direct registry listener, an unprivileged write to `/workspace`, and persistence across Stop, dashboard restart, and Resume.
- [ ] Rebuild the packaged dashboard with the command below. In **Free Lab**, choose **Registry only** and select **Experiment container**. Preview shows the registry, experiment container, relay, two named volumes, and zero host bindings.
- [ ] Save and Apply. Once the environment shows **Running**, use the **Experiment terminal** card and run the registry starter. It reports HTTP 200 through the relay.
- [ ] Stop the environment. The terminal card disappears. Resume the same environment and verify the card returns. Stop the test environment when finished.

[Experiment walkthrough and Bash commands](labs/free-lab-experiment.md)

```powershell
.\.venv\Scripts\python.exe dashboard/launch.py --setup
```

## I07 · Portable Free Lab configurations

The browser round-trip passed in the development workspace. Use these checks if you want to try it on your desktop.

- [ ] In a new environment, choose **Core security**, enable the optional gateway binding, and preview. Export the configuration and save the plan to reserve its port.
- [ ] Choose **New environment** and import the JSON. The same gateway selection and dependencies appear, and the proposed loopback port differs from the reserved one. The first environment is still present.
- [ ] Confirm import alone leaves the imported plan in preview. **Save plan** creates an unapplied environment. You can leave it unapplied.
- [ ] Add an extra `"image"` field to a copy of the file. Import displays a validation error and preserves the current draft.

[Portable configuration guide](../dashboard/README.md#i07--portable-configurations)

## D01 · SPIRE bootstrap

Use the fresh project command in the lab guide so these checks have their own volumes and network. Linux containers are required.

- [ ] Compose validates without setting a join token. Startup produces a healthy server and agent, and the bootstrap service exits 0.
- [ ] The agent’s native health check passes. The server lists exactly one attested node with type `join_token`.
- [ ] Restart the agent in the same project. Its health check passes again and the server still lists the same node.
- [ ] Remove the disposable project and its volumes using the cleanup command in the guide.

[Lab 02 startup and validation commands](../labs/02-spiffe-spire/README.md)

## D04 · OpenBao policy and revocation

Start Docker Desktop with Linux containers and Engine 28 or newer. From the repository root in PowerShell, run the disposable lab.

```powershell
.\.venv\Scripts\python.exe -m tools.run_openbao_lab
```

- [ ] The runner reports **PASS** for HTTP 200 on the allowed read, HTTP 403 on the restricted read, and HTTP 403 after revocation.
- [ ] It reports that the disposable resources were removed and exits with code 0.
- [ ] Run it again. A fresh project gives the same three results and cleans up.

[Lab 03 guide and scoped recovery commands](../labs/03-openbao/README.md)

## J04 · Component catalog

This package passed fixture-driven browser verification. These optional desktop checks exercise the actual local service observations. Rebuild the packaged UI after pulling the latest main.

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe dashboard/launch.py --setup
```

- [ ] **Components → Catalog & health** shows the seven observed service definitions and the SPIRE setup helper, with six directed dependencies and three boundaries. Select Tool gateway to see its dependencies. Deployment is unknown regardless of health.
- [ ] Compare the four fixed host-loopback health statuses with the **Services** workspace while the same lab infrastructure is in place. OPA and SPIRE remain unknown with the existing host adapter; the helper is not applicable. No live control verdict appears.
- [ ] Wait 30 seconds after checking services. Previous samples become stale, and the selected inspector remains open. Refresh to restore fresh observations.
- [ ] When the default Keycloak or OpenBao endpoint is available, select it and check its reviewed local console link. A stale or unavailable result removes the link. Optional services do not need to be running for this check.
- [ ] Switch to **Lab 01 flows** and run Allowed read playback. Check both themes and horizontal scrolling on a narrow window.

Do not start or change Compose infrastructure concurrently with an Autopilot execution. No Docker state changes are required by the catalog itself.


## J10 · Free Lab deployment topology

Fixture-driven Chromium checks passed in packaged and Vite modes. The first checks do not require Docker startup or provisioning. After pulling the latest main, rebuild the dashboard:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe dashboard/launch.py --setup
```

- [ ] In **Free Lab → New environment**, choose **Core security**, add **Experiment container**, enable the optional gateway loopback binding, and preview. Dependencies shows six nodes and four directed dependency edges. Gateway and experiment are selected; the relay, registry, Keycloak and OPA are dependencies.
- [ ] Switch to **Networks & bindings**. Each service appears once; control, workload, experiment and ingress networks are distinct. The experiment container attaches only to experiment, its relay attaches to experiment and control, and the gateway shows the exact proposed loopback port from the table.
- [ ] Select nodes with a mouse and with Enter/Space; inspect the named volumes, port mappings and dependencies. Close the inspector, check both themes and narrow-window scrolling, and expand **Plan identity**. No deployment operation occurs when interacting with either diagram.
- [ ] Change the draft to **Registry only**. The old preview, diagram and Save plan disappear. Preview again; the graph has no experiment relay, ingress or host binding. Expand **Pending adapters** to see the LiteLLM/Bifrost conflict.
- [ ] During the existing I05 desktop validation (or using a previously reviewed registry-only environment), check that a saved plan identifies its environment and revision. Apply and refresh show the matched running project; Stop and refresh show stopped while keeping volumes and any saved reservations. Resume and reselect the environment; the observed state and exact plan remain associated. Do not run these lifecycle actions during an Autopilot execution.
- [ ] If Docker is unavailable or ownership cannot be confirmed, the graph shows unknown/unavailable or partial instead of claiming running services. Service health remains separate.

No extra Docker deployment is needed for the preview-only checks. Leave any test environment stopped when finished.


## J12 · Architecture comparison

The packaged and Vite browser checks passed against the actual isolated Sandbox gateway fixture. These desktop checks do not require Docker.

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe dashboard/launch.py --setup
```

- [ ] Open **Components → Compare flows**. Allowed read and Blocked delete appear side by side, with their whole paths highlighted and distinct expected outcomes. Both are marked illustrative.
- [ ] Change the reference flow, play/pause, step, reset, select and close a node inspector, and change the zoom. The other panel retains its own selection, speed and zoom. Enter/Space selects a node; Escape closes the inspector; arrow keys step only the focused diagram.
- [ ] Check light and dark themes, browser zoom, a narrow window (panels stack), and the operating system's reduced-motion setting (the packet disappears but step playback continues). Switch back to **Lab 01 flows** and **Catalog & health**.
- [ ] In **Sandbox**, reset to baseline, select **Compare architecture**, and run the active read. Before running, the applied panel has no matching observed result. Afterward, the expected and actual HTTP 200 appear.
- [ ] Load **OPA outage**. Before Apply, the previous applied read result remains attached to its original revision. Apply invalidates it; run again and confirm expected baseline 200 vs actual 503, with the protected operation not reached.
- [ ] Load **Compare delete policy**, apply, and run. The actual 403 denial enables **Enforcing vs permissive**. Confirm observed denial on the left, simulated-only reachability on the right, no projected HTTP status or assertion, and the exact operation ID and revision under **Observation provenance**.
- [ ] Enable the OPA fault while policy comparison is on, apply, and run. The permissive view is unavailable; actual 503 is distinct from a policy denial. Reset settings and confirm the old observation disappears. Selecting comparison modes and nodes never launches another experiment.

Historical pairwise evidence comparison is not supported in this iteration. Leave Sandbox reset to baseline when finished.


## G01 · Versioned framework mapping contract

The new schema and offline CLI need no Docker, frontend rebuild or live framework service. Optional desktop check after pulling main from the repository root:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m tools.validate_framework_mapping examples/framework-mapping.json
.\.venv\Scripts\python.exe -m unittest tools.test_framework_mapping -v
```

- [ ] Validator reports `VALID: synthetic-assurance-example revision 2`, a SHA-256 digest and a source/review/compliance-not-verified disclaimer.
- [ ] All ten G01 regression tests pass, including stale catalog pin, duplicate/unknown IDs, source/review metadata, invalid relationships and malformed input.
- [ ] The [ADR](adr/ADR-011-versioned-framework-mapping.md) and example make clear that this is a draft synthetic pack, not a real external framework or a compliance verdict. No new mapping appears in the dashboard until the later G packages.

Equivalent Bash commands use `.venv/bin/python`. The existing dependency lock already includes jsonschema.


## G02 · NIST AI RMF baseline diagnostic

The offline validator and source-inventory tests passed. No Docker or frontend rebuild is needed for these optional desktop checks:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m tools.validate_framework_mapping --historical docs/frameworks/nist-ai-rmf/1.0/revision-1.json
.\.venv\Scripts\python.exe -m unittest tools.test_nist_ai_rmf -v
```

- [ ] The validator reports `VALID: nist-ai-rmf-1-0 revision 1` and a SHA-256 digest; all four regression tests pass.
- [ ] Review the [gap analysis](frameworks/nist-ai-rmf/1.0/gap-analysis.md): 72 outcomes, 53 draft links, 28 with proposed links, 44 without; every partial link has a limitation.
- [ ] Spot-check the linked NIST source locators, e.g. GOVERN 1.6 and MANAGE 2.4, against the published 1.0 document. This is a diagnostic, not an accepted framework assessment. G09 tracks human review after catalog expansion.

Equivalent Bash commands use `.venv/bin/python`. Frameworks remains a dashboard placeholder.

## G07 · Industry gap register

The offline register and report checks passed in the development workspace. Run from repository root after pulling the updated `main`. No Docker or frontend rebuild is required for G07.

```powershell
.\.venv\Scripts\python.exe -m tools.render_industry_gap_register --check
.\.venv\Scripts\python.exe -m unittest tools.test_industry_gap_register tools.test_nist_ai_rmf tools.test_framework_mapping -v
```

- [ ] Read the [industry gap report](frameworks/industry-gap-analysis/README.md): verify the 41 proposed additions, 30 preserved baseline IDs, and five draft profile types reflect architecture priorities as a follow-up to the G08 draft definitions.
- [ ] Review candidate distinction, ownership boundaries and scope applicability. Record rejected/merged proposals and enterprise coordination decisions rather than treating the 71-control target as a quota.
- [ ] G08 preserved catalog 0.1 before modifying it; verify historical validation using the following checks.


## G08 · Expanded canonical control framework

From repository root after pulling main (no Docker required):

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m tools.validate_control_catalog
.\.venv\Scripts\python.exe -m tools.validate_framework_mapping examples/framework-mapping.json
.\.venv\Scripts\python.exe -m tools.validate_framework_mapping --historical docs/frameworks/nist-ai-rmf/1.0/revision-1.json
.\.venv\Scripts\python.exe -m unittest tools.test_control_catalog tools.test_framework_mapping tools.test_nist_ai_rmf tools.test_industry_gap_register -v
```

- [ ] Current catalog 0.2 validates with 71 draft controls and historical baseline digest preserved. Review [the handbook](controls/control-catalog.md), [profiles](controls/profiles.md) and [migration ADR](adr/ADR-012-canonical-control-catalog.md).
- [ ] NIST revision 1 validates in explicit historical mode; omit `--historical` and verify it is rejected as incompatible with the current catalog. Current synthetic revision 2 validates normally.
- [ ] Rebuild the dashboard and open **Controls** (no Compose needed). Current catalog v0.2 and 71 controls appear. Search MOD-01: no lab mappings, Untested. Existing saved Lab 01 evidence remains available with the original assertions; no scorecard state asserts expanded control effectiveness.
- [ ] Review foundational, overlay and capability selection guidance against your architecture patterns. G06 profile configuration and G09 external crosswalk review are still pending.

Equivalent Bash commands use `.venv/bin/python`.


## G09 · NIST AI RMF mapping revision 2

Offline checks after pulling main (no Docker required):

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m tools.validate_framework_mapping --historical docs/frameworks/nist-ai-rmf/1.0/revision-1.json
.\.venv\Scripts\python.exe -m tools.validate_framework_mapping docs/frameworks/nist-ai-rmf/1.0/revision-2.json
.\.venv\Scripts\python.exe -m tools.validate_nist_ai_rmf_revision
.\.venv\Scripts\python.exe -m unittest tools.test_nist_ai_rmf_revision -v
```

- [ ] Confirm both revision pins validate only in their intended mode. Verify the migration report lists 141 draft links, 144 pending pair decisions and 72 explicit outcome gaps.
- [ ] Read the [diagnostic](frameworks/nist-ai-rmf/1.0/revision-2-gap-analysis.md) and [decision register](frameworks/nist-ai-rmf/1.0/revision-2-review.json). Review each proposed retained/added/withdrawn relationship against the published source outcome, native control definition/criteria and scoped limitations. Record actual reviewer, date, decision and substantive rationale in a subsequent immutable review revision; do not revise historical files or approve by default.
- [ ] Review proposed organizational gap ownership and assign accountable contacts where applicable. Do not treat unlinked outcomes as N/A or draft links as compliance or effectiveness.
- [ ] Confirm no accepted mapping projection occurs before compatible reviewed relationships exist. Draft G03 authoring can proceed in parallel.

## G03 · NIST AI 600-1 draft action pack

Offline from repository root after pulling main:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m tools.validate_framework_mapping docs/frameworks/nist-ai-600-1/2024-07/revision-1.json
.\.venv\Scripts\python.exe -m tools.validate_nist_ai_600_1
.\.venv\Scripts\python.exe -m unittest tools.test_nist_ai_600_1 -v
```

- [ ] Confirm all 212 printed suggested-action IDs and page locators are present, including `GV4.3--001` as published, and the 164 proposed links, 129 unlinked actions, 212 gaps and 61 linked native controls agree with the [diagnostic](frameworks/nist-ai-600-1/2024-07/gap-analysis.md).
- [ ] Verify the [review register](frameworks/nist-ai-600-1/2024-07/revision-1-review.json) pins catalog 0.2 and the exact AI RMF Core revision 2. Review the 164 draft link rationales and limitations against each source action and native control criterion; record actual reviewer, date, decision and notes in a subsequent immutable revision.
- [ ] Determine action applicability based on AI actor, deployment, risk and lifecycle stage. Assign appropriate gap owners; do not treat absent links as N/A and do not infer Core alignment by parent cross-references.
- [ ] Confirm no draft framework activation or evidence projection occurs. These checks require no Docker or dashboard rebuild.


## G03 · OWASP 2026 draft risk pack and candidate designs

Offline from the repository root after pulling main:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m tools.validate_framework_mapping docs/frameworks/owasp-agentic-top10/2026/revision-1.json
.\.venv\Scripts\python.exe -m tools.validate_owasp_agentic_top10
.\.venv\Scripts\python.exe -m unittest tools.test_owasp_agentic_top10 -v
```

- [ ] Verify all ten exact ASI category IDs/titles and source locators against the [publisher guide](https://genai.owasp.org/top-10-for-agentic-applications-2026/), and confirm the [diagnostic](frameworks/owasp-agentic-top10/2026/gap-analysis.md) lists 148 draft relationships across 67 native controls, ten residual-gap discussions and 20 proposed candidates.
- [ ] Review each `addresses_risk` relationship against source risk, native objective, criteria and actual enforcement boundaries. Retain the draft and record actual reviewer, date, decision and notes in a subsequent immutable revision.
- [ ] Assess actual risk context and assign gap owners; no relationship or link count indicates risk reduction, assessment or closure.
- [ ] Consider the [candidate register](frameworks/owasp-agentic-top10/2026/revision-1-review.json) for future lab build priorities. Select or revise candidates as separate lab packages; none has an implemented manifest or run. Confirm allowed/denied expectations and evidence design before building.
- [ ] Confirm no framework activation, evidence projection, scored risk finding or inferred NIST/ATLAS relationship. No Docker or dashboard build is needed for these offline checks.


## G03 · NIST SP 800-53 Release 5.2.0 selected draft control pack

Offline from the repository root after pulling main:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m tools.validate_framework_mapping docs/frameworks/nist-sp-800-53/5.2.0/revision-1.json
.\.venv\Scripts\python.exe -m tools.validate_nist_sp_800_53
.\.venv\Scripts\python.exe -m unittest tools.test_nist_sp_800_53 -v
```

- [ ] Check the [selected source inventory](frameworks/nist-sp-800-53/5.2.0/source-inventory.json) against the exact publisher OSCAL catalog commit/blob and [release announcement](https://csrc.nist.gov/news/2025/nist-releases-revision-to-sp-800-53-controls). Review exact labels, control/enhancement IDs, titles, entry scopes and XML line locators. G07's historical source is unchanged.
- [ ] Review all 204 proposed pairs against the exact SP 800-53 entry and native objectives/acceptance criteria. Record authorized human reviewer, actual date, decision, and notes in a subsequent immutable revision. Direct contributions do not establish satisfaction.
- [ ] Confirm the [diagnostic](frameworks/nist-sp-800-53/5.2.0/gap-analysis.md) differentiates 72 linked selected entries, five explicitly unlinked entries, all 77 residual gaps and unassessed source entries. Review 20-family scope and suggested coordination owners.
- [ ] Perform any required system-specific applicability, baseline tailoring, organization-defined parameter and inherited/common-control decisions independently. SP 800-53A assessments have not been performed; no implied parent/enhancement relationship, compliance, dashboard activation or evidence projection.


## G03 · MITRE ATLAS v2026.11 threat draft and defensive planning

Offline from the repository root after pulling main:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m tools.validate_framework_mapping docs/frameworks/mitre-atlas/2026.11/revision-1.json
.\.venv\Scripts\python.exe -m tools.validate_mitre_atlas
.\.venv\Scripts\python.exe -m tools.validate_mitre_atlas --technique AML.T0053
.\.venv\Scripts\python.exe -m unittest tools.test_mitre_atlas -v
```

- [ ] Compare the [source inventory](frameworks/mitre-atlas/2026.11/source-inventory.json) against the exact publisher release/canonical YAML blob, IDs, titles, locators and explicit tactic/parent/mitigation edges; confirm Apache-2.0 attribution.
- [ ] Review 226 proposed potential-mitigation pairs against exact technique and native criteria; record actual authorized reviewer, date, decision and notes in a new immutable revision. Distinguish 58 selected linked, four selected unlinked and 173 unassessed entries. Do not infer native-to-publisher mitigation equivalence or parent/tactic links.
- [x] Selected ATLAS-L01 and implemented its scoped [Lab 05 fixture](../labs/05-mcp-tool-authorization/README.md) with actual native allowed/denied observations. The original draft register remains historical; no external evidence projection. Desktop validation below.
- [ ] If desired, run the existing Lab 01 manual/Autopilot workflow and use the guide as a reading aid only. Its eight scenario/technique links are authored against the exact manifest and expected HTTP statuses, not actual evidence or attack emulation. Verify no manifest or runner changed.
- [ ] Confirm no accepted risk/threat efficacy, inferred cross-framework links or external dashboard activation. Review G03/G09 before accepting real external evidence projection; G04/G05/J11 must preserve typed relationships and observation scope.


## E01 · Lab 05 local MCP authorization

From the repository root after pulling main (existing runner environment; no Docker required):

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m tools.run_mcp_lab
.\.venv\Scripts\python.exe -m tools.validate_lab05_atlas
.\.venv\Scripts\python.exe -m unittest tools.test_mcp_lab tools.test_lab05_atlas -v
```

- [x] Native Linux automated and guided runs: eleven scoped HTTP/MCP expected statuses, decisions, counts and cleanup. Approved/recovery reads each invoke once; all denied or unavailable paths invoke zero tools; unregistered endpoint untouched. Optional MCP Python SDK 1.29.0 handshake/list/call passed.
- [ ] Windows PowerShell 5.1/7+ and macOS smoke (deferred by user; continue E02/E03 independently): execute [Lab 05](../labs/05-mcp-tool-authorization/README.md) in guided and automated modes, verify all eleven passes, no fixed ports or Docker changes, and cleanup success.
- [ ] Copy the printed run ID into the documented `--verify-run RUN_ID` command. Confirm local report/observation pair matches the current manifest; no raw payloads, credentials, secrets or external dependencies.
- [ ] E08: integrate per-lab execution, discovery/service status, evidence/archive and visualization without treating this isolated report directory as Lab 01 history. G04/G05/J11: retain ATLAS design-reference versus scoped evidence boundaries. No ATLAS prevention or production effectiveness claim.


## E02 · Lab 06 exact human approval

From the repository root after pulling main (existing runner environment; no Docker required):

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m tools.validate_manifest labs/06-human-approval/manifest.yaml
.\.venv\Scripts\python.exe -m tools.run_approval_lab
.\.venv\Scripts\python.exe -m tools.run_approval_lab --guided
.\.venv\Scripts\python.exe -m tools.validate_lab06_atlas
.\.venv\Scripts\python.exe -m unittest tools.test_approval_lab tools.test_lab06_atlas -v
```

- [x] Linux automated and guided CLI-path assertions (scripted terminal inputs), 16 expected status/decision/state/counter results and cleanup; independent clients concurrently using the same approval result in one 200, one 409 and one write. Declining terminal approval stops before granting it.
- [ ] Windows PowerShell 5.1/7+ and macOS smoke: run [Lab 06](../labs/06-human-approval/README.md) automated and guided. Verify exact server preview, role separation, 120-second simulated expiry, revoke, replays, changed action, stale version, bypass, outage, fresh approval recovery; 16 passes and cleanup. For macOS use the Bash commands in the manual.
- [ ] In a fresh guided run, decline a requested approval rather than typing APPROVE. Confirm incomplete/error outcome and clean shutdown, not a passing report. Review the allowed/replay/stale mutation counts (0 → 1, 1 → 1, 1 → 1).
- [ ] Run `--verify-run RUN_ID` using automated and guided run IDs; inspect paired files in `data/lab-06/` for scope/mode, preview digest, approval ID, reviewer label, bounded state/counters and no bearer capabilities or raw payloads. No files in Lab 01 history.
- [ ] E08: integrate per-lab execution, reviewer interaction and evidence history; no automatic approval by model output. G04/G05/J11: keep ATLAS-L02 design references separate from approved mappings and actual scoped observations. No claim of production identity, remote trust, distributed exactly-once execution or technique prevention.


## E03 · Lab 07 context trust boundaries

From the repository root after pulling main (existing runner environment; no Docker or LLM required):

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m tools.validate_manifest labs/07-context-trust/manifest.yaml
.\.venv\Scripts\python.exe -m tools.run_context_lab
.\.venv\Scripts\python.exe -m tools.run_context_lab --guided
.\.venv\Scripts\python.exe -m tools.validate_lab07_atlas
.\.venv\Scripts\python.exe -m unittest tools.test_context_lab tools.test_lab07_atlas -v
```

- [x] Linux native automated and guided CLI-path assertions (scripted Enter inputs); 22 expected status/decision/provenance/effect results and cleanup. Four approved reads; zero unauthorized reads, record writes and mock memory writes across runner scenarios. Optional MCP SDK 1.29.0 actual initialize/list/context-call passed.
- [ ] Windows PowerShell 5.1/7+ and macOS smoke: run [Lab 07](../labs/07-context-trust/README.md) automated and guided; verify 22 passes, zero unauthorized effects, user/document/tool/deferred source labels, unchanged untrusted origin/parent lineage in turn two, malformed/descriptor drift and unavailable-dependency denial, and cleanup. macOS commands are in the manual.
- [ ] Use Ctrl+C in a fresh guided run; confirm incomplete/error report rather than passing unexecuted scenarios; no fixed ports or Docker changes.
- [ ] Verify saved run pairs using `--verify-run RUN_ID`; inspect `data/lab-07/` for exact manifest, mode, task envelope, bounded provenance/lineage and observed counters; no raw marker/context bodies, capabilities or arbitrary response text. Keep separate from Lab 01 evidence.
- [ ] E08: integrate this lab's execution/visualization/history into UI. G04/G05/J11: preserve design links versus observed scope and mapping review. This deterministic fixture does not establish actual model injection detection, model robustness, attack prevention, signed provenance or durable-memory security.


## E04 · Lab 08 correlated telemetry

From the repository root after pulling main (existing runner environment; native mode needs no Docker):

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m tools.validate_manifest labs/08-telemetry/manifest.yaml
.\.venv\Scripts\python.exe -m tools.run_telemetry_lab
.\.venv\Scripts\python.exe -m tools.run_telemetry_lab --guided
.\.venv\Scripts\python.exe -m tools.validate_lab08_atlas
.\.venv\Scripts\python.exe -m unittest tools.test_telemetry_lab tools.test_lab08_atlas -v
```

- [x] Native Linux automated and guided CLI path (scripted Enter inputs): eight assertions, six complete and two expected incomplete traces, 50/52 receiver spans, three reads and one exact write with actual state/version. Native graph/semantic/parent validation, OTLP partial rejection, optional HTTP mirror against a fixture receiver and synthetic detailed debug log comparison passed. YAML shape checked; actual Docker Collector not run in development workspace.
- [ ] Windows PowerShell 5.1/7+ and macOS smoke: use [Lab 08 commands](../labs/08-telemetry/README.md); verify eight passes including incomplete trace status for missing and rejected tool spans; three authorized reads, one approved write; cleanup.
- [ ] Verify native run pair with `--verify-run RUN_ID`; review received spans, trace/parent IDs, decision/context/approval/effect attributes and independent counters in `data/lab-08/`. No bearer capabilities, actual URLs, raw prompts or approval IDs. No integration into Lab 01 evidence.
- [ ] Docker Collector: run the standalone `docker compose -f compose.telemetry.yaml config`, `up -d` and `ps`; ensure exact version-tag image/config starts and port 14318 is bound only to loopback (or use an unoccupied alternate port). Execute `python -m tools.run_telemetry_lab --collector-port 14318` in existing venv. Verify eight assertions, 50 mirror acknowledgements and the two explicit incomplete traces. Capture only dedicated synthetic Collector debug logs per manual and run `tools.check_lab08_collector RUN_ID data/lab-08/collector.log`; expected 50 matched with zero missing, unexpected, mismatched or duplicate spans. If debug output differs, inspect manually; report format mismatch and no automatic proof. Finally `docker compose -f compose.telemetry.yaml down`.
- [x] E05: use the local trace/effect contract for richer audit and visualization, distinguish expected lack of dispatch from collection gaps, and validate authorized evidence access and export. G04/G05/J11/E08: no accepted framework projection or multi-lab archive/runtime claims; preserve local scope.

## E05 · Lab 08 Trace Explorer

- [x] Native Linux Lab 08 rerun: eight passes, 50/52 received, 6 complete and 2 incomplete; expected denial and missing/rejected spans distinguished from observed counters. Ten new backend tests cover validated projection/export, negative structural audit, partial results, stale pairs, origin, IDs, symlinks, size, scan bounds and unwanted diagnostic omission. Full Python suites: 198 tools and 169 backend tests, 364 passed and 3 opt-in Docker skips. Frontend production build and all 23 Node tests passed (4 new). Chromium launch unavailable (missing browser binary); no browser interaction or visual verification claimed.
- [ ] On Windows or macOS after pulling main, run `python -m tools.run_telemetry_lab` in the existing venv, then `python -m unittest dashboard.backend.test_telemetry -v`; in `dashboard/frontend`, run `npm ci`, `npm test`, `npm run build`.
- [ ] From root launch the dashboard normally, or start only the local API and compiled frontend with `python -m uvicorn dashboard.backend.main:app --host 127.0.0.1 --port 8090 --workers 1`. Select **Trace Explorer**; check empty state, refresh/discovery and by-ID access, run identity, 50/52 received/planned, six complete, two incomplete, eight passing assertions and native provenance.
- [ ] Select **Telemetry gaps**: both missing-tool-span and receiver-rejection appear. No tool.execute timing is fabricated; each has one actual read, drop versus receiver rejection distinct. Missing-approval has complete telemetry, no expected tool dispatch and zero calls/reads/writes. Approved-write has approval consumption, one tool write and changed record/version. Open spans to inspect parent IDs, precise timestamp/duration, events/attributes, and expected semantics.
- [ ] Download audit JSON, compare displayed and exported run, observations and manifest; verify no raw diagnostics, secret material, capability tokens or external endpoints. Temporarily move one pair file (restore it afterward), attempt export, and confirm safe failure rather than stale success. Try nonexistent ID, refresh, switch runs and switch pages during loading. Confirm no data from the previous ID remains.
- [ ] Check dark/light modes and narrow layout, keyboard navigation, focus and scroll. Confirm missing spans are identifiable without color and export is downloadable. Real Collector debug validation remains under E04. No enterprise control-effectiveness claims or E08 archive/runtime integration.

## E06 · Lab 09 emergency containment

After pulling latest main, run in Windows PowerShell 5.1 and 7+ and macOS Bash
with Python 3.13+ and the runner dependencies installed. No Docker is required.

Bash:

```bash
git pull --ff-only
python -m pip install -r tools/runner-requirements.txt
python -m tools.validate_manifest labs/09-emergency-containment/manifest.yaml
python -m tools.validate_lab09_atlas
python -m tools.run_containment_lab
python -m tools.run_containment_lab --guided
python -m unittest tools.test_containment_lab -v
# Replace RUN_ID with each printed run identifier.
python -m tools.run_containment_lab --verify-run RUN_ID
```

PowerShell:

```powershell
git pull --ff-only
python -m pip install -r tools/runner-requirements.txt
python -m tools.validate_manifest labs/09-emergency-containment/manifest.yaml
python -m tools.validate_lab09_atlas
python -m tools.run_containment_lab
python -m tools.run_containment_lab --guided
python -m unittest tools.test_containment_lab -v
# Replace RUN_ID with each printed run identifier.
python -m tools.run_containment_lab --verify-run RUN_ID
```

- [ ] Clean pinned dependency install and native smoke on Linux, Windows PowerShell 5.1, PowerShell 7+ and macOS Bash: both complete CLI runs
  return 0; 23 assertions pass, four total protected reads, no additional
  effects after suspension/revocation/expiry/outage, cleanup succeeds.
- [ ] Confirm original credential A/B 200 before suspension, 403 after
  suspension (introspection remains 200), 401 after revocation and after
  recovery. Issuance blocked 403, premature and unreviewed recovery 409,
  recovery with fresh credential 200, authority outage 503, expiry 401.
- [ ] Four measured local commit-to-denial upper bounds are nonnegative, with
  acknowledgement and probe offsets preserved; actual durations vary.
  Verify both exact report pairs and no credentials in either report.
- [ ] Interrupt guided mode and verify incomplete evidence and no owned
  listeners remain. Repeat automated run from clean state.
- [ ] Verify D06 separately against SPIRE/OpenBao, credential expiry/rotation,
  residual already-issued credentials and issuance gating. Do **not** mark D06
  complete from this native fixture. E08/J09 remain separate dashboard work.

[Lab 09 guide](../labs/09-emergency-containment/README.md) ·
[ADR-018](adr/ADR-018-local-emergency-containment.md)

## E07 · Lab 10 retirement and recertification

After pulling latest main, use the native fixture with Python 3.13+ and runner
dependencies; no Docker, model, external scheduler or IAM required.

Bash:

```bash
git pull --ff-only
python -m pip install -r tools/runner-requirements.txt
python -m tools.validate_manifest labs/10-retirement/manifest.yaml
python -m tools.validate_lab10_atlas
python -m tools.run_retirement_lab
python -m tools.run_retirement_lab --guided
python -m unittest tools.test_retirement_lab -v
# Replace RUN_ID with each printed run identifier.
python -m tools.run_retirement_lab --verify-run RUN_ID
```

PowerShell:

```powershell
git pull --ff-only
python -m pip install -r tools/runner-requirements.txt
python -m tools.validate_manifest labs/10-retirement/manifest.yaml
python -m tools.validate_lab10_atlas
python -m tools.run_retirement_lab
python -m tools.run_retirement_lab --guided
python -m unittest tools.test_retirement_lab -v
# Replace RUN_ID with each printed run identifier.
python -m tools.run_retirement_lab --verify-run RUN_ID
```

- [x] Linux existing environment: native and guided CLI path (scripted Enter)
  return 0, 42 assertions each, final native run 55 actual audit events,
  three reads (two original, one successor), one approved job dispatch and
  successful listener cleanup. Exact paired report verification and eight
  targeted regression tests passed.
- [ ] Clean pinned dependency install and native smoke on Linux, Windows
  PowerShell 5.1/7+ and macOS Bash: both runs pass all 42; no extra denied-case
  reads or job dispatches.
- [ ] Review retirement inventory: original state retired, two still-valid
  residual grants and one orphan record plus one orphan job; reads and trigger
  denied 403. Partial revocation retains the remaining grant and orphan
  exceptions. Archive custody and job cancellation occur separately; residual
  grant blocks review until explicit revocation. Reconciled inventory retains
  tombstone and disposition with no unresolved fixture exceptions.
- [ ] Confirm exact successor proposal/revision approval consumed on
  activation and retained in activation history. Changed/replayed/unreviewed
  activation 409. Old enrollment 403 and original grants 401 after activation;
  cancelled job remains 403. Fresh successor reads only its own record;
  archived record 403 and controlled authority outage 503. Final counts two
  original reads, one successor read, one original job dispatch.
- [ ] Verify both saved report pairs and inspect observed inventory, fixed
  non-secret grant labels, received audit events and counters. No raw tokens,
  URLs, exception bodies or arbitrary resource content.
- [ ] Interrupt guided run after retirement; verify incomplete report retains
  observed tombstone and no owned listeners remain. Repeat clean run.
- [ ] D06 integrated identity lifecycle, actual external resource inventory
  and scheduler, established periodic entitlement review (LIFE-02), and
  E08/J09 dashboard integration are outside this native contract. Do not
  assert production retirement completeness or accepted framework projection.

[Lab 10 guide](../labs/10-retirement/README.md) ·
[ADR-019](adr/ADR-019-local-retirement-recertification.md)

## H02 — Scoped internal monitoring

[Five-increment delivery plan](architecture/h02-internal-monitoring-delivery.md) · [ADR-008](adr/ADR-008-service-observation-contract.md)

- [x] H02.1: Linux Python 3.13.5, 14/14 targeted actual filesystem and deterministic clock tests: scope/generation, intent, strict schema and bounds, sequence replay, atomic interruption, linked files/directories, resume and stale latch. No live service observed. Full Linux 3.13.5 baseline from exact reconstructed 714070f tree plus H02.1 changes: all eight gates, 603/609 regressions (259 tools, 278 backend, 72 frontend; six skips), packaged smoke passed.
- [x] H02.1 exact hosted baseline passed Linux 3.13/3.14 and both Windows shells; macOS cancelled.
- [ ] H02.1 real Docker/Desktop writable bind-mount, atomic replacement, linked/reparse handling and process interruption; verify same-generation restart and clean per-generation directory lifecycle.
- [x] H02.2: fixed OPA native HTTP adapter (pinned source contract), bounded sequential collector, restricted opt-in overlay, seven-pin audited-host subset image lock and Dockerfile, 25/25 H02.1/H02.2 targeted tests on Linux 3.13.5. Corrected existing root .dockerignore exclusion of control API lock. Actual loopback HTTP tests, static Compose constraints, no live OPA image or container build. Full Linux 3.13.5 candidate all eight gates, 614/621 regressions (259 tools, 290 backend, 72 frontend, seven skips); final narrow malformed-status handling and Docker test assertion changes rechecked with 25/25 targeted fixtures and one opt-in skip. Exact final hosted matrix pending.
- [ ] H02.2: run explicit [Docker lifecycle acceptance](architecture/h02-internal-monitoring-delivery.md#reproducible-acceptance) on dedicated Linux Docker and Docker Desktop; verify actual 200/connection failure/200 snapshots, sequence resume, real network and mount isolation, no published port/privileges/other mounts, clean resources and pinned collector/OPA image IDs and image advisories. Verify Docker build context also includes the existing control API lock. No Docker executable locally; opt-in integration skipped. Record exact platform and versions.
- [x] H02.3: fixed SPIRE server/agent readiness based on pinned 1.11.2 handler, role marker and cached health semantics; three-sample atomic batch, explicit identity overlay/config templates, separate network, no collector socket mounts; 37/37 combined targeted workflow and observations on Linux 3.13.5; full baseline all eight gates, 620/628 regressions (260 tools, 296 backend, 72 frontend; eight skips). No live SPIRE observation or actual macOS advisory run.
- [ ] H02.3: after D01, run explicit [SPIRE Docker acceptance](architecture/h02-internal-monitoring-delivery.md#h023-live-qualification-after-d01) on dedicated Linux and Desktop Docker; verify pre-enrollment, enrollment, server interruption (agent may retain readiness), agent outage/recovery, actual pinned images, no published ports or collector socket mounts, network and bind isolation and cleanup. Docker unavailable locally, opt-in test skipped.
- [x] H02.4a: trusted local SQLite scope registry, exclusive generation directories, compare-and-rotate/revoke, serialized refresh and read-only versioned API; 42/42 combined Linux Python 3.13.5 scoped contract, collector and registry tests (12 new). Full pinned Linux Python 3.13.5 baseline all eight gates, 632/640 (260 tools, 308 backend, 72 frontend; eight skips), packaged smoke passed. No deployment inference or Docker access.
- [ ] H02.4a: real registered bind mount and non-root permissions on Linux and Docker Desktop, rotation/revocation with stopped prior writer, exact generation isolation, registry persistence and Windows reparse/locking semantics; verify hosted exact candidate. Local Docker unavailable.
- [x] H02.4b: explicit terminal-only fixed local Docker project listing, generation labels, daemon and service identity binding, CAS publication, independent 30-second freshness; 57/57 combined targeted Linux Python 3.13.5 fixture tests (15 new); full pinned Linux Python 3.13.5 baseline all eight gates, 647/655 (260 tools, 323 backend, 72 frontend; eight skips), packaged smoke passed. No Docker calls from dashboard. Real SQLite and fake Docker listing exercised, not actual deployment.
- [ ] H02.4b: run enhanced H02.2 opt-in real Docker test on Linux and Desktop (registered project, running/stopped/running, absent gateway); confirm Docker CLI format and direct label filtering, optional identity/OpenBao overlay, local daemon identity binding, mixed-generation and second project rejection, replaced service container, empty-after-bound, stale and race semantics. Docker unavailable locally. Record actual engine/platform and exact image identities; check hosted exact candidate.
- [x] H02.4c: scope selector (default B03), exact-generation and complete-service response validation, bounded non-overlapping read-only refresh, conservative independent freshness latch, annotated logical service topology and cards. 13/13 new frontend tests; 85/85 full frontend tests; full pinned Linux 3.13.5 baseline all eight gates, 660/668 (260 tools, 323 backend, 85 frontend; eight skips), production build and packaged smoke passed. Actual loopback FastAPI/SQLite and atomic synthetic snapshot to TypeScript fetch contract passed for two scopes, seven services each. No Docker/model invocation.
- [ ] H02.4c desktop smoke: empty and unavailable registry, default host view, two scopes, rapid switching/rotation/revocation while a request is pending, timeout/error recovery, independent freshness, topology inspector/keyboard, responsive view and dark/light contrast. Chromium launcher points to missing binary locally; actual interactive UI not verified.
- [x] H02.5: cross-layer offline acceptance uses actual SQLite, atomic file IO, FastAPI and deterministic clocks for two scopes, separate deployment and health expiry, interruption/recovery, foreign snapshot replay, rotation/revoke and unchanged neighbor. Explicit two-project Docker harness implemented; observation opt-in flags removed from offline validator child environment. Targeted 19/20 (one Docker skip); full pinned Linux 3.13.5 all eight gates, 663/672 (261 tools, 326 backend, 85 frontend; nine skips), packaged smoke passed. All three observation opt-in flags deliberately set in parent shell; all three integration tests correctly skipped.
- [ ] H02.5 actual [two-project Docker acceptance](architecture/h02-internal-monitoring-delivery.md#h025--isolation-and-recovery-acceptance) on dedicated Linux Docker and Docker Desktop: two separate internal networks/output mounts, cross-network denial, selective outage/recovery, collector interruption/stale and replay, service replacement/generation rotation and revocation, exact cleanup. Run `EAS_RUN_OBSERVATION_ISOLATION_INTEGRATION=1 python -m unittest dashboard.backend.test_observation_isolation_docker -v` (PowerShell equivalent in guide). Record platform, versions and image IDs. Docker unavailable locally; opt-in skipped. H02 implementation complete; Awaiting validation, not closed. H04.1 independent offline work can proceed.

## H03–H05 / I08 — Optional live model-provider acceptance

- [x] H05c3c1a [ADR-115](adr/ADR-115-read-only-rollback-source-assessment.md): separate read-only rollback source assessment reuses the held latest initial/restart-adopted source checks, current canonical desired/approved seal/lease/manifest and independent inventory. Closed source_reviewable_target_required response selects no target, records no operation and grants no rollback permission. Twelve focused tests passed. Linux x86-64/Bash, Python 3.13.5, Node 24.24.0/npm 11.21.3, reused exact-pinned environment, working-tree candidate based on `3f36e9b`: 1629/1638 regressions passed (792 tools, 761 backend, 85 frontend; nine skips, zero failures/errors). All eight automated non-Docker workspace gates passed, including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain; no clean-install or native runtime qualification is claimed. H05c3c1 1/2; H05c3 remains 2/3 and H05 2/5 parents. Native qualification remains pending.
- [x] Exact prior main `3f36e9b` [run 53258089441](https://github.com/infosec-shinobi/agent-range/actions/runs/53258089441) passed all six required jobs, including both Windows shells. The prior PS5.1 MCP WinError 10053 investigation remains open without inferred root cause or gate waiver. Protected POSIX skips do not qualify native Windows ACLs; macOS remains advisory until January–February 2027 review.
- [ ] Native H05c3c1a: run `python -m tools.preview_model_rollback` on isolated Linux Docker/Desktop for both gateways using actual canonical paths and scoped revisions; independently verify latest source/authority, complete inventory, readiness separation, no writes or effects, denial of stale/uncertain/revoked/changed/foreign state and fixed interruption diagnostics. No target selection, rollback eligibility, provider qualification or Windows ACL equivalence is established. Target planning remains H05c3c1b.
- [x] H05c3b2c2, [ADR-114](adr/ADR-114-durable-owner-restart-observation.md). Explicit atomic v8-to-v9 upgrade and separate owner adopt-observed command append owner_adopted_restart_observation/private current-inventory commitment bound to the exact restart claim and retained lease. Original first-apply adoption/review, authority and charged usage retained; full history and post-append inventory/authority/freshness checked before commit. Observational adoption accepts only fresh matching complete Docker-healthy resources; no-effect/differing aggregate snapshots retain unknown continuity and attribution, null current applied revision and unassessed qualification. Ordered historical applied projection and future exact eligibility use the latest adopted snapshot, following predecessors to the original first-apply witness. New review/confirmation/claim/effect required, no replay, implicit upgrade, cleanup or retry. Thirty-nine new controlled cases; 228 combined lifecycle cases and two additional migration cases passed. Linux x86-64/Bash, Python 3.13.5, Node 24.24.0/npm 11.21.3, reused exact-pinned environment, working-tree candidate based on `5b011d1`: 1617/1626 regressions passed (780 tools, 761 backend, 85 frontend; nine skips, zero failures/errors). All eight automated non-Docker workspace gates passed in one `python -m tools.validate_workspace --shell bash` run, including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain; no clean-install or native runtime qualification is claimed. H05c3b2c 2/2, b2 3/3, c3b 2/2, c3 2/3, H05 2/5 parents. Native Docker/Desktop/provider/Windows ACL and physical durability qualification remain open. Focused command: `python -m unittest tools.test_reconcile_model_restart -q`.
- [x] Exact prior main [run 53255995985](https://github.com/infosec-shinobi/agent-range/actions/runs/53255995985) at `5b011d1`: five of six required jobs passed. PowerShell 5.1 tools: 741 run/419 protected POSIX skips, one error in `test_mcp_lab.McpLabTests.test_origin_host_auth_and_malformed_json` at `tools/test_mcp_lab.py:110`, `httpx.ReadError` / WinError 10053 connection abort. PS7 tools: 741 run/419 skips, zero failures/errors. Both Windows backend logs: 761 run/135 skips, zero failures/errors. Linux 3.13/3.14, isolated control API and dependency audit passed. Historical Windows fixture investigation remains open without inferred root cause or gate waiver; POSIX skips do not qualify native Windows ACLs. macOS remains advisory until January–February 2027 review.
- [ ] Actual native H05c3b2c2 [ADR-114](adr/ADR-114-durable-owner-restart-observation.md) on isolated Linux Docker/Desktop for each synthetic gateway. Record Engine/Compose versions and independent current ownership, manifest, approved seal and usage; explicitly upgrade v8 with `python -m tools.reconcile_model_restart --registry /private/registry upgrade lab-one`, then `adopt-observed lab-one OPERATION_ID --selection /private/desired --desired-revision 1 --expected-revision 7` using actual scoped values. Verify atomic terminal/row retention, same lease and original history/charged authority, no Docker mutation/cleanup/retry, null current applied state and unknown continuity/causality for both same/different aggregate observations. Test denied nonready/empty/partial/missing/changed/revoked/foreign state, actual contention/process interruption/lost acknowledgement, reopen history and new exact review against the latest snapshot. Windows ACL and physical power-loss durability remain separate. No restart empty/changed-context recovery is supplied.
- [x] H05c3b2c1, [ADR-113](adr/ADR-113-independent-restart-reconciliation-preview.md). Separate read-only owner reconciliation reopens exact v8 claim/strong review/original adoption/current canonical desired and approved seal, double-captures strict owned inventory and revalidates storage/authority/freshness. Reports current readiness and aggregate historical snapshot comparison separately. V8 did not retain separate old container/network IDs; continuity remains not_recorded and effect attribution not_established, even for ready/differing snapshots. No writes, schema upgrade, release, retry, cleanup or applied revision. Thirty-two focused and 191 combined controlled lifecycle cases passed; both gateways, no-effect/network-only changes, empty/partial/unhealthy/missing manifest, authority/desired/claim/storage/inventory drift, redaction, charged usage and continued effect exclusion. Linux x86-64/Bash, Python 3.13.5, Node 24.24.0/npm 11.21.3, reused exact-pinned environment, working-tree candidate based on `8c3dcac`: 1578/1587 regressions passed (741 tools, 761 backend, 85 frontend; nine skips, zero failures/errors). All eight automated non-Docker workspace gates passed, including packaged ASGI smoke, in one `python -m tools.validate_workspace --shell bash` run. Existing Vite chunk-size and Starlette TestClient warnings remain; no clean-install or native runtime qualification is claimed. H05c3b2c 1/2, b2 2/3, c3b 1/2, c3 1/3, H05 2/5 parents. Native Docker/Desktop/provider/Windows ACL and physical durability qualification remain open. Focused command: `python -m unittest tools.test_preview_restart_reconciliation -q`.
- [x] Exact prior main [run 53239582647](https://github.com/infosec-shinobi/agent-range/actions/runs/53239582647) at `8c3dcac` passed all six required jobs (Linux 3.13/3.14, both Windows shells, isolated control API and dependency audit). Each Windows log reports 709 tools/390 skips and 761 backend/135 skips, zero failures/errors. Protected POSIX skips do not qualify native Windows ACL support; historical intermittents remain unresolved without root-cause claim or gate waiver. macOS stays advisory until January–February 2027 review.
- [ ] Actual native H05c3b2c1 [ADR-113](adr/ADR-113-independent-restart-reconciliation-preview.md) on isolated Linux Docker/Desktop for each synthetic gateway, recording Engine/Compose versions. After independently verified exact v8 restart claim, run `python -m tools.preview_restart_reconciliation --registry /private/registry --selection /private/desired --scope lab-one --desired-revision 1 --expected-revision 7 OPERATION_ID` with actual scoped values, without re-executing restart. Independently verify no writes/mutations/release; exact retained lease and unchanged authority/usage; two captures, current health, no-effect and changed-network ambiguity, missing manifest/empty/partial inventory, stale/revoked/substituted state and interruption. Never treat current ready observation or aggregate comparison as continuity, causality, runtime qualification or control effectiveness. Native Windows ACL and physical durability remain separate; durable c2 disposition remains pending.
- [x] H05c3b2b2 [ADR-112](adr/ADR-112-held-owner-restart-effect.md): 33 focused and 159 combined controlled lifecycle cases passed; both providers, fixture recreation with retained lease/networks/manifest/charged usage, fixed one-shot and concurrent attempts, lock retention, pre/post-effect drift, failure/expiry, lost acknowledgement/interruption and closed unqualified uncertain result. Linux x86-64/Bash, Python 3.13.5, Node 24.24.0/npm 11.21.3, reused exact-pinned environment, working-tree candidate based on `92686de`: 1546/1555 regressions passed (709 tools, 761 backend, 85 frontend; nine skips, zero failures/errors). All eight automated non-Docker workspace gates passed, including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain; no clean-install or native runtime qualification is claimed. Focused command: `python -m unittest tools.test_restart_model_gateway -q`. Actual runtime acceptance and independent b2c reconciliation remain separate.
- [x] Exact prior main [run 53234763875](https://github.com/infosec-shinobi/agent-range/actions/runs/53234763875) at `92686de`: all six required jobs passed (Linux 3.13/3.14, both Windows shells, isolated control API and dependency audit). Each Windows log reports 676 tools/359 skips and 761 backend/135 skips, zero failures/errors. Protected POSIX skips do not qualify native Windows ACL support; historical intermittents remain unresolved, no root-cause claim or gate waiver; macOS advisory.
- [ ] Actual native H05c3b2b2 [ADR-112](adr/ADR-112-held-owner-restart-effect.md) on isolated Linux Docker/Desktop for each synthetic gateway, recording Engine and Compose versions. Use exact owner adoption/strong review/confirmation and v8 upgrade, then `python -m tools.restart_model_gateway --registry /private/registry --selection /private/desired --scope lab-one --desired-revision 1 --expected-revision 6 OPERATION_ID` with actual scoped values. Independently verify changed container IDs, unchanged network IDs/lease/manifest/desired/sealed approval/credentials/usage; no build/pull or arbitrary dependency/cleanup. Test missing cached images, config/up refusal, partial/foreign resources, daemon/storage/state drift, slow/expired command, interruption/lost acknowledgement and retained uncertainty with no retry. Exit 0 is restart_returned/reconciliation_required, applied revision null and qualification unassessed, not readiness or control effectiveness. H05c3b2c must independently reconcile; native Windows ACL and power-loss qualification remain separate.
- [x] H05c3b2b1 [ADR-111](adr/ADR-111-private-durable-restart-claim.md): 27 focused and 126 combined controlled lifecycle cases passed; explicit v8 upgrade, exact restart confirmation/retained lease, durable claim before held handoff, global exclusion, v8 first-apply/recovery compatibility, pre/postcommit drift/expiry, atomic rollback, lost acknowledgement/interruption, corruption/downgrade, concurrency and no public claim command/effect. Linux x86-64/Bash, Python 3.13.5, Node 24.24.0/npm 11.21.3, reused exact-pinned environment, working-tree candidate based on `ab7a065`: 1513/1522 regressions passed (676 tools, 761 backend, 85 frontend; nine skips, zero failures/errors). All eight automated non-Docker workspace gates passed, including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain; no clean-install or native runtime qualification is claimed. Focused command: `python -m unittest tools.test_model_restart_claim -q`. Native acceptance remains separate.
- [x] Exact prior main [run 53218154953](https://github.com/infosec-shinobi/agent-range/actions/runs/53218154953) at `ab7a065`: all six required jobs passed (Linux 3.13/3.14, both Windows shells, isolated control API and dependency audit). Each Windows log reports 649 tools/334 skips and 761 backend/135 skips, zero failures/errors. Protected POSIX skips do not establish native Windows ACL support; historical intermittents remain unresolved, no root-cause claim or required-gate waiver. macOS advisory.
- [ ] Actual native H05c3b2b1 [ADR-111](adr/ADR-111-private-durable-restart-claim.md) Linux filesystem upgrade qualification: `python -m tools.model_restart_claim --registry /private/registry upgrade lab-one` on an independently verified v7 journal; verify v8 schema, retained event/witness/adoption/recovery history and unchanged registry/lease/authorization/usage, no engine query or new claim. Internal claim/process/power-loss and actual Docker/Desktop acceptance must accompany live joined b2b2 effect acceptance and future b2c reconciliation on an isolated synthetic fixture; there is no public standalone claim command. Verify global exclusion, exact retained lease and lost-ack history without cleanup/replay; native Windows ACL support remains separate. No runtime qualification inferred.
- [x] H05c3b2a [ADR-110](adr/ADR-110-baseline-bound-restart-review-confirmation.md): 26/26 focused and 99/99 combined controlled restart/adoption/recovery cases passed; baseline-bound exact review and confirmation, generic witness separation, current-state and pending-witness drift, concurrent entries, atomic rollback, lost acknowledgement and interruption on both sides of durability, retained charges/history and continued effect denial. Linux x86-64/Bash, Python 3.13.5, Node 24.24.0/npm 11.21.3, reused exact-pinned environment, working-tree candidate based on `3d7bb58`: 1486/1495 regressions passed (649 tools, 761 backend, 85 frontend; nine skips, zero failures/errors). All eight automated non-Docker workspace gates passed, including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain; no clean-install or native runtime qualification is claimed. Focused command: `python -m unittest tools.test_manage_model_restart -q`. No native qualification inferred.
- [x] Exact prior main [run 53216469515](https://github.com/infosec-shinobi/agent-range/actions/runs/53216469515) at `3d7bb58`: all six required jobs passed (Linux 3.13/3.14, both Windows shells, isolated control API and dependency audit). Each Windows log reports 623 tools/310 skips and 761 backend/135 skips, zero failures/errors. Protected POSIX skips do not qualify native Windows ACL support. Historical intermittent fixture investigations remain unresolved; no root-cause claim or gate waiver; macOS advisory.
- [ ] Actual native H05c3b2a [ADR-110](adr/ADR-110-baseline-bound-restart-review-confirmation.md) on dedicated Linux Docker/Desktop with an exact adopted synthetic baseline for each gateway: `python -m tools.manage_model_restart --registry /private/registry review lab-one --selection /private/desired --desired-revision 1 --expected-revision 4`, then `confirm lab-one OPERATION_ID` with the actual review output and revised scoped journal precondition. Confirm retained lease/approval/credentials/usage and no Docker mutation, strict generic/new witness separation, stale/foreign/state/manifest/authority drift denial, native filesystem contention, interruption/lost acknowledgement and authoritative reopened history without auto-retry. New confirmation still cannot execute restart. Windows ACL and physical power-loss qualification remain separate; H05c3b2b2 effect is implemented with controlled tests; H05c3b2c reconciliation remains pending.
- [x] H05c3b1 [ADR-109](adr/ADR-109-exact-read-only-restart-eligibility.md): 25/25 controlled focused and 73/73 combined restart/adoption/recovery cases passed; exact adopted history, current canonical authority/desired/lease/manifest, independent inventory, scope isolation, revocation, identity/storage/state drift and closed CLI denial. Linux x86-64/Bash, Python 3.13.5, Node 24.24.0/npm 11.21.3, reused exact-pinned environment, working-tree candidate based on `1b18f70`: 1460/1469 regressions passed (623 tools, 761 backend, 85 frontend; nine skips, zero failures/errors). All eight automated non-Docker workspace gates passed, including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain; no clean-install or native runtime qualification is claimed. Focused command: `python -m unittest tools.test_preview_model_restart -q`. No restart effect or native qualification inferred.
- [x] Exact prior main [run 53174657211](https://github.com/infosec-shinobi/agent-range/actions/runs/53174657211) at `1b18f70`: all six required jobs passed (Linux 3.13/3.14, both Windows shells, isolated control API and dependency audit). Each Windows log reports 598 tools/287 skips and 761 backend/135 skips, zero failures/errors. Protected POSIX skips do not establish native Windows ACL support; historical intermittent fixture investigations remain unresolved, no common root cause or gate waiver. macOS remains advisory until the January–February 2027 review.
- [ ] Actual native H05c3b1 [ADR-109](adr/ADR-109-exact-read-only-restart-eligibility.md) owner preview on dedicated Linux Docker/Desktop for both synthetic providers: `python -m tools.preview_model_restart --registry /private/registry --selection /private/desired --scope lab-one --desired-revision 1 --expected-revision 4` with actual scoped paths/revisions and an existing owner-adopted baseline. Expect a read-only reviewable_not_authorized result with null applied revision, separate readiness and blocked execution; independently confirm unchanged journal/registry/lease/approval/usage. Check stopped/unhealthy complete resources, replacement/partial/foreign/unknown resources, manifest/daemon and filesystem drift, revoked seal/approval, stale intent and unresolved neighbor claims, freshness and sanitized failures. No restart effect or provider request; native Windows ACL and physical interruption qualification remain separate. H05c3b2 must freshly revalidate within its future effect boundary.
- [x] H05c2c2 durability revalidation (2027-01-01), [ADR-106](adr/ADR-106-explicit-owner-adoption-history.md): six additional controlled adoption cases, 22/22 focused passed; one concurrent terminal record, healthy identity drift denial, pre-durability failed commit and interruption on both sides of commit, independent process reopening after v5-to-v7 upgrades. Linux x86-64/Bash, Python 3.13.5, Node 24.24.0/npm 11.21.3, reused exact-pinned environment and working-tree candidate based on `df116a0`: 1435/1444 regressions passed (598 tools, 761 backend, 85 frontend; nine skips, zero failures/errors). All eight automated non-Docker workspace gates passed, including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain; no clean-install or native/runtime qualification is claimed. Run the focused suite with `python -m unittest tools.test_model_owner_adoption -q`; native acceptance below remains open.
- [x] Rechecked exact main hosted [run 53165978917](https://github.com/infosec-shinobi/agent-range/actions/runs/53165978917) at `df116a0`: all six required jobs passed (Linux 3.13/3.14, both Windows shells, isolated control API and dependency audit). Each Windows log reports 592 tools (281 skips) and 761 backend tests (135 skips), zero failures/errors. Protected POSIX test skips do not establish Windows ACL support. Historical intermittent fixture investigations remain open; no root-cause claim or required-gate waiver; macOS remains advisory until the January–February 2027 review.
- [x] H05c3a2 [ADR-108](adr/ADR-108-changed-context-empty-claim-recovery.md): explicit v7 historical claim closure after desired edit or revocation, exact historical witness/seal, current desired/journal CAS, duplicate fixed empty inventory, atomic sanitized recovery history without effects; nine focused controlled cases passed. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, working-tree candidate based on 1e0f734: 1429/1438 regressions (592 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed including packaged ASGI smoke. Final expanded focused tests 9/9 and combined recovery/adoption tests 42/42; existing Vite chunk-size and Starlette TestClient warnings remain. Exact prior hosted run 53163723400 at 1e0f734: all six required jobs passed. Intermittent Windows failures remain open without waiver; macOS advisory.
- [ ] Actual native H05c3a2 owner recovery on Linux Docker/Desktop: changed desired/offline and revoked approval with retained charged budget, exact original sealed generation and native preflight, reserved/foreign/rotated or missing authority denial, drift and power-loss/lost-ack durability; Windows ACL/native qualification open. No provider/runtime qualification inferred.
- [x] H05c3a1 [ADR-107](adr/ADR-107-explicit-empty-state-claim-recovery.md): exact v6 terminal empty-state recovery after double fresh fixed preflight, original reviewed desired and approved seal; 17/17 focused and 176/176 combined controlled cases passed. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 0f32fef: 1420/1429 regressions (583 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain. Past effect remains unknown; no automatic cleanup, retry, approval or budget reset.
- [ ] Actual native H05c3a1 owner recovery on Linux Docker/Desktop: interrupted pre-lease and separately stopped prior deployment, reserved-empty/partial/foreign collision denial, daemon and filesystem drift, power-loss or lost acknowledgement and exact preserved authorization/usage, sanitized output; native Windows ACL remains open. H05c3a2 changed desired/approval recovery implemented; native qualification separate.
- [x] Exact H05c2c2 hosted [53098176926](https://github.com/infosec-shinobi/agent-range/actions/runs/53098176926) at 0f32fef: five of six required jobs passed (Linux 3.13/3.14, isolated control API, dependency audit, PS7). PS5.1 tools 566 run/256 skips, two errors test_context_lab.ContextLabTests.test_untrusted_identity_and_body_constraints and test_telemetry_lab.TelemetryLabTests.test_trace_context_is_not_authentication (httpx.ReadError WinError 10053); backend 761 run/135 skips, two failures test_containment_adapter.ContainmentAdapterTests.test_audit_loss_fails_assertion_with_observed_denial_and_clean_teardown (error/2 vs fail/1, line 227) and test_cross_lab_integration.CrossLabIntegrationTests.test_all_native_adapters_through_one_manager_and_all_read_surfaces (lab-07 error/2 vs pass/0, line 96). No common root cause or waiver; macOS advisory nonblocking until January–February 2027 review.
- [ ] Reproduce PS5.1 context untrusted identity/body and telemetry trace authentication HTTP read aborts, containment audit-loss outcome and cross-lab lab-07 error with sanitized fixture diagnostics. Preserve denial and effect assertions; no shared root cause inferred or required gate waived.
- [x] H05c2c2 [ADR-106](adr/ADR-106-explicit-owner-adoption-history.md): explicit v5 upgrade, exact fresh claim/authority/manifest and double matching fixed inventory, atomic terminal adoption and historical applied baseline, no claim attribution/current applied inference or effect; 16/16 controlled focused, 159/159 combined tests passed. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on d49405e: 1403/1412 regressions (566 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [ ] Actual native H05c2c2 owner adoption on dedicated Linux Docker/Desktop: exact healthy and out-of-band matching start, interrupted/foreign/unhealthy/changed inventory, lost commit acknowledgement, power-loss durability, DB identity/ACL, retained lease/approval/usage/history, output sanitization; Windows ACL qualification and actual provider/runtime acceptance remain open. H05c3a1 exact empty recovery and H05c3a2 changed-context recovery are implemented with controlled tests; native qualification and restart/rollback remain open.
- [x] Exact H05c2c1 hosted [53086138617](https://github.com/infosec-shinobi/agent-range/actions/runs/53086138617) at d49405e: Linux 3.13/3.14, isolated control API, dependency audit and PS5.1 passed; PS7 tools 550 run/241 skips, one failure test_mcp_lab.McpLabTests.test_full_native_run_and_saved_evidence (exit 2 rather than 0, line 32); PS7 backend 761 run/135 skips, one failure test_context_adapter.ContextAdapterTests.test_real_context_run_and_switch_to_approval (error rather than pass, line 154). No root cause or required-gate waiver. macOS advisory nonblocking until January–February 2027 review.
- [ ] Reproduce PS7 MCP full native saved-evidence exit 2 and context-to-approval switch error with sanitized fixture telemetry; preserve native evidence/status assertions, no common root cause inferred. Prior Windows fixture investigations remain open.
- [x] H05c2c1 [ADR-105](adr/ADR-105-read-only-claim-reconciliation-preview.md): independent read-only exact claim/witness/desired/authority/lease/manifest/inventory reconciliation preview; 14/14 controlled focused cases passed. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on c54f59a: 1387/1396 regressions (550 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed including packaged ASGI smoke. Combined lifecycle regressions 143/143; final docstring-only edit rechecked with 14/14 focused tests. Existing Vite chunk-size and Starlette TestClient warnings remain. Matching healthy inventory is not attribution, applied revision or qualification. No mutation or release.
- [ ] H05c2c1 actual native owner CLI on dedicated Linux Docker/Desktop: empty unreserved/leased, interrupted manifest and resource creation, complete nonhealthy/healthy, out-of-band direct H04 start, actual Docker inventory drift, lost daemon, replaced filesystem/manifest and observed freshness, retained lease/approval/usage/journal and sanitized output; Windows ACL qualification remains open. H05c2c2 explicitly adopts matching ready state without attributing to the claim; other uncertainty remains blocked.
- [x] Exact H05c2b2 hosted [53081142856](https://github.com/infosec-shinobi/agent-range/actions/runs/53081142856) at c54f59a: all six required jobs passed (Linux 3.13/3.14, isolated control API, dependency audit, both Windows shells). Previous intermittent Windows failures remain unresolved; macOS advisory unscheduled and nonblocking until January–February 2027 review.
- [x] H05c2b2 [ADR-104](adr/ADR-104-explicit-owner-managed-first-apply.md): Explicit trusted-owner journal apply command, exact confirmed operation and desired/journal CAS, one-shot held sealed first start; local attempt classifier distinguishes no commit attempt, unknown commit acknowledgement and committed claim, closed sanitized result and fixed CLI diagnostics, interruption exit 130, no inferred applied revision, automatic retry or cleanup. Nineteen new focused cases passed; 162 combined H04/H05 regressions passed against controlled engines and actual protected SQLite/filesystem, including nonzero retained budget. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 1e4dba0: 1373/1382 regressions (536 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [ ] H05c2b2 actual native owner CLI on Docker/Linux and Desktop (explicit synthetic provider only), startup/readiness with held approval, lost commit acknowledgement, process/power interruption, stale/foreign/drift denial, exact retained authority/lease/history, sanitized output, Windows ACL qualification; exact hosted CI reviewed above. H05c2c1 independent read-only preview implemented; H05c2c2 durable applied history, H05c3 restart/rollback. No automatic replay or qualification inferred.
- [x] Exact H05c2b1b hosted [53060182444](https://github.com/infosec-shinobi/agent-range/actions/runs/53060182444) at 1e4dba0: all six required jobs passed (Linux 3.13/3.14, isolated control API, dependency audit and both Windows shells); both Windows tools 517 run/211 skips and backend 761 run/135 skips, zero failures/errors. Prior intermittent fixture investigations remain open, no root cause or waiver; macOS advisory unscheduled.
- [x] H05c2b1b [ADR-103](adr/ADR-103-held-sealed-claim-start.md): One-shot private start bound to the committed uncertain claim; held exact journal/witness, registry, canonical desired and sealed approval revalidation; explicitly transition same registry connection to write under retained flock and approval/desired transactions, restore query-only, shared H04 lease/manifest/Compose checks; no approval writer reacquisition, replay, applied state or public managed apply. Thirteen new focused cases passed; 122 combined H04/H05 regressions passed against controlled engines and actual protected SQLite/filesystem. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 95e3b28: 1354/1363 regressions (517 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain. Final docstring/formatting-only edits rechecked with 29/29 effect-entry tests.
- [ ] Actual Docker/Desktop startup/readiness with retained approval writer, lease/claim and filesystem/role drift before and during effects, native process/power-loss and Windows ACL qualification; exact hosted CI reviewed above. H05c2b2 explicit managed first apply implemented; H05c2c independent reconciliation; no actual runtime qualification inferred.
- [x] Exact H05c2b1a hosted [53047844343](https://github.com/infosec-shinobi/agent-range/actions/runs/53047844343) at 95e3b28: five of six required jobs passed (Linux 3.13/3.14, isolated control API, dependency audit, PS7). Both Windows backend 761 run/135 skips passed; PS7 tools 504 run/198 skips passed; PS5.1 tools 504 run/198 skips, one error test_containment_lab.ContainmentTests.test_trace_id_is_not_authority_and_bad_origin_rejected, httpx.ReadError/WinError 10053 connection abort. No root cause or waiver; macOS advisory unscheduled.
- [ ] Reproduce Windows PS5.1 containment trace-ID/origin denial fixture WinError 10053 with sanitized loopback diagnostics. Preserve trace/authority and origin assertions, no common root cause inferred, previous PS7 containment and Lab 05 failures remain open.
- [x] H05c2b1a [ADR-102](adr/ADR-102-shared-lock-held-h04-start.md): Shared internal lock-held H04 start, exact live connection and private registry/lock/database identity, explicit lease CAS and exact row/manifest/inventory rechecks, retained lease on failure, legacy direct CLI and schema compatibility. Five new focused cases passed; 53 combined H04 deployment/Bifrost/observation/H05 claim tests passed. Managed sealed revalidation/write transition and explicit apply are not implemented. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 7ca4f5b: 1341/1350 regressions (504 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [ ] Actual native non-root POSIX filesystem/descriptor identity, durable lease across interruption/power loss, Docker/Desktop drift during Compose config/up, Windows ACL qualification, exact hosted CI reviewed above. H05c2b1b held sealed revalidation/write transition implemented; H05c2b2 explicit managed apply, H05c2c independent reconciliation; no actual runtime qualification inferred.
- [x] Exact H05c2a hosted [53037391935](https://github.com/infosec-shinobi/agent-range/actions/runs/53037391935) at 7ca4f5b: five of six required jobs passed (Linux 3.13/3.14, isolated control API, dependency audit, PS5.1). PS5.1 tools 499 run/193 skips and backend 761 run/135 skips passed; PS7 tools 499 run/193 skips passed; backend 741 run/135 skips, one setup error test_multi_lab_history.MultiLabHistoryTests.setUpClass line 42: Lab 05 real fixture did not complete (Fixture execution or verification failed), 20 tests not run. No root cause or waiver; macOS advisory unscheduled.
- [ ] Reproduce PS7 intermittent native Lab 05 multi-lab fixture execution/verification failure with sanitized runner and HTTP diagnostics; no shared root-cause inference from this setup assertion, prior Lab 10 multi-lab setup and containment transport failures remain open. Keep native fixture gates required.
- [x] H05c2a [ADR-101](adr/ADR-101-private-effect-entry-and-uncertain-claim.md): Explicit atomic v3-to-v4 phase upgrade, private effect-entry context with fresh exact confirmed witness equality, scoped CAS, durable effect_claimed_uncertain event before handoff, same locked registry connection/engine and approval context, retained uncertainty and registry-wide managed effect exclusion, no replay/abandonment or standalone effect. Sixteen new focused cases passed; 87 combined journal/preview/review/confirmation/claim regressions passed. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 6d84f9a: 1336/1345 regressions (499 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [ ] H05c2a actual native operator interruption/power-loss, external Docker drift, filesystem and Windows ACL, exact hosted CI reviewed above. H05c2b1a shared H04 primitive implemented; H05c2b1b held sealed revalidation and explicit write transition, H05c2b2 explicit managed apply; H05c2c independent reconciliation of retained uncertainty and applied state; no standalone claim CLI or effect now.
- [x] Exact H05c1b2b hosted [53032225497](https://github.com/infosec-shinobi/agent-range/actions/runs/53032225497) at 6d84f9a: five of six required jobs passed; both Windows backend 761 run/135 skips passed, PS5.1 tools 483 run/178 skips passed; PS7 tools 483 run/178 skips, one error test_containment_lab.ContainmentTests.test_non_operator_and_non_reviewer_cannot_change_lifecycle, httpx.ReadError WinError 10053 (established connection aborted). No root cause or waiver; macOS advisory unscheduled.
- [ ] Investigate Windows PS7 containment loopback transport abort WinError 10053 with sanitized fixture/server diagnostics; do not weaken authorization denial assertions or waive CI. Prior intermittents remain open; no shared-cause attribution.
- [x] H05c1b2b [ADR-100](adr/ADR-100-explicit-owner-operation-confirmation.md): Explicit atomic v2-to-v3 journal phase upgrade, exact private operation ID/scope/desired/journal CAS, fresh preview witness equality and one-shot confirmed_not_executed event, retained abandonment and history, denial of stale/substituted/replayed/foreign requests, no execution or effects. Twenty new focused cases passed; 71 combined review/journal/preview/confirmation regressions passed. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 52f76bb: 1320/1329 regressions (483 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [ ] H05c1b2b actual operator-owned filesystem, crash/power-loss, Docker/Desktop external drift/lease and Windows ACL qualification, exact hosted CI reviewed above; H05c2a controlled effect entry implemented, actual effect/interruption and applied history remain open.
- [x] Exact H05c1b2a hosted [53028599318](https://github.com/infosec-shinobi/agent-range/actions/runs/53028599318) at 52f76bb: all six required jobs passed including Linux Python 3.14 and both Windows shells; Windows tools 463 run/159 skips and backend 761 run/135 skips, zero failures/errors. Prior intermittent fixtures passed on this run; no root cause or waiver; macOS advisory unscheduled.
- [x] H05c1b2a [ADR-099](adr/ADR-099-exact-private-operation-review.md): Protected exact private fresh preview witness, explicit atomic v1-to-v2 journal upgrade retaining all events and identities, reviewed_not_confirmed phase, scoped CAS and retained abandonment, stale/interrupted atomic rollback, no confirmation or effects. Twelve new focused cases passed. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 1303ca2d: 1300/1309 regressions (463 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [ ] H05c1b2a actual operator-owned filesystem and native crash/power-loss qualification, Docker/Desktop independent inventory mutation, Windows ACL; exact hosted CI reviewed above and H05c1b2b controlled confirmation implemented. H05c2 effect-boundary and interrupted-operation reconciliation open.
- [x] Exact H05c1b1 hosted [53023531652](https://github.com/infosec-shinobi/agent-range/actions/runs/53023531652) at 1303ca2d: five of six required jobs passed; both Windows tools 451 run/147 skips passed, PS7 backend 761 run/135 skips passed; PS5.1 backend 761 run/135 skips, one failure test_model_approval.ApprovalTests.test_atomic_concurrent_reservation (two synthetic successes instead of three). No root cause or waiver; macOS advisory unscheduled.
- [ ] Investigate PS5.1 intermittent concurrent synthetic reservation under native Windows load. Assertion alone shows under-admission, not overdraw, and does not establish a shared root cause with previous fixtures. Reproduce with sanitized outcomes/ledger totals; do not weaken fail-closed admission or waive CI.
- [x] H05c1b1 [ADR-098](adr/ADR-098-protected-model-operation-journal.md): protected registry-bound journal, scoped CAS, retained draft_not_reviewed/abandoned events, storage substitution/copy/overlap, concurrent transitions, busy/interrupted/corrupt state and cap denial, no confirmation or effect. Twenty-one focused cases; 92 combined regressions passed. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 5bfbdfb: 1288/1297 regressions (451 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [ ] H05c1b1 actual operator filesystem and interruption/power-loss qualification, Windows ACL design remains open; exact hosted run reviewed above.
- [x] Reviewed exact H05c1a hosted [53002833712](https://github.com/infosec-shinobi/agent-range/actions/runs/53002833712) at 5bfbdfb: five of six required jobs passed; both Windows tools 430 run/128 skips passed, PS7 backend 761 run/135 skips passed; PS5.1 backend 761 run/135 skips, one failure test_context_adapter.ContextAdapterTests.test_real_context_run_and_switch_to_approval (line 67, error/exit 2 instead of pass/0). New preview request/unsupported-platform cases passed. No root-cause claim/waiver; macOS advisory unscheduled.
- [ ] Reproduce PS5.1 context adapter transition failure with sanitized native runner/HTTP diagnostics; no underlying transport detail in hosted assertion, no shared-cause attribution. Keep existing fixture gates required.
- [x] H05c1a [ADR-097](adr/ADR-097-owner-lifecycle-preview.md): fixed expected revision, exact private registry and desired DB provenance, pinned preflight and complete restart inventory, canonical seal/current approval and freshness; denial on drift, foreign overlap, retained neighbor lease even without resources, alternate store, tampering, revocation and partial/unknown state. No operation ID or lifecycle effects. Eighteen focused cases; 71 combined regressions passed. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 154777b: 1267/1276 regressions (430 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [ ] Actual operator Linux Docker/Desktop preview with empty/colliding namespace, active/partial/intermediate state, revoked approval, storage/daemon loss and externally changed inventory. H05c1b must record explicit confirmation; H05c2 must independently revalidate before effects. Actual Docker and native Windows ACL qualification remain open.
- [x] Reviewed exact H05b2 hosted [52899860236](https://github.com/infosec-shinobi/agent-range/actions/runs/52899860236) at 154777b: all six required jobs passed, both Windows tools 412 run/112 skips and backend 761 run/135 skips. Earlier MCP malformed JSON and retirement role-boundary passed both; no root cause or waiver, macOS advisory unscheduled.
- [x] H05b2 [ADR-096](adr/ADR-096-joined-model-management-state.md): trusted joined projection, exact after-capture private registry provenance, revision/generation/lease race rejection, disabled and revoked state, alternate-store conflict, invalid coordinated credential-copy substitution, stale and neighbor isolation, no application claim. Fourteen focused cases; 53 combined regressions passed. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 963a3c9: 1249/1258 regressions (412 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [ ] Operator actual Linux Docker/Desktop joined-state checks, resource changes during inventory, missing/revoked authority, disabled desired intent, provider/generation drift and stale observation. No qualification or lifecycle permission from report. H05c must revalidate before effects.
- [x] Reviewed exact H05b1 hosted [52893877581](https://github.com/infosec-shinobi/agent-range/actions/runs/52893877581) at 963a3c9: all six required jobs passed, both Windows tools 398 run/99 skips and backend 761 run/135 skips. No failures/errors or waiver, historical Windows fixture investigation remains open, macOS advisory unscheduled.
- [x] H05b1 [ADR-095](adr/ADR-095-independent-gateway-deployment-inventory.md): independent registry/inventory capture for both providers, no approval/desired coupling, exact private daemon/generation/lease/resource identity, closed read-only result, partial/empty/conflict/unavailable/unregistered/stale states, container health metadata distinct from native probe. Ten focused cases; 48 combined regressions passed. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 044733c: 1235/1244 regressions (398 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [ ] Operator actual registered Linux Docker 28+/Desktop run, inspect partial/missing/mismatched resources, native service/daemon failure and recovery, stale capture, neighbor isolation, external mutation/race limitations; no lifecycle effect or qualification claim. H05b2 joins exact private current provenance; no summary replay.
- [x] H05a3c [ADR-094](adr/ADR-094-joined-sealed-gateway-verification.md): canonical joined seal and approval transaction, strict revision verification, read-only closed v2 summary, no lifecycle effect, actual lock contention and both rotation directions retaining nonzero debits and identity/policy/seal rows. Six new tests; 67 focused regressions passed. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 98ed008: 1225/1234 regressions (388 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [x] Reviewed exact H05a3c hosted [run 52891926067](https://github.com/infosec-shinobi/agent-range/actions/runs/52891926067) at 044733c: all six required jobs passed; both Windows tools 388 run/90 skips and backend 761 run/135 skips, zero failures/errors. Both earlier MCP malformed JSON and retirement role-boundary cases and retirement adapter passed; unsupported-platform denial passed both. No root cause or gate waiver; macOS advisory unscheduled.
- [x] H05a3b [ADR-093](adr/ADR-093-generation-bound-gateway-bundle-seals.md): explicit fresh sealed stage/verify, durable generation reservation, authority-side exact private role-byte commitment, both providers, paired substitution and foreign-bundle denial, interrupted staging and no legacy adoption. Nine focused cases and 39 combined profile/binding regressions passed. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 86f652a: 1219/1228 regressions (382 tools, 761 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [x] Reviewed exact H05a3b hosted [run 52889971482](https://github.com/infosec-shinobi/agent-range/actions/runs/52889971482) at 98ed008: five required jobs passed; PS5.1 tools 382 run/84 skips, one retirement test_distinct_roles_trace_and_local_boundary HTTP WinError 10053; backend 761 run/135 skips passed including seal platform denial and retirement adapter. PS7 tools 382/84 skips and backend 761/135 skips passed including MCP and retirement role-boundary cases. No root cause or waiver; macOS advisory unscheduled.
- [ ] Reproduce PS5.1 retirement role-boundary response abort, collect sanitized child/HTTP diagnostics (earlier PS7 recurrence also recorded); no gate waiver or shared-cause assertion. Actual protected ACL, backup/restore/power-loss and mounted native runtime qualification pending.
- [x] H05a3a [ADR-092](adr/ADR-092-canonical-model-authority-join.md): canonical owner enrollment and local read-only registered candidate join, registry/authority/selection identity and scope/provider/current approval checks, stale/revoked/alternate-root denial, retained nonzero synthetic debit, sanitized blocked_unsealed report. Ten focused tests pass. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 2a2e3fc: 1210/1219 regressions (382 tools, 752 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [x] Reviewed exact H05a3a hosted [run 52876197560](https://github.com/infosec-shinobi/agent-range/actions/runs/52876197560) at 86f652a: five required jobs passed; PS5.1 tools 382 run/84 skips, one MCP malformed JSON HTTP WinError 10053 (test_origin_host_auth_and_malformed_json); backend 752 run/127 skips passed, retirement adapter passed. No root cause or waiver; macOS advisory unscheduled.
- [ ] Reproduce exact PS5.1 MCP malformed JSON HTTP abort on Windows, capture sanitized iteration and server diagnostics; do not waive gate or assume shared cause.
- [x] Exact H05a2 hosted [run 52872198866](https://github.com/infosec-shinobi/agent-range/actions/runs/52872198866) at 2a2e3fc: all six required jobs passed; both Windows tools 372/75 skips and backend 752/127 skips, zero failures/errors. Retirement adapter and unsupported-platform denial passed both; no historical root-cause claim or required-gate waiver; macOS advisory unscheduled.
- [x] H05a2 [ADR-091](adr/ADR-091-protected-model-selection-store.md): local POSIX owner root/scope binding, initial revision zero, read-only reopen, atomic CAS/audit, strict schema/history and fail-closed path/copy/lock/corruption checks, fixed terminal CLI. Thirteen new tests pass. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on f01928d: 1200/1209 regressions (372 tools, 752 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [x] H05a2 exact hosted CI reviewed above; baseline includes `python -m unittest dashboard.backend.test_model_management_store tools.test_manage_model_selection -v` on Linux 3.13/3.14; Windows denies unsupported private store (POSIX tests skip).
- [ ] H05a2 Windows ACL, audit capacity/backup restore and filesystem/power-loss durability qualification; future reviewed migration only, no silent rollover.
- [ ] Reproduce PS5.1 retirement adapter failure from H05a1 run 52856956275: `python -m unittest dashboard.backend.test_retirement_adapter.RetirementAdapterTests.test_real_retirement_run_and_switch_to_containment -v`; expected pass/exit 0, actual latest error/exit 2 at line 72. Capture sanitized child diagnostics; do not assume shared cause or waive required gate.
- [x] H05a1 [ADR-090](adr/ADR-090-scoped-model-management-intent.md) implements closed, scope-bound desired selection only; eight focused Linux Python 3.13.5 tests passed with explicit opt-in, strict revision, foreign scope/field and real profile denial, closed projection and no effects. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned working-tree candidate based on 1ad9907: 1187/1196 regressions (371 tools, 740 backend, 85 frontend; nine skips, zero failures/errors); all eight automated non-Docker workspace gates passed in one run, including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [x] Exact H05a1 hosted [run 52856956275](https://github.com/infosec-shinobi/agent-range/actions/runs/52856956275) at f01928d: five required jobs passed (Linux 3.13/3.14, PS7, isolated API, audit); PS5.1 tools 371/74 skips passed, backend 740/116 skips, one retirement adapter failure; all eight H05a1 cases passed. No waiver; macOS advisory unscheduled.
- [x] H05a3c: joined current registered approved seal verification, strict expected desired revision, legacy unsealed denial, stale/rotated/revoked generation denial, controlled retained nonzero debits and identity/policy/seal history in both cross-provider directions. H05a implementation complete; future H05c must revalidate exact generation/revision/ownership before effects. Actual Windows secret-storage ACL qualification remains open.
- [ ] H05b–e: trusted inventory/health projection, separate explicit operator apply/restart/rollback with exact ownership and interrupted lease recovery, scoped UI, monitoring and controlled acceptance. See [H05 delivery plan](architecture/h05-model-gateway-management.md). Run `python -m tools.validate_workspace --shell bash` after each increment; actual Docker 28+ Linux/Desktop, browser, native vendor and real-provider acceptance remain separate. No automatic launch or actual readiness claim from intent.

- [x] H04.5a [ADR-079](adr/ADR-079-cross-provider-security-comparison-contract.md): closed six-profile catalog and normalized per-operation comparison contract; scope-specific provenance remains the harness responsibility, effect semantics and meter differences explicit, no runtime qualification. Controlled offline/loopback HTTP/TLS and local SQLite regression comparisons only.
- [x] H04.5a local regression and individual gate validation: Linux x86-64 Python 3.13.5 (Node 24.24.0/npm 11.21.3), exact pinned dependencies: 1144/1153 regressions (336 tools, 732 backend, 85 frontend; nine skips, zero failures/errors). All eight non-Docker gate components passed across the initial workspace run and targeted reruns: the initial aggregate report failed only because the UV-created environment lacked pip; after installing pip, the exact dependency-consistency check passed, and the final updated tools suite passed independently. Backend, frontend build/tests and packaged ASGI smoke passed in the initial run; no single all-green final aggregate report. Existing Vite large-chunk and Starlette TestClient warnings remain. Local Python 3.14, Docker, actual provider, private-network and Windows ACL qualification unavailable; hosted baseline retained.
- [x] H04.5a exact hosted main [run 52551114428](https://github.com/infosec-shinobi/agent-range/actions/runs/52551114428) at `9950669`: all six required jobs passed, including both Windows shells and Linux 3.13/3.14, isolated API and dependency audit. Both Windows logs: 336 tools (57 skips), 732 backend (116 skips), zero failures/errors; MCP malformed-body, context untrusted-identity/body, approval invalid-payload and retirement audit-loss fixtures passed. No historical intermittent Windows root-cause resolution or waiver; macOS advisory unscheduled.
- [x] H04.5b1 [ADR-080](adr/ADR-080-cross-gateway-authority-isolation.md): controlled simultaneous scope/route/identity isolation, bidirectional gateway rotation, exact owner CAS, independent loopback gateway attempts/upstream dispatch counts and full read-only authority history. Sixteen targeted tests passed (four new); no actual vendor or Docker qualification.
- [x] H04.5b1 full local validation: Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate working tree based on 9950669: 1148/1157 regressions (340 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run, including packaged ASGI smoke. Six additional repeated bidirectional trials passed. Existing Vite chunk-size and Starlette TestClient warnings remain. Local Python 3.14, actual Docker/vendor/host egress and Windows ACL qualification unavailable; hosted baseline retained.
- [x] Exact H04.5b1 hosted main [run 52569457660](https://github.com/infosec-shinobi/agent-range/actions/runs/52569457660) at `262c7b6`: all six required jobs passed; preserve Windows intermittent investigation and nonblocking macOS advisory.
- [x] H04.5b2a [ADR-081](adr/ADR-081-cross-real-profile-retention.md): exact hosted [run 52643192918](https://github.com/infosec-shinobi/agent-range/actions/runs/52643192918) at `641fb8d` failed both Linux 3.13/3.14 jobs only on two new tests comparing observed `(0,0,0)` with expected `(0,0)`; both Windows, isolated control API and dependency audit passed. Fixed test expectation; four ADR-081/082 targeted tests pass locally. No runtime change, no required-gate waiver. macOS advisory unscheduled.
- [x] H04.5b2b [ADR-082](adr/ADR-082-cross-real-claim-isolation.md): two controlled directions validate stale still-active bearer, unspent claim, mixed reviews/peers, unchanged private authority history, denial with zero TLS attempts and one authorized new settlement after reopen. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on 641fb8d: 1152/1161 regressions (344 tools, 732 backend, 85 frontend; nine skips, zero failures/errors); all eight non-Docker workspace gates passed in one run, including packaged ASGI smoke. Final tightened replay assertion independently revalidated in all 344 tools tests and the four targeted tests. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [x] Exact corrected H04.5b2b hosted [run 52661756461](https://github.com/infosec-shinobi/agent-range/actions/runs/52661756461) at `e7157a0`: Linux 3.13/3.14, isolated API and audit passed. PS5.1 tools 344 run/61 skips passed; backend 712 run/116 skips, one error in `test_multi_lab_history.MultiLabHistoryTests.setUpClass` line 42 (Lab 10 real fixture did not complete: Fixture execution failed; remaining 20 tests not run). PS7 tools 344 run/61 skips, one error in `test_context_lab.ContextLabTests.test_untrusted_identity_and_body_constraints` line 127 (expected HTTP 400 for malformed/oversized body; exact iteration unknown), httpx.ReadError/WinError 10053; backend 732 run/116 skips passed. macOS advisory unscheduled. No root-cause attribution or waiver.
- [ ] Reproduce PS5.1 Lab 10 multi-lab history fixture setup failure with child diagnostics; separately reproduce PS7 context HTTP abort and retain earlier Windows MCP/context/approval/retirement follow-ups. Do not assume common cause.
- [x] H04.5c1 [ADR-083](adr/ADR-083-cross-synthetic-budget-windows.md): controlled offline and swapped gateway request/byte windows, actual concurrent calls and independent read-only ledger/gateway/upstream effects, held-writer deny, reopen and no refund. Three focused tests passed. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on e7157a0: 1155/1164 regressions (347 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Three repeat runs (nine additional focused executions) passed. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [x] Exact H04.5c1 hosted [run 52667156839](https://github.com/infosec-shinobi/agent-range/actions/runs/52667156839) at `5150ac7`: all six required jobs passed. Both Windows tools 347 run/61 skips and backend 732 run/116 skips passed; prior context/MCP/approval/retirement and multi-lab history fixtures passed on both shells. Historical intermittent root cause remains open; macOS advisory unscheduled, no waiver.
- [x] H04.5c2 [ADR-084](adr/ADR-084-cross-real-budget-windows.md): controlled native/cost one-shot reservation and claim races, 5959 vs 5960 microUSD owner ceiling, exact pending debit during one observed TLS request, settled/incident/retained charge, no replay/reopen reset and cross-profile incident retention with unaffected neighboring scope. Three focused tests passed. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on 5150ac7: 1158/1167 regressions (350 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Three repeat runs (nine additional focused executions) passed. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [x] Exact H04.5c2 hosted [run 52673861605](https://github.com/infosec-shinobi/agent-range/actions/runs/52673861605) at `0b4f300`: Linux 3.13/3.14, PS7, isolated API and audit passed. PS5.1 tools 350 run/64 skips/one error in `test_containment_lab.ContainmentTests.test_non_operator_and_non_reviewer_cannot_change_lifecycle` line 68, unauthorized lifecycle request loop (exact iteration unknown), HTTP read WinError 10053; backend 732 run/116 skips passed. No waiver or common root cause inferred. macOS advisory unscheduled.
- [ ] Reproduce PS5.1 containment lifecycle HTTP abort separately; earlier PS7 recurrence and other Windows MCP/context/approval/retirement/Lab 10 history investigations remain open.
- [x] H04.5d1 [ADR-085](adr/ADR-085-cross-gateway-recovery.md): controlled swapped gateway error/redirect/deadline/invalid usage, one HTTP attempt each, distinguish zero vs nonzero upstream dispatch, retained debit, unaffected neighbor, explicit same-generation reopen/recovery and exhausted budget deny. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on 0b4f300: 1160/1169 regressions (352 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Three repeat runs (six additional focused executions) passed. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [x] Exact H04.5d1 hosted [run 52677244663](https://github.com/infosec-shinobi/agent-range/actions/runs/52677244663) at `e096283`: all six required jobs passed. Both Windows tools 352 run/64 skips and backend 732 run/116 skips, zero failures/errors. Prior containment/context/MCP/approval/retirement cases passed both shells; historical intermittent root cause remains open. macOS advisory unscheduled.
- [x] H04.5d2 [ADR-086](adr/ADR-086-cross-real-recovery.md): controlled swapped real refusal/wrong leaf/fresh recovery, independent connection/application effects, full retained charges, restored listener and reopened stale replay deny, fresh review/key/generation required and neighbor unaffected. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on e096283: 1162/1171 regressions (354 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Backend completed in 331.225s. Three repeat runs (six additional focused executions) passed. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [x] Exact H04.5d2 hosted [run 52679813347](https://github.com/infosec-shinobi/agent-range/actions/runs/52679813347) at `92a62b7`: all six required jobs passed. Both Windows tools 354 run/66 skips and backend 732 run/116 skips, zero errors/failures; containment/context/MCP/approval/retirement cases passed, no root-cause claim or waiver. macOS advisory unscheduled.
- [x] H04.5e1 [ADR-087](adr/ADR-087-cross-real-credential-boundary.md): controlled cross/same-profile sealed slot copy and identical key material, exact binding/foreign review/standalone resolver denial, restore/reopen replay, revocation and unaffected neighbor. Pre-fix commercial slot deletion after claim before send reproduced actual released local response; fixed commercial pre-send exact sealed reread and verified zero application bytes/full retained debit on both profiles. 63 targeted tests pass. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on 92a62b7, validated 2026-12-30: 1167/1176 regressions (359 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Three repeat runs (15 additional focused executions) passed in the restored environment. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [x] Exact H04.5e1 hosted run 52760954605 passed all six required jobs; both Windows tools 359 run/71 skips, backend 732 run/116 skips, zero failures/errors. Context and retirement cases passed; historical Windows MCP/context/approval/retirement/containment investigations remain open, macOS advisory unscheduled.
- [x] H04.5e2 [ADR-088](adr/ADR-088-cross-gateway-credential-and-portable-evidence.md): Controlled staged cross/same-provider gateway credential and role tests with independent HTTP/ledger effects, one-sided substitution denial, scope isolation, direct service reachability bypass and retained debit after revocation; candidate LiteLLM master vs Bifrost virtual/admin distinction; coherent owner key-copy substitution not sealed. Closed portable evidence projection across six profiles and actual offline/gateway/real acceptance redaction. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on e4dec24: 1171/1180 regressions (363 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Three repeat runs (nine additional gateway credential executions) passed. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [x] Exact H04.5e2 hosted run 52780697079 passed all six required jobs; both Windows tools 363 run/74 skips and backend 732 run/116 skips, zero failures/errors; MCP/context/approval/retirement/containment groups each shell 75 passed/two skipped, no root-cause claim or required-gate waiver; macOS advisory unscheduled.
- [x] H04.5f [ADR-089](adr/ADR-089-cross-provider-regression-report.md): Fixed explicit comparative regression report with 13 groups/35 named witnesses, six-profile capability/applicability and runtime backlog, exact child selection, failures/skips/unavailable distinct, closed evidence, local HEAD/dirty provenance without attestation and no aggregate readiness or qualification. Two explicit controlled report executions passed all 35 selected tests in 13 groups, all six profiles represented and all actual qualification fields not_assessed; final candidate HEAD bc8f76b with dirty flag true, no source attestation. Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on bc8f76b: 1179/1188 regressions (371 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Existing Vite chunk-size and Starlette TestClient warnings remain.
- [x] Exact H04.5f hosted [run 52814745928](https://github.com/infosec-shinobi/agent-range/actions/runs/52814745928) at `1ad9907`: all six required jobs passed (Linux 3.13/3.14, PS5.1/7, isolated API, dependency audit); both Windows tools 371 run/74 skips and backend 732 run/116 skips, zero failures/errors; context untrusted-body, approval invalid-payload, containment lifecycle and retirement audit-loss cases passed both. No historical intermittent root-cause claim or required-gate waiver; macOS advisory unscheduled.
- [ ] H04 actual provider account/key scope and revocation, native admin, OS-wide egress, Docker and credential-platform qualification remain open. H05 may proceed independently.
- [ ] H05 design review: legacy gateway role copies are trusted-host material and not sealed; ADR-093 explicit fresh sealed staging and ADR-094 joined verification/controlled rotation implemented. Revalidate at actual H05c effects; retain legacy owner workflow without claiming it sealed. Qualify actual vendor direct-service network isolation and native service revocation separately from Range workflow revocation.
- [ ] H04.5b1 actual vendor and Docker acceptance, two-scope/rotation and direct bypass isolation with independent observed traffic and ledger/registry evidence; local stand-ins do not establish network or native key behavior. H04.5b2 controlled rotations and retained authority complete; actual qualification remains outstanding.
- [x] H04.5b–f controlled common identity/policy/route/provider isolation, retained authority, concurrent/reopened budgets, outage/recovery, protected credentials and sanitized evidence implemented; comparative report reconciles controlled regression witnesses without inferred passes. Actual Docker/vendor/native provider, egress/account and Windows ACL qualification remains tracked separately.

- [x] H04.3a [ADR-050](adr/ADR-050-bifrost-release-and-synthetic-route.md): v2.9.2 Docker Hub OCI index, both Linux platform manifests and config bytes hash-verified; source tag separately resolved. Private Bifrost synthetic route/naming and HTTP upstream fixture; 129/129 combined targeted Linux Python 3.13.5/3.14.11 (12 new); restricted LiteLLM runtime module subset separately imports under 3.14. No gateway service or default change.
- [x] H04.3a Full pinned Linux Python 3.13.5 candidate passed all eight gates, 780/789 regressions (294 tools, 410 backend, 85 frontend; nine skips), packaged smoke passed. No Docker, vendor execution or desktop qualification. Existing Starlette/Uvicorn deprecation and Vite size warnings remain.
- [ ] H04.3a actual provenance/advisory: verify exact pinned digest signature/attestation availability and trust chain (or obtain explicit owner-approved alternative); verify exact base and derived images with current scanner/advisory database, non-root UID/GID behavior, entrypoint and declared /app/data volume. No layers pulled, signature verified or scan performed.
- [ ] H04.3b–d separately qualify Bifrost fixed provider/model translation, upstream auth, inference-only vs administration credentials, /health response and no inference side effect, no retries/fallback, private destination and egress, explicit config/log store behavior, no prompt persistence, actual registered Docker networks and UID/volume ownership, scoped budgets and independent effects, outage/recovery and cleanup. Reuse H04.2 acceptance methodology without claiming Bifrost compatibility. Docker unavailable locally.
- [x] H04.3a exact hosted [51917858137](https://github.com/infosec-shinobi/agent-range/actions/runs/51917858137): all six required jobs passed; macOS advisory unscheduled, earlier PS5.1 MCP failure remains open for diagnosis.
- [x] H04.3b [ADR-051](adr/ADR-051-bifrost-local-transport-and-authority.md): scoped provider-bound durable authority, real three-role loopback fixture, fixed Bifrost name/key boundary, separate bounded readiness, independent upstream effects and retained reservations. 140/140 targeted Linux Python 3.13.5/3.14.11 (11 new); restricted LiteLLM runtime subset imports; separate health timeout/refused connection passed. No actual vendor runtime.
- [x] H04.3b Full pinned Linux Python 3.13.5 candidate passed all eight gates, 791/800 regressions (294 tools, 421 backend, 85 frontend; nine skips), packaged smoke passed. Existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain; no actual Docker, vendor or desktop acceptance.
- [x] H04.3b exact hosted push reviewed [52030059625](https://github.com/infosec-shinobi/agent-range/actions/runs/52030059625): five of six required jobs passed; macOS advisory unscheduled.
- [ ] H04.3b hosted Windows PS5.1 tools `test_context_lab.ContextLabTests.test_untrusted_identity_and_body_constraints`: httpx.ReadError / WinError 10053, 294 tests/one error/33 skips; trace points to line 127 (malformed/oversized-body HTTP 400 assertion). Same test passed isolated Linux Python 3.14.11; diagnose native loopback transport without weakening untrusted-body assertions. Separate earlier PS5.1 MCP backend fixture setup issue remains open; no waiver or root-cause claim.
- [x] H04.3c1 [ADR-052](adr/ADR-052-bifrost-protected-role-staging.md): protected host-only Bifrost role staging, distinct candidate keys, shared authority and retained cross-provider generation history, emergency revocation; 149/149 combined targeted Linux Python 3.13.5/3.14.11 (nine new), restricted LiteLLM runtime subset imports; no vendor or Docker qualification.
- [x] H04.3c1 Full pinned Linux Python 3.13.5 passed all eight gates, 800/809 regressions (294 tools, 430 backend, 85 frontend; nine skips), packaged smoke passed. Existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain.
- [x] H04.3c1 exact hosted [52041970003](https://github.com/infosec-shinobi/agent-range/actions/runs/52041970003): all six required jobs passed, including both Windows PowerShell lanes; previous context/MCP failures did not recur, no root-cause claim; macOS advisory unscheduled.
- [x] H04.3c2a1 [ADR-053](adr/ADR-053-bifrost-private-role-runtime.md): fixed private Python runtime, common role loader and exact canonical staged bytes, Bifrost provider-specific transport/authority/upstream, independent effect file, separate pinned Python image specification. 159/159 combined targeted Linux Python 3.13.5/3.14.11 (ten new); both restricted runtime module subsets import in a clean nine-dependency runtime lock environment on 3.14.11; dependency consistency passed; separate clean runtime process loaded approved Bifrost ingress/upstream roles and denied the LiteLLM role loader. Local ASGI/HTTP stand-in, no real private binding, Docker or vendor qualification.
- [x] H04.3c2a1 Full pinned Linux Python 3.13.5 passed all eight gates, 810/819 regressions (294 tools, 440 backend, 85 frontend; nine skips), packaged smoke passed. Existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain.
- [x] H04.3c2a1 exact hosted [52048725679](https://github.com/infosec-shinobi/agent-range/actions/runs/52048725679): all six required jobs passed; earlier Windows context/MCP failures remain open for diagnosis, macOS advisory unscheduled.
- [x] H04.3c2a2i [ADR-054](adr/ADR-054-bifrost-vendor-config-candidate.md): exact pinned source-schema hash verified and offline schema check passed, provider/model/key-ID allowlists, independent admin secret and intended ephemeral SQLite config store, no log/vector stores or remote catalog URLs; corrected exact db_pings health response. 169/169 targeted Linux Python 3.13.5/3.14.11 (ten new), final exact pinned 2019-09 schema check and new ten tests on both; separate 3.14 process rendered a maximum-length alias staged role, exact schema valid, secret-free config and no role writes. Host-only, no actual vendor qualification.
- [x] H04.3c2a2i Full pinned Linux Python 3.13.5 passed all eight gates, 820/829 regressions (294 tools, 450 backend, 85 frontend; nine skips), packaged smoke passed. Existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain.
- [x] H04.3c2a2i exact hosted [52050301902](https://github.com/infosec-shinobi/agent-range/actions/runs/52050301902): five required jobs passed; Windows PS5.1 tools 294 run with POSIX skips, backend 447 run, one setup error/36 skips: test_approval_facts.ApprovalFactsTests.setUpClass, Guided fixture did not pass. Earlier MCP/context failures did not recur in this run; root cause unresolved. macOS advisory unscheduled.
- [x] H04.3c2a2ii [ADR-055](adr/ADR-055-bifrost-isolated-startup-candidate.md): pinned native launcher and standalone restricted Compose candidate (exact Go builder OCI index and both platform manifest/config hashes verified, no layer/signature proof), bounded private tmpfs, exact local synthetic catalogs, separate admin environment and bounded readiness; 174/174 targeted Linux Python 3.13.5/3.14.11 (five new), native Go 1.27.4 six cases and 22 subtests passed, static amd64/arm64 builds (arm64 unexecuted), separate actual staged maximum-length role interop and exact pinned schema checks passed. No supported launch.
- [x] H04.3c2a2ii Full pinned Linux Python 3.13.5 passed all eight gates, 825/834 regressions (294 tools, 455 backend, 85 frontend; nine skips), packaged smoke passed. Existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain.
- [ ] H04.3c2a2ii/c2b/d: native Windows private ACL qualification remains open. On dedicated Linux Docker 28+ after c2b registration, verify builder/vendor/derived image identities and scans, actual tmpfs owner/size/mount flags/empty startup, no anonymous volume, rejected missing/wrong role and nonempty or persistent storage, config/local catalog loading and fresh SQLite migration, exact health, virtual-key vs admin semantics, no prompt persistence or unintended egress, no retry/fallback effect (source core may grant extra attempts beyond max_retries), cleanup and retained authority. Repeat on Docker Desktop when feasible. Docker unavailable locally. Do not launch raw Compose.
- [x] H04.3c2a2ii exact hosted [52140434496](https://github.com/infosec-shinobi/agent-range/actions/runs/52140434496): five required jobs passed; PS5.1 tools 294 run, one error/33 skips, retirement test_distinct_roles_trace_and_local_boundary, WinError 10053; backend 455 run/36 skips passed. No macOS advisory run.
- [ ] Reproduce latest PS5.1 retirement transport WinError 10053 (python -m unittest tools.test_retirement_lab.RetirementTests.test_distinct_roles_trace_and_local_boundary -v); approval setup, MCP fixture, and context failures remain open. No waiver.
- [x] H04.3c2b [ADR-056](adr/ADR-056-bifrost-registered-deployment.md): explicit provider-bound registered orchestration, v1-compatible registry upgrade, shared scope/authority/daemon lease, exact Bifrost manifest/provider labels, entrypoint/health and tmpfs inventory guards; LiteLLM acceptance explicitly denies Bifrost. 183/183 targeted Linux Python 3.13.5/3.14.11 (nine new), separate CLI init/upgrade and repeat-upgrade denial passed. Controlled fixtures only.
- [x] H04.3c2b Full pinned Linux Python 3.13.5 passed all eight gates, 834/843 regressions (303 tools, 455 backend, 85 frontend; nine skips), packaged smoke passed. Existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain.
- [x] H04.3c2b exact hosted [52152939434](https://github.com/infosec-shinobi/agent-range/actions/runs/52152939434): all six required jobs passed, including PS5.1/PS7. Prior Windows MCP/context/approval/retirement intermittent failures remain open without root-cause claim; macOS advisory unscheduled.
- [x] H04.3d1 [ADR-057](adr/ADR-057-bifrost-acceptance-inventory.md): exact Bifrost v2.9.2 and Python 3.14 base OCI index/manifest/config bytes independently SHA-256 verified for Linux amd64/arm64 and recorded reviewed diff IDs and config. Explicit read-only registered Bifrost preflight/running/cleanup, both bases and role-specific derived image checks, stable identities, sanitized readiness and retained authority. 191/191 targeted Linux 3.13.5/3.14.11 (eight new); controlled fixtures only.
- [x] H04.3d1 full pinned Linux Python 3.13.5: 842/851 regressions (311 tools, 455 backend, 85 frontend; nine skips, zero failures), all eight gates and packaged ASGI smoke passed. Existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain. Standalone CLI unavailable Docker/registration returns sanitized fail-closed result.
- [ ] H04.3d1 actual dedicated Docker 28+ Linux and Desktop acceptance per ADR-057: verify actual base index/config IDs and Docker inspect shapes (including canonical repo names, layer counts, inherited environment and volume metadata), review fresh signature/attestations (Bifrost unverified), builder/derived provenance, pinned base/builder/derived OS and application advisories, actual host/VPN overlap, scoped runtime and cleanup. No Docker or scans available; no claim of image safety. Exact hosted d1 reviewed below.
- [x] H04.3d1 exact hosted [52159134950](https://github.com/infosec-shinobi/agent-range/actions/runs/52159134950): all six required jobs passed, including PS5.1/PS7; prior Windows MCP/context/approval/retirement intermittent failures remain open with no root-cause claim. macOS advisory unscheduled.
- [x] H04.3d2 [ADR-058](adr/ADR-058-bifrost-workload-acceptance.md): separate provider-bound controlled workload/effects trial, exact native denial checks and local storage observation, independent private upstream attempt and dispatch counts, budget, outage/recovery, retirement and retained authority. Controlled local fixtures; H04.3 implementation complete (9/9). Full clean reconstructed Linux Python 3.13.5 candidate: 849/858 regressions (318 tools, 455 backend, 85 frontend; nine skips, zero failures), all eight validation gates and packaged ASGI smoke passed. Final targeted 24/24 on Python 3.13.5 and 3.14.11; seven new Python regression tests. Verified Go 1.27.4 native suite (seven top-level cases), static amd64/arm64 builds (arm64 unexecuted). The initial connector-only reconstruction had all eight gate results pass but failed the overall revision guard (no Git metadata); restored unchanged assets and verified all blob identities, then repeated in a clean local Git candidate with matching revision at both ends. Existing Vite chunk and Starlette/Uvicorn deprecation warnings remain. CLI unavailable Docker and missing protected role material fail closed with sanitized output.
- [ ] H04.3d2 actual independent Docker 28+ Bifrost workload/effects trial per ADR-058, including actual virtual-key inference and management denial, unauthenticated/direct upstream key admission denial, exact response model translation, independent zero denied dispatches and attempts, three/45 reservations and two dispatches, guarded restart, local tmpfs/catalog/SQLite header and retained authority across stop/recreation. Do not reuse LiteLLM acceptance as Bifrost evidence. No Docker here.
- [ ] H04.3d2 broader live acceptance: actual admin positive authentication and alternate direct-key surfaces, failed-upstream retry behavior, remote DNS/egress traffic and absence of prompt storage, actual SQLite migrations and catalogs, cross-scope/rotation/concurrent reservations and credential exclusion; bounded trial does not prove all possible vendor paths. Native Windows ACL, host/VPN and Desktop isolation, image provenance and fresh advisory scans remain outstanding.
- [x] Reviewed H04.3d2 exact hosted [52163810777](https://github.com/infosec-shinobi/agent-range/actions/runs/52163810777): five of six required jobs passed; PS5.1 tools passed (318 run, 55 skips), backend 455 run/36 skips with one failure in `test_context_adapter.ContextAdapterTests.test_real_context_run_and_switch_to_approval` line 154 (second lab approval run status error vs pass); no root-cause claim or waiver. Prior MCP/context/approval/retirement intermittent diagnostics remain open; macOS advisory unscheduled.
- [ ] Reproduce the PS5.1 exact context-to-approval transition regression and collect bounded sanitized runner/evidence status; investigate independently alongside prior MCP/context/approval/retirement fixture failures. Do not weaken the assertion.
- [x] H04.4a [ADR-059](adr/ADR-059-real-route-approval-metering-contract.md): strict private real-route approval/review envelope, exact binding, reviewed request-bound meter upper bound, integer USD micro-unit rounded cost proposals and sanitized plan-only evidence. No actual active authority, reservation, tokenization or transport, no real credentials or paid inference. Clean Linux Python 3.13.5: 859/868 regressions (318 tools, 465 backend, 85 frontend; nine skips, zero failures), all eight validation gates and packaged ASGI smoke passed; targeted 22/22 on Python 3.13.5 and 3.14.11 (ten new). Existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain. Historical Windows job logs independently reviewed: MCP scenario facts setup (real MCP fixture did not pass), approval facts setup (guided fixture did not pass), context/retirement tools WinError 10053 connection aborts, older approval transport and retirement adapter classification failures. Latest context-to-approval backend failure has no recorded underlying transport detail; no common root cause established.
- [x] H04.4b1 [ADR-060](adr/ADR-060-shared-real-model-authority.md) implements explicit additive schema v2 migration, a shared synthetic/real active-generation CAS and permanent tombstones, exact real review binding, scoped opaque workload identity/lifecycle/policy and transactional non-reserving plan observation. No real budget debit, credential resolution or transport. Clean Linux Python 3.13.5: 869/878 regressions (318 tools, 475 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain. Targeted 56/56 each on Linux Python 3.13.5 and 3.14.11 (ten new). H04.4a exact hosted 52186231632 passed five of six required jobs; PS7 tools context private-backend capability/cross-task fixture WinError 10053 connection abort, no common root cause or waiver. macOS advisory unscheduled.
- [x] H04.4b2 [ADR-061](adr/ADR-061-atomic-real-model-reservations.md) implements explicit v3 ledger migration, transactional revalidation and aggregate request/token/cost budget enforcement, private exact reservation correlation and sanitized committed evidence; no reconciliation, key, dispatch or live provider qualification. Clean Linux Python 3.13.5: 881/890 regressions (318 tools, 487 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain. Targeted 68/68 each on Linux Python 3.13.5 and 3.14.11 (12 new). H04.4b1 exact hosted 52198799535 passed all six required jobs including both Windows shells; historical intermittent MCP/context/approval/retirement failures remain open, macOS advisory unscheduled. Local concurrency independently caps requests, tokens and cost, and separate process exit before/after commit verifies rollback/retention.
- [x] H04.4b3 [ADR-062](adr/ADR-062-conservative-real-model-reconciliation.md) implements explicit v4 migration, exact historic reservation/review-bound trusted usage settlement, conservative integer tariff floor, retained uncertainty, permanent request debit, idempotent duplicates and durable scope-wide real-inference incident hold across rotation. No provider usage/dispatch or billing qualification. Clean Linux Python 3.13.5: 895/904 regressions (318 tools, 501 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain. Targeted 82/82 each on Linux Python 3.13.5 and 3.14.11 (14 new). H04.4b2 exact hosted 52210916642 passed all six required jobs including both Windows shells; prior intermittent MCP/context/approval/retirement failures remain open, macOS advisory unscheduled. Independent rows, concurrent settlement and separate process exit before/after commit verified.
- [ ] H04.4b1–b3 actual registered deployment migration, Windows ACL qualification and independently observed provider usage/billing/effects; approved operator incident recovery workflow (no automatic clear). H04.4c/d/e independently qualify scoped credential resolution, destination/TLS, reviewed actual tokenizer/pricing/protocol, validated usage, actual egress and controlled live identity/policy/budget/effect behavior. Actual external calls only with explicit owner consent.
- [x] Reviewed H04.4a exact hosted [52186231632](https://github.com/infosec-shinobi/agent-range/actions/runs/52186231632): Linux 3.13/3.14, PS5.1, control API and audit passed; PS7 tools `test_context_lab.ContextLabTests.test_private_backend_capability_and_cross_task` errored with httpx/httpcore ReadError WinError 10053. Backend gate passed.
- [x] Reviewed H04.4b1 exact hosted [52198799535](https://github.com/infosec-shinobi/agent-range/actions/runs/52198799535): all six required jobs passed including Linux 3.13/3.14, PS5.1/PS7, control API and audit; prior intermittent Windows errors did not recur, no root-cause claim.
- [x] Reviewed H04.4b2 exact hosted [52210916642](https://github.com/infosec-shinobi/agent-range/actions/runs/52210916642): all six required jobs passed including Linux 3.13/3.14, PS5.1/PS7, control API and audit; prior intermittent Windows errors did not recur, no root-cause claim.
- [x] Reviewed H04.4b3 exact hosted [52214210149](https://github.com/infosec-shinobi/agent-range/actions/runs/52214210149): all six required jobs passed including Linux 3.13/3.14, PS5.1/PS7, control API and audit; prior intermittent Windows errors did not recur, no root-cause claim.
- [x] H04.4c1 [ADR-063](adr/ADR-063-scoped-real-model-credentials.md) implements explicit v5 credential claim migration, exclusive scope/generation/route/review-bound private POSIX file provisioning, exact pending authorized reservation revalidation and one-time durable credential resolution, no ambient or plaintext bearer fallback; no destination/TLS qualification, provider dispatch or paid call. Clean Linux Python 3.13.5 candidate: 909/918 regressions (318 tools, 515 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; final same-directory alias hardening rechecked in 14/14 credential tests on both versions. Existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain. Targeted 96/96 each on Linux Python 3.13.5 and 3.14.11 (14 new); seven POSIX-only positive/file fixtures skip on Windows, portable deny and unauthenticated DIY remain. H04.4b3 exact hosted 52214210149 passed all six required jobs including both Windows shells; prior intermittent MCP/context/approval/retirement failures remain open, macOS advisory unscheduled.
- [ ] H04.4c1 actual registered deployment private-root/key mount and OS access checks; reviewed Windows ACL/OS-backed credential resolver (file backend currently fail-closed on Windows), operator secret lifecycle/cleanup; H04.4c2 controlled actual destination/TLS and peer checks, then H04.4d one-attempt protocol integration.
- [x] Reviewed H04.4c1 exact hosted [52218346348](https://github.com/infosec-shinobi/agent-range/actions/runs/52218346348): all six required jobs passed including Linux 3.13/3.14, PS5.1/PS7, control API and audit; prior intermittent Windows errors did not recur, no root-cause claim.
- [x] H04.4c2 [ADR-064](adr/ADR-064-fixed-real-model-destinations.md) implements explicit v6 migration, immutable scope/generation/route-reviewed numeric peer and CA binding, current authorized pending reservation revalidation and one-time durable peer-only attempt, no DNS/proxy/redirect or credential transmission, explicit TLS trust and actual local TCP/TLS peer fixtures. H04.4c local implementation complete; no protocol dispatch or live vendor qualification. Clean Linux Python 3.13.5: 920/929 regressions (318 tools, 526 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain. Targeted 107/107 each on Linux Python 3.13.5 and 3.14.11 (11 new); disposable TLS fixture skips where OpenSSL unavailable. H04.4c1 exact hosted 52218346348 passed all six required jobs including both Windows shells; earlier intermittent MCP/context/approval/retirement failures remain open, macOS advisory unscheduled.
- [ ] H04.4c2 actual named public TLS address/CA review, DNS/egress and OS-level destination enforcement, registered deployment migration and peer/credential independence; H04.4d single actual attempt on same verified socket with reviewed bounded protocol and usage, never reuse a peer-only probe.
- [x] Reviewed H04.4c2 exact hosted [52220183568](https://github.com/infosec-shinobi/agent-range/actions/runs/52220183568): all six required jobs passed, including Linux 3.13/3.14, Windows PS5.1/PS7, control API and audit.
- [x] H04.4d1 [ADR-065](adr/ADR-065-reviewed-real-model-protocol.md) implements a pure, exact reviewed text-only chat request encoder, wire-body-bound meter report, strict bounded response schema and exact reservation/usage correlation; over-bound usage retains an incident candidate without returning text. No tokenization, HTTP dispatch, usage settlement, paid call or live qualification. Clean Linux Python 3.13.5 code candidate: 932/941 regressions (318 tools, 538 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; existing Vite large-chunk and Starlette/Uvicorn deprecation warnings remain. Targeted 108/108 each on Linux Python 3.13.5 and 3.14.11 (12 new). H04.4c2 exact hosted 52220183568 passed all six required jobs including both Windows shells; prior intermittent MCP/context/approval/retirement failures remain open, macOS advisory unscheduled.
- [ ] H04.4d2: independently review actual tokenizer and framing/provider overhead bounds, exact wire-body retention, single durable authorized attempt on verified peer, no redirect/retry/fallback, bounded HTTP framing/deadline, audit observed effects and settle before text release; retain full debit on uncertainty, persistent hold on over-bound usage. Actual provider compatibility, usage semantics and billing not qualified by d1.
- [x] Reviewed H04.4d1 exact hosted [52221906203](https://github.com/infosec-shinobi/agent-range/actions/runs/52221906203): five required jobs passed; PS7 tools test_non_operator_and_non_reviewer_cannot_change_lifecycle in test_containment_lab failed with HTTP read WinError 10053; PS7 backend passed (538 run, 43 skips, no failures/errors). No root-cause claim.
- [x] H04.4d2a [ADR-066](adr/ADR-066-bounded-real-model-http-exchange.md) implements a private fixed HTTP/1.1 POST on the same caller-owned verified peer, bounded unique response headers, exact Content-Length, JSON-only response, one absolute I/O deadline, TLS close notification and no redirects/retries/fallback. Actual controlled loopback HTTP/TLS byte effects observed; no durable joined dispatch, reviewed tokenizer, usage settlement, registered deployment or real provider enabled. Clean Linux Python 3.13.5 code candidate: 943/952 regressions (318 tools, 549 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; existing Vite large-chunk and Starlette deprecation warnings remain. Targeted 119/119 each on Linux Python 3.13.5 and 3.14.11 (11 new). H04.4d1 exact hosted 52221906203 passed five of six required jobs; Windows PS7 tools containment lifecycle authorization fixture WinError 10053 (backend passed), prior intermittent Windows MCP/context/approval/retirement failures remain open without root-cause claim; macOS advisory unscheduled.
- [ ] H04.4d2b: join durable peer/credential attempts and reviewed meter binding to the exact canonical body, revalidate current authority before write, share route deadline, reconcile authenticated response before release, retain reservation on uncertainty or process loss. No external provider dispatch until independently reviewed actual meter/usage/pricing and registered deployment acceptance.
- [x] Reviewed H04.4d2a exact hosted [52229626074](https://github.com/infosec-shinobi/agent-range/actions/runs/52229626074): all six required jobs passed; intermittent Windows failures did not recur, no root-cause claim.
- [x] H04.4d2b1 [ADR-067](adr/ADR-067-joined-controlled-real-execution.md) implements explicit v7 atomic joined credential/peer/body claims, exact reviewed host meter report and current identity/policy revalidation, one same-peer route-bounded send under the authority lock, durable claim-bound settlement and release revalidation. Actual independent loopback HTTP/TLS effects, over-bound scope hold, unavailable settlement and simulated interruption retention; explicit literal-loopback DIY only, no actual tokenizer, external commercial/private API enablement, registered gateway or vendor qualification. Clean Linux Python 3.13.5 code candidate: 959/968 regressions (318 tools, 565 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed; existing Vite large-chunk and Starlette deprecation warnings remain. Targeted 135/135 each on Linux Python 3.13.5 and 3.14.11 (16 new). H04.4d2a exact hosted 52229626074 passed all six required jobs including both Windows shells; prior intermittent Windows MCP/context/approval/retirement/containment failures remain open, macOS advisory unscheduled.
- [ ] H04.4d2b2: independently review actual tokenizer/framing/billed overhead, usage and tariff semantics, bind immutable reviewed meter/adapter selection to the approved route and exact body, explicit commercial and non-loopback DIY opt-in, independent evidence of provider behavior. Do not permit external dispatch just because the controlled local execution component works. H04.4e: process-exit independent effects, registered deployment, Windows credential backend and qualified TLS/egress.
- [x] H04.4d2b1 exact hosted [52231441991](https://github.com/infosec-shinobi/agent-range/actions/runs/52231441991): all six required jobs passed, both Windows shells, Linux 3.13/3.14, isolated API and dependency audit; macOS advisory unscheduled.
- [x] [ADR-068](adr/ADR-068-closed-reviewed-reference-meter.md) H04.4d2b2a implements closed code-defined reference meter and zero-tariff selection, exact Unicode scalar/framing metering before reservation and dispatch, independent response counting, claim-only settlement and scope hold on observed over-bound text; unknown and external adapters denied. Controlled fixture only; actual LLM tokenizer, vendor pricing and external enablement remain open. Clean Linux Python 3.13.5 code candidate a5c574c: 969/978 regressions (318 tools, 575 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed. Targeted real-model 120/120 on Linux Python 3.13.5 and 3.14.11 (ten new). Existing Vite large-chunk and Starlette TestClient deprecation warnings remain.
- [x] Reviewed H04.4d2b2a exact hosted [52237281538](https://github.com/infosec-shinobi/agent-range/actions/runs/52237281538): H04.4d2b2a exact hosted 52237281538: five of six required jobs passed; PS7 tools test_saved_observation_pair_rejects_counter_and_identity_drift returned code 2 instead of 0 (318 run, one failure, 55 skips), backend 575 run/44 skips passed; no root-cause claim or waiver. macOS advisory unscheduled.
- [x] [ADR-069](adr/ADR-069-source-pinned-vllm-context-meter.md): H04.4d2b2b1 implements source-pinned vLLM v0.36.0/TinyLlama revision, full 2,048 context reservation plus requested output, exact text-only codec and token-ID/usage corroboration, closed zero-tariff bearer/TLS literal-loopback profile; mismatches retain or hold scope. Twelve new tests; actual pinned tokenizer asset inspection and independent offline sample counts, controlled TLS effects only. No real LLM or remote/commercial dispatch enabled. Clean Linux Python 3.13.5 code candidate eaf5094: 981/990 regressions (318 tools, 587 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed. Targeted real-model 132/132 each on Linux Python 3.13.5 and 3.14.11. Existing Vite large-chunk and Starlette TestClient deprecation warnings remain.
- [x] H04.4d2b2b1 exact hosted [52239525708](https://github.com/infosec-shinobi/agent-range/actions/runs/52239525708): H04.4d2b2b1 exact hosted 52239525708: all six required jobs passed, including both Windows shells; historical intermittent failures remain open, macOS advisory unscheduled.
- [x] [ADR-070](adr/ADR-070-restricted-private-diy-deployment-authority.md): H04.4d2b2b2 implements explicit v8 immutable scoped private deployment review, distinct closed vLLM/TinyLlama canary profile, literal private/loopback TLS including exact leaf pin, 512-byte canonical body/8192-byte wire and measured 17-ID synthetic Hello preflight, freshness/revocation, atomic deployment-bound claims and independent prompt-ID correlation. Seventeen new tests; actual loopback TLS correct/wrong pin effects, controlled private-peer double only. No actual private-network/vendor qualification or general prompt egress. Clean Linux Python 3.13.5 code candidate 5a23aae: 998/1007 regressions (318 tools, 604 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed. Targeted real-model 149/149 each on Linux Python 3.13.5 and 3.14.11; repeated real TLS positive/wrong-pin 10/10 each. Existing Vite large-chunk and Starlette TestClient deprecation warnings remain.
- [ ] H04.4d2b2b2/H04.4e live qualification: verify exact pinned vLLM release, model/tokenizer/config/artifacts and hard context, image/build provenance and fresh advisory scan, fixed native chat template, no alternate models/adapters/tools/reasoning/multimodal/truncation/remote code, disable prompt logging and verify no unapproved egress; impose a reviewed canonical prompt/wire byte bound and exact compatible local tokenizer or stricter preflight fit gate before general nonloopback prompt enablement; bind explicit private deployment/destination review to active authority, prove TLS/credential and independent actual token usage, nonloopback authorization and failure retention. No actual vLLM server/GPU/Docker/private network interface here. Run the controlled suite using `python -m unittest dashboard.backend.test_real_model_deployment -v` (17 cases; positive TLS tests require POSIX/OpenSSL); then independently inspect actual pinned runtime artifacts/config/weights, certificate DER, no logging/retention, advisory/provenance and source/effect evidence before supplying a private review. On a dedicated owner-controlled private endpoint with explicit consent, register exact destination and review, observe the fixed synthetic canary input IDs and independent attempt/effect counters; prove wrong pin/revoked/expired/wrong generation produce zero application bytes, outage retains worst-case charge, and scope holds survive rotation. Do not send arbitrary prompts until an independently reviewed exact local tokenizer/fit gate and data classification/egress approval exist.
- [x] [ADR-071](adr/ADR-071-commercial-cohere-native-planning.md): H04.4d2b2b3a implements a closed native Cohere Chat V2 planning candidate for the live dated command-r7b-12-2024 model, fixed synthetic Hello, full 128,000-context plus bounded output, public-list tariff and conservative max(billed,total) usage with no cache discount; all paid reservations, key provisioning/resolution, destination registration/probe and dispatch denied pending account-specific authority. Nine new tests; no actual key, commercial traffic, settlement or runtime qualification. Clean Linux Python 3.13.5 code candidate 85c4b87: 1007/1016 regressions (318 tools, 613 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed. Targeted real-model 158/158 each on Linux Python 3.13.5 and 3.14.11. Existing Vite large-chunk and Starlette TestClient deprecation warnings remain. H04.4d2b2b2 exact hosted 52329947807: all six required jobs passed including both Windows shells; historical intermittent Windows MCP/context/approval/retirement/containment failures remain open; macOS advisory unscheduled.
- [x] [ADR-072](adr/ADR-072-commercial-account-review-authority.md): H04.4d2b2b3b1 implements explicit v9 immutable commercial account review and atomic native public destination registration, distinct account meter and integer all-in upper tariff, one route/agent/fixed canary, exact raw/body/approval/credential-reference/peer/ceiling binding, one-hour freshness and permanent revocation/unique consent across scope and generation; current observational planning only, no paid reservations, keys or network. Sixteen new tests; actual local database/CA-context effects, no public TLS or account qualification. Clean Linux Python 3.13.5 code candidate 9f4f7f1: 1023/1032 regressions (318 tools, 629 backend, 85 frontend; nine skips, zero failures), all eight automated gates and packaged ASGI smoke passed. Targeted real-model 174/174 each on Linux Python 3.13.5 and 3.14.11. Existing Vite large-chunk and Starlette TestClient deprecation warnings remain. H04.4d2b2b3a hosted 52333843709: five of six required jobs passed; Windows PS5.1 backend commercial concurrent cap fixture 1 vs 2 reservations (613 run/49 skips); tools passed 318 run/55 skips. Separated concurrent safety from exact saturation by fresh independent requests after contention, no production changes/retry or root-cause claim. Historical Windows fixture issues remain open, macOS advisory unscheduled.
- [x] [ADR-073](adr/ADR-073-joined-commercial-canary-execution.md): H04.4d2b2b3b2 implements explicit v10 joined one-shot commercial canary: owner-bound immutable sealed POSIX key slot, exact account/peer/review/body/cost linked durable single reservation and atomic claims, native /v2/chat on the same CA/SAN/leaf-verified peer, bounded wire and deadline, conservative claim-bound settlement/incident hold and current release revalidation. Twenty-six new tests; controlled actual local ledger, child-exit and loopback TLS substitution effects, no live public peer, commercial key or paid call. H04.4d implementation complete; actual account/provider/egress qualification and general DIY preflight remain open. Clean Linux Python 3.13.5 code candidate 149b780: 1049/1058 regressions (318 tools, 655 backend, 85 frontend; nine skips, zero failures), all eight automated non-Docker validation gates passed; targeted real-model suite 200/200 on Python 3.13.5 and 3.14.11. Existing Vite chunk-size and Starlette TestClient deprecation warnings remain. H04.4d2b2b3b1 exact hosted 52385757449 passed all six required jobs including both Windows shells; former concurrent-cap fixture failure did not recur, historical intermittent issues remain open; macOS advisory unscheduled.
- [x] [ADR-074](adr/ADR-074-offline-native-diy-preflight.md): H04.4e1a implements a distinct offline native DIY preflight-only profile: exact pinned local tokenizer/config bytes, optional version-checked runtime, native template and independent Hello-ID self-check, bounded prompt/body/rendered bytes and full input-plus-output context fit; raw/body/approval-bound private report, no consent, reservations, keys, peers, dispatch or qualification. Twelve new tests including actual local zero-effect authority and controlled tokenizer/template doubles; actual native artifacts/runtime unavailable. Clean Linux Python 3.13.5 code candidate e4b743e: 1061/1070 regressions (318 tools, 667 backend, 85 frontend; nine skips, zero failures), all eight automated non-Docker validation gates passed; targeted real-model suite 212/212 on Python 3.13.5. A separate actual Jinja2 3.1.6 sandbox fixture rendered template-like prompt data literally with a synthetic tokenizer (not native qualification). Local Python 3.14 interpreter unavailable; required hosted gate retained. Existing Vite chunk-size and Starlette TestClient deprecation warnings remain. H04.4d2b2b3b2 exact hosted 52389073155: five of six required jobs passed; PS5.1 backend retirement adapter test_real_retirement_run_and_switch_to_containment returned (error, 2, False) instead of (pass, 0, False). No root-cause claim or waiver; macOS advisory unscheduled.
- [ ] H04.4e1a actual native runtime: independently acquire and hash the pinned tokenizer JSON/config, install and verify optional tokenizers/Jinja artifacts and advisories in an isolated approved environment, validate exact native template/token IDs and context boundary across representative text and actual vLLM response; no real dependencies/artifacts available locally. Python 3.14 local interpreter unavailable in this environment; retain exact hosted gate.
- [x] [ADR-075](adr/ADR-075-general-diy-data-egress-review.md): H04.4e1b1 implements explicit v11 immutable general DIY deployment and one-request data-owner consent, exact locally recomputed native preflight/raw/body/agent/approval/peer/leaf binding, independently reviewed classification (synthetic/public/internal_non_sensitive only), bounded wire review, fresh current scope/lifecycle/policy and atomic destination registration with permanent revocation and unique consent. Eighteen new tests; actual local SQLite and CA parsing, controlled tokenizer/template doubles, no credential, debit, network, dispatch or qualification. Clean Linux Python 3.13.5 code candidate 42526d0: 1079/1088 regressions (318 tools, 685 backend, 85 frontend; nine skips, zero failures), all eight automated non-Docker validation gates passed; targeted real-model suite 230/230. Twenty repeated conflicting-registration/rollback checks passed; separate process observed and revoked the review with durable tombstone and zero debit, dispatch or credential files. Local Python 3.14 interpreter and actual native assets/runtime unavailable; required hosted gate retained. Existing Vite chunk-size and Starlette TestClient deprecation warnings remain. H04.4e1a exact hosted 52433159355: five of six required jobs passed; PS5.1 tools context-lab test_untrusted_identity_and_body_constraints HTTP ReadError WinError 10054 (318 run, one error, 55 skips), backend 667 run, 73 skips, zero failures/errors passed. Historical intermittents remain open; no waiver or root-cause claim; macOS advisory unscheduled.
- [x] [ADR-076](adr/ADR-076-general-diy-sealed-admission.md): H04.4e1b2a implements explicit v12 protected owner-provisioned nonce-sealed POSIX key marker tied to exact data-egress review, independently recomputed native preflight and current authorized one-shot full-context debit (2048 plus requested output; zero API fee), atomic review/key link and shared budget caps. No standalone secret release, network, dispatch or settlement; missing slot after provisioning may retain a full debit, with actual slot validation deferred to joined claim. Fifteen new local tests. Clean Linux Python 3.13.5 code candidate 2a6dba0: 1094/1103 regressions (318 tools, 700 backend, 85 frontend; nine skips, zero failures), all eight automated non-Docker gates and packaged ASGI smoke passed; targeted real-model suite 245/245. Thirty repeated concurrency/rollback/orphan checks passed; an independent OS process observed the exact durable debit, one unique review link and zero dispatch; second admission denied. Local Python 3.14 and actual native assets/runtime unavailable; hosted gate retained. Existing Vite large-chunk and Starlette TestClient deprecation warnings remain. H04.4e1b1 exact hosted 52436801155 passed all six required jobs; historical intermittent Windows fixtures remain open, macOS advisory unscheduled.
- [x] [ADR-077](adr/ADR-077-general-diy-joined-execution.md): H04.4e1b2b implements explicit v12 host-only joined general DIY execution: independently recomputed exact native preflight at claim and dispatch, current authorization and review, sealed POSIX root/slot verification at claim and send, atomic one-shot claims and immutable review/key-bound claim digest, same-socket CA/IP SAN/leaf and complete bounded wire, exact ordered native prompt IDs and usage corroboration, conservative historical settlement and current release revalidation. Thirty-two new tests including actual local TLS correct/wrong leaf and wrong IP SAN, two child-process interruption cases and scope incident after rotation. No actual native runtime, deployed provider, private network or production credentials qualified. H04.4e1 implementation complete. Clean Linux Python 3.13.5 code candidate 6bcee11: 1126/1135 regressions (318 tools, 732 backend, 85 frontend; nine skips, zero failures), all eight automated non-Docker gates and packaged ASGI smoke passed; targeted real-model suite 277/277. Twenty-five repeated concurrency/atomic rollback/actual TLS positive and negative checks passed; two actual subprocess interruptions retained debit and prevented replay. Local Python 3.14 and actual native assets/runtime unavailable; hosted gate retained. Existing Vite large-chunk and Starlette TestClient deprecation warnings remain. H04.4e1b2a exact hosted 52455205559 passed all six required jobs; historical Windows intermittents remain open, macOS advisory unscheduled.
- [ ] H04.4e1b2b live qualification: independently validate actual deployed vLLM TLS peer and hard context, exact native tokenizer/runtime and reported prompt and completion IDs/usage, current deployment and scoped data-owner review, actual owner key scope/isolation, no prompt logging/retention or unapproved egress, real private-network outage/recovery and retained authority. Do not enable unreviewed sensitive data or default inference.
- [ ] H04.4e1 general live qualification: independently verify exact compatible local tokenizer/chat-template and fit including full bounded output; explicit data/egress consent, private runtime/deployment review and scoped general prompt limits. Keep synthetic-only closed canaries distinct; no implicit fallback.
- [x] [ADR-078](adr/ADR-078-real-upstream-controlled-acceptance.md): H04.4e2 delivers the explicit independent registered-owner-review controlled trial for commercial Cohere and general DIY, actual loopback TLS effects and read-only ledger/slot observations, one-shot budget, authorization/isolation, outage/fresh recovery, revocation, missing key, incident and retained history, plus operator acceptance procedures. H04.4 implementation complete (5/5); actual native runtime, account/billing, credentials/egress and private deployment qualification pending. Six targeted tests passed. Full clean Linux x86-64 Python 3.13.5 candidate b77a86a: 1132/1141 regressions (324 tools, 732 backend, 85 frontend; nine skips, zero failures), all eight non-Docker workspace gates and packaged ASGI smoke passed. Three additional independent CLI trials passed. Local Python 3.14 unavailable; hosted gate retained. Existing Vite large-chunk and Starlette TestClient warnings remain. [Operator procedure](architecture/h04-real-upstream-operator-acceptance.md).

- [ ] H04.4 actual operator qualification: independently validate real public CA/SAN/leaf and vendor HTTP/schema, native runtime/artifacts, owner review/account scope, conservative all-in tariff and actual receipts, production credential lifecycle/isolation, private-network deployment, data retention/egress, outage/recovery and history. Windows ACL backend remains unsupported; no live call without explicit scoped owner key, reviewed spend/data consent and exact trusted route. Controlled registration is not deployed runtime qualification.
- [ ] H04.4e/H04.5 commercial account evidence: owner completes fresh account/model/key scope, all-in rates/tax/fees/minimum/rounding/cache/hidden dimensions, account limit, one-shot synthetic data/egress and exact cost consent; independently verify real public peer and account/key/data handling. Do not enable without independently reviewed upper bounds; actual account unavailable in baseline.
- [ ] H04.4e/H04.5 Cohere live acceptance: exact native Chat V2 response and integer billed/total counts (including optional cache and hidden dimensions), actual model identity limitations, rate/rounding/fee reconciliation against owner account, authorized destination and credential isolation; no live network or paid call without owner-provided key and approval.
- [ ] H04.4d2b2b actual provider review: pin model/encoding/template, verify all billed input framing/hidden tokens/output cap and actual usage, tariff incl. rounding and extra fees, immutable adapter and explicit cost/destination consent; deny unreviewed models. Then H04.4e independently observe registered and live effects. No real provider traffic in baseline.
- [ ] Reproduce intermittent Windows context/MCP/approval/retirement/containment fixture errors and collect sanitized diagnostics; macOS advisory nonblocking until January–February 2027 review.
- [ ] H04.3c2b/d actual dedicated Docker 28+ Linux and Desktop: follow ADR-056 explicit provider workflow, verify Docker inspect entrypoint/Cmd/Healthcheck and HostConfig.Tmpfs shapes, actual owner, bounds and mount flags, no anonymous volume, no external network, cross-provider lease and exact-ID cleanup, generation rotation/revocation and retained authority. No Docker available locally. Exact hosted c2b reviewed above.
- [ ] H04.3c–d qualify vendor virtual-key inference vs management behavior, actual response model/fields and /health component shape, no logging/store discovery/egress, exact deployment and UID/volume/lease checks. Local stand-in and host readiness not evidence of vendor compatibility.


- [x] H04.2b1 actual local [workload admission authority](adr/ADR-043-model-workload-admission-authority.md): random opaque credential digest and controlled expiry, independent lifecycle and route policy, exact approval generation/rotation/revocation, actual durable atomic budget and effect counts. 50/50 combined targeted on Linux Python 3.13.5 and 3.14.11 (13 new). Separate real process check: three successful dispatches; reopened process budget-denied with zero dispatches; revoked generation denied a third process with zero dispatches; durable ledger (3,45). No network, exposed ingress or external provider. POSIX owner-only permission assertions; Windows ACL and namespace/volume isolation remain unqualified.
- [x] H04.2b1 full pinned Linux 3.13.5 candidate: all eight gates, 701/710 regressions (261 tools, 364 backend, 85 frontend; nine skips), package smoke passed. No new dependencies, network or Docker.
- [x] H04.2b1 exact hosted main baseline 51876762372: Linux 3.13/3.14 and PS5.1/PS7, isolated API/advisory gates all passed. Previous PS7 tools transport failure did not recur; root cause remains open separately. macOS advisory unscheduled.
- [x] H04.2b2 [local ingress and fixed gateway transport](adr/ADR-044-local-model-http-ingress.md): actual loopback HTTP with separate service/workload credentials, independent dispatch counts and ledger, explicit deny/timeout/oversize/no-proxy/no-redirect cases, cancellation and bounded concurrency. 63/63 combined targeted on Linux Python 3.13.5 and 3.14.11 (13 new). Full pinned Linux 3.13.5 candidate passed all eight gates, 714/723 (261 tools, 377 backend, 85 frontend; nine skips), packaged smoke passed. No real LiteLLM or Docker.
- [x] H04.2b2 exact hosted baseline 51883294235 reviewed: five required jobs passed; PS7 tools `test_distinct_roles_trace_and_local_boundary` (retirement) HTTP WinError 10053, backend 377 tests with five skips passed. No root-cause claim, no waiver; macOS advisory unscheduled.
- [x] H04.2c1 [protected local profile staging](adr/ADR-045-scoped-model-profile-staging.md): actual role files and distinct gateway/upstream keys, POSIX ownership/link and permissions, one scoped authority/root binding, explicit CAS and revocation, missing/swapped authority and partial stage refusal, no model/network or launch. 74/74 combined targeted Linux 3.13.5/3.14.11 (11 new). Separate-process CLI init/stage/verify/approve/revoke passed; revoked generation reapproval denied. Full pinned Linux 3.13.5 candidate passed all eight gates, 725/734 (261 tools, 388 backend, 85 frontend; nine skips), packaged smoke passed.
- [x] H04.2c1 exact hosted baseline 51885970230: all six required jobs passed; native Windows staging remains denied until private ACLs can be validated. PS7 prior abort did not recur; no cause claim. macOS advisory unscheduled.
- [x] H04.2c2a [private runtime and static Compose candidate](adr/ADR-046-private-model-runtime-candidate.md): fixed private literal addresses, exact peer/Host, staged role mounts, exact approved generation, private readiness without dispatch, vendor wrapper config fixed synthetic-only with telemetry/retry/fallback disabled by intent. Pinned Dockerfile bases, locked host subset, three internal networks only and no published ports; 84/84 combined targeted Linux 3.13.5/3.14.11 (10 new). Fresh 3.14 nine-package runtime lock/install/import consistency passed. Full pinned Linux 3.13.5 candidate passed all eight gates, 735/744 (261 tools, 398 backend, 85 frontend; nine skips), packaged smoke passed. No actual Docker/Compose CLI or image execution.
- [x] H04.2c2a exact hosted baseline 51887317470: all six required jobs passed, macOS advisory unscheduled.
- [x] H04.2c2b [registered deployment orchestration](adr/ADR-047-registered-model-deployment.md): controlled Docker CLI/inventory fixture, durable registry/lease, generation/root/daemon and role ownership checks, isolated Docker 28+ network config, overlapping local network and unknown ownership denied, exact-ID cleanup, scoped readiness without model calls or budget reset. 97/97 combined targeted Linux Python 3.13.5/3.14.11 (13 new); full pinned Linux 3.13.5 candidate passed all eight gates, 748/757 (274 tools, 398 backend, 85 frontend; nine skips), packaged smoke passed; separate-process CLI init passed, repeated init and Docker-unavailable registration denied; no actual Docker.
- [x] H04.2c2b exact hosted baseline [51892402572](https://github.com/infosec-shinobi/agent-range/actions/runs/51892402572): all six required jobs passed; macOS advisory unscheduled.
- [x] H04.2d1 [read-only acceptance inventory](adr/ADR-048-model-acceptance-inventory.md): fixed phase checks, exact local pinned image config/platform, image/entrypoint/command/layer relationship, normalized readiness and retained scope binding; 110/110 combined targeted Linux Python 3.13.5/3.14.11 (13 new), missing-Docker CLI nonzero with no qualification; controlled Docker fixture only.
- [x] H04.2d1 pinned Linux 3.13.5 full validation all eight gates, initial 760/769 (286 tools, 398 backend, 85 frontend; nine skips). The final same-daemon empty-resource lease guard changes only the tools harness; full tools suite rerun 283/287, combined final coverage 761/770, no failures. Both final targeted Python suites passed 110/110; packaged ASGI smoke passed. Existing Vite size and Starlette TestClient deprecation warnings remain.
- [ ] H04.2d1 exact hosted baseline [51895222357](https://github.com/infosec-shinobi/agent-range/actions/runs/51895222357): five required jobs passed; Windows PS5.1 backend `test_scenario_facts.ScenarioFactsTests.setUpClass` “Real MCP fixture did not pass,” 394 tests/one setup error/18 skips, tools 287/27 skips. Setup suppresses native runner output and discards the returned run/report; hosted log exposes only the assertion. Reproduce on PS5.1 with `python -m unittest dashboard.backend.test_scenario_facts -v` and `python -m tools.run_mcp_lab`; preserve sanitized native result/observations and diagnose without extending timeouts or blind retries. No root-cause claim, no waiver. macOS advisory unscheduled.
- [ ] H04.2d1 actual Docker/image acceptance: follow ADR-048 on isolated Linux Docker 28+; repeat Cosign signature verification, verify tool/version and fresh Trivy DB, scan exact base and derived image IDs, run preflight/running/cleanup, review all actual image/daemon field shapes and UID mapping; no scan or Docker here. Observe host/VPN overlap separately and never treat phase pass as security qualification.
- [x] H04.2d2 [controlled workload/effect harness](adr/ADR-049-synthetic-workload-acceptance.md): four-role registered opt-in candidate, no-mount workload, private process epoch/count, exact-ID trial and retained authority check; controlled real loopback HTTP/SQLite and Docker inventory fixture. No actual vendor or Docker. 117/117 targeted Linux Python 3.13.5/3.14.11 (7 new), full pinned Linux 3.13.5 all eight gates, 768/777 (294 tools, 398 backend, 85 frontend; nine skips); final tools rerun 290/294 and final workload tests 7/7 on each interpreter; packaged smoke passed.
- [x] H04.2d2 exact hosted baseline [51916474542](https://github.com/infosec-shinobi/agent-range/actions/runs/51916474542): six required jobs passed (Linux 3.13/3.14, PS5.1/PS7, isolated API and advisory). Earlier PS5.1 MCP setup failure did not recur; root cause remains open. macOS advisory unscheduled.
- [ ] H04.2d2 actual Docker trial on isolated Linux 28+: complete ADR-048 base/derived provenance and scan, run ADR-049 explicit budget-consuming trial, verify two upstream dispatches/three reservations and identity retirement, confirm actual gateway failure/recovery and scoped direct-slot isolation. Record before/after stop/recreate retained budget and exact generation; assess actual host/VPN/WSL/Desktop and external reachability separately. Actual Docker, signature/advisories and vendor translation unqualified. H04.2 implementation complete; awaiting live acceptance, H04.3 independent.
- [ ] H04.2d actual operator workflow: execute registered init/register/start/status/stop on local Docker Engine 28+ (Linux/WSL/Desktop separately); verify exact inspect schema/options and Compose CLI, actual owner UID/GID mapping, host/VPN subnet overlap, isolated host/bridge and external egress, no unauthorized network members, actual readiness, outage and cleanup. Vendor master key privileged; actual inference-only capability remains unqualified.
- [ ] H04.2c2b–d: consume role-scoped material with non-root runtime ownership, trusted deployment registration preventing duplicate roots, no broad mounts, fixed private addressing, isolated networks and readiness. Validate actual Docker/WSL/Desktop ownership; no rollback/restore or reinitialization to reset budgets.
- [ ] H04.2c2–d: deploy bounded ingress and separately qualify fixed private service addressing using the one approval authority; do not expose trusted prepared requests or admin methods. Verify service credentials are separate and not agent-accessible, actual credential expiry/revocation, generation and request-window persistence through process/container replacement and concurrent admissions; Windows private ACL qualification. Do not reuse Lab 01 tool audience/policy as model authorization; separately qualify any OIDC/OPA adapter. Verify in-flight reservation semantics and no refund/reset on ambiguous failure.

- [x] H04.2a candidate [pin](../infrastructure/model-gateway/litellm.release.json): actual GHCR public OCI index, Linux AMD64 and ARM64 manifests and config bytes SHA-256 matched the recorded digests; declared non-root user, entrypoint and exposed ports verified. Exact Cosign v3.1.7 signature passed for vendor workflow identity/issuer, claims and transparency log; verifier executable matched official immutable release asset digest. Local synthetic HTTP fixture targeted tests pass: `python -m unittest dashboard.backend.test_synthetic_model_upstream -v` (10/10). Actual loopback Uvicorn positive/negative effects plus bounded ASGI timeout/overrun checks. Not an agent-facing ingress or provider qualification.
- [x] H04.2a combined targeted 37/37 on Linux Python 3.13.5 and 3.14.11; full pinned Linux 3.13.5 candidate all eight gates, 688/697 (261 tools, 351 backend, 85 frontend; nine opt-in skips), packaged ASGI smoke pass. No new requirements or default service changes.
- [x] Reviewed H04.2a exact hosted main baseline 51875430359: five required jobs pass; PS7 existing MCP tools transport error remains open (F05 above), backend including new fixture tests passed. macOS advisory unscheduled.
- [ ] H04.2b–d: repeat exact 1.115.1 OCI signature verification at deployment, and run pinned image OS/application advisory scan; inspect actual image commands/entrypoint, architecture and database/storage dependencies, no unnecessary services; confirm exact request translation, no retries/fallback, telemetry disabled and fixed readiness. Docker unavailable for H04.2a; no layers run. Cosign exact signature verification passed. Implement and qualify agent ingress and isolated gateway/upstream access before enabling the profile, protected credential and ledger generation lifecycle, independent backend counts, actual failure/recovery and cleanup. Do not infer compatibility from synthetic direct HTTP.

- [x] H04.1 actual offline fixture targeted tests on Linux Python 3.13.5 and 3.14.11: `python -m unittest dashboard.backend.test_model_gateway_contract dashboard.backend.test_model_provider -v` — 27/27, including 15 new fixture tests. Exact scoped H03 authorization, fixed response, byte-unit limits, independent dispatch counts and durable SQLite effects, concurrent reservations, reopen, missing/corrupt/busy storage, no silent reset/retry and no network. [ADR-041](adr/ADR-041-offline-synthetic-model-provider.md).
- [x] H04.1 full pinned Linux x86-64 Bash candidate on Python 3.13.5, Node 24.24.0/npm 11.21.3: all eight gates pass, 678/687 regressions (261 tools, 341 backend, 85 frontend; nine opt-in skips), packaged ASGI smoke passes. Initial venv lacked pip; installed it and reran full validator successfully. Separate real two-process check: first process dispatches three, reopened process denied with zero dispatches; independent SQLite query retains three requests/45 reserved byte units. No Docker, actual gateway or desktop claim.
- [x] H04.1 exact hosted main baseline passed (run 51727453539 above): all required Linux 3.13/3.14 and Windows PS5.1/7 lanes and isolated control API/audit completed successfully; macOS advisory remains nonblocking. No real provider or Docker claim.
- [ ] H04.2/H04.3 qualify protected approval-generation ledger ownership across actual container restart and recreation; bind to the same trusted generation, refuse missing state and verify independent request counts, concurrent reservations and no direct agent access. H04.1 trusted local file lifecycle does not protect against deliberate host-owner tampering or re-provisioning. Actual ingress authentication, provider transport timeouts and network isolation not implemented by H04.1.

- [ ] Exact H03 [run 51647647891](https://github.com/infosec-shinobi/agent-range/actions/runs/51647647891) reviewed: Linux 3.12/3.14 and Windows PS5.1 each 587/593 (257 tools, 264 backend, 72 frontend; six skips), service and advisory jobs successful. Windows PS7 tools 257/4 skips, backend 261 run/one setup error/two skips: `test_retirement_facts.RetirementFactsTests` setup “Native retirement fixture failed”; frontend 72 pass. Diagnose native run and independent observations, do not waive or assume Python cause. macOS tools 257/4 skips; backend deadline with last observed unittest start `test_multi_lab_history.MultiLabHistoryTests.test_composite_identity_and_keyset_pagination` (not a result or causal diagnosis); frontend 72 pass. Both failed artifacts uploaded. Previous F05 run 51462238653 macOS rerun cancelled. Reproduce on the selected runtime floor and review exact new hosted results; do not extend deadlines or retry failures blindly.
- [x] H03 targeted contract tests: `python -m unittest dashboard.backend.test_model_gateway_contract -v` — 12/12 pass on Linux Python 3.12.16, no networking, new dependencies or real credentials. Roadmap snapshot check passes.
- [ ] H03 exact main commit full pinned baseline: `python -m tools.validate_workspace` after pinned Python install and `npm ci` in dashboard/frontend. Verify all eight gates and both Python suites (12 additional backend tests over F05.2d); historical H03 3.12/3.14 results are recorded above; review the new 3.13/3.14 candidate and full matrix, plus service/advisory checks and artifacts. The H03 session had a connector-only subset, no full baseline claim. F05.2d run 51462238653 attempt 2 six completed successes and macOS in progress at review; a new main push may supersede it. No manual Docker workflow runs in returned repository run list.
- [ ] H04 separately pin and build each provider profile with synthetic upstream, then verify actual ingress identity, bound policy verdict, secret-reference resolution, total budget reservation/reconciliation with restart and concurrent calls, deadlines, fail-closed outage, egress allowlist, DNS/TLS/redirect handling, cross-environment and direct bypass denial. H03 only checks declarative limits and syntax; it provides no enforcement or deployment.
- [ ] H05/I08 review safe local settings, apply/restart, approval window, isolated developer access and raw-secret exclusion from all exports and observed evidence; verify no model required by core flows.

## System requirements and sizing

- [ ] Qualify each applicable [sizing tier](system-requirements.md) on fresh pinned hosts/VMs. Record actual CPU/RAM, OS/arch, Docker VM allocation, free disk before/after image pulls and builds, startup times, peak memory/CPU, scenario pass/cleanup and evidence growth. Native and Lab 01 tiers first, then concurrent Free Lab and optional model gateways after H04; revise estimates based on observations. No hardware measurements have been collected yet.

## Live provider acceptance (H04–H05 / I08)

- [ ] After implementation, opt in to one commercial test model with an owner-provided scoped key and one DIY/self-hosted test endpoint (authenticated when configured). Verify authorized agent routing, denied unapproved routes, invalid/revoked credentials, unreachable upstream, bounded request/token budgets, destination isolation, consent and no silent fallback. Record pinned versions and sanitized results only; never collect raw keys, prompts containing sensitive data or provider billing details in shared evidence. Synthetic CI remains offline; run actual calls only with owner consent and a defined cost budget.
