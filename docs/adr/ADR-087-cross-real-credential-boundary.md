# ADR-087 — Cross-real credential boundary and commercial pre-send parity

- Status: Controlled implementation; actual runtime qualification pending
- Date: 2026-12-29
- Extends ADR-063, ADR-073, ADR-076, ADR-077 and ADR-086.

## Decision

Split H04.5e into e1 scoped real-producer credential protection and
revocation, e2 gateway credential/admin boundaries and portable evidence
sanitization. Use shared v12 protected authority and controlled TLS/native
fixtures. No provider/default/schema change or live external call.

Exercise both commercial/general DIY directions and same-profile neighbor
scopes with identical credential references and, in same-profile trials,
identical raw key material. Independent nonces and review/slot/root
bindings must still be distinct. Wrong-scope owner review provisioning,
standalone resolution, duplicate provisioning, foreign bearer misuse
and copied sealed sibling bytes deny. Preserve permissions during the
controlled copy; observe no socket/application work, one unavailable
credential claim and full retained debit. Restore the exact original slot
and reopen authority: no reuse or replacement is allowed. Independently
authorized neighbor must execute once using its untouched own slot and
settle. Fresh approval/key with explicit owner-review revocation at TLS
connect must deny application bytes, retain charge, preserve history
and refuse replay/reprovision even though its slot bytes remain present.

### Identified and corrected capability gap

Commercial claim-time verification was not repeated at pre-send,
whereas DIY performed a second verification. The new controlled actual TLS
regression initially failed for commercial after deletion of its sealed
slot between claim and send: the fixture returned a released response.
General DIY already denied. Align the commercial path to independently
reread and match its exact protected sealed bytes and root at the same
pre-send write-locked authority boundary as DIY. Deletion now retains
the consumed claim and original charge, with one TLS connection and zero
application request bytes, in both profiles. No secret is returned or
exported. An explicit review/approval revocation remains authoritative;
filesystem existence is not a remote account revocation protocol and
cannot undo prior transmission. This is not atomicity against a malicious
same-UID host owner modifying files between the check and write.

Credential files remain protected POSIX local state, not encrypted vault
storage or proof of Windows ACLs, native account/key-scope controls,
OS-wide egress, or vendor/Docker deployment isolation. Actual provider
qualification remains in the backlog.

## Validation

- One intentional pre-fix regression failure for commercial; fixed and
  63/63 focused and existing commercial/general execution tests passed
  on Linux Python 3.13.5, including five new tests.
- Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on 92a62b7, validated 2026-12-30: 1167/1176 regressions (359 tools, 732 backend, 85 frontend; nine skips, zero failures/errors), all eight automated non-Docker workspace gates passed in one run including packaged ASGI smoke. Three repeat runs (15 additional focused executions) passed in the restored environment. Existing Vite chunk-size and Starlette TestClient warnings remain.
- Exact prior H04.5d2 hosted run 52679813347 passed all six required jobs.
  Both Windows shells passed prior intermittent cases; keep investigations
  open and macOS advisory unscheduled. Exact H04.5e1 hosted run 52760954605 passed all six required jobs; both Windows tools 359 run/71 skips, backend 732 run/116 skips, zero failures/errors. Context and retirement cases passed; historical Windows MCP/context/approval/retirement/containment investigations remain open, macOS advisory unscheduled.

H04.5e 1/2, H04.5 4/6 controlled implementation. Next e2 gateway
credential/admin boundaries and portable evidence sanitization.
