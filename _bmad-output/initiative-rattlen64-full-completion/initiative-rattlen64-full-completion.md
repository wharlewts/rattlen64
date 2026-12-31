---
type: "initiative"
title: "RattleN64 Full Completion"
okrs: ["OKR-1", "OKR-2", "OKR-3", "OKR-4", "OKR-5", "OKR-6"]
sources: ["_bmad-output/initiative-rattlen64-full-completion/planning-inputs.md", "docs/spec/toplevel.md", "goals.md", "goals-2h.md", "docs/validation/wave9-mutation-hardening.md", "docs/validation/wave9-rdp-copy-textured.md", "docs/validation/wave5-commercial.md", "docs/validation/wave8-discriminators.md", "docs/validation/wave8-vi-cadence.md", "docs/validation/wave5-vi-bank-conflict.md", "docs/validation/diagnostic-waves.md"]
companions: ["_bmad-output/initiative-rattlen64-full-completion/release-ledger.md"]
risk: "high"
---

# RattleN64 Full Completion

## Description

The release owner needs one answer for a specific console revision. The [release ledger](release-ledger.md) separates historical passes, provisional edits, failing controls and missing physical evidence. The current verdict is **open**.

## Outcome

Maintainers can reproduce every functional, timing, proof and consumer result for one candidate and identify every unsupported claim.

## OKRs

| ID | Historical or provisional baseline | Required outcome | Measurement |
|---|---|---|---|
| OKR-1 | 20/20 fill, local 8/8 and 84/84, earlier expansion 47/72 | Match every frozen RDP case byte for byte, including hidden state where applicable. | Full memory diffs by family, including all pinned upstream suites |
| OKR-2 | 313 active, 286 clean of 317 | Reach 317/317 active and independently 317/317 clean. | Full fixed-input replay with per-title receipts |
| OKR-3 | CP1 0/40, CPU 0/42, paired conflicts 1/36 | Meet all pinned timing bands and exact cases while retaining variable observations. | Per-operation residuals and held-out interval membership |
| OKR-4 | 80/103 seen, 30 LW/SW cases, whole-console theorem open | Pass the unseen panel and prove M2–M5 over all reachable states. | Witness-backed mutation score and independent kernel replay |
| OKR-5 | Historical 12 crates, 25/25, 5088 per mode. Current hygiene fails. | Pass every applicable release check on one candidate across all five trees. | Digest-matched replay, negative controls and per-suite receipts |
| OKR-6 | Earlier pin 7ca736c, five smoke runs, 101 entries | Reproduce the candidate in isolated consumers with verified input, visible frame changes and deterministic restore. | Pin hashes, test logs, poll counts and frame and checkpoint hashes |

## Capabilities

| ID | Capability | Owning epic | Measure |
|---|---|---|---|
| CAP-1 | Match every frozen RDP case byte for byte, including hidden state where applicable. | [Reproduce and complete renderer conformance](tickets/epic-renderer/epic-renderer.md) | OKR-1 |
| CAP-2 | Reach 317/317 active and independently 317/317 clean. | [Recover commercial execution](tickets/epic-commercial/epic-commercial.md) | OKR-2 |
| CAP-3 | Meet all pinned timing bands and exact cases while retaining variable observations. | [Adjudicate pipeline timing](tickets/epic-timing/epic-timing.md) | OKR-3 |
| CAP-4 | Pass the unseen panel and prove M2–M5 over all reachable states. | [Strengthen contracts and prove console behavior](tickets/epic-proof/epic-proof.md) | OKR-4 |
| CAP-5 | Pass every applicable release check on one candidate across all five trees. | [Certify the frozen release matrix](tickets/epic-certification/epic-certification.md) | OKR-5 |
| CAP-6 | Reproduce the candidate in isolated consumers with verified input, visible frame changes and deterministic restore. | [Verify downstream determinism](tickets/epic-consumers/epic-consumers.md) | OKR-6 |

## Execution order

Start with the first renderer story. In separate workspaces, the first commercial, timing, proof and input stories can proceed independently. Read each row left to right for priority. The two certification replays can run in parallel. Cross-epic waits are enforced by the story manifests.

| Priority | Work in priority order |
|---|---|
| 1 · Renderer | [Reproduce seeded replay on a compliant build](tickets/epic-renderer/tickets/story-reproduce-seeded-replay-on-a-compliant-build.md) → [Lock copy and one cycle results](tickets/epic-renderer/tickets/story-lock-copy-and-one-cycle-results.md) → [Verify transfers and flipped rectangles](tickets/epic-renderer/tickets/story-verify-transfers-and-flipped-rectangles.md) → [Resolve expanded sampling mismatches](tickets/epic-renderer/tickets/story-resolve-expanded-sampling-mismatches.md) → [Close combiner coverage and blending](tickets/epic-renderer/tickets/story-close-combiner-coverage-and-blending.md) |
| 2 · Commercial | [Trace the first DK64 instruction](tickets/epic-commercial/tickets/story-trace-the-first-dk64-instruction.md) → [Locate the Namco wait after PI](tickets/epic-commercial/tickets/story-locate-the-namco-wait-after-pi.md) → [Find both BattleTanx list producers](tickets/epic-commercial/tickets/story-find-both-battletanx-list-producers.md) → [Separate genuine stalls from interrupt counts](tickets/epic-commercial/tickets/story-separate-genuine-stalls-from-interrupt-counts.md) → [Verify both commercial denominators](tickets/epic-commercial/tickets/story-verify-both-commercial-denominators.md) |
| 3 · Timing | [Distinguish active scanout from empty video](tickets/epic-timing/tickets/story-distinguish-active-scanout-from-empty-video.md) → [Test bank conflict predictions offline](tickets/epic-timing/tickets/story-test-bank-conflict-predictions-offline.md) → [Adjudicate recorded timing evidence](tickets/epic-timing/tickets/story-adjudicate-recorded-timing-evidence.md) → [Verify VI output against the pinned suites](tickets/epic-timing/tickets/story-verify-vi-output-against-the-pinned-suites.md) |
| 4 · Proof | [Recover the survivor inventory](tickets/epic-proof/tickets/story-recover-the-survivor-inventory.md) → [Strengthen general postconditions](tickets/epic-proof/tickets/story-strengthen-general-postconditions.md) → [Relate reference memory to machine steps](tickets/epic-proof/tickets/story-relate-reference-memory-to-machine-steps.md) → [Prove remaining CPU transitions](tickets/epic-proof/tickets/story-prove-remaining-cpu-transitions.md) → [Prove concurrent device transitions](tickets/epic-proof/tickets/story-prove-concurrent-device-transitions.md) → [Establish reachable timed trace soundness](tickets/epic-proof/tickets/story-establish-reachable-timed-trace-soundness.md) → [Grade one unseen panel](tickets/epic-proof/tickets/story-grade-one-unseen-panel.md) |
| 5 · Certification | [Rebuild all five proof receipts](tickets/epic-certification/tickets/story-rebuild-all-five-proof-receipts.md) → [Replay functional and timing matrices](tickets/epic-certification/tickets/story-replay-functional-and-timing-matrices.md) → [Reconcile the core release decision](tickets/epic-certification/tickets/story-reconcile-the-core-release-decision.md) |
| 6 · Consumers | [Validate the input library](tickets/epic-consumers/tickets/story-validate-the-input-library.md) → [Verify the isolated trueN64 pin](tickets/epic-consumers/tickets/story-verify-the-isolated-truen64-pin.md) → [Compare FrameZero checkpoint continuation](tickets/epic-consumers/tickets/story-compare-framezero-checkpoint-continuation.md) |

**Review points.** A person checks the MIPS III reference functions in the third proof story. EEPROM timing remains open without independent native records.

**Silicon dependency.** The third timing story is blocked pending independent records. Final device composition, holdout grading, certification and consumer sign-off wait for the approved timing model. Run provisional checks on stable software snapshots in parallel. Keep the fresh holdout sealed until the candidate is frozen.

## Invariants

- **INV-1 — Software only** Agents shall confine execution to offline software with authorized local inputs.
- **INV-2 — Soundness** The core shall preserve deterministic total Rattle under the proof and memory rules in the release ledger.
- **INV-3 — Scoring** Reviewers shall apply the frozen mode and oracle rules to every result.
- **INV-4 — Provenance** Each result shall identify the exact candidate, tools, command, inputs and outputs in a sanitized receipt.
- **INV-5 — Fail closed** IF a required check lacks matching passing evidence, THEN the release report shall keep that gate open.

## Done when

- Replay R1, R2 and C1 against the frozen inventories with zero missing cases and both commercial targets met.
- Confirm every T1 row against its adjudicated oracle. Keep silicon-dependent items open until matching independent evidence exists.
- Recompute P1 on the single unseen panel and verify M1–M5 including timed reachability under P2.
- Reproduce G1 and G2 for the same release source and all required variants. Reject a mismatched receipt.
- Compare D1 pins and checkpoints, then independently rerun G3 including consumer results. No required failure, block, skip, pending or unrun row may remain.

## Boundaries

- The renderer owns RDP and capture tools. Commercial owns the boot runner. Timing owns isolated VI arbitration and recorded observations. Proof owns reference definitions and fault panels. Certification owns the evidence index, historical witnesses and software suites. Consumers own isolated sync and playback checks.
- Exclude physical operations, publication, deployments, live sibling changes, route search, and frontend redesign. Missing silicon remains a release blocker.
- The backlog is ready for pickup subject to its dependencies. Starting work and signing off the release are separate decisions.

## References

- Contract — [release matrix](../../README.md#adjudicated-release-matrix--mode-scope) and [theorem](../../docs/spec/toplevel.md)
- Scope — [Wave 10 goals](planning-inputs.md) and [handoff](planning-inputs.md)
- Research — [original study](planning-inputs.md) and [independent checks](planning-inputs.md)
- Companion — [release ledger and commands](release-ledger.md)

## Notes

- Decision: 2026-12-31. The user requires every release gate and forbids physical access.
- Decision: 2026-12-31. Use seeded replay first because eight comparisons depend on transport. Permit independent host traces, isolated timing, survivor triage and input validation. Require one immutable snapshot before final scoring.
- Source conflict: Historical seed 20261235 totals differ. P1 preserves both. G1 also requires reconciling 13 directed kills with the actual edits before credit.
- Source conflict: Historical audit coverage and the Wave 9 narrative refer to different evidence. Rebuild G1 before carrying any result forward.
