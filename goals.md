# Next eight hours of N64 validation

**The proofs caught more defects. Hardware accuracy is still open.**
The next decision is whether moving memory refresh relative to video
requests explains the bank conflict without making other tests worse.
Keep the release behavior at the [reviewed checkpoint](https://github.com/wharlewts/rattlen64/tree/4f7b1bc)
while testing that hypothesis.

Use the [run prompt](goal-prompt.md) on public main. The verified
console stays separate from [experimental timing](tools/timing_candidate/README.md).
All timing remains UNPINNED. No hardware session is scheduled here.

## Percentage review

These comparisons use the same denominator before and after the last
contract changes. A mutation is an intentional code edit. Rejection
means a proof detected the change.

| Measure | Before | After | Change in percentage points |
|---|---:|---:|---:|
| [Previously seen RDP/VI edits](tools/proof_mutation/rdp_transfer.md) | 49/68 (72.1%) | 68/68 (100%) | +27.9 |
| [New directed RDP edits](tools/proof_mutation/rdp_transfer.md), before feedback | 10/21 (47.6%) | 15/21 (71.4%) | +23.8 |
| Same directed panel after targeted fixes | 15/21 (71.4%) | 21/21 (100%) | +28.6 |
| [Functions with postconditions](README.md#contract-coverage) | 428/791 (54.1%) | 428/791 (54.1%) | 0 |
| [Public dependency names covered](docs/validation/dependency-coverage.json) | 275/389 (70.7%) | 275/389 (70.7%) | 0 |
| [Release model jobs](tools/timing_candidate/proofs.md#replay-after-strengthening-the-rdp-contracts) | 336/336 (100%) | 336/336 (100%) | 0 |

The extra contracts strengthened already covered functions. The 68/68
and 21/21 scores are retests after seeing failures. Keep 15/21 as the
blinded result. No fresh silicon measurements establish an accuracy gain.
The 30/30 [untimed LW/SW cases](docs/spec/toplevel.md) exclude MI Repeat
during eviction. These percentages cannot be averaged into project completion.

## Evidence behind the priorities

| Area | Evidence | Still open |
|---|---|---|
| VI traffic | [72 configurations](tests/hw_probes/slot_replay.md), 1,728 warm model legs, 234 matching verdicts, 898 disagreements and 20 undecided. | Only 21/1,152 intervals touched or overlapped. The request-time line change left the main discrepancy intact. |
| VI probe | [Boot and observer crossover](docs/validation/position-cross.md) on 18 binaries. The packaged miss recurred on fresh inputs. | All 144 position cells lack silicon scores. The 120 predictions test model separation. |
| SP interrupt | [90 instrumented replays](tests/hw_probes/sp_queue.md) matched the original outputs and step counts. The queue was empty at every shared miss. | 38 SP reads missed across phases. Three differing hardware bits share complete recorded model trajectories. |
| Count and SI | The [packaged Count study](tests/hw_probes/drain_qualification.md) passed its controls. The [SI test](tests/hw_probes/advance_qualification.md) returned base throughout. | Four of 264 held-out Count contrasts missed. Earlier physical SI base + 56 remains unexplained. |
| RDP | [45 distinct added postconditions](tools/proof_mutation/rdp_transfer.md). The prior executable panel improved from 49/68 to 68/68. The new panel went from 10/21 to 15/21 blinded and 21/21 after review. | Three invalid prior edits stay visible. Exact readiness by opcode remains open. |
| Integration | [Both kernels](docs/validation/console-audit.json) checked 8,965 modules. All 25 standard edits rejected. [Release logs](tools/timing_candidate/proofs.md#replay-after-strengthening-the-rdp-contracts) unchanged on 336 jobs. | Each experimental timing variant still has 80 differences against the release expectations. No timing changes promoted. |

## Next eight hours

Time ranges are coordinator checkpoints. Start independent proof and
device work in parallel after the baseline check. Use the authorized
builder within its resource limits and keep one integration owner.

| Elapsed | Priority | Deliverable and decision |
|---|---|---|
| 0–30 min | Confirm the baseline | Run `make source-check evidence-check regression-images` in a fresh checkout. Reconstruct the VI comparison and [SP trace collisions](tests/hw_probes/sp_queue.md). Freeze the proposed change, scoring rules and controls before running it. |
| 30–150 min | Separate refresh from the first VI burst | Keep refresh enabled and total bytes fixed. Start with [case 2925](docs/validation/position-cross.md#load-accounting), which accounts for +518 of the +823 shift. Trace the first divergent service decision back to phase wait and boot. Test one scheduling rule on both spans, both CPU banks, normal and silent observers and all four boot/payload combinations. |
| 150–245 min | Explain SP interrupt visibility | Compare repeat and swap against phase and offsets. Trace store issue, device service, MI mask and Cause sampling. Design a phase reference outside the resident loop with a matched control. Separate gap 18 from 19–22, assertion from ACK and Cause visibility from handler entry. |
| 245–315 min | Triage the 80 model differences | Use the [paired log review](tools/timing_candidate/log-review.md) to classify all 40 cold assertion and 40 warm discovery jobs per variant. Trace DP progress with MI.DP and AI consumption at 2259.1 and 2404.3. Separate stale expectations from implementation defects using independent evidence. Leave unexplained cases open. |
| 315–370 min | Extend an end-to-end proof | Start with a reachable dirty eviction with MI Repeat enabled. Specify expected writeback and final MI mode independently, add a negative control, then attempt one untimed step through `N64::step`. If semantics are uncertain, publish the distinguishing test and retain the exclusion. Preserve all 30 existing cases. |
| 370–415 min | Check Count drift and future lab readiness | Replay matched challenges on wait-first silent phase 3 trials 33 and 34. Preserve the four held misses. Prepare a separate physical test plan for VI and SP. Keep the serialized SI test queued until the +56 observation can be discriminated safely. |
| 415–480 min | Verify and publish | Recheck changed console trees with fresh independent kernels, 25 standard edits and relevant directed panels. Run 336 matched jobs and both 4,432-check modes. Preserve historical scores. Publish reviewed changes, open discrepancies and CI results on main. |

## What qualifies as progress

* **VI** — Compare against the same parent on each historical visit.
  Require smaller total absolute interval gaps on both visits, no fewer
  interval overlaps and no increase in wrong or undecided verdicts.
  [Removing refresh](docs/validation/position-cross.md#does-the-refresh-result-generalize)
  reduced the gap for 21/36 pairs but raised wrong verdicts from 396
  to 502. Keep any historical improvement experimental until an independent
  physical visit tests a frozen prediction.
* **SP** — The 38 common misses had empty queues. Two resets shared the
  same recorded trajectory but differed at three reads. A proposed
  explanation must identify a new observable that can distinguish them.
  Do not select an initial phase using the measured answer.
* **Proofs** — Report new case coverage only after the reference,
  reachability witness, deliberate defect and both kernels agree.
  Keep exact RDP command readiness and duplicate-clause cleanup next
  in the queue. Count newly covered functions separately from stronger
  guarantees on functions already covered.
* **Release** — Keep 336/336 baseline jobs passing and compare words
  separately from step counts. The 80 experimental discrepancies are
  model expectation differences, not a physical accuracy estimate.

## Lab boundary

Any new physical session needs separate authorization, exclusive lab
ownership, qualified images, a pre-run manifest, explicit reset type,
echoed fresh nonce and increasing sequence. Keep warm and cold separate.
Keep private logs and all images outside git. Stop on a control failure.
Never retry the [spent SI overlap](docs/validation/hourly.md#guarded-si-control-stopped-before-reissue)
under the previous authorization. Neither model agreement nor a proof
of a model contract establishes physical timing.
