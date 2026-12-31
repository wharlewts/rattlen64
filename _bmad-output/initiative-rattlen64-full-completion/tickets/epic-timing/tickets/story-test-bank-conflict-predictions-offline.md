---
id: 2
type: story
title: "Test bank conflict predictions offline"
parent: epic-timing
covers: [E03-REQ-04, E03-REQ-05, E03-REQ-06]
okrs: [OKR-3]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave8-vi-cadence.md, docs/validation/wave5-vi-bank-conflict.md, docs/validation/cop1-vi-console.json, crates/vi_ai/src/vi.rt, tools/timing_candidate/vi_bank_conflict_score.py]
after: [1]
refined: true
hitl: false
risk: high
---

# Test bank conflict predictions offline

## Description

Use paired residuals to test a frozen arbitration rule. Supply predictions and missing contrasts for adjudication.

## Requirements

- **E03-REQ-04 — Outcome** The scorer shall report in-band membership for every paired trial.
- **E03-REQ-05 — Failure** IF a contrast is missing, THEN the report shall keep the original denominator visible.
- **E03-REQ-06 (OKR-3) — Measurement** WHEN verification finishes, the reviewer shall record all hot, paired and address-bit contrasts by phase.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E03-REQ-04 | Archived blank, active, hot, bit-13 and bit-20 records with fixed phases | The scorer shall report in-band membership for every paired trial. |
| E03-REQ-05 | a contrast is missing | The report shall keep the original denominator visible. |
| E03-REQ-06 | Completed run | All hot, paired and address-bit contrasts by phase. |

Verify: Run T1 and the archived bank scorer. Preserve 36 hot controls. Score 36 conflicts, six bit-13 and six bit-20 contrasts. Save a bounded paired protocol with predictions, visit split and rejection rules only.

## References

- Parent — [epic-timing](../epic-timing.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave8-vi-cadence.md](../../../../../docs/validation/wave8-vi-cadence.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
