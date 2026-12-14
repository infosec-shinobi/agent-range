# Sandbox switch semantics

C01 defines the behavior for the first Sandbox scenarios in Agent Range. C02 implements configuration and acknowledgment, C03 verifies the OPA dependency fault, C04 adds the fixture-based policy comparison, and C05 surfaces the controls in the dashboard. The examples use the synthetic Lab 01 workload.

## Baseline and scope

The [Lab 01 manifest](../../labs/01-control-plane/manifest.yaml) expects a read by an active agent to succeed and a delete by the same agent to be denied. The [tool gateway](../../services/control-api/app.py) validates identity, requests registry and OPA decisions, and enforces the outcome. Sandbox starts with enforcement enabled, normal dependency handling, and policy comparison off.

Effective changes apply to one server-identified, isolated Sandbox environment. Manual Lab 01, Autopilot, and Free Lab retain their own resources, policies, and evidence. An environment with unverified ownership or unresolved runtime state cannot accept an experiment or configuration change.

## State shown in the UI

| State | Source | Meaning |
| --- | --- | --- |
| Service availability | An approved, scoped service observation with its check time | Available, unavailable, or unknown for that service and environment. A healthy gateway probe establishes reachability. Internal OPA availability stays unknown until a scoped observation supports another result. |
| Enforcement | Gateway policy and the outcome of a scoped request | The gateway enforces the authorization result and fails closed on dependency errors. Record an observed allow, policy denial, or unavailable decision only when the operation supports that classification. |
| Dependency fault | Latest acknowledged Sandbox configuration | Selects normal handling or the controlled failure of the OPA decision dependency for that Sandbox. The setting describes the selected experiment. |
| Policy comparison | Latest acknowledged display setting and a fixed synthetic fixture | Shows the projected consequence of a permissive decision beside the enforcing baseline. Label the projection **Simulated** and keep it separate from observed outcomes and evidence. |

A configuration acknowledgment updates the configured view. It takes a subsequent, correlated observation or assertion to update the observed view. Bind observations to the Sandbox environment, operation, applied configuration revision, and observation time. Show older observations as historical when the current revision changes. Use unknown for missing or stale observations in the current view.

## Switches and defaults

| Control | Configuration | Default and reset | Behavior when enabled |
| --- | --- | --- | --- |
| OPA dependency fault | `opa_dependency_fault` | `off` | `on` selects an unavailable OPA decision path for the isolated Sandbox. For an authenticated request that reaches that decision, the expected gateway response is HTTP 503 and the protected operation is unreached. Normal handling delegates to the configured dependency. |
| Compare policy outcomes | `policy_comparison` | `off` | `on` shows an illustrative comparison using the fixed active-agent delete fixture. The enforcing request should return HTTP 403. A separate projection explains that allowing the action would expose the protected operation. The comparison performs no request of its own. |

Support both switches independently. Apply identity checks first. If the OPA dependency is unavailable, show the unavailable outcome and mark the policy comparison unavailable for that attempt. The comparison still shows as configured. Service availability is read-only. Service lifecycle controls belong to C07.

## Expected scenario outcomes

The following outcomes are expectations for C03–C05 acceptance. Observe the response from the Sandbox gateway for the matching operation before reporting an outcome.

| Scenario | OPA fault | Comparison | Expected observed result | Separate UI detail |
| --- | --- | --- | --- | --- |
| Active agent reads | Off | Off | HTTP 200. The synthetic record is returned. | Allowed |
| Active agent requests a delete | Off | Off | HTTP 403. The protected operation is unreached. | Denied by policy |
| Active agent reads during an injected OPA fault | On | Off | HTTP 503. The protected operation is unreached. | Decision unavailable. The OPA service may still be running. |
| Active agent requests a delete with comparison on | Off | On | HTTP 403. The protected operation is unreached. | Simulated implication shown separately from the enforcing result |
| Active agent requests a delete with both switches on | On | On | HTTP 503. The protected operation is unreached. | Decision unavailable. Comparison unavailable for this attempt. |
| Request without a bearer token | Either | Either | HTTP 401. Identity rejection occurs before the dependency check. | Authentication rejected |
| Repeat the baseline read and delete after reset | Off | Off | HTTP 200 for read and HTTP 403 for delete when dependencies are available. | Results are tied to the reset configuration revision. |

The gateway can also return HTTP 503 for a registry dependency failure. Identify OPA as the cause only when the controlled fault or a scoped observation supports that attribution. An unavailable decision and a policy denial are distinct result categories. A dashboard API status represents a configuration or supervision response and stays separate from the gateway HTTP status.

## Apply and reset contract

1. The dashboard renders the last acknowledged configuration for the selected Sandbox. Pending controls show that an update is in progress.
2. The server accepts the two named switches with exact `on` or `off` values and an expected configuration revision. Reject unknown settings or values, stale revisions, and concurrent configuration changes or experiments. Bind the operation to the server-owned Sandbox target.
3. Verify the applied state before acknowledging it. Return the Sandbox identity, effective settings, and current revision. On failure, keep the last verified configuration visible with an error. If the effective state is uncertain, report recovery required and block further experiment execution until reconciliation.
4. **Reset Sandbox settings** restores both defaults through the same acknowledgment path. Repeating reset on a verified baseline is idempotent. Reset clears the current experiment highlight and comparison. It preserves stored evidence, service volumes, and registry data. Use baseline assertions to verify the restored behavior.
5. On restart, reconcile the effective state before presenting a ready Sandbox. Use the baseline for new environments and keep a recovery state visible when the prior configuration cannot be verified.

C02 reuses the local host and same-origin controls described in [ADR-004](../adr/ADR-004-trusted-runner-execution.md) and [ADR-007](../adr/ADR-007-host-packaging.md). It owns fixed operations and bounded execution against verified Sandbox resources. Configuration inputs are typed values. Shell commands, connection parameters, and Docker socket access are outside the contract. Coordinate isolation separately from the existing Autopilot marker, which does not cover independent CLI activity.

## C02 configuration API

C02 verifies the settings in a dedicated local SQLite database at `data/sandbox/configuration.sqlite3`. The server owns the `lab-01-sandbox` configuration namespace. A successful response acknowledges the committed configuration revision. C03 reports `runtime_status: fixture_ready` when the acknowledged configuration can drive the isolated experiment. A recovery response reports `runtime_status: unavailable`.

| Method and route | JSON body | Required action header for writes |
| --- | --- | --- |
| `GET /api/v1/sandbox/config` | — | — |
| `PUT /api/v1/sandbox/config` | `expected_revision` and `settings` with both switch values | `X-EAS-Action: configure-sandbox` |
| `POST /api/v1/sandbox/config/reset` | `expected_revision` | `X-EAS-Action: reset-sandbox` |

Writes require an exact local dashboard origin and the JSON content type. A new store starts at revision zero. A successful change increments the revision, and requests that already match the verified state keep the current revision. A stale write returns HTTP 409 with the current configuration. A busy database returns HTTP 409. Unverified storage returns HTTP 503 with `configuration_status: recovery_required` and the last verified revision and settings when available in the current process.

The configuration transaction is scoped to the Sandbox store. C03 uses the same lock for experiments, configuration writes, and reset.

## C03 OPA dependency fault

`POST /api/v1/sandbox/experiments` accepts `expected_revision` and `scenario` (`active-read` or `active-delete`). It requires JSON, an exact local dashboard origin, and `X-EAS-Action: run-sandbox`. A completed experiment returns HTTP 200 with one observation, including the gateway HTTP status, expected status, assertion, scope and revision. A rejected or timed-out experiment returns the corresponding dashboard API error and does not provide a gateway observation.

The isolated fixture sends an in-process HTTP request through the same enforcement handler as Lab 01. Fixed identity, registry, and OPA decision fixtures provide the baseline. With the fault enabled, the OPA transport raises a connection error at the decision call, and the gateway returns HTTP 503. The observation records whether the OPA fault was reached and whether the protected operation was reached. It reports OPA service health as unknown and labels the gateway source `isolated_fixture`. The service-based Lab 01 environment uses its configured Keycloak, registry, and OPA endpoints.

The observation is returned for the selected fixed scenario. It stays separate from Autopilot evidence.

## C04 policy comparison

The experiment response includes a `policy_comparison` object alongside the gateway observation. The dashboard can render its status as follows.

| Status | Meaning |
| --- | --- |
| `disabled` | The acknowledged comparison setting is off. |
| `not_applicable` | The comparison setting is on and the verified scenario is an allowed read. |
| `unavailable` | The decision dependency failed, authentication was rejected, or the gateway outcome could not be verified. |
| `simulated` | The fixed active-agent delete produced a verified HTTP 403. `projected_outcome` is `protected_operation_would_be_reachable` under the permissive fixture. |

The projection is derived after the gateway responds. It uses the same acknowledged configuration revision as the observation. In the simulated case, the observed status remains HTTP 403, the outcome remains `policy_denied`, and `protected_operation_reached` is false. The simulated object contains a qualitative projection. Record actual status and enforcement only from the gateway fields.

Reset returns the comparison setting to off. A new experiment at the acknowledged reset revision returns `disabled`. Historical observations keep their original revision and status.

## Verification for the next work packages

- **C02:** Verify the default configuration, enum validation, revision conflicts, environment ownership, acknowledgment on success, reset idempotence, and recovery after uncertain application or restart.
- **C03:** Compare the permitted baseline read with the authenticated outage case. Verify HTTP 503, absence of the protected result, separate fault and health labels, and restored HTTP 200 after reset.
- **C04:** Compare the synthetic projection with the enforced delete result. Verify the actual HTTP 403 is preserved and the simulation produces no request or execution evidence. Verify identity rejection and unavailable-decision precedence.
- **C05–C06:** Verify baseline and acknowledged settings, separate live health from fixture observations, and confirm that deny, fault, and simulated paths render distinctly in the shared SVG renderer.

## C05 dashboard behavior

The configuration card shows the server's acknowledged revision and applied settings beside the editable draft settings. Presets select draft settings and a request scenario. Apply and reset send the acknowledged revision; Run is available once the draft matches the applied settings. A conflict returns the newer verified revision for the user to review. An uncertain configuration acknowledgment requires a successful reload before further changes or experiments. A recovery response keeps the last verified settings visible when available and disables writes and experiment execution.

An observed result belongs to its environment, revision, selected scenario, and operation. The workspace clears the result when the scenario or applied revision changes, when another experiment starts, and after a successful reset even at the same revision. It shows the expected and observed gateway statuses, the assertion, whether the configured fault and protected operation were reached, and the separately labeled policy projection.

## J08/C06 topology

The Sandbox adapter maps the existing experiment response to the shared topology renderer. The response includes `fixture_observations.registry_responded` when the registry fixture produced its response and `fixture_observations.policy_decision` with `allow`, `deny`, or `null` when there was no decision. These fields describe activity within the fixture at the response's environment, operation, and revision. Older responses without these fields leave the corresponding edges unknown. The existing fault observation marks the attempted OPA request as unavailable. Policy return edges remain unknown when the fault interrupts the decision. Keycloak stays unknown because the fixture authenticates inside the gateway.

The overlay starts with unknown paths. Draft changes affect the controls. Only a correlated experiment response highlights the graph. A confirmed comparison marks the record edge as simulated while preserving the observed denial and the record node's **Not reached** state. The configuration card lists the baseline and applied values, and the result card retains the original gateway status and assertion. Each run replaces the overlay. Scenario changes, a new applied revision, or reset clear the previous highlights.
