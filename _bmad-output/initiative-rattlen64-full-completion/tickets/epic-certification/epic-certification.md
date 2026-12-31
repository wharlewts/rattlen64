---
type: "epic"
title: "Certify the frozen release matrix"
parent: "initiative-rattlen64-full-completion"
covers: ["CAP-5"]
okrs: ["OKR-5"]
invariants: ["INV-1", "INV-2", "INV-3", "INV-4", "INV-5"]
sources: ["_bmad-output/initiative-rattlen64-full-completion/initiative-rattlen64-full-completion.md", "Makefile"]
companions: ["_bmad-output/initiative-rattlen64-full-completion/release-ledger.md"]
after: ["epic-proof"]
refined: true
risk: "high"
---

# Certify the frozen release matrix

## Description

Use the frozen source from proof grading. Independent proof and platform checks can run in isolated output trees.

## Outcome

Pass every applicable release check on one candidate across all five trees.

## OKRs

| ID | Historical or provisional baseline | Required outcome | Measurement |
|---|---|---|---|
| OKR-5 | Historical 12 crates, 25/25, 5088 per mode. Current hygiene fails. | Pass every applicable release check on one candidate across all five trees. | Digest-matched replay, negative controls and per-suite receipts |

## Invariants

- **INV-1 — Software only** Agents shall confine execution to offline software with authorized local inputs.
- **INV-2 — Soundness** The core shall preserve deterministic total Rattle under the proof and memory rules in the release ledger.
- **INV-3 — Scoring** Reviewers shall apply the frozen mode and oracle rules to every result.
- **INV-4 — Provenance** Each result shall identify the exact candidate, tools, command, inputs and outputs in a sanitized receipt.
- **INV-5 — Fail closed** IF a required check lacks matching passing evidence, THEN the release report shall keep that gate open.

## Requirements

- **E05-REQ-01 — Outcome** Both kernels shall accept every module of each of the five independently built trees.
- **E05-REQ-02 — Failure** IF a control is missing or counted as a kill, THEN the audit shall refuse certification.
- **E05-REQ-03 (OKR-5) — Measurement** WHEN verification finishes, the reviewer shall record each tree digest, kernel module totals and mutation verdicts.
- **E05-REQ-04 — Outcome** The replay report shall meet each applicable gate in G2 separately.
- **E05-REQ-05 — Failure** IF a raw oracle contradicts an adjudication, THEN the report shall show both outcomes with evidence.
- **E05-REQ-06 (OKR-5) — Measurement** WHEN verification finishes, the reviewer shall record per-mode raw and adjudicated suite totals.
- **E05-REQ-07 — Outcome** The report shall account for every required row against one candidate identity.
- **E05-REQ-08 — Failure** IF a gate is unresolved, THEN the report shall withhold core certification.
- **E05-REQ-09 (OKR-5) — Measurement** WHEN verification finishes, the reviewer shall record the status and evidence digest of each mandatory core gate.

## Story Coverage Matrix

| Story | Outcome | Requirements | Invariants | OKR |
|---|---|---|---|---|
| [S1](tickets/story-rebuild-all-five-proof-receipts.md) | Rebuild all five proof receipts | E05-REQ-01, E05-REQ-02, E05-REQ-03 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-5 |
| [S2](tickets/story-replay-functional-and-timing-matrices.md) | Replay functional and timing matrices | E05-REQ-04, E05-REQ-05, E05-REQ-06 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-5 |
| [S3](tickets/story-reconcile-the-core-release-decision.md) | Reconcile the core release decision | E05-REQ-07, E05-REQ-08, E05-REQ-09 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-5 |

## Done when

- Pass every applicable release check on one candidate across all five trees.
- Reproduce the integrated result using digest-matched replay, negative controls and per-suite receipts on the final candidate.
- Confirm every negative control rejects its specified failure. Retain an explicit open gate for any missing input.

## Boundaries

Own clean-room replay, historical preservation and the core verdict. No change to another epic's scoring rules or physical operations.

## References

- Parent — [RattleN64 Full Completion](../../initiative-rattlen64-full-completion.md), CAP-5
- Verification — [release ledger](../../release-ledger.md)
- Evidence — [Makefile](../../../../Makefile)

## Notes

- Decision: 2026-12-31. Use the frozen source from proof grading. Independent proof and platform checks can run in isolated output trees.
- Risk is high because false credit can admit an incorrect release. Recheck receipt identity against the integrated snapshot.
