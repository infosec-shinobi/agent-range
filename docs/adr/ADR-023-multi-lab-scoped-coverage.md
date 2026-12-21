# ADR-023 — Scoped multi-lab assertion coverage

**Status:** Accepted (E08.4); desktop validation queued.

## Context

The original F02 scorecard is a Lab 01 HTTP assertion view. E08.3 makes locally saved native evidence independently discoverable and validates report/observation pairs. Native assertions can fail on audit, effect or trace checks even when expected and actual HTTP status are equal. A control may map to scenarios in more than one lab. We need an honest, bounded coverage view before enterprise profiles or framework projection.

## Decision

- Preserve GET `/api/v1/controls` and the legacy Lab 01 scorecard. Add GET `/api/v1/controls/multi-lab` with an optional supported `lab_id`. Default the UI to all seven supported labs, with individual-lab and legacy modes. No changes to native writers, retention, pins or persisted evidence formats.
- Load current canonical catalog and code-owned scenario contracts, requiring consistent catalog schema/digest, scenario inventory and known control mappings. Recheck contracts after the scan. Every scope shows all 71 canonical draft controls; the all-lab scope contains 127 distinct mapped scenarios across 32 controls. Composite lab/scenario identity is required; a scenario mapped to multiple controls is not multiple distinct tests.
- Share the E08.3 bounded history scanner: 4,096 entries, 128 candidate reports, 16 MiB read budget, exact validated identities and completion-marker checks. No partial-success response on an exhausted/failed scan. The endpoint is read-only, local-origin guarded and no-store. ADR-022 still applies: independent CLI writers are not coordinated with readers; this is not a transactional filesystem snapshot.
- Report matching, known legacy manifest mismatch, invalid and pending counts for every selected source, with current manifest digest. Stale native evidence is invalid under current native contracts; known legacy mismatch is excluded. An invalid/pending report is unresolved across that source, so mapped controls cannot claim complete passing coverage from older reports alone.
- Select the latest compatible finalized report for each composite scenario by UTC run completion and run ID, retaining its attempt and last conclusive pass/fail. Each reference binds lab/run ID, manifest digest, recorded mode/guided, validation scope, run outcome, assertion outcome, expected/actual status and timestamps. A later interruption retains prior conclusive evidence but does not hide the latest error or not_run. Exact drilldown revalidates the reference against historical detail and rejects a changed assertion or metadata.
- Derive scoped states: any latest failed assertion is `assertion_failed`; all mapped scenarios' latest attempts pass with no unresolved source is `assertions_passed`; any attempt or unresolved mapped source without the preceding states is `incomplete`; otherwise `untested` (including no mapping). Use the recorded assertion outcome, not HTTP equality. A failure superseded by an inconclusive attempt remains visible as the prior conclusive result.
- Return `control_effectiveness: not_assessed`. The catalog digest describes the current contextual catalog, not a catalog attested by historical reports. Recorded execution mode is not authenticated provenance. Scope-specific results are not comparable maturity scores or acceptance against full control objectives.

## Consequences

The view connects canonical control IDs to actual local fixture evidence without inferring production effectiveness, signed provenance, coverage outside the selected scope or framework acceptance. A clean passing fixture set yields 32 assertion-passed and 39 untested controls, not 71 validated controls. Uncertainty from invalid/pending evidence deliberately reduces apparent coverage. Exact evidence remains accessible independently if the bounded aggregate scan fails. Further visualization, real platform validation and framework/profile projection remain separate work.
