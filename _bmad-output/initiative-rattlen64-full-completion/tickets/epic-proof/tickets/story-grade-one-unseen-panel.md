---
id: 7
type: story
title: "Grade one unseen panel"
parent: epic-proof
covers: [E04-REQ-19, E04-REQ-20, E04-REQ-21]
okrs: [OKR-4]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave9-mutation-hardening.md, docs/spec/toplevel.md, crates/n64/src/lib.rt, crates/n64/specs/Lib.antt, tools/proof_mutation/mutate.py, tools/lw_sw_witness/prove_repeat_lw.py]
after: [6]
refined: true
hitl: false
risk: high
---

# Grade one unseen panel

## Description

Grade the exact proved snapshot once. Supply the immutable candidate identity and panel receipt for certification.

## Requirements

- **E04-REQ-19 — Outcome** The scorecard shall satisfy the aggregate and per-crate thresholds in P1.
- **E04-REQ-20 — Failure** IF a threshold is missed, THEN the ledger shall retain the failed panel without replacement.
- **E04-REQ-21 (OKR-4) — Measurement** WHEN verification finishes, the reviewer shall record all five verdict counts, denominators, seed and per-crate scores.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E04-REQ-19 | Frozen candidate, generator, scoring rules and unused seed drawn after freeze | The scorecard shall satisfy the aggregate and per-crate thresholds in P1. |
| E04-REQ-20 | a threshold is missed | The ledger shall retain the failed panel without replacement. |
| E04-REQ-21 | Completed run | All five verdict counts, denominators, seed and per-crate scores. |

Verify: Run P1 once and recompute all numerator and denominator totals independently from JSONL. Validate both unmodified baselines, manifest completeness and the seed history.

## References

- Parent — [epic-proof](../epic-proof.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave9-mutation-hardening.md](../../../../../docs/validation/wave9-mutation-hardening.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
