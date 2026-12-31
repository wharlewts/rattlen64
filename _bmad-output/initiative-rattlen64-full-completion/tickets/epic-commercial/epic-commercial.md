---
type: "epic"
title: "Recover commercial execution"
parent: "initiative-rattlen64-full-completion"
covers: ["CAP-2"]
okrs: ["OKR-2"]
invariants: ["INV-1", "INV-2", "INV-3", "INV-4", "INV-5"]
sources: ["_bmad-output/initiative-rattlen64-full-completion/initiative-rattlen64-full-completion.md", "docs/validation/wave4-commercial.md"]
companions: ["_bmad-output/initiative-rattlen64-full-completion/release-ledger.md"]
after: []
refined: true
risk: "high"
---

# Recover commercial execution

## Description

Run host traces independently of renderer work. Order changes to shared boot and runner code before the library replay.

## Outcome

Reach 317/317 active and independently 317/317 clean.

## OKRs

| ID | Historical or provisional baseline | Required outcome | Measurement |
|---|---|---|---|
| OKR-2 | 313 active, 286 clean of 317 | Reach 317/317 active and independently 317/317 clean. | Full fixed-input replay with per-title receipts |

## Invariants

- **INV-1 — Software only** Agents shall confine execution to offline software with authorized local inputs.
- **INV-2 — Soundness** The core shall preserve deterministic total Rattle under the proof and memory rules in the release ledger.
- **INV-3 — Scoring** Reviewers shall apply the frozen mode and oracle rules to every result.
- **INV-4 — Provenance** Each result shall identify the exact candidate, tools, command, inputs and outputs in a sanitized receipt.
- **INV-5 — Fail closed** IF a required check lacks matching passing evidence, THEN the release report shall keep that gate open.

## Requirements

- **E02-REQ-01 — Outcome** The trace shall record both complete 4096-byte IMEM views at CPU writes, DMA, unhalt and first fetch.
- **E02-REQ-02 — Failure** IF both views agree at fetch, THEN the trace shall follow retirement through SP_WR_LEN 0xFE817000 and the 0x2FE1C0 cookie.
- **E02-REQ-03 (OKR-2) — Measurement** WHEN verification finishes, the reviewer shall record the first divergent event, both IMEM digests and boot outcomes.
- **E02-REQ-04 — Outcome** The trace shall identify the awaited event with its producer and interrupt state.
- **E02-REQ-05 — Failure** IF no controller polls occur, THEN the report shall withhold input playback credit.
- **E02-REQ-06 (OKR-2) — Measurement** WHEN verification finishes, the reviewer shall record the repeated PC, awaited event, poll count and both input outcomes.
- **E02-REQ-07 — Outcome** The trace shall identify the first initialization, overwrite or missed scheduling event for each list head.
- **E02-REQ-08 — Failure** IF a proposed fix bypasses a guest fault, THEN the regression shall reject the change.
- **E02-REQ-09 (OKR-2) — Measurement** WHEN verification finishes, the reviewer shall record both fault PCs, producer events and boot control results.
- **E02-REQ-10 — Outcome** The report shall assign each title a first divergence or an explicit unresolved reason.
- **E02-REQ-11 — Failure** IF an EXL transition has only a stale exception code, THEN the diagnostic shall exclude it from confirmed interrupt events.
- **E02-REQ-12 (OKR-2) — Measurement** WHEN verification finishes, the reviewer shall record the 31 original labels and their witness dispositions.
- **E02-REQ-13 — Outcome** The scorecard shall show 317 active and 317 clean from independent predicates.
- **E02-REQ-14 — Failure** IF any title or input identity is missing, THEN the scorecard shall label the result a subset.
- **E02-REQ-15 (OKR-2) — Measurement** WHEN verification finishes, the reviewer shall record separate active, clean, poll and frame results across 317 titles.

## Story Coverage Matrix

| Story | Outcome | Requirements | Invariants | OKR |
|---|---|---|---|---|
| [S1](tickets/story-trace-the-first-dk64-instruction.md) | Trace the first DK64 instruction | E02-REQ-01, E02-REQ-02, E02-REQ-03 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-2 |
| [S2](tickets/story-locate-the-namco-wait-after-pi.md) | Locate the Namco wait after PI | E02-REQ-04, E02-REQ-05, E02-REQ-06 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-2 |
| [S3](tickets/story-find-both-battletanx-list-producers.md) | Find both BattleTanx list producers | E02-REQ-07, E02-REQ-08, E02-REQ-09 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-2 |
| [S4](tickets/story-separate-genuine-stalls-from-interrupt-counts.md) | Separate genuine stalls from interrupt counts | E02-REQ-10, E02-REQ-11, E02-REQ-12 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-2 |
| [S5](tickets/story-verify-both-commercial-denominators.md) | Verify both commercial denominators | E02-REQ-13, E02-REQ-14, E02-REQ-15 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-2 |

## Done when

- Reach 317/317 active and independently 317/317 clean.
- Reproduce the integrated result using full fixed-input replay with per-title receipts on the final candidate.
- Confirm every negative control rejects its specified failure. Retain an explicit open gate for any missing input.

## Boundaries

Own boot diagnostics, generic recovery and commercial classification. No change to another epic's scoring rules or physical operations.

## References

- Parent — [RattleN64 Full Completion](../../initiative-rattlen64-full-completion.md), CAP-2
- Verification — [release ledger](../../release-ledger.md)
- Evidence — [docs/validation/wave4-commercial.md](../../../../docs/validation/wave4-commercial.md)

## Notes

- Decision: 2026-12-31. Run host traces independently of renderer work. Order changes to shared boot and runner code before the library replay.
- Risk is high because false credit can admit an incorrect release. Recheck receipt identity against the integrated snapshot.
