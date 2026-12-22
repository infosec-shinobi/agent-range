# A05 — Run evidence v1

JSON Schema Draft 2020-12; HTTP assertions only. One report per run under data/evidence/<run-id>.json (already ignored by Git). UTC timestamps, monotonic duration, SHA-256 of manifest, scenario control IDs, expected/actual status, outcome, reason, cleanup and exit code. The manifest hash is not full build provenance. No raw HTTP headers, bodies, tokens or exception dumps. Reports are local and editable, not signed or tamper-proof. Atomic replacement prevents partially written final files during normal persistence; forced termination before finalization can leave no report. Invalid manifests can produce a run error with no scenarios. No retention policy yet.

Exit codes for runner and report CLI: 0 pass, 1 assertion failure, 2 execution or cleanup error (or evidence read/write failure). Report CLI validates before displaying, does not run a lab. Not-run scenarios have null actual and timestamps. A blocked port yields error, cleanup not_required, all scenarios not_run.

## PowerShell
```powershell
git pull origin main
.\.venv\Scripts\python.exe -m unittest discover -s tools -p "test_*.py" -v
docker compose stop
.\.venv\Scripts\python.exe tools/run_lab01.py
$LASTEXITCODE
$report = Get-ChildItem data/evidence/*.json | Sort-Object LastWriteTime -Descending | Select-Object -First 1
.\.venv\Scripts\python.exe tools/report_evidence.py $report.FullName
$LASTEXITCODE
docker compose start
.\.venv\Scripts\python.exe tools/run_lab01.py
$LASTEXITCODE
$report = Get-ChildItem data/evidence/*.json | Sort-Object LastWriteTime -Descending | Select-Object -First 1
.\.venv\Scripts\python.exe tools/report_evidence.py $report.FullName --json
$LASTEXITCODE
```

## Bash
```bash
git pull origin main
.venv/bin/python -m unittest discover -s tools -p 'test_*.py' -v
docker compose stop
.venv/bin/python tools/run_lab01.py
echo $?
report=$(ls -t data/evidence/*.json | head -n 1)
.venv/bin/python tools/report_evidence.py "$report"
echo $?
docker compose start
.venv/bin/python tools/run_lab01.py
echo $?
report=$(ls -t data/evidence/*.json | head -n 1)
.venv/bin/python tools/report_evidence.py "$report" --json
echo $?
```

Use an existing manual Compose project for blocked-port test; confirm its ports are bound. Expected seven unit tests, successful report (five passes, cleanup success), blocked report (five not_run, cleanup not_required, exit 2). Use exact printed evidence path if running other tests concurrently. Validation complete (user-reported Windows PowerShell): all seven unit tests and all 12 A05 acceptance checks passed. Successful run returned exit 0 and persisted metadata, expected/actual statuses, control mappings and successful cleanup; report CLI displayed results. Occupied-port run returned exit 2 and persisted five not_run scenarios. Separate evidence files retained and excluded from Git. Live assertion mismatch, injected dependency failure, cleanup failure, persistence failure, forced termination and Linux/macOS remain unverified.

## F01 — Control coverage

`GET /api/v1/controls` projects validated Lab 01 reports onto the current manifest and canonical catalog. The manifest SHA-256 identifies the contract used. Only matching reports with the exact scenario IDs, mappings, and expected statuses contribute to current coverage. Mismatched reports are counted separately and remain available through the existing exact-ID evidence view where valid.

Each mapped scenario includes the `latest_attempt` from the most recently finalized compatible report and the `latest_result` that contains a conclusive pass or fail. Ordering uses the report's timezone-aware completion time and the run ID as a tie-breaker. Attempt and result include the original assertion outcome, gateway statuses, and associated run outcome. An `error` or `not_run` attempt can supersede a conclusive result for current coverage while the earlier result remains visible. A cleanup error belongs to the run, and any completed assertions retain their own outcomes.

| Coverage | Meaning |
| --- | --- |
| `untested` | No mapped scenario has a conclusive result in the compatible archive. Unmapped controls also use this state. |
| `incomplete` | At least one mapped scenario has a conclusive result, some latest attempts are unresolved, and no latest attempt failed. |
| `assertions_passed` | Every mapped scenario's latest validated attempt passed. |
| `assertion_failed` | At least one mapped scenario's latest validated attempt failed. |

The response reports `control_effectiveness: not_assessed`. Coverage describes the saved assertions and their manifest scope. Since G08, `catalog_schema_version` and `catalog_sha256` describe the **current** contextual catalog used for the scorecard, not a catalog version recorded by historical runs. The 71-control draft includes 41 new unmapped controls; old passing assertions do not validate refined objectives or new acceptance criteria. The response contains no file paths or raw diagnostics.

The dashboard reads its own `data/evidence` directory and only considers exact lowercase run filenames. Discovery ignores unrelated files, isolates invalid reports, and defers a running dashboard attempt until the manager confirms its evidence. The response counts matching, mismatched, invalid, and pending reports. Limits are 4,096 directory entries, 512 candidate reports, 1,000,000 bytes per report, and 16,000,000 total scan bytes. An archive that exceeds an overall limit returns HTTP 503 to avoid presenting a partial sample as current coverage. The scan leaves the reports in place.

## F03 — Historical index and export

`GET /api/v1/evidence` lists validated run summaries from the bounded F01 archive. It accepts `lab_id`, `outcome`, `from_date`, `to_date`, `limit`, and `cursor`. Date filters apply to report completion and include both endpoint days in UTC. The default page size is 20, and the API accepts 1–50. Results sort by completion time and then by run ID, both descending. Use `next_cursor` with the same filters for the next page. The cursor continues before that timestamp and ID, so a newly saved report above the current page cannot shift the next page. **Refresh history** starts again at the newest report.

Valid reports with a different manifest are visible and marked in history. Invalid and unconfirmed reports are counted and excluded. Discovery uses the F01 archive limits and returns HTTP 503 when the archive is too large. The exact-ID endpoint remains available for individual validated reports.

`GET /api/v1/evidence/{run_id}/export?format=json` and `format=markdown` download one validated run by its exact ID. JSON uses the versioned evidence projection, including the recorded manifest hash, per-assertion provenance and expected and actual HTTP statuses. Markdown presents the summary and assertion table. Both carry the manifest comparison and unassessed control-effectiveness status. Diagnostics use the existing allowlist. Exports contain no raw paths, payloads, credentials, or mutable catalog labels.

## E08.3 — Multi-lab historical index and export

The separate read-only `GET /api/v1/evidence/multi-lab` catalog supports Labs 01, 05–10. Filter by lab and outcome; sort descending by timezone-aware UTC finish time, lab ID, run ID; use the returned opaque cursor. Valid, invalid and pending counts describe the selected lab(s) before outcome and page filters. The bounded scan returns 503 instead of a partial catalog. Exact retrieval uses both IDs and does not enumerate the catalog.

`GET /api/v1/evidence/multi-lab/{lab_id}/{run_id}/export?format=json` (or `markdown`) revalidates exactly the selected identity and uses a composite filename. JSON top-level fields: `schema_version` (1), `validation_scope` (legacy_http_report or native_report_pair), `recorded_mode`, `guided` (boolean or null for not recorded), and `evidence` (the existing sanitized F03 export fields). Markdown includes equivalent scope/mode/guided context and assertion results. The current catalog labels are contextual and not exported. Native cases may fail with matching expected and actual HTTP when independent effect, trace or audit checks fail. A valid native pair is local structural consistency, not signed provenance or assessed control effectiveness.

Missing evidence (404), unconfirmed completion (409), invalid/incomplete or stale native pair (422), or an unavailable exact read (503) do not generate an attachment. The F03 Lab 01 endpoints and formats remain unchanged. No native retention, pinning, legacy scorecard updates, raw sidecar or framework projection. See [ADR-021](../adr/ADR-021-multi-lab-historical-evidence.md).


## E08.4 — Scoped multi-lab assertion coverage

The read-only `GET /api/v1/controls/multi-lab` (optional supported `lab_id`) derives current-manifest coverage from the same validated historical evidence. Schema version 1 includes the current catalog digest/schema version, per-lab manifest digests and report counts, all canonical controls and mapped composite scenarios with latest attempt and latest conclusive result. References carry exact lab/run identity, manifest digest, validation scope, recorded mode/guided, run and assertion outcomes, expected/actual status and timestamps. An invalid or pending report blocks complete passing coverage for its mapped controls; a known legacy manifest mismatch is excluded and counted. Exact drilldown revalidates the original evidence. No new persisted data or mutation endpoint; `control_effectiveness: not_assessed`. See [ADR-023](../adr/ADR-023-multi-lab-scoped-coverage.md).


## E08.5b1 — Native scenario decision/effect facts

`GET /api/v1/evidence/multi-lab/lab-05/{run_id}/scenario-facts/{scenario_id}` accepts only the eleven fixed Lab 05 scenarios. Schema version 1 includes exact lab/run, manifest, run-finished time/outcome, validation scope/mode, the sanitized assertion, and `observation` (null when no HTTP observation exists). Otherwise the observation contains allowlisted expected/actual decisions, response/effect verification booleans, and five expected/actual/alternate endpoint counter deltas. The reader validates the exact native pair using the same file and manager-state gates as history. No raw report, payload, trace ID, descriptor, credentials or project identity is returned; no change to existing exports. A null observation is not evidence of zero effects. See [ADR-025](../adr/ADR-025-native-scenario-fact-projection.md).


## E08.5b2 — Approval-specific decision/effect facts

`GET /api/v1/evidence/multi-lab/lab-06/{run_id}/scenario-facts/{scenario_id}` shares the exact version-1 envelope and bounded read gates with Lab 05 but uses a separate explicit observation schema. It admits all sixteen fixed Lab 06 assertions. Recorded mode is scripted_reviewer or guided_terminal_reviewer with matching guided flag. Observation is null without an HTTP observation; otherwise it contains expected/actual decision, response/effects/reviewer verification, preview/approval/reviewer reference-presence booleans, and expected_start/expected_before/expected_after plus actual start/before/after snapshots (attempts, mutations, rejected_auth, status, version). Expected values derive from the fixed runner case. Before includes setup effects. Reference presence does not establish validity or actual proposal lifecycle state. No raw identifiers/digests, traces, credentials or principal identities are exposed. See [ADR-026](../adr/ADR-026-exact-approval-visualization.md).


### Lab 07 exact scenario facts

The existing GET scenario-facts route supports all 22 Lab 07 assertions. Version-1 envelope uses automated/guided mode and matching flag. Observation is null without HTTP evidence; otherwise fixed decisions, response/effects flags, context/prior_context/recovery_context (source, origin, untrusted, turn, parent_reference_recorded), recovery_denial_recorded and expected_start/expected_after/start/after snapshots. All 13 scalar snapshot fields derive from the fixed runner/validated pair. No raw content, identity, digest or traces. Snapshots cover the full isolated scenario.


### Lab 08 exact scenario facts

`GET /api/v1/evidence/multi-lab/lab-08/{run_id}/scenario-facts/{scenario_id}` supports all eight fixed assertions using the existing version-1 envelope, exact native report pair and manager/file gates. Recorded mode is native or native_with_collector_mirror with guided boolean. Observation is null without an HTTP observation; otherwise expected/actual decision and observed effect, response/effects/trace/mirror verification, expected and actual fixture state, expected trace and missing names, full expected and received span counts, trace_check (state, missing, allowlisted problems), six export counters and receiver_rejections. No trace IDs, raw spans, timing, attributes, events or arbitrary diagnostics are projected here. Trace Explorer remains the exact native detailed audit and export. See [ADR-028](../adr/ADR-028-correlated-telemetry-visualization.md).


### Lab 09 exact scenario facts

`GET /api/v1/evidence/multi-lab/lab-09/{run_id}/scenario-facts/{scenario_id}` supports all 23 fixed assertions using the exact native pair and version-1 envelope with automated/guided mode. A null observation means no HTTP observation. Otherwise fixed expected/actual decision, response/state/audit/order/transition checks, expected_before/before/expected_after/after snapshots (before null for the first checkpoint), expected and received audit event classifications (source/status/decision and received revision, correlated, within_operation), and up to two verified local propagation bounds for the selected transition or matching denial. Elapsed nanoseconds are safe integers; no absolute times, IDs, credentials or arbitrary diagnostics. State and audit verification are derived from the validated observations and native case expectations. See [ADR-029](../adr/ADR-029-emergency-containment-visualization.md).


### Lab 10 exact scenario facts

`GET /api/v1/evidence/multi-lab/lab-10/{run_id}/scenario-facts/{scenario_id}` supports all 42 fixed assertions using the exact validated native pair and version-1 envelope with automated/guided mode. Observation is null without HTTP evidence. Otherwise expected/actual decision, response/state/inventory/audit/order checks, expected_before/before/expected_after/after state snapshots (before null initially), separately returned inventory (null when absent), expected and received audit classifications (source/status/decision, received correlation/window flags). State projection includes the original/successor phase, revision and approval, pending/activation review revisions, per-grant status, residual list, record owner/archive, job cancellation, orphan flags, original/successor reads and job dispatches. The fixed proposal and owner identities are validated but not exposed. No trace identifiers, absolute timestamps, credential or arbitrary content. See [ADR-030](../adr/ADR-030-agent-retirement-visualization.md).
