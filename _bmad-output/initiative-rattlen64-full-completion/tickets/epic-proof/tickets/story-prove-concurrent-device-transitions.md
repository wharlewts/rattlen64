---
id: 5
type: story
title: "Prove concurrent device transitions"
parent: epic-proof
covers: [E04-REQ-13, E04-REQ-14, E04-REQ-15]
okrs: [OKR-4]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave9-mutation-hardening.md, docs/spec/toplevel.md, crates/n64/src/lib.rt, crates/n64/specs/Lib.antt, tools/proof_mutation/mutate.py, tools/lw_sw_witness/prove_repeat_lw.py]
after: [4, '1.5', '2.5', '3.4']
refined: true
hitl: false
risk: high
---

# Prove concurrent device transitions

## Description

Compose CPU lemmas with device events using the qualified RDP, commercial and VI behavior. Supply subsystem preservation proofs.

## Requirements

- **E04-REQ-13 — Outcome** Each subsystem proof shall preserve Rel for every admitted event ordering.
- **E04-REQ-14 — Failure** IF a DMA witness incorrectly observes a private dirty line, THEN the reference comparison shall reject it.
- **E04-REQ-15 (OKR-4) — Measurement** WHEN verification finishes, the reviewer shall record transition coverage by device and ordering.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E04-REQ-13 | CPU lemmas, RSP, RDP, bus, caches, DMA, interrupts, VI, AI, PIF, SI, PI, cartridge and controller transitions | Each subsystem proof shall preserve Rel for every admitted event ordering. |
| E04-REQ-14 | a DMA witness incorrectly observes a private dirty line | The reference comparison shall reject the stale DMA observation. |
| E04-REQ-15 | Completed run | Transition coverage by device and ordering. |

Verify: Integrate the isolated proof changes with reviewed functional changes in one serial merge. Refreeze and reprove all affected witnesses. Run P2 on each subsystem. Contrast cached and physical reads, simultaneous interrupts, reset inputs and clock phases. Require no missing state or event edges.

## References

- Parent — [epic-proof](../epic-proof.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave9-mutation-hardening.md](../../../../../docs/validation/wave9-mutation-hardening.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
