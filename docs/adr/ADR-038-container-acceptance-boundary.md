# ADR-038 — Separate opt-in Lab 01 live acceptance and image audit

**Status:** Accepted implementation; hosted/manual Docker and scanner results pending.

## Decision

- Keep F04/F05's ordinary hosted regression and Python/npm advisory workflow
  non-Docker. Add a separate manual-dispatch hosted Ubuntu workflow using
  the existing opt-in lifecycle suite and pinned official actions. No
  deployment, release, broad cleanup, secrets or PR-triggered containers.
- Exercise the real Lab 01 lifecycle twice, then separately exercise real OPA
  unavailability in a unique disposable project. Verify active registry,
  same Keycloak token, 200 before, 503 while stopped, 200 after bounded
  recovery. Preserve existing evidence and dashboard contracts; the extra
  integration test is not a new authored scenario or effectiveness claim.
- Require a separate explicit local-image scan for all four Lab 01 service
  IDs. The auditor uses a reviewed locally installed Trivy, local Docker
  source only, full immutable IDs, versioned machine output, no inherited
  scanner configuration, no severity or unfixed waiver, and a temporary
  advisory cache. Validate image identity, inventory and required control
  API Python pins; distinguish findings, unavailable and review-required.
  No scanner or image install, execution, mutation or remote-image fallback.
- An image advisory inventory does not establish actual build provenance or
  which image executed a particular scenario. Record running IDs and
  registry/base digests using the local acceptance guide; compare them
  directly. Absent/unsupported inventory is not clean. Other lab images
  require separate review.

## Consequences

The two additional opt-in paths can be executed independently; actual
Docker, macOS, advisory, browser and owner review gates remain open.
No container or Trivy installation in the development environment.
Fixture tests establish parser/gate behavior only. See
[release checklist](../release-checklist.md#f052d--hosted-review-and-opt-in-container-acceptance)
and [validation backlog](../validation-todo.md).
