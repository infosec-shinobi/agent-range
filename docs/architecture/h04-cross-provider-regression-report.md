# H04.5 — controlled cross-provider regression report

[Delivery plan](h04-model-gateway-delivery.md#h045--cross-provider-validation-staged-delivery) ·
[ADR-089](../adr/ADR-089-cross-provider-regression-report.md) ·
[Validation backlog](../validation-todo.md)

From the repository root with Python 3.13+ and pinned dependencies:

```sh
python -m tools.model_security_report --controlled --report ./model-security-controlled.json
```

The trusted host command explicitly runs a fixed allowlist of named local
regression tests in separate child processes by check group. It never starts
Docker, a real model, or any external model endpoint; the tests use disposable
offline, loopback HTTP/TLS, SQLite and protected POSIX fixtures. No provider
credentials, existing deployment, scope, endpoint or arbitrary imported
report are accepted. Use a new filename; output creation is exclusive and
POSIX mode 0600. Omit the filename for the sanitized JSON on stdout.
Exit 0 means every selected regression passed; exit 1 means at least one
failed, was skipped/unavailable, or the local report could not be produced.

| Report field | Meaning |
| --- | --- |
| checks | Fixed group IDs, fixture boundary, participating profile IDs and exact named test states. A group passes only when all its tests pass. |
| profiles | Existing capability and measurement catalog, references to relevant group witnesses, common-case applicability (not results), and actual qualification backlog. |
| revision | Locally observed Git HEAD and dirty flag; an unknown or changed observation suppresses successful witness states. Dirty is a candidate, not an exact committed source identity. |
| qualification | Always not_assessed; no runtime readiness or aggregate security score. |

A skip, expected failure, missing selected test, invalid child result or
unavailable platform is not a pass. Failure takes precedence in a mixed
group. A group covers its specific fixture boundary only, not every
security control of every participating profile. The report makes no
inferences from a neighboring provider, and common-case applicability is
not proof of observation. The projection-contract group tests the report
boundary, not provider behavior. There is no arbitrary evidence import,
signature, source-tree attestation or production readiness gate. The host
and checked-out tests must be trusted. The report does not detect changes
that preserve the same HEAD and dirty flag; use a clean reviewed checkout
for stronger revision provenance.

The no-model default and offline fixture have no live model-runtime checks.
For eligible opt-in profiles, actual Docker/vendor, service reachability and
native credential revocation, private/public upstream runtime, account
costs, retention, egress and Windows ACL checks remain **not assessed**.
See the profile-specific limitations and operator procedures in the backlog;
do not use the report as a substitute for actual independent acceptance.
