---
id: 4
type: story
title: "Prove remaining CPU transitions"
parent: epic-proof
covers: [E04-REQ-10, E04-REQ-11, E04-REQ-12]
okrs: [OKR-4]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave9-mutation-hardening.md, docs/spec/toplevel.md, crates/n64/src/lib.rt, crates/n64/specs/Lib.antt, tools/proof_mutation/mutate.py, tools/lw_sw_witness/prove_repeat_lw.py]
after: [3]
refined: true
hitl: false
risk: high
---

# Prove remaining CPU transitions

## Description

Use the state relation to cover memory, arithmetic, branches and exception paths. Supply CPU lemmas for composition.

## Requirements

- **E04-REQ-10 — Outcome** The CPU proof shall provide a matching reference event for each supported transition.
- **E04-REQ-11 — Failure** IF an instruction or exceptional edge has no lemma, THEN the inventory shall report that edge as open.
- **E04-REQ-12 (OKR-4) — Measurement** WHEN verification finishes, the reviewer shall record proof and witness IDs for each opcode and exception class.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E04-REQ-10 | Frozen opcode and exception inventory including TLB faults, delay slots, COP0 and soft-float COP1 | The CPU proof shall provide a matching reference event for each supported transition. |
| E04-REQ-11 | an instruction or exceptional edge has no lemma | The inventory shall report that edge as open. |
| E04-REQ-12 | Completed run | Proof and witness IDs for each opcode and exception class. |

Verify: Run P2 in order of loads and stores, ALU and branches, then exceptions. Attach a positive witness and a rejected observable edit for each family. Compare inventory IDs to proof names.

## References

- Parent — [epic-proof](../epic-proof.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave9-mutation-hardening.md](../../../../../docs/validation/wave9-mutation-hardening.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
