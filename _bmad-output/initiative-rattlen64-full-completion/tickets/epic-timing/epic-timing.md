---
type: "epic"
title: "Adjudicate pipeline timing"
parent: "initiative-rattlen64-full-completion"
covers: ["CAP-3"]
okrs: ["OKR-3"]
invariants: ["INV-1", "INV-2", "INV-3", "INV-4", "INV-5"]
sources: ["_bmad-output/initiative-rattlen64-full-completion/initiative-rattlen64-full-completion.md", "docs/validation/wave8-vi-cadence.md"]
companions: ["_bmad-output/initiative-rattlen64-full-completion/release-ledger.md"]
after: []
refined: true
risk: "high"
---

# Adjudicate pipeline timing

## Description

Use an isolated timing overlay. Cadence and contention precede bank attribution and scanout comparisons.

## Outcome

Meet all pinned timing bands and exact cases while retaining variable observations.

## OKRs

| ID | Historical or provisional baseline | Required outcome | Measurement |
|---|---|---|---|
| OKR-3 | CP1 0/40, CPU 0/42, paired conflicts 1/36 | Meet all pinned timing bands and exact cases while retaining variable observations. | Per-operation residuals and held-out interval membership |

## Invariants

- **INV-1 — Software only** Agents shall confine execution to offline software with authorized local inputs.
- **INV-2 — Soundness** The core shall preserve deterministic total Rattle under the proof and memory rules in the release ledger.
- **INV-3 — Scoring** Reviewers shall apply the frozen mode and oracle rules to every result.
- **INV-4 — Provenance** Each result shall identify the exact candidate, tools, command, inputs and outputs in a sanitized receipt.
- **INV-5 — Fail closed** IF a required check lacks matching passing evidence, THEN the release report shall keep that gate open.

## Requirements

- **E03-REQ-01 — Outcome** The scorer shall report separate Count windows and operation residuals for every geometry.
- **E03-REQ-02 — Failure** IF a candidate loses any control, THEN the scorer shall reject that candidate.
- **E03-REQ-03 (OKR-3) — Measurement** WHEN verification finishes, the reviewer shall record per-operation errors, exact matches and interval membership.
- **E03-REQ-04 — Outcome** The scorer shall report in-band membership for every paired trial.
- **E03-REQ-05 — Failure** IF a contrast is missing, THEN the report shall keep the original denominator visible.
- **E03-REQ-06 (OKR-3) — Measurement** WHEN verification finishes, the reviewer shall record all hot, paired and address-bit contrasts by phase.
- **E03-REQ-07 — Outcome** The release matrix shall admit only independently supported timing behavior.
- **E03-REQ-08 — Failure** IF the evidence conflicts or remains incomplete, THEN the matrix shall keep the candidate isolated.
- **E03-REQ-09 (OKR-3) — Measurement** WHEN verification finishes, the reviewer shall record each prediction, observation, oracle class and admission decision.
- **E03-REQ-10 — Outcome** The VI comparator shall match every pinned output pixel.
- **E03-REQ-11 — Failure** IF a scanout mismatch appears, THEN the report shall identify the first differing field, line and pixel.
- **E03-REQ-12 (OKR-3) — Measurement** WHEN verification finishes, the reviewer shall record field and pixel differences for all 24 suites.

## Story Coverage Matrix

| Story | Outcome | Requirements | Invariants | OKR |
|---|---|---|---|---|
| [S1](tickets/story-distinguish-active-scanout-from-empty-video.md) | Distinguish active scanout from empty video | E03-REQ-01, E03-REQ-02, E03-REQ-03 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-3 |
| [S2](tickets/story-test-bank-conflict-predictions-offline.md) | Test bank conflict predictions offline | E03-REQ-04, E03-REQ-05, E03-REQ-06 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-3 |
| [S3](tickets/story-adjudicate-recorded-timing-evidence.md) | Adjudicate recorded timing evidence | E03-REQ-07, E03-REQ-08, E03-REQ-09 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-3 |
| [S4](tickets/story-verify-vi-output-against-the-pinned-suites.md) | Verify VI output against the pinned suites | E03-REQ-10, E03-REQ-11, E03-REQ-12 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-3 |

## Done when

- Meet all pinned timing bands and exact cases while retaining variable observations.
- Reproduce the integrated result using per-operation residuals and held-out interval membership on the final candidate.
- Confirm every negative control rejects its specified failure. Retain an explicit open gate for any missing input.

## Boundaries

Own offline VI and bus timing predictions and comparison with existing evidence. No change to another epic's scoring rules or physical operations.

## References

- Parent — [RattleN64 Full Completion](../../initiative-rattlen64-full-completion.md), CAP-3
- Verification — [release ledger](../../release-ledger.md)
- Evidence — [docs/validation/wave8-vi-cadence.md](../../../../docs/validation/wave8-vi-cadence.md)

## Notes

- Decision: 2026-12-31. Use an isolated timing overlay. Cadence and contention precede bank attribution and scanout comparisons.
- Risk is high because false credit can admit an incorrect release. Recheck receipt identity against the integrated snapshot.
