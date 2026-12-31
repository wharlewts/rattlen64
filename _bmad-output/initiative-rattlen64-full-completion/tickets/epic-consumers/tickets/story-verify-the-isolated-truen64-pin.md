---
id: 2
type: story
title: "Verify the isolated trueN64 pin"
parent: epic-consumers
covers: [E06-REQ-04, E06-REQ-05, E06-REQ-06]
okrs: [OKR-6]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, _bmad-output/initiative-rattlen64-full-completion/planning-inputs.md, docs/validation/wave5-commercial.md, crates/n64/src/power_on.rt]
after: [1, '5.2']
refined: true
hitl: false
risk: high
---

# Verify the isolated trueN64 pin

## Description

Use validated inputs and platform receipts to compare trueN64 with the frozen source. Supply replay checkpoints.

## Requirements

- **E06-REQ-04 — Outcome** The replay verifier shall produce five verified input receipts on the intended core.
- **E06-REQ-05 — Failure** IF polls are zero or generated hashes differ, THEN the parity check shall fail.
- **E06-REQ-06 (OKR-6) — Measurement** WHEN verification finishes, the reviewer shall record the source pin, generated hashes, polls, cycles, samples and frame deltas for each run.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E06-REQ-04 | Disposable synchronized core, five real-input streams and 250 million cycles per case | The replay verifier shall produce five verified input receipts on the intended core. |
| E06-REQ-05 | polls are zero or generated hashes differ | The parity check shall fail. |
| E06-REQ-06 | Completed run | The source pin, generated hashes, polls, cycles, samples and frame deltas for each run. |

Verify: Run D1. Require all workspace tests, positive bounded samples, positive VI and polls, cycle parity and independently measured changing framebuffers. Confirm original sibling state is unchanged.

## References

- Parent — [epic-consumers](../epic-consumers.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [Planning inputs](../../../planning-inputs.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
