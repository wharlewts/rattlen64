---
id: 4
type: story
title: "Verify VI output against the pinned suites"
parent: epic-timing
covers: [E03-REQ-10, E03-REQ-11, E03-REQ-12]
okrs: [OKR-3]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave8-vi-cadence.md, docs/validation/wave5-vi-bank-conflict.md, docs/validation/cop1-vi-console.json, crates/vi_ai/src/vi.rt, tools/timing_candidate/vi_bank_conflict_score.py]
after: [3]
refined: true
hitl: false
risk: high
---

# Verify VI output against the pinned suites

## Description

Use adjudicated cadence to score VI pixels separately from timing. Supply the VI inventory for candidate freeze.

## Requirements

- **E03-REQ-10 — Outcome** The VI comparator shall match every pinned output pixel.
- **E03-REQ-11 — Failure** IF a scanout mismatch appears, THEN the report shall identify the first differing field, line and pixel.
- **E03-REQ-12 (OKR-3) — Measurement** WHEN verification finishes, the reviewer shall record field and pixel differences for all 24 suites.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E03-REQ-10 | 24 pinned VI suites with input buffers, registers and field phases | The VI comparator shall match every pinned output pixel. |
| E03-REQ-11 | a scanout mismatch appears | The report shall identify the first differing field, line and pixel. |
| E03-REQ-12 | Completed run | Field and pixel differences for all 24 suites. |

Verify: Replay all 24 suites offline under T1. Compare full outputs and preserve raw timing results separately. Recheck InterruptVI and both scrolling DMA cases.

## References

- Parent — [epic-timing](../epic-timing.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave8-vi-cadence.md](../../../../../docs/validation/wave8-vi-cadence.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
