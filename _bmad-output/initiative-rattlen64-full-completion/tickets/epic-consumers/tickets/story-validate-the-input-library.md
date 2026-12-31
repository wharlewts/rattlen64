---
id: 1
type: story
title: "Validate the input library"
parent: epic-consumers
covers: [E06-REQ-01, E06-REQ-02, E06-REQ-03]
okrs: [OKR-6]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-rattlen64-full-completion/release-ledger.md, _bmad-output/initiative-rattlen64-full-completion/planning-inputs.md, docs/validation/wave5-commercial.md, crates/n64/src/power_on.rt]
after: []
refined: true
hitl: false
risk: high
---

# Validate the input library

## Description

Establish a reproducible gameReplays manifest for the consumer comparison.

## Requirements

- **E06-REQ-01 — Outcome** The validator shall account for each input by revision, stream digest and controller metadata.
- **E06-REQ-02 — Failure** IF a stream has no matching authorized ROM revision, THEN the report shall mark playback blocked.
- **E06-REQ-03 (OKR-6) — Measurement** WHEN verification finishes, the reviewer shall record stream counts and identity mismatches.

## Invariants & Boundaries

INV-1 — Software only, INV-2 — Soundness, INV-3 — Scoring, INV-4 — Provenance, INV-5 — Fail closed. Apply all five [receipt checks](../../../release-ledger.md#receipt-review-for-every-story).

## Verification

| ID | Input or condition | Expected observation |
|---|---|---|
| E06-REQ-01 | Local gameReplays revision and 101 historical entries plus any additions | The validator shall account for each input by revision, stream digest and controller metadata. |
| E06-REQ-02 | a stream has no matching authorized ROM revision | The report shall mark playback blocked. |
| E06-REQ-03 | Completed run | Stream counts and identity mismatches. |

Verify: Run only the gameReplays validation in D1. Compare validated entries against the historical 101 by identity. Check P1 extraction against the 4398-tick Dam Agent control and reject a truncated stream.

## References

- Parent — [epic-consumers](../epic-consumers.md), Requirements
- Verification — [release ledger](../../../release-ledger.md)
- Evidence — [Planning inputs](../../../planning-inputs.md)

## Notes

- High risk because an incorrect result could admit a false release claim. Independently check that a mismatched source digest invalidates the receipt.
