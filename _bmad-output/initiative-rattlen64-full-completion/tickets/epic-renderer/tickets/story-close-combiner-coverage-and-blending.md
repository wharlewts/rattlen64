---
id: 5
type: story
title: "Close combiner coverage and blending"
parent: epic-renderer
covers: [E01-REQ-13, E01-REQ-14, E01-REQ-15]
okrs: [OKR-1]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, _bmad-output/initiative-rattlen64-full-completion/planning-inputs.md, docs/validation/wave9-rdp-copy-textured.md, crates/rdp/src/cmd.rt, crates/rdp/src/lib.rt, crates/n64/src/rdp_ops.rt, tools/renderer_diff/replay/src/main.rt, tools/renderer_diff/upstream_fill.py]
after: [4]
refined: true
hitl: false
risk: high
---

# Close combiner coverage and blending

## Description

Use matched samples to verify one-cycle and two-cycle color, coverage and blend outcomes. Supply the RDP matrix for candidate freeze.

## Requirements

- **E01-REQ-13 — Outcome** The comparator shall report zero differing bytes across the frozen RDP inventory.
- **E01-REQ-14 — Failure** IF hidden bits cannot round-trip independently, THEN the comparator shall reject coverage claims.
- **E01-REQ-15 (OKR-1) — Measurement** WHEN verification finishes, the reviewer shall record per-family pass counts, hidden-bit diffs and full RDRAM hashes.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E01-REQ-13 | 16 combiner cases, nonzero hidden bits, independent AA and blender vectors, remaining pinned RDP inventory | The comparator shall report zero differing bytes across the frozen RDP inventory. |
| E01-REQ-14 | hidden bits cannot round-trip independently | The comparator shall reject coverage claims. |
| E01-REQ-15 | Completed run | Per-family pass counts, hidden-bit diffs and full RDRAM hashes. |

Verify: Run R2 family by family. Require 72/72 expanded, both 8/8 combiners, sync-only hidden-bit identity and one-bit rejection. Recheck fill, copy, textured, transfers and graphics diagnostics without silently dropping unsupported operations.

## References

- Parent — [epic-renderer](../epic-renderer.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [Planning inputs](../../../planning-inputs.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
