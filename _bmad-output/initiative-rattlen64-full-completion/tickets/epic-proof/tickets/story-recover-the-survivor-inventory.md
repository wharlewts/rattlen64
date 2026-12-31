---
id: 1
type: story
title: "Recover the survivor inventory"
parent: epic-proof
covers: [E04-REQ-01, E04-REQ-02, E04-REQ-03]
okrs: [OKR-4]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, docs/validation/wave9-mutation-hardening.md, docs/spec/toplevel.md, crates/n64/src/lib.rt, crates/n64/specs/Lib.antt, tools/proof_mutation/mutate.py, tools/lw_sw_witness/prove_repeat_lw.py]
after: []
refined: true
hitl: false
risk: high
---

# Recover the survivor inventory

## Description

Reconcile historical mutation manifests and give each survivor an evidence-backed disposition. Supply witnesses for stronger contracts.

## Requirements

- **E04-REQ-01 — Outcome** The ledger shall account for 80 kills, 23 survivors and five invalids by ID.
- **E04-REQ-02 — Failure** IF an original manifest cannot be recovered, THEN the report shall mark that reconstruction unverified.
- **E04-REQ-03 (OKR-4) — Measurement** WHEN verification finishes, the reviewer shall record per-crate verdicts and the 23 survivor dispositions.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E04-REQ-01 | Original seed 20261236 plan, source and verdicts plus 20261235 variants | The ledger shall account for 80 kills, 23 survivors and five invalids by ID. |
| E04-REQ-02 | an original manifest cannot be recovered | The report shall mark that reconstruction unverified. |
| E04-REQ-03 | Completed run | Per-crate verdicts and the 23 survivor dispositions. |

Verify: Apply P1. Distinguish each survivor by state and wrong output or reviewed equivalence argument. Preserve unresolved cases. Check all nine named RSP and N64 survivors and all remaining crates.

## References

- Parent — [epic-proof](../epic-proof.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [docs/validation/wave9-mutation-hardening.md](../../../../../docs/validation/wave9-mutation-hardening.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
