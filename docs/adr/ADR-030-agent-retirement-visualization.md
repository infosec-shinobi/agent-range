# ADR-030 — Agent retirement walkthrough and exact reconciliation facts

**Status:** Accepted (E08.5e2 implementation; interactive validation queued)

## Decision

Extend the manifest-pinned walkthrough registry to all 42 Lab 10 sequential assertions. Distinguish original and successor enrollment, operator, reviewer, custodian, explicit job trigger, registry/authority, gateway, resource and scheduler boundaries. The audit checkpoint is a logical reporting checkpoint, not observed network traffic. Registry retirement is not grant revocation or accountable resource disposition; successor activation requires explicit reconciliation and review of the exact fixed proposal.

Reuse the existing exact scenario-facts route, native pair validator and manager/file gates. Project fixed decisions, expected and observed cumulative states (19 semantic fields), previous saved snapshot if present, separately returned inventory where applicable, response/state/inventory/audit verification, ordered expected and received audit classifications and correlation/window flags. Native review proposal and owner identities are fixed by validation; expose only review revisions and semantic ownership labels. The original job and successor record owner are fixed by the native contract. Preserve each grant status and the residual-grant list, including a discrepancy rather than silently reducing it to a count. Null is unrecorded, not zero. First prior snapshot is absent; the expected initial state is authored. Counters describe cumulative scoped fixture effects.

No raw credentials, trace IDs, timestamps, proposal body, endpoint or record/generation identifiers. The client checks exact run/mode/manifest/assertion, reviewed expected fixture state, inventory and audit consistency. A successful inventory HTTP status does not prove return completeness. The projection does not replace the native evidence validator.

## Consequences

The fixture demonstrates permanent retirement, explicit residual revocation, archived/cancelled disposition records, independent review, single-use activation and scoped distinct successor admission. Archive/cancellation is not physical deletion; the model is not a real external scheduler, production distributed transaction, actual human approval, SLA or comprehensive control assessment. No runner, evidence storage, retention or privileged execution change. J09 and D06 remain separate.

All 122 native scenarios across Labs 05–10 now have authored walkthroughs and exact facts. E08.6 cross-lab regression, failure/recovery, cancellation review and packaged/cross-platform smoke checks remain next; E08 is not yet complete.
