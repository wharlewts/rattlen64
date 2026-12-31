---
type: "epic"
title: "Verify downstream determinism"
parent: "initiative-rattlen64-full-completion"
covers: ["CAP-6"]
okrs: ["OKR-6"]
invariants: ["INV-1", "INV-2", "INV-3", "INV-4", "INV-5"]
sources: ["_bmad-output/initiative-rattlen64-full-completion/initiative-rattlen64-full-completion.md", "_bmad-output/initiative-rattlen64-full-completion/planning-inputs.md"]
companions: ["_bmad-output/initiative-rattlen64-full-completion/release-ledger.md"]
after: []
refined: true
risk: "high"
---

# Verify downstream determinism

## Description

Validate input identities independently. Sync a disposable copy only after candidate platform replay, then compare checkpoint continuation.

## Outcome

Reproduce the candidate in isolated consumers with verified input, visible frame changes and deterministic restore.

## OKRs

| ID | Historical or provisional baseline | Required outcome | Measurement |
|---|---|---|---|
| OKR-6 | Earlier pin 7ca736c, five smoke runs, 101 entries | Reproduce the candidate in isolated consumers with verified input, visible frame changes and deterministic restore. | Pin hashes, test logs, poll counts and frame and checkpoint hashes |

## Invariants

- **INV-1 — Software only** Agents shall confine execution to offline software with authorized local inputs.
- **INV-2 — Soundness** The core shall preserve deterministic total Rattle under the proof and memory rules in the release ledger.
- **INV-3 — Scoring** Reviewers shall apply the frozen mode and oracle rules to every result.
- **INV-4 — Provenance** Each result shall identify the exact candidate, tools, command, inputs and outputs in a sanitized receipt.
- **INV-5 — Fail closed** IF a required check lacks matching passing evidence, THEN the release report shall keep that gate open.

## Requirements

- **E06-REQ-01 — Outcome** The validator shall account for each input by revision, stream digest and controller metadata.
- **E06-REQ-02 — Failure** IF a stream has no matching authorized ROM revision, THEN the report shall mark playback blocked.
- **E06-REQ-03 (OKR-6) — Measurement** WHEN verification finishes, the reviewer shall record stream counts and identity mismatches.
- **E06-REQ-04 — Outcome** The replay verifier shall produce five verified input receipts on the intended core.
- **E06-REQ-05 — Failure** IF polls are zero or generated hashes differ, THEN the parity check shall fail.
- **E06-REQ-06 (OKR-6) — Measurement** WHEN verification finishes, the reviewer shall record the source pin, generated hashes, polls, cycles, samples and frame deltas for each run.
- **E06-REQ-07 — Outcome** The comparison shall match architectural state and frame hashes at every common checkpoint.
- **E06-REQ-08 — Failure** IF the first divergent checkpoint is found, THEN the report shall preserve its prior matching state.
- **E06-REQ-09 (OKR-6) — Measurement** WHEN verification finishes, the reviewer shall record state and frame hashes at each checkpoint across all continuations.

## Story Coverage Matrix

| Story | Outcome | Requirements | Invariants | OKR |
|---|---|---|---|---|
| [S1](tickets/story-validate-the-input-library.md) | Validate the input library | E06-REQ-01, E06-REQ-02, E06-REQ-03 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-6 |
| [S2](tickets/story-verify-the-isolated-truen64-pin.md) | Verify the isolated trueN64 pin | E06-REQ-04, E06-REQ-05, E06-REQ-06 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-6 |
| [S3](tickets/story-compare-framezero-checkpoint-continuation.md) | Compare FrameZero checkpoint continuation | E06-REQ-07, E06-REQ-08, E06-REQ-09 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-6 |

## Done when

- Reproduce the candidate in isolated consumers with verified input, visible frame changes and deterministic restore.
- Reproduce the integrated result using pin hashes, test logs, poll counts and frame and checkpoint hashes on the final candidate.
- Confirm every negative control rejects its specified failure. Retain an explicit open gate for any missing input.

## Boundaries

Own input validation, isolated core parity and checkpoint comparison. No change to another epic's scoring rules or physical operations.

## References

- Parent — [RattleN64 Full Completion](../../initiative-rattlen64-full-completion.md), CAP-6
- Verification — [release ledger](../../release-ledger.md)
- Evidence — [Planning inputs](../../planning-inputs.md)

## Notes

- Decision: 2026-12-31. Validate input identities independently. Sync a disposable copy only after candidate platform replay, then compare checkpoint continuation.
- Risk is high because false credit can admit an incorrect release. Recheck receipt identity against the integrated snapshot.
