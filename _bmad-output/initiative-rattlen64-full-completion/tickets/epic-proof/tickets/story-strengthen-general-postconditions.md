---
id: 2
type: story
title: "Strengthen general postconditions"
parent: epic-proof
covers: [E04-REQ-04, E04-REQ-05, E04-REQ-06]
okrs: [OKR-4]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave9-mutation-hardening.md, docs/spec/toplevel.md, crates/n64/src/lib.rt, crates/n64/specs/Lib.antt, tools/proof_mutation/mutate.py, tools/lw_sw_witness/prove_repeat_lw.py]
after: [1]
refined: true
hitl: false
risk: high
---

# Strengthen general postconditions

## Description

Use survivor witnesses to close observable contract gaps without executable edits. Supply the proof baseline for refinement.

## Requirements

- **E04-REQ-04 — Outcome** The prover shall reject each witnessed defect covered by a new postcondition.
- **E04-REQ-05 — Failure** IF a contract excludes a previously valid input, THEN the review shall reject it.
- **E04-REQ-06 (OKR-4) — Measurement** WHEN verification finishes, the reviewer shall record witnessed rejections and the executable diff size.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E04-REQ-04 | Reviewed non-equivalent witnesses, starting with N64, RSP and VR4300 | The prover shall reject each witnessed defect covered by a new postcondition. |
| E04-REQ-05 | a contract excludes a previously valid input | The review shall reject it. |
| E04-REQ-06 | Completed run | Witnessed rejections and the executable diff size. |

Verify: Use a separate immutable snapshot for proof-only edits. Run P1 directed controls and prove originals. Compare executable bodies before and after, require zero changes, no vacuous clauses, no new assumptions and one fault rejection per added guarantee.

## References

- Parent — [epic-proof](../epic-proof.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave9-mutation-hardening.md](../../../../../docs/validation/wave9-mutation-hardening.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
