---
id: 2
type: story
title: "Locate the Namco wait after PI"
parent: epic-commercial
covers: [E02-REQ-04, E02-REQ-05, E02-REQ-06]
okrs: [OKR-2]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave4-commercial.md, docs/validation/wave5-commercial.md, docs/validation/wave8-discriminators.md, crates/n64/src/power_on.rt, crates/n64/src/mem.rt, crates/n64/src/rsp_ops.rt, tools/rom_runner/src/main.rt]
after: [1]
refined: true
hitl: false
risk: high
---

# Locate the Namco wait after PI

## Description

Reuse the event trace to identify the first unmet Namco Museum 64 condition. Supply scheduler observations for fault tracing.

## Requirements

- **E02-REQ-04 — Outcome** The trace shall identify the awaited event with its producer and interrupt state.
- **E02-REQ-05 — Failure** IF no controller polls occur, THEN the report shall withhold input playback credit.
- **E02-REQ-06 (OKR-2) — Measurement** WHEN verification finishes, the reviewer shall record the repeated PC, awaited event, poll count and both input outcomes.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E02-REQ-04 | First PI completion through the first repeated PC, neutral and START streams | The trace shall identify the awaited event with its producer and interrupt state. |
| E02-REQ-05 | no controller polls occur | The report shall withhold input playback credit. |
| E02-REQ-06 | Completed run | The repeated PC, awaited event, poll count and both input outcomes. |

Verify: Run C1 with both streams. Compare PI, SI, PIF, scheduler, MI and COP0 timelines against the prior one PI and zero SI result. Verify active SP and VI with a passing boot control.

## References

- Parent — [epic-commercial](../epic-commercial.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave4-commercial.md](../../../../../docs/validation/wave4-commercial.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
