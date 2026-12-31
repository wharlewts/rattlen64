---
id: 3
type: story
title: "Verify transfers and flipped rectangles"
parent: epic-renderer
covers: [E01-REQ-07, E01-REQ-08, E01-REQ-09]
okrs: [OKR-1]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, _bmad-output/initiative-rattlen64-full-completion/planning-inputs.md, docs/validation/wave9-rdp-copy-textured.md, crates/rdp/src/cmd.rt, crates/rdp/src/lib.rt, crates/n64/src/rdp_ops.rt, tools/renderer_diff/replay/src/main.rt, tools/renderer_diff/upstream_fill.py]
after: [2]
refined: true
hitl: false
risk: high
---

# Verify transfers and flipped rectangles

## Description

Use the eight draw controls to isolate texture transfer and flip behavior. Deliver independent flip vectors to the expansion panel.

## Requirements

- **E01-REQ-07 — Outcome** Replay shall match all 84 TMEM digests with unchanged source RAM.
- **E01-REQ-08 — Failure** IF flip swaps the wrong axis, THEN the paired coordinate test shall identify the first incorrect pixel.
- **E01-REQ-09 (OKR-1) — Measurement** WHEN verification finishes, the reviewer shall record all 84 transfer outcomes and both axis comparisons.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E01-REQ-07 | Seven suites of 12 transfers plus independent 0x24 and 0x25 asymmetric draws | Replay shall match all 84 TMEM digests with unchanged source RAM. |
| E01-REQ-08 | flip swaps the wrong axis | The paired coordinate test shall identify the first incorrect pixel. |
| E01-REQ-09 | Completed run | All 84 transfer outcomes and both axis comparisons. |

Verify: Run R1 loads and compare horizontal versus vertical gradients against dual-renderer captures. Check tile/block 8, 16, 32 and TLUT 16, boundary wrapping and sync. Recheck all prior draws.

## References

- Parent — [epic-renderer](../epic-renderer.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [Planning inputs](../../../planning-inputs.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
