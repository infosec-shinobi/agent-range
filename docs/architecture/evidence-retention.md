# Evidence retention

Retention is a global Agent Range setting. The settings database lives at `data/settings.sqlite3` beside the evidence archive. It uses the local application data directory and contains policy values and a revision. The archive continues to store the reports in `data/evidence/`.

## F07 settings contract

| Field | Default | Meaning |
| --- | --- | --- |
| `enabled` | `false` | Preference for automatic retention once an approved policy is active. |
| `max_saved_runs` | `500` | Target number of recent validated reports. `null` means unlimited. |
| `max_age_days` | `null` | Optional age limit in days measured from report completion. `null` means unlimited. |
| `preserve_failed_runs` | `true` | Preserve both failed and errored runs. |
| `preserve_pinned_runs` | `true` | Preserve runs that the user pins. |

`GET /api/v1/settings` returns `schema_version`, `revision`, and `evidence_retention`. A missing database starts at revision zero. `PUT /api/v1/settings` accepts the complete retention policy and `expected_revision`. It uses the existing localhost Origin, JSON content type, and `X-EAS-Action: configure-settings`. Boolean fields are strict. Limits accept positive integers or `null`. A committed change increments the revision. Saving identical settings at the current revision is idempotent. A stale revision returns HTTP 409 with the current snapshot. Invalid input returns HTTP 422. Unreadable or unsupported settings storage returns HTTP 503.

F07 saves preferences only. It runs independently of the Lab 01 runner, Sandbox, and evidence archive. Automatic enforcement will require a preview and activation when the retention engine is available. Upgrading from F07 with `enabled: true` alone carries forward the saved preference.

## F08 retention engine

- Use the same report identity and validation rules as the Evidence workspace. The archive root belongs to the application. Derive each candidate filename from a validated run ID. Leave unrelated, linked, invalid, or unconfirmed files in place.
- Rank by report completion time and run ID. A report is eligible if it falls outside the newest configured count or is older than the age limit. Apply enabled protections for failed, errored, and pinned reports after evaluating those criteria. Protected reports can exceed the target count. Skip active runs and defer cleanup during run recovery.
- Run automatic cleanup after a dashboard-managed run has finalized its evidence and confirmed cleanup. This keeps policy application out of the runner's assertion and cleanup paths. Manual cleanup can also cover reports from CLI runs.
- Use the same selection rules for preview, manual cleanup, and automatic cleanup. Require confirmation against a current preview before manual removal. Recheck the revision, pins, and candidate file identity before deleting. Preserve run evidence if the application cannot establish that a candidate is eligible. Record actual removals and errors as retention audit entries without raw report data.
- The archive discovery bounds from F01 remain independent of the policy. A retention preview must account for incomplete discovery explicitly. Changing the count does not raise the archive scan limits. Coverage recalculates from the remaining evidence. Downloads already saved outside the archive remain available.

## F09 settings and evidence workflow

Use a Settings workspace for the global policy, report count and storage used, protection totals, preview, activation, and manual cleanup. Offer pinning from the historical Evidence workspace and show it in retention previews. Clearly identify which runs qualify for removal and why. Continue using exact run IDs and the validated evidence view for drilldown.
