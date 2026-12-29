# Next eight hours of N64 validation

**First priority is the source of the VI timing error.** The best
directional match still missed every measured interval in its two
historical visits. The SP problem also needs a new observation. Two
resets with indistinguishable model traces gave different early
interrupt bits.

Use the [run prompt](goal-prompt.md) on public main. The verified
console stays separate from [experimental timing](tools/timing_candidate/README.md).
All timing remains UNPINNED. No hardware session is scheduled here.

## What the last hour established

| Area | Evidence | Still open |
|---|---|---|
| VI traffic | [72 configurations](tests/hw_probes/slot_replay.md), 1,728 warm model legs, 234 matching verdicts, 898 disagreements and 20 undecided. | Only 21/1,152 intervals touched or overlapped. The request-time line change left the main discrepancy intact. |
| VI probe | [Boot and observer crossover](docs/validation/position-cross.md) on 18 binaries. The packaged miss recurred on fresh inputs. | All 144 position cells lack silicon scores. The 120 predictions test model separation. |
| SP interrupt | [90 instrumented replays](tests/hw_probes/sp_queue.md) matched the original outputs and step counts. The queue was empty at every shared miss. | 38 SP reads missed across phases. Three differing hardware bits share complete recorded model trajectories. |
| Count and SI | The [packaged Count study](tests/hw_probes/drain_qualification.md) passed its controls. The [SI test](tests/hw_probes/advance_qualification.md) returned base throughout. | Four of 264 held-out Count contrasts missed. Earlier physical SI base + 56 remains unexplained. |
| RDP | [45 distinct added postconditions](tools/proof_mutation/rdp_transfer.md). The prior executable panel improved from 49/68 to 68/68. The new panel went from 10/21 to 15/21 blinded and 21/21 after review. | Three invalid prior edits stay visible. Exact readiness by opcode remains open. |
| Integration | [Both kernels](docs/validation/console-audit.json) checked 8,965 modules. All 25 standard edits rejected. [Release logs](tools/timing_candidate/proofs.md#replay-after-strengthening-the-rdp-contracts) unchanged on 336 jobs. | Each experimental timing variant still has 80 differences against the release expectations. No timing changes promoted. |

## Work order

| Elapsed | Work | Required result |
|---|---|---|
| 0–45 min | Reproduce the checkpoint | Run source, evidence and image tests in a fresh checkout. Rebuild the four VI corner summaries and SP counts. Stop dependent claims if any source, payload, control or count differs. |
| 45–130 min | Locate the first divergent VI event | Trace the silent MB116 bank 2 case at span 240, then the normal observer and bank 3 controls. [Case 2925](docs/validation/position-cross.md#load-accounting) already accounts for +518 of the +823 difference. Trace backwards from its first load through the phase wait, cache warmth, VI setup and boot exit. Require the same guest results and steps without tracing. Identify the earliest divergence that survives repeated challenges. |
| 130–195 min | Test one VI mechanism | Keep refresh enabled. Isolate refresh placement from video slot 0, then freeze a quantitative prediction for both the selected result and the historical misses. Include both spans and banks. Preserve byte counts, count dropped requests and compare signed distances on all historical cells. Report every regression. No picking a phase from an answer. |
| 195–265 min | Add an independent SP phase reference | Design a matched observer outside the resident sequence. Audit emitted words, delay slots and memory traffic. Use the equal-trace pair as a negative control. Freeze predictions for gap 18, gaps 19–22, ACK and assertion separately. Keep handler entry distinct from Cause visibility. |
| 265–325 min | Explain packaged Count drift | Pair identical model challenges across observer builds. Start with silent wait-first phase 3 trials 33 and 34. Log pre-sample phase, MI.VI and trial order. Preserve the four held misses and test new predictions on fresh inputs. |
| 325–355 min | Prepare SI discrimination | Check independent decoding of the existing serialized write-only probe at all four bases. Retain base, last beat and exclusive end before and after ACK. Validate unknown status, timeout and guard failures. No live transfers. |
| 355–415 min | Strengthen RDP readiness | Specify exact complete versus partial boundaries by opcode, including 1, 2 and 22 words, address alignment, frozen and empty states. Remove the redundant readiness clause in the next recertified tree. Freeze a fresh directed panel before seeing results. Keep prior evidence reproducible. |
| 415–480 min | Review and publish | Require fresh independent kernels on every changed tree, 25 standard edits, directed panels, 336 paired logs, platform regression in both modes and green CI. Update the README, scope, open counts and next goals. Push reviewed changes to main. |

Run independent CPU work in parallel. Start long proof replays as soon
as their inputs are frozen. Use the authorized builder queue within
its resource limits. Keep one integration owner.

## Lab boundary

Any new physical session needs separate authorization, exclusive lab
ownership, qualified images, a pre-run manifest, explicit reset type,
echoed fresh nonce and increasing sequence. Keep warm and cold separate.
Keep private logs and all images outside git. Stop on a control failure.
Never retry the [spent SI overlap](docs/validation/hourly.md#guarded-si-control-stopped-before-reissue)
under the previous authorization. Neither model agreement nor a proof
of a model contract establishes physical timing.
