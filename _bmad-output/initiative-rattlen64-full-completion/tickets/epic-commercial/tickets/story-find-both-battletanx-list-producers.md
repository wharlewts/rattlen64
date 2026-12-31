---
id: 3
type: story
title: "Find both BattleTanx list producers"
parent: epic-commercial
covers: [E02-REQ-07, E02-REQ-08, E02-REQ-09]
okrs: [OKR-2]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave4-commercial.md, docs/validation/wave5-commercial.md, docs/validation/wave8-discriminators.md, crates/n64/src/power_on.rt, crates/n64/src/mem.rt, crates/n64/src/rsp_ops.rt, tools/rom_runner/src/main.rt]
after: [2]
refined: true
hitl: false
risk: high
---

# Find both BattleTanx list producers

## Description

Use scheduler observations to trace both null list links to the first divergent writer. Supply the final pair of boot controls.

## Requirements

- **E02-REQ-07 — Outcome** The trace shall identify the first initialization, overwrite or missed scheduling event for each list head.
- **E02-REQ-08 — Failure** IF a proposed fix bypasses a guest fault, THEN the regression shall reject the change.
- **E02-REQ-09 (OKR-2) — Measurement** WHEN verification finishes, the reviewer shall record both fault PCs, producer events and boot control results.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E02-REQ-07 | Both first TLBL faults at 0x10 with EPC 0x80121854 and 0x801111D4 | The trace shall identify the first initialization, overwrite or missed scheduling event for each list head. |
| E02-REQ-08 | a proposed fix bypasses a guest fault | The regression shall reject the change. |
| E02-REQ-09 | Completed run | Both fault PCs, producer events and boot control results. |

Verify: Run C1. Preserve ASID, all 32 TLB entries, BadVAddr and producer history. Compare paired event order and verify active SP and VI for both with prior controls.

## References

- Parent — [epic-commercial](../epic-commercial.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave4-commercial.md](../../../../../docs/validation/wave4-commercial.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
