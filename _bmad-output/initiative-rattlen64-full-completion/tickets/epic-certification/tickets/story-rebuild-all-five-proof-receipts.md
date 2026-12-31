---
id: 1
type: story
title: "Rebuild all five proof receipts"
parent: epic-certification
covers: [E05-REQ-01, E05-REQ-02, E05-REQ-03]
okrs: [OKR-5]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, Makefile, docs/validation/console-audit.json, docs/validation/diagnostic-waves.md, tools/verify_cleanroom/replay_core.py, tools/verify_cleanroom/audit_proofs.py, tools/timing_candidate/frame_panel.py, tools/verify_cleanroom/check_recorded.py]
after: ['4.7']
refined: true
hitl: false
risk: high
---

# Rebuild all five proof receipts

## Description

Use the graded snapshot to re-establish the witness chain and both kernels. Supply proof identities for release review.

## Requirements

- **E05-REQ-01 — Outcome** Both kernels shall accept every module of each of the five independently built trees.
- **E05-REQ-02 — Failure** IF a control is missing or counted as a kill, THEN the audit shall refuse certification.
- **E05-REQ-03 (OKR-5) — Measurement** WHEN verification finishes, the reviewer shall record each tree digest, kernel module totals and mutation verdicts.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E05-REQ-01 | Frozen core plus four live timing variants and archived transformations | Both kernels shall accept every module of each of the five independently built trees. |
| E05-REQ-02 | a control is missing or counted as a kill | The audit shall refuse certification. |
| E05-REQ-03 | Completed run | Each tree digest, kernel module totals and mutation verdicts. |

Verify: Run G1. Check each tree digest and kernel module list, directed and standard panels, dependency coverage and forward/reverse historical digests. Repeat a stale digest as a negative control.

## References

- Parent — [epic-certification](../epic-certification.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [Makefile](../../../../../Makefile)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
