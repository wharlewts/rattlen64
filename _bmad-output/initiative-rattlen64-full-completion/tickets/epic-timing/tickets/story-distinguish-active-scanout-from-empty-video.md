---
id: 1
type: story
title: "Distinguish active scanout from empty video"
parent: epic-timing
covers: [E03-REQ-01, E03-REQ-02, E03-REQ-03]
okrs: [OKR-3]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave8-vi-cadence.md, docs/validation/wave5-vi-bank-conflict.md, docs/validation/cop1-vi-console.json, crates/vi_ai/src/vi.rt, tools/timing_candidate/vi_bank_conflict_score.py]
after: []
refined: true
hitl: false
risk: high
---

# Distinguish active scanout from empty video

## Description

Test an isolated cadence and contention candidate on held-out geometry. Supply paired residuals to the bank analysis.

## Requirements

- **E03-REQ-01 — Outcome** The scorer shall report separate Count windows and operation residuals for every geometry.
- **E03-REQ-02 — Failure** IF a candidate loses any control, THEN the scorer shall reject that candidate.
- **E03-REQ-03 (OKR-3) — Measurement** WHEN verification finishes, the reviewer shall record per-operation errors, exact matches and interval membership.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E03-REQ-01 | Archived H_SYNC 3093 and 3101, empty and active video, no-VI controls | The scorer shall report separate Count windows and operation residuals for every geometry. |
| E03-REQ-02 | a candidate loses any control | The scorer shall reject that candidate. |
| E03-REQ-03 | Completed run | Per-operation errors, exact matches and interval membership. |

Verify: Run T1. Reproduce the cadence-only negative control. Require per-op signed residuals, MAE, exact totals, held-out predictions and an isolated rejection report for any miss. Keep timing changes outside release.

## References

- Parent — [epic-timing](../epic-timing.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave8-vi-cadence.md](../../../../../docs/validation/wave8-vi-cadence.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
