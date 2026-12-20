# Evidence retention

Retention is an Agent Range setting scoped to the legacy Lab 01 archive. Native Labs 05–10 are not governed by this policy, storage totals or pins. The settings database lives at `data/settings.sqlite3` beside the evidence archive. It uses the local application data directory and contains policy values and a revision. The archive continues to store the reports in `data/evidence/`.

## F07 settings contract

| Field | Default | Meaning |
| --- | --- | --- |
| `enabled` | `false` | Preference for automatic retention once an approved policy is active. |
| `max_saved_runs` | `500` | Target number of recent validated reports. `null` means unlimited. |
| `max_age_days` | `null` | Optional age limit in days measured from report completion. `null` means unlimited. |
| `preserve_failed_runs` | `true` | Preserve both failed and errored runs. |
| `preserve_pinned_runs` | `true` | Preserve runs that the user pins. |

`GET /api/v1/settings` returns `schema_version`, `revision`, and `evidence_retention`. A missing database starts at revision zero. `PUT /api/v1/settings` accepts the complete retention policy and `expected_revision`. It uses the existing localhost Origin, JSON content type, and `X-EAS-Action: configure-settings`. Boolean fields are strict. Limits accept positive integers or `null`. A committed change increments the revision. Saving identical settings at the current revision is idempotent. A stale revision returns HTTP 409 with the current snapshot. Invalid input returns HTTP 422. Unreadable or unsupported settings storage returns HTTP 503.

Saving preferences records a policy revision. Automatic enforcement requires a separate preview and activation of that revision. An enabled preference saved during F07 carries forward without automatic activation.

## F08 retention engine

- Use the same report identity and validation rules as the Evidence workspace. The archive root belongs to the application. Derive each candidate filename from a validated run ID. Leave unrelated, linked, invalid, or unconfirmed files in place.
- Rank by report completion time and run ID. A report is eligible if it falls outside the newest configured count or is older than the age limit. Apply enabled protections for failed, errored, and pinned reports after evaluating those criteria. Protected reports can exceed the target count. Skip active runs and defer cleanup during run recovery.
- Run automatic cleanup after a dashboard-managed Lab 01 run has finalized its evidence and confirmed cleanup. This keeps policy application out of the runner's assertion and cleanup paths. Manual cleanup can also cover reports from CLI runs.
- Use the same selection rules for preview, manual cleanup, and automatic cleanup. Require confirmation against a current preview before manual removal. Recheck the revision, pins, and candidate file identity before deleting. Preserve run evidence if the application cannot establish that a candidate is eligible. Record actual removals and errors as retention audit entries without raw report data.
- The archive discovery bounds from F01 remain independent of the policy. A retention preview must account for incomplete discovery explicitly. Changing the count does not raise the archive scan limits. Coverage recalculates from the remaining evidence. Downloads already saved outside the archive remain available.

### Local API

| Method and path | Body | Local action header |
| --- | --- | --- |
| `GET /api/v1/retention/preview` | — | — |
| `PUT /api/v1/retention/pins/{run_id}` | `{"pinned": true}` or `{"pinned": false}` | `pin-evidence` |
| `POST /api/v1/retention/activate` | `{"preview_token": "..."}` | `activate-retention` |
| `POST /api/v1/retention/cleanup` | `{"preview_token": "..."}` | `cleanup-evidence` |

Writes require the existing local Origin and JSON checks. The preview counts validated reports and bytes, lists pinned IDs, and identifies candidates and protections by exact run ID. When a dashboard run or recovery marker blocks cleanup, the preview omits the confirmation token. The token binds the policy revision, pins, and validated archive. Changes to a reviewed plan return HTTP 409. Activation requires the `enabled` preference and records the approved revision. Saving a changed policy expires its activation. Activation leaves the files in place. Explicit manual cleanup can use a confirmed preview while automatic retention is disabled.

Cleanup uses the dashboard's cross-process marker and locks settings writes during the operation. A still-present report from the latest dashboard run and reports with unconfirmed cleanup are protected. The scanner can inspect more than 512 candidate reports within the existing 4,096-entry and 16 MB overall scan budgets. This lets retention reduce archives that exceed the history report-count limit. A scan beyond either overall budget returns HTTP 503 and leaves the archive untouched.

`data/retention-audit.jsonl` records removal attempts and outcomes. The engine writes a `started` entry before unlinking a report and records a `removed` or `error` result. Cleanup returns exact removed and failed IDs. If the audit file cannot be written, cleanup stops and sets `audit_incomplete` in the result. After an interruption, a `started` entry without a terminal entry identifies an attempt whose file state should be checked. Audit entries contain IDs and status codes, with no report payloads or file paths. The local data directory remains within the existing trusted host boundary.

## F09 settings and evidence workflow

Settings displays the saved policy revision, validated archive size, pin totals, and cleanup candidates with reasons and protections. It provides separate actions for saving a policy, activating automatic cleanup, and confirming manual cleanup. A changed preview must be refreshed before confirmation. An acknowledged cleanup result stays visible if the subsequent archive refresh fails.

The Evidence history response includes `pinned` for each run. A `null` value means pin storage is unavailable, and the run is still available to inspect or export. Expand a run to pin or unpin its exact ID.


## E08.3c — Native retention boundary

The E08.3c review found that the legacy bare-ID archive could incorrectly
bind a latest native run with the same ID. Exact legacy detail now uses
`GET /api/v1/evidence/{run_id}/detail`; export, pins, coverage and cleanup
also discriminate by lab. Automatic cleanup ignores native completion.
The Settings workspace identifies Lab 01 as the exclusive policy scope.

[ADR-022](../adr/ADR-022-native-evidence-retention-boundary.md) defines the
future composite pin, coordinated writer/reader, committed bundle, safe
migration, quarantine, restore, purge, activation and recovery gates. No
native mutation is implemented; preserve both files and leave split pairs
outside legacy policy. Do not reuse existing activation for native retention.
