---
id: 4
type: story
title: "Separate genuine stalls from interrupt counts"
parent: epic-commercial
covers: [E02-REQ-10, E02-REQ-11, E02-REQ-12]
okrs: [OKR-2]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave4-commercial.md, docs/validation/wave5-commercial.md, docs/validation/wave8-discriminators.md, crates/n64/src/power_on.rt, crates/n64/src/mem.rt, crates/n64/src/rsp_ops.rt, tools/rom_runner/src/main.rt]
after: [3]
refined: true
hitl: false
risk: high
---

# Separate genuine stalls from interrupt counts

## Description

Use all four boot controls to classify the 31 historical non-clean runs. Supply per-title evidence to the full sweep.

## Requirements

- **E02-REQ-10 — Outcome** The report shall assign each title a first divergence or an explicit unresolved reason.
- **E02-REQ-11 — Failure** IF an EXL transition has only a stale exception code, THEN the diagnostic shall exclude it from confirmed interrupt events.
- **E02-REQ-12 (OKR-2) — Measurement** WHEN verification finishes, the reviewer shall record the 31 original labels and their witness dispositions.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E02-REQ-10 | 4 inactive, 10 late stalls and 17 IRQ labels with original log and input hashes | The report shall assign each title a first divergence or an explicit unresolved reason. |
| E02-REQ-11 | an EXL transition has only a stale exception code | The diagnostic shall exclude it from confirmed interrupt events. |
| E02-REQ-12 | Completed run | The 31 original labels and their witness dispositions. |

Verify: Verify the complete manifest and classifier hashes in C1 before the full horizon. Separately recheck the Command & Conquer zero-RDP lead and every newly non-clean case against the earlier clean controls. Retain original classification alongside enabled pending sources, acknowledgements, progress windows and frame deltas. Reduce each real failure to a reusable regression before proposing generic repairs.

## References

- Parent — [epic-commercial](../epic-commercial.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave4-commercial.md](../../../../../docs/validation/wave4-commercial.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
