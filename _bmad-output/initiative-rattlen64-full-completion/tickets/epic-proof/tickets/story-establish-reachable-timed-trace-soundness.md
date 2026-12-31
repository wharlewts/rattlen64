---
id: 6
type: story
title: "Establish reachable timed trace soundness"
parent: epic-proof
covers: [E04-REQ-16, E04-REQ-17, E04-REQ-18]
okrs: [OKR-4]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave9-mutation-hardening.md, docs/spec/toplevel.md, crates/n64/src/lib.rt, crates/n64/specs/Lib.antt, tools/proof_mutation/mutate.py, tools/lw_sw_witness/prove_repeat_lw.py]
after: [5]
refined: true
hitl: false
risk: high
---

# Establish reachable timed trace soundness

## Description

Use device preservation and independent observations to compose the timed theorem. Supply the final proved source for freezing.

## Requirements

- **E04-REQ-16 — Outcome** The kernels shall accept step_sound and inductive run_sound for every reachable timed state.
- **E04-REQ-17 — Failure** IF a reachable state falls outside Supported, THEN the completion report shall identify a proof gap.
- **E04-REQ-18 (OKR-4) — Measurement** WHEN verification finishes, the reviewer shall record both theorem names, kernel results and uncovered reachable states.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E04-REQ-16 | Power-on states, admitted inputs, independently bounded events and subsystem lemmas | The kernels shall accept step_sound and inductive run_sound for every reachable timed state. |
| E04-REQ-17 | a reachable state falls outside Supported | The completion report shall identify a proof gap. |
| E04-REQ-18 | Completed run | Both theorem names, kernel results and uncovered reachable states. |

Verify: Run P2. Check base and successor cases for arbitrary n, a two-step witness, complete reachability and rejection of an out-of-band event. Require M3 evidence separately from proof success.

## References

- Parent — [epic-proof](../epic-proof.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave9-mutation-hardening.md](../../../../../docs/validation/wave9-mutation-hardening.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
