---
id: 2
type: story
title: "Replay functional and timing matrices"
parent: epic-certification
covers: [E05-REQ-04, E05-REQ-05, E05-REQ-06]
okrs: [OKR-5]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, Makefile, docs/validation/console-audit.json, docs/validation/diagnostic-waves.md, tools/verify_cleanroom/replay_core.py, tools/verify_cleanroom/audit_proofs.py, tools/timing_candidate/frame_panel.py, tools/verify_cleanroom/check_recorded.py]
after: ['4.7']
refined: true
hitl: false
risk: high
---

# Replay functional and timing matrices

## Description

Use the graded snapshot to produce mode-specific receipts for release review and consumer comparison.

## Requirements

- **E05-REQ-04 — Outcome** The replay report shall meet each applicable gate in G2 separately.
- **E05-REQ-05 — Failure** IF a raw oracle contradicts an adjudication, THEN the report shall show both outcomes with evidence.
- **E05-REQ-06 (OKR-5) — Measurement** WHEN verification finishes, the reviewer shall record per-mode raw and adjudicated suite totals.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E05-REQ-04 | Frozen platform, boundary, diagnostic, external, RDP, timing and commercial inventories | The replay report shall meet each applicable gate in G2 separately. |
| E05-REQ-05 | a raw oracle contradicts an adjudication | The report shall show both outcomes with evidence. |
| E05-REQ-06 | Completed run | Per-mode raw and adjudicated suite totals. |

Verify: Run every diagnostic inventory row in G2, including IO-01 and MEM-01, then rerun R1, R2, C1 and T1 on the graded identity. Check both modes and classify every raw discrepancy, including all nine Peter Lemon failures. Verify a removed case fails completeness.

## References

- Parent — [epic-certification](../epic-certification.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [Makefile](../../../../../Makefile)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
