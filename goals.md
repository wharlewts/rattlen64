# N64 validation work plan

## Three-hour follow-up

### After the independent proof and order checks

* Both [frozen builds](docs/validation/dp-retirement.md#proof-and-device-follow-up)
  cleared the proof panels. The corrected builds reproduced every one
  of their logs, including failures. Prioritize a guest-visible control
  for in-flight redirects or status clears. Verify the new contracts separately.
* [Pad 12](tests/hw_probes/dpgrid.md) distinguished eleven models.
  Retain pad 8 as a separate order test with a measured observer effect.
  Preserve all three reads, including those that disagree with a majority.
* Investigate MI Repeat when no dirty victim is evicted. Begin with
  the hit path. A hit must preserve the arm bit through the whole step.

### After the second device and position panels

1. [Four selective I-cache fills](tests/hw_probes/dpprime.md) removed
   the first-trial bias in both read orders. Find two observations that
   separate the six service rates and an early read for startup delay.
   Keep trials matched and measure margins across reporters.
2. [The 45 device cases](tools/timing_candidate/dp_device_boundaries.md)
   found 17 failures of the first correction. The second correction
   matched all 23,427 ticks and retained all 18,416 earlier samples.
   Test frame conditions and rerun all 336 jobs before relying on it.
3. [Three additional VI windows](tests/hw_probes/vi_transfer.md) matched
   144 predictions. Their sums were sensitive to the refresh anchor but
   could not distinguish small shifts of the VI accumulator. Target the
   nearest video row transition next. Keep the ten AI differences open.

### Reassessment after the complete matrix

* The release with the expanded MI proof reproduced 336 logs. Verify the
  four timing trees and directed edits before updating the proof dashboard.
* The [DP matrix](docs/validation/dp-retirement.md#full-regression-comparison)
  kept all 80 failure classes and changed guest words only in six warm
  jobs per order. Separate fetch timing from service by selectively
  warming the four first-trial instruction lines in [the new probe](tests/hw_probes/dpedge.md).
* The [device correction](tools/timing_candidate/dp_device.md) resolved
  nine synthetic inconsistencies across 26 cases. Challenge it with
  simultaneous status writes, duplicate END and redirects during FREEZE.
* The [one-instruction VI delay](tests/hw_probes/vi_delay.md) shifted
  one diagnostic sum by 115 clocks while both continuous variants stayed
  within two. Test a second position before generalizing this result.

### DP retirement checkpoint

[The first candidate](docs/validation/dp-retirement.md) reached all 72
delayed-interrupt observations in both read orders. It cut historical
word errors from 481 to 50 per build. Eleven configurations fit the
development panel. The retrospective eight-error fit is a discriminator
target. Keep the frozen choice and all 50 residuals in the report.

1. Compare all 336 jobs, check both kernels and the standard proof
   controls. Preserve the original release and distinguish embedded
   expectation failures from comparisons with hardware.
2. Build a new matched terminal probe that distinguishes service
   hypotheses without changing code or list length between models.
   Check odd-length tails and the transition from fetch to retirement.
3. Retain separate MI Repeat, audio, SP phase and VI contention work.
   Reassess each after its independent checks. No device use.

### Observer checkpoints

* [AI](tests/hw_probes/aioff.md) sampled the old descriptor 600 times
  when the post-step state was already empty. The pre-final-tick
  prediction matched all 12,672 model windows. The ten differences
  against historical hardware remain. Keep both timing controls.
* [SP](tests/hw_probes/spram.md) identified the modeled starting phase
  in all 288 matched pairs. The conservative rule got 27,526 correct,
  none wrong and 122 unknown. The unguarded rule made 16 errors.
  Before a physical proposal, isolate which early reads retain dispatch
  timing effects. Preserve the 38 open hardware misses.
* [VI](tests/hw_probes/vi_service.md) separated two identical +158
  results. A one-memory-clock intervention produced +161 and +83.
  Next test the prediction using guest instructions that advance both
  clocks. The one-clock host intervention remains a diagnostic.

## Previous eight-hour plan results

**Keep the release timing unchanged.** The group of parallel experiments
identified gaps in the model, including a DP state that the experimental
runner cannot represent. No new console captures were taken. The
[future visit plan](docs/validation/next-visit.md) keeps SP and SI offline.

| Decision | Evidence | Remaining scope |
|---|---|---|
| Reject early refresh | [2,160 replays](docs/validation/refresh-placement.md) lost all nine interval overlaps across two historical visits. The position prediction score fell from 479/480 (99.8%) to 355/480 (74.0%). | The 576 position cells lack physical validation. Do not tune the deadline on these results. |
| Isolate boot history | [96 timing switches and controls](docs/validation/refresh-placement.md#follow-up-with-identical-history-through-the-phase-wait) reproduced the silent +158 contribution with a late switch. | Four totals can differ while the combined effect agrees. Compare individual reads before proposing a timing change. |
| Keep the SP reference offline | [Four profiles](tests/hw_probes/sp_window.md) account for 141 warm word changes. The [pre-loop reference](tests/hw_probes/spref.md) added no correct held predictions. | All 38 historical misses and three physical collisions remain. |
| Preserve the Count holdout | [Matched windows](tests/hw_probes/count_drift.md) took 41 CPU clocks at both trial indices. Entry phase explains the 20/21 split. | 260/264 interactions still match (98.5%). All four misses retained. |
| Keep release expectations | [All 80 discrepant jobs per build](tools/timing_candidate/triage.md) classified. At least 16 overlap and 17 wait-first warm jobs differ from every archived vector for that image. | All 40 cold stops and 40 warm differences remain open per build. |
| Extend the proof separately | [MI Repeat](tools/lw_sw_witness/repeat-lw.md) caught a routing edit the previous proof accepted. Nine of nine directed defects rejected, including eight cache-layer controls. | Untimed, uncached fetch and dirty LW only. Nine hardware comparisons remain open. |

The [overlay certificate](tools/lw_sw_witness/repeat-lw.md#independent-replay-and-regression)
records 8,966 modules per kernel, all 25 standard mutations rejected,
336/336 unchanged logs and both 4,432-check modes passing. Function
coverage stays at 428/791 (54.1%). Public dependency coverage of the
release stays at 275/389 (70.7%). No combined completion percentage
or physical improvement can be inferred from these checks.

### Recommended order for the next run

1. **DP command fetch and pipeline retirement.** Specify the state
   CURRENT = END with the pipe still busy and MI.DP low. Preserve the
   [70-command observation](tools/timing_candidate/dp-window.md) as
   development evidence. Check both FLUSH settings, 78-command lists
   and early acknowledgement without fitting an interrupt delay per
   case. Keep historical comparisons distinct from a new held visit.
2. **MI Repeat proof integration.** Extend the one-case overlay to SW
   and cached instruction fetch. Prove which bytes a partial store
   changes after the fill. Include a victim overlapping the instruction
   and preserve the original fetched word. Recheck all affected proof
   variants before changing the release tree.
3. **AI prefetch timing.** Bound the [eight-byte LEN difference](tools/timing_candidate/ai-window.md)
   with independent enable and submit offsets. Use the paired controls
   before considering a global latency change.
4. **VI and SP readiness.** Require per-image prediction improvements
   and a new SP observable that separates the colliding trajectories.
   Keep the physical approval and stop criteria below.

## Original eight-hour plan

**The proofs caught more defects. Hardware accuracy is still open.**
The original question was whether moving memory refresh relative to video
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

## Planned checkpoints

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
