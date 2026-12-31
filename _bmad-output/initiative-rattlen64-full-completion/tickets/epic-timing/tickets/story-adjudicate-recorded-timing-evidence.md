---
id: 3
type: story
title: "Adjudicate recorded timing evidence"
parent: epic-timing
covers: [E03-REQ-07, E03-REQ-08, E03-REQ-09]
okrs: [OKR-3]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave8-vi-cadence.md, docs/validation/wave5-vi-bank-conflict.md, docs/validation/cop1-vi-console.json, crates/vi_ai/src/vi.rt, tools/timing_candidate/vi_bank_conflict_score.py]
after: [2]
refined: true
hitl: true
risk: high
---

# Adjudicate recorded timing evidence

## Description

A reviewer supplies independently authorized archived captures for unresolved contrasts. Use the frozen predictions to decide timing admission.

## Requirements

- **E03-REQ-07 — Outcome** The release matrix shall admit only independently supported timing behavior.
- **E03-REQ-08 — Failure** IF the evidence conflicts or remains incomplete, THEN the matrix shall keep the candidate isolated.
- **E03-REQ-09 (OKR-3) — Measurement** WHEN verification finishes, the reviewer shall record each prediction, observation, oracle class and admission decision.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E03-REQ-07 | Independent warm and cold holdouts plus T1 receipts | The release matrix shall admit only independently supported timing behavior. |
| E03-REQ-08 | the evidence conflicts or remains incomplete | The matrix shall keep the candidate isolated. |
| E03-REQ-09 | Completed run | Each prediction, observation, oracle class and admission decision. |

Verify: Compare every T1 target, including timer, DMA, IP7, COP2, DP, AI and SP observations, to disjoint capture records. Preserve gap 17 and the 18–22 bracket. Require updated timing contracts and fresh proof before promotion.

## References

- Parent — [epic-timing](../epic-timing.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave8-vi-cadence.md](../../../../../docs/validation/wave8-vi-cadence.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
- Unknown: Independent silicon records are required for disputed timing. No device access is authorized.
