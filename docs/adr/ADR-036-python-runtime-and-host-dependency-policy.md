# ADR-036 — Python runtime floor and host dependency policy

**Status:** Historical F05.2a decision; runtime floor superseded by [ADR-040](ADR-040-python313-floor-python314-preferred.md). Dependency and checkout integrity policy retained.

## Context

The F05.1 host audit surfaced unresolved dependencies and the Windows checkout
changed byte-pinned manifest inputs. An earlier compatibility goal included
Python 3.10 and 3.11; the project owner explicitly chose Python 3.12 or newer
on 2026-12-23. The current host CI baseline is 3.12. The previous FastAPI
required an older incompatible Starlette version.

## Decision

- Minimum supported host interpreter is Python 3.12. Reject 3.10/3.11 in the
  launcher, common manifest entry points, ASGI package and validation/audit
  commands before setup or work. Remove the obsolete exceptiongroup marker
  and pin. Newer versions are admitted by the minimum gate; do not claim
  acceptance without compatible dependencies and actual regression results.
- Resolve and review explicit compatible FastAPI/Starlette versions and
  affected dependencies; preserve unrelated pins where possible and use one
  host version constraint file for packaged, development and native runner
  installations. A fresh isolated environment avoids stale packages.
- Preserve exact manifest and mapping input bytes in Git checkouts using
  LF attributes for YAML/YML/JSON. Never normalize bytes when computing an
  evidence hash, change a historical hash, or weaken a digest gate.
- Advisory audit remains a separate required release gate. A clean no-finding
  report only describes scanned pins at that time; separately installed
  container/image, OS and optional SDK dependencies are not covered.

## F05.2c follow-up

[ADR-037](ADR-037-control-api-lock-and-python314.md) updates the PyYAML and
rpds-py pins and adds a dedicated Linux 3.14 baseline; actual tested
combinations are recorded in the release checklist.

## Consequences

Linux Python 3.12.16 and 3.13.5 clean candidates passed all eight checks
(562 pass, five skips each) and the online host/frontend audit returned
zero findings. Python 3.14 wheel-only resolution stopped at the existing
PyYAML pin; actual 3.14+ acceptance and broader binary wheel review remain
queued. The new Starlette TestClient warning needs later transport review.
No claim of Windows, macOS, Docker or interactive browser acceptance. See
[release checklist](../release-checklist.md) and [backlog](../validation-todo.md).
