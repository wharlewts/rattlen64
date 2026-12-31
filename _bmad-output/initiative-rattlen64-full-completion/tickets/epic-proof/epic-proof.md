---
type: "epic"
title: "Strengthen contracts and prove console behavior"
parent: "initiative-rattlen64-full-completion"
covers: ["CAP-4"]
okrs: ["OKR-4"]
invariants: ["INV-1", "INV-2", "INV-3", "INV-4", "INV-5"]
sources: ["_bmad-output/initiative-rattlen64-full-completion/initiative-rattlen64-full-completion.md", "docs/validation/wave9-mutation-hardening.md"]
companions: ["_bmad-output/initiative-rattlen64-full-completion/release-ledger.md"]
after: []
refined: true
risk: "high"
---

# Strengthen contracts and prove console behavior

## Description

Triage and reference design use independent inputs. Sequence shared proof edits, then grade only a frozen candidate.

## Outcome

Pass the unseen panel and prove M2–M5 over all reachable states.

## OKRs

| ID | Historical or provisional baseline | Required outcome | Measurement |
|---|---|---|---|
| OKR-4 | 80/103 seen, 30 LW/SW cases, whole-console theorem open | Pass the unseen panel and prove M2–M5 over all reachable states. | Witness-backed mutation score and independent kernel replay |

## Invariants

- **INV-1 — Software only** Agents shall confine execution to offline software with authorized local inputs.
- **INV-2 — Soundness** The core shall preserve deterministic total Rattle under the proof and memory rules in the release ledger.
- **INV-3 — Scoring** Reviewers shall apply the frozen mode and oracle rules to every result.
- **INV-4 — Provenance** Each result shall identify the exact candidate, tools, command, inputs and outputs in a sanitized receipt.
- **INV-5 — Fail closed** IF a required check lacks matching passing evidence, THEN the release report shall keep that gate open.

## Requirements

- **E04-REQ-01 — Outcome** The ledger shall account for 80 kills, 23 survivors and five invalids by ID.
- **E04-REQ-02 — Failure** IF an original manifest cannot be recovered, THEN the report shall mark that reconstruction unverified.
- **E04-REQ-03 (OKR-4) — Measurement** WHEN verification finishes, the reviewer shall record per-crate verdicts and the 23 survivor dispositions.
- **E04-REQ-04 — Outcome** The prover shall reject each witnessed defect covered by a new postcondition.
- **E04-REQ-05 — Failure** IF a contract excludes a previously valid input, THEN the review shall reject it.
- **E04-REQ-06 (OKR-4) — Measurement** WHEN verification finishes, the reviewer shall record witnessed rejections and the executable diff size.
- **E04-REQ-07 — Outcome** The reference relation shall cover every architectural field after each supported LW/SW step.
- **E04-REQ-08 — Failure** IF bookkeeping affects a later architectural observation, THEN the relation check shall fail.
- **E04-REQ-09 (OKR-4) — Measurement** WHEN verification finishes, the reviewer shall record covered state fields, 30 case IDs and negative controls.
- **E04-REQ-10 — Outcome** The CPU proof shall provide a matching reference event for each supported transition.
- **E04-REQ-11 — Failure** IF an instruction or exceptional edge has no lemma, THEN the inventory shall report that edge as open.
- **E04-REQ-12 (OKR-4) — Measurement** WHEN verification finishes, the reviewer shall record proof and witness IDs for each opcode and exception class.
- **E04-REQ-13 — Outcome** Each subsystem proof shall preserve Rel for every admitted event ordering.
- **E04-REQ-14 — Failure** IF a DMA witness incorrectly observes a private dirty line, THEN the reference comparison shall reject it.
- **E04-REQ-15 (OKR-4) — Measurement** WHEN verification finishes, the reviewer shall record transition coverage by device and ordering.
- **E04-REQ-16 — Outcome** The kernels shall accept step_sound and inductive run_sound for every reachable timed state.
- **E04-REQ-17 — Failure** IF a reachable state falls outside Supported, THEN the completion report shall identify a proof gap.
- **E04-REQ-18 (OKR-4) — Measurement** WHEN verification finishes, the reviewer shall record both theorem names, kernel results and uncovered reachable states.
- **E04-REQ-19 — Outcome** The scorecard shall satisfy the aggregate and per-crate thresholds in P1.
- **E04-REQ-20 — Failure** IF a threshold is missed, THEN the ledger shall retain the failed panel without replacement.
- **E04-REQ-21 (OKR-4) — Measurement** WHEN verification finishes, the reviewer shall record all five verdict counts, denominators, seed and per-crate scores.

## Story Coverage Matrix

| Story | Outcome | Requirements | Invariants | OKR |
|---|---|---|---|---|
| [S1](tickets/story-recover-the-survivor-inventory.md) | Recover the survivor inventory | E04-REQ-01, E04-REQ-02, E04-REQ-03 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-4 |
| [S2](tickets/story-strengthen-general-postconditions.md) | Strengthen general postconditions | E04-REQ-04, E04-REQ-05, E04-REQ-06 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-4 |
| [S3](tickets/story-relate-reference-memory-to-machine-steps.md) | Relate reference memory to machine steps | E04-REQ-07, E04-REQ-08, E04-REQ-09 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-4 |
| [S4](tickets/story-prove-remaining-cpu-transitions.md) | Prove remaining CPU transitions | E04-REQ-10, E04-REQ-11, E04-REQ-12 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-4 |
| [S5](tickets/story-prove-concurrent-device-transitions.md) | Prove concurrent device transitions | E04-REQ-13, E04-REQ-14, E04-REQ-15 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-4 |
| [S6](tickets/story-establish-reachable-timed-trace-soundness.md) | Establish reachable timed trace soundness | E04-REQ-16, E04-REQ-17, E04-REQ-18 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-4 |
| [S7](tickets/story-grade-one-unseen-panel.md) | Grade one unseen panel | E04-REQ-19, E04-REQ-20, E04-REQ-21 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-4 |

## Done when

- Pass the unseen panel and prove M2–M5 over all reachable states.
- Reproduce the integrated result using witness-backed mutation score and independent kernel replay on the final candidate.
- Confirm every negative control rejects its specified failure. Retain an explicit open gate for any missing input.

## Boundaries

Own mutation evaluation, independent specification and transition proofs. No change to another epic's scoring rules or physical operations.

## References

- Parent — [RattleN64 Full Completion](../../initiative-rattlen64-full-completion.md), CAP-4
- Verification — [release ledger](../../release-ledger.md)
- Evidence — [docs/validation/wave9-mutation-hardening.md](../../../../docs/validation/wave9-mutation-hardening.md)

## Notes

- Decision: 2026-12-31. Triage and reference design use independent inputs. Sequence shared proof edits, then grade only a frozen candidate.
- Risk is high because false credit can admit an incorrect release. Recheck receipt identity against the integrated snapshot.
