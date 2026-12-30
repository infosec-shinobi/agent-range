# ADR-082 — Controlled cross-real stale credential and claim isolation

- Status: Controlled implementation validated locally; live qualification pending
- Date: 2026-12-29
- Extends ADR-078 through ADR-081.

## Decision

Exercise both directions of commercial/general DIY approval rotation using the
existing shared v12 authority, owner-review registration and local TLS fixture.
Keep the previous workload identity active and its old reservation unspent
while superseding its approval. Independently inspect exact private authority
rows in read-only transactions; do not serialize them into portable evidence.

Require stale registration, mixed review/destination registration, old and
cross-generation bearer admission, mixed reservation and destination execution,
and reopened executor stale execution to fail without any authority-row drift
or peer connection/application effects. Require the authorized new generation
to have exactly one application request, debit and settlement; subsequent replay
must deny. Old reservation history remains intact and is not revived.

The peer is a disposable local TLS server and the native tokenizer is a
controlled double. No actual commercial service, credentials, native runtime,
Docker gateway, host-wide egress, Windows private-file ACL or billing is
qualified. POSIX/OpenSSL-only trials explicitly skip on unsupported hosts.
No production runtime, default provider, or configuration changes are made.

## Validation

- Prior H04.5b2a exact hosted run 52643192918 failed Linux 3.13 and 3.14
  solely on the incorrect pair-versus-triple zero-effect assertion. Both
  Windows jobs, isolated control API and dependency audit passed.
- Corrected previous assertion and ran both directional tests for each ADR:
  four passing tests on Linux Python 3.13.5.
- Linux x86-64 Python 3.13.5, Node 24.24.0/npm 11.21.3, pinned candidate based on 641fb8d: 1152/1161 regressions (344 tools, 732 backend, 85 frontend; nine skips, zero failures/errors); all eight non-Docker workspace gates passed in one run, including packaged ASGI smoke. Final tightened replay assertion independently revalidated in all 344 tools tests and the four targeted tests. Existing Vite chunk-size and Starlette TestClient warnings remain.
- Corrected exact hosted run 52661756461 at e7157a0: both Linux 3.13/3.14, isolated control API and dependency audit passed. PS5.1 tools passed (344, 61 skips); backend Lab 10 multi-lab history fixture setup failed (712 tests, 116 skips, one error). PS7 tools context untrusted identity/body HTTP WinError 10053 (344, 61 skips, one error); backend passed (732, 116 skips). No waiver or asserted common cause. macOS advisory unscheduled.

H04.5b is complete as controlled implementation, not live qualification.
Proceed with H04.5c independent budget/concurrency, restart and meter effects.
