---
id: 3
type: story
title: "Relate reference memory to machine steps"
parent: epic-proof
covers: [E04-REQ-07, E04-REQ-08, E04-REQ-09]
okrs: [OKR-4]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave9-mutation-hardening.md, docs/spec/toplevel.md, crates/n64/src/lib.rt, crates/n64/specs/Lib.antt, tools/proof_mutation/mutate.py, tools/lw_sw_witness/prove_repeat_lw.py]
after: [2]
refined: true
hitl: true
risk: high
---

# Relate reference memory to machine steps

## Description

Extend the proof baseline to independent Reference, Rel and Next definitions. A person checks the reference functions against MIPS III before accepting the 30 state lemmas.

## Requirements

- **E04-REQ-07 — Outcome** The reference relation shall cover every architectural field after each supported LW/SW step.
- **E04-REQ-08 — Failure** IF bookkeeping affects a later architectural observation, THEN the relation check shall fail.
- **E04-REQ-09 (OKR-4) — Measurement** WHEN verification finishes, the reviewer shall record covered state fields, 30 case IDs and negative controls.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E04-REQ-07 | All fetch and victim combinations including stale cache and dirty overlap, existing Repeat and imm6 clauses | The reference relation shall cover every architectural field after each supported LW/SW step. |
| E04-REQ-08 | bookkeeping affects a later architectural observation | The relation check shall fail. |
| E04-REQ-09 | Completed run | Covered state fields, 30 case IDs and negative controls. |

Verify: Block acceptance without a recorded MIPS III reference review. Run P2. Replay 30/30 plus Repeat LW/SW and cached fetch, imm6 and 44 negative controls. Check MI mode, COP0 and device frames. Exhibit satisfying witnesses and demonstrate noninterference.

## References

- Parent — [epic-proof](../epic-proof.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave9-mutation-hardening.md](../../../../../docs/validation/wave9-mutation-hardening.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
