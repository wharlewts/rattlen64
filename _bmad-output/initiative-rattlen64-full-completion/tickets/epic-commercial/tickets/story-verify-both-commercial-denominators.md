---
id: 5
type: story
title: "Verify both commercial denominators"
parent: epic-commercial
covers: [E02-REQ-13, E02-REQ-14, E02-REQ-15]
okrs: [OKR-2]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave4-commercial.md, docs/validation/wave5-commercial.md, docs/validation/wave8-discriminators.md, crates/n64/src/power_on.rt, crates/n64/src/mem.rt, crates/n64/src/rsp_ops.rt, tools/rom_runner/src/main.rt]
after: [4]
refined: true
hitl: false
risk: high
---

# Verify both commercial denominators

## Description

Replay the classified corpus with the original inputs. Supply the commercial manifest for candidate freeze.

## Requirements

- **E02-REQ-13 — Outcome** The scorecard shall show 317 active and 317 clean from independent predicates.
- **E02-REQ-14 — Failure** IF any title or input identity is missing, THEN the scorecard shall label the result a subset.
- **E02-REQ-15 (OKR-2) — Measurement** WHEN verification finishes, the reviewer shall record separate active, clean, poll and frame results across 317 titles.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E02-REQ-13 | All 317 authorized images with the frozen configuration and reviewed general repairs | The scorecard shall show 317 active and 317 clean from independent predicates. |
| E02-REQ-14 | any title or input identity is missing | The scorecard shall label the result a subset. |
| E02-REQ-15 | Completed run | Separate active, clean, poll and frame results across 317 titles. |

Verify: Verify the original classifier and manifest. Run C1 on all 62 streams and 255 attract runs. Verify 317 unique receipts and positive polls for playback claims. Retain 314 as an intermediate milestone only. Rerun the four controls and reject any previously clean regression.

## References

- Parent — [epic-commercial](../epic-commercial.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave4-commercial.md](../../../../../docs/validation/wave4-commercial.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
