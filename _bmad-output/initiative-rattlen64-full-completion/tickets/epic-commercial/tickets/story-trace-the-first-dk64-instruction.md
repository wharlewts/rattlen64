---
id: 1
type: story
title: "Trace the first DK64 instruction"
parent: epic-commercial
covers: [E02-REQ-01, E02-REQ-02, E02-REQ-03]
okrs: [OKR-2]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave4-commercial.md, docs/validation/wave5-commercial.md, docs/validation/wave8-discriminators.md, crates/n64/src/power_on.rt, crates/n64/src/mem.rt, crates/n64/src/rsp_ops.rt, tools/rom_runner/src/main.rt]
after: []
refined: true
hitl: false
risk: high
---

# Trace the first DK64 instruction

## Description

Compare the DK64 handoff with booting Banjo-Tooie. Supply a reproducible event trace for the remaining boot investigations.

## Requirements

- **E02-REQ-01 — Outcome** The trace shall record both complete 4096-byte IMEM views at CPU writes, DMA, unhalt and first fetch.
- **E02-REQ-02 — Failure** IF both views agree at fetch, THEN the trace shall follow retirement through SP_WR_LEN 0xFE817000 and the 0x2FE1C0 cookie.
- **E02-REQ-03 (OKR-2) — Measurement** WHEN verification finishes, the reviewer shall record the first divergent event, both IMEM digests and boot outcomes.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E02-REQ-01 | Identical IPL3 settings for both CIC-6105 images through first fetch and game entry | The trace shall record both complete 4096-byte IMEM views at CPU writes, DMA, unhalt and first fetch. |
| E02-REQ-02 | both views agree at fetch | The trace shall follow retirement through sp_wr_len 0xfe817000 and the 0x2fe1c0 cookie. |
| E02-REQ-03 | Completed run | The first divergent event, both IMEM digests and boot outcomes. |

Verify: Run C1. Compare PC and fetched word, bisect visibility on disagreement. Check 0xAD170014 and the first missed event. Require DK64 active with Banjo still active for recovery. Preserve a reduced witness if unresolved.

## References

- Parent — [epic-commercial](../epic-commercial.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave4-commercial.md](../../../../../docs/validation/wave4-commercial.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
