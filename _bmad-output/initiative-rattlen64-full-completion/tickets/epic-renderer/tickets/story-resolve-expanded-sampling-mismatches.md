---
id: 4
type: story
title: "Resolve expanded sampling mismatches"
parent: epic-renderer
covers: [E01-REQ-10, E01-REQ-11, E01-REQ-12]
okrs: [OKR-1]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, _bmad-output/initiative-rattlen64-full-completion/planning-inputs.md, docs/validation/wave9-rdp-copy-textured.md, crates/rdp/src/cmd.rt, crates/rdp/src/lib.rt, crates/n64/src/rdp_ops.rt, tools/renderer_diff/replay/src/main.rt, tools/renderer_diff/upstream_fill.py]
after: [3]
refined: true
hitl: false
risk: high
---

# Resolve expanded sampling mismatches

## Description

Use flipped controls to separate sampling failures from combiner failures. Deliver matched texel traces.

## Requirements

- **E01-REQ-10 — Outcome** Replay shall match the 56 non-combiner outputs in full.
- **E01-REQ-11 — Failure** IF a case cannot be recovered, THEN the report shall mark its original identity blocked.
- **E01-REQ-12 (OKR-1) — Measurement** WHEN verification finishes, the reviewer shall record all 72 identities with separate sampling and combiner totals.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E01-REQ-10 | Freeze the earlier 72 identities and both renderer revisions before replay | Replay shall match the 56 non-combiner outputs in full. |
| E01-REQ-11 | a case cannot be recovered | The report shall mark its original identity blocked. |
| E01-REQ-12 | Completed run | All 72 identities with separate sampling and combiner totals. |

Verify: Run R2. Require 32 copy and 8 each of I8, interpolation and conversion. Reduce the first difference per family with old and new masks. Preserve all 16 combiner rows for the next comparison.

## References

- Parent — [epic-renderer](../epic-renderer.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [Planning inputs](../../../planning-inputs.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
