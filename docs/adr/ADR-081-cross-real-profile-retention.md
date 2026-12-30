# ADR-081 — Controlled cross-real-profile retention

- Status: Controlled implementation validated locally; live qualification pending
- Date: 2026-12-29
- Extends ADR-078, ADR-079 and ADR-080.

Reuse the existing disposable _Authority and loopback TLS fixtures from
H04.4e2. Exercise both directions of commercial/general DIY transition in
one scope, each with a successful settled call, then an incident on the
opposite profile. Check historical owner review, key markers, claim counts,
debits, settlements, and observed application effects using independent
read-only SQLite snapshots. Explicitly transition through synthetic
approval, workload identity and policy; synthetic inference may operate
because the documented incident hold applies to real inference. Re-enter
the initial real profile with a fresh generation and review. The incident
must still prevent registration and reservation; the old synthetic bearer
must deny; historical usage and approvals remain. Guard all application
connection attempts using the existing loopback fixture tripwire.

The tests use the existing controlled tokenizer double and TLS peer
substitution only. No actual provider, account, private network, Docker,
native tokenizer or host-wide egress qualification. No runtime or default
behavior change. The fixture records no new portable report. The next
increment must independently exercise stale still-active workload credentials
and cross-generation owner-review/claim misuse, not merely settled replay.

## Validation

Prior exact hosted H04.5b1 run 52569457660 passed all six required jobs.
The executor failed to start for this authoring session, so local tests and
workspace validation are unavailable. The authored candidate failed hosted Linux 3.13 and 3.14 (run 52643192918): both cases compared a three-counter observation with a two-item expected tuple. Corrected to (0, 0, 0), with no runtime change; both directions passed locally alongside ADR-082. Corrected hosted acceptance awaits CI. Run from repository root:

```sh
python -m unittest tools.test_cross_real_profile_retention -v
python -m tools.validate_workspace
```

Expected: both directional controlled cases pass, no unexpected connections,
no historical drift, both fresh owner-review attempts denied, and no
additional real debit or dispatch; all aggregate gates pass. The four ADR-081/082 targeted tests passed locally on Python 3.13.5. See ADR-082 for the aggregate candidate result.
