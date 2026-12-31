---
id: 3
type: story
title: "Compare FrameZero checkpoint continuation"
parent: epic-consumers
covers: [E06-REQ-07, E06-REQ-08, E06-REQ-09]
okrs: [OKR-6]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, _bmad-output/initiative-rattlen64-full-completion/planning-inputs.md, docs/validation/wave5-commercial.md, crates/n64/src/power_on.rt]
after: [2]
refined: true
hitl: false
risk: high
---

# Compare FrameZero checkpoint continuation

## Description

Use the verified replay checkpoints to provide deterministic consumer receipts for initiative review.

## Requirements

- **E06-REQ-07 — Outcome** The comparison shall match architectural state and frame hashes at every common checkpoint.
- **E06-REQ-08 — Failure** IF the first divergent checkpoint is found, THEN the report shall preserve its prior matching state.
- **E06-REQ-09 (OKR-6) — Measurement** WHEN verification finishes, the reviewer shall record state and frame hashes at each checkpoint across all continuations.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E06-REQ-07 | Same ROM, input, mode and cycle horizon for uninterrupted and restored runs | The comparison shall match architectural state and frame hashes at every common checkpoint. |
| E06-REQ-08 | the first divergent checkpoint is found | The report shall preserve its prior matching state. |
| E06-REQ-09 | Completed run | State and frame hashes at each checkpoint across all continuations. |

Verify: Reject empty or unequal checkpoint inventories before comparison. Run D1 twice from cold software initialization and once from a saved checkpoint. Compare polls, input cursor, cycle, memory and framebuffer hashes. Keep route-search and performance findings separate.

## References

- Parent — [epic-consumers](../epic-consumers.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [Planning inputs](../../../planning-inputs.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
