---
type: "epic"
title: "Reproduce and complete renderer conformance"
parent: "initiative-rattlen64-full-completion"
covers: ["CAP-1"]
okrs: ["OKR-1"]
invariants: ["INV-1", "INV-2", "INV-3", "INV-4", "INV-5"]
sources: ["_bmad-output/initiative-rattlen64-full-completion/initiative-rattlen64-full-completion.md", "_bmad-output/initiative-rattlen64-full-completion/planning-inputs.md"]
companions: ["_bmad-output/initiative-rattlen64-full-completion/release-ledger.md"]
after: []
refined: true
risk: "high"
---

# Reproduce and complete renderer conformance

## Description

Prove transport before interpreting draws. Serialize shared command and pixel paths.

## Outcome

Match every frozen RDP case byte for byte, including hidden state where applicable.

## OKRs

| ID | Historical or provisional baseline | Required outcome | Measurement |
|---|---|---|---|
| OKR-1 | 20/20 fill, local 8/8 and 84/84, earlier expansion 47/72 | Match every frozen RDP case byte for byte, including hidden state where applicable. | Full memory diffs by family, including all pinned upstream suites |

## Invariants

- **INV-1 — Software only** Agents shall confine execution to offline software with authorized local inputs.
- **INV-2 — Soundness** The core shall preserve deterministic total Rattle under the proof and memory rules in the release ledger.
- **INV-3 — Scoring** Reviewers shall apply the frozen mode and oracle rules to every result.
- **INV-4 — Provenance** Each result shall identify the exact candidate, tools, command, inputs and outputs in a sanitized receipt.
- **INV-5 — Fail closed** IF a required check lacks matching passing evidence, THEN the release report shall keep that gate open.

## Requirements

- **E01-REQ-01 — Outcome** The runner shall preserve all 4194304 RDRAM bytes and 4096 logical TMEM bytes across one sync at CURRENT = END.
- **E01-REQ-02 — Failure** IF a seed length differs by one byte, THEN the runner shall reject it without output files.
- **E01-REQ-03 (OKR-1) — Measurement** WHEN verification finishes, the reviewer shall record seed lengths, sync count, final pointer and both buffer digests.
- **E01-REQ-04 — Outcome** Replay shall match all four copy and all four one-cycle full-memory hashes.
- **E01-REQ-05 — Failure** IF a byte diverges, THEN the report shall identify the first affected span with expected and actual values.
- **E01-REQ-06 (OKR-1) — Measurement** WHEN verification finishes, the reviewer shall record four copy and four textured outcomes with initial, expected and actual hashes.
- **E01-REQ-07 — Outcome** Replay shall match all 84 TMEM digests with unchanged source RAM.
- **E01-REQ-08 — Failure** IF flip swaps the wrong axis, THEN the paired coordinate test shall identify the first incorrect pixel.
- **E01-REQ-09 (OKR-1) — Measurement** WHEN verification finishes, the reviewer shall record all 84 transfer outcomes and both axis comparisons.
- **E01-REQ-10 — Outcome** Replay shall match the 56 non-combiner outputs in full.
- **E01-REQ-11 — Failure** IF a case cannot be recovered, THEN the report shall mark its original identity blocked.
- **E01-REQ-12 (OKR-1) — Measurement** WHEN verification finishes, the reviewer shall record all 72 identities with separate sampling and combiner totals.
- **E01-REQ-13 — Outcome** The comparator shall report zero differing bytes across the frozen RDP inventory.
- **E01-REQ-14 — Failure** IF hidden bits cannot round-trip independently, THEN the comparator shall reject coverage claims.
- **E01-REQ-15 (OKR-1) — Measurement** WHEN verification finishes, the reviewer shall record per-family pass counts, hidden-bit diffs and full RDRAM hashes.

## Story Coverage Matrix

| Story | Outcome | Requirements | Invariants | OKR |
|---|---|---|---|---|
| [S1](tickets/story-reproduce-seeded-replay-on-a-compliant-build.md) | Reproduce seeded replay on a compliant build | E01-REQ-01, E01-REQ-02, E01-REQ-03 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-1 |
| [S2](tickets/story-lock-copy-and-one-cycle-results.md) | Lock copy and one cycle results | E01-REQ-04, E01-REQ-05, E01-REQ-06 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-1 |
| [S3](tickets/story-verify-transfers-and-flipped-rectangles.md) | Verify transfers and flipped rectangles | E01-REQ-07, E01-REQ-08, E01-REQ-09 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-1 |
| [S4](tickets/story-resolve-expanded-sampling-mismatches.md) | Resolve expanded sampling mismatches | E01-REQ-10, E01-REQ-11, E01-REQ-12 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-1 |
| [S5](tickets/story-close-combiner-coverage-and-blending.md) | Close combiner coverage and blending | E01-REQ-13, E01-REQ-14, E01-REQ-15 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-1 |

## Done when

- Match every frozen RDP case byte for byte, including hidden state where applicable.
- Reproduce the integrated result using full memory diffs by family, including all pinned upstream suites on the final candidate.
- Confirm every negative control rejects its specified failure. Retain an explicit open gate for any missing input.

## Boundaries

Own RDP transport, command execution and differential comparisons. No change to another epic's scoring rules or physical operations.

## References

- Parent — [RattleN64 Full Completion](../../initiative-rattlen64-full-completion.md), CAP-1
- Verification — [release ledger](../../release-ledger.md)
- Evidence — [Planning inputs](../../planning-inputs.md)

## Notes

- Decision: 2026-12-31. Prove transport before interpreting draws. Serialize shared command and pixel paths.
- Risk is high because false credit can admit an incorrect release. Recheck receipt identity against the integrated snapshot.
