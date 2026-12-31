---
id: 2
type: story
title: "Lock copy and one cycle results"
parent: epic-renderer
covers: [E01-REQ-04, E01-REQ-05, E01-REQ-06]
okrs: [OKR-1]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, _bmad-output/initiative-rattlen64-full-completion/planning-inputs.md, docs/validation/wave9-rdp-copy-textured.md, crates/rdp/src/cmd.rt, crates/rdp/src/lib.rt, crates/n64/src/rdp_ops.rt, tools/renderer_diff/replay/src/main.rt, tools/renderer_diff/upstream_fill.py]
after: [1]
refined: true
hitl: false
risk: high
---

# Lock copy and one cycle results

## Description

Use the qualified runner to verify rectangle and triangle writes across the eight seeded streams. Supply byte-level controls for transfer work.

## Requirements

- **E01-REQ-04 — Outcome** Replay shall match all four copy and all four one-cycle full-memory hashes.
- **E01-REQ-05 — Failure** IF a byte diverges, THEN the report shall identify the first affected span with expected and actual values.
- **E01-REQ-06 (OKR-1) — Measurement** WHEN verification finishes, the reviewer shall record four copy and four textured outcomes with initial, expected and actual hashes.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E01-REQ-04 | Pinned eight streams with manifest hashes, raw TMEM lane conversion and initial RAM | Replay shall match all four copy and all four one-cycle full-memory hashes. |
| E01-REQ-05 | a byte diverges | The report shall identify the first affected span with expected and actual values. |
| E01-REQ-06 | Completed run | Four copy and four textured outcomes with initial, expected and actual hashes. |

Verify: Run R1 seeded replay. Split copy 1 rectangle + 3 triangles and textured 2 + 2. Trace tile, coordinates, texel, coverage and mask at the first write. Check clipping, packed neighbors, load-free TMEM and 20/20 fill.

## References

- Parent — [epic-renderer](../epic-renderer.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [Planning inputs](../../../planning-inputs.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
