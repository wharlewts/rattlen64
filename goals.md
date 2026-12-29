# N64 validation work plan

## Three-hour follow-up

### Current decisions

| Area | What changed | Next decision |
|---|---|---|
| DP guest | [Clearing counters during FREEZE](tests/hw_probes/dpclear.md) exposed 72 changed busy flags that the full matrix missed. | [Redirects](tests/hw_probes/dpredirect.md) distinguished both corrections. The [source change](tools/timing_candidate/dp_mixed.md) can move an interrupt one edge. The [queue bounds](tools/timing_candidate/dp_queue.md) and [public operations](tools/timing_candidate/dp_queue_mmio.md) passed development checks. Prove that no stale interrupt bit survives above the occupied depth. |
| DP proofs | Both [original retirement builds](docs/validation/dp-retirement.md) passed independent replay. All [six added controls](tools/timing_candidate/dp_device_contracts.md) failed in their intended functions. | Five queue edits and three MMIO edits also failed at their intended targets. Require both kernels on both read orders before attaching each audit. |
| MI Repeat | Dirty replacement now has six one-step cases in the candidate. The hit and clean replacement proofs pass the development prover. | Check accounting, written-byte masks and readback after a second access. Keep each source digest and mutation score separate. |
| AI | An [earlier LEN read](tests/hw_probes/aipoll.md) can reproduce individual +8 differences. One common shift breaks eleven controls. | Keep all ten differences open. Test a cause that can affect a single transfer. |
| VI | [Three more windows](tests/hw_probes/vi_transfer.md) reproduced 144 predictions. Small VI accumulator shifts produced no differences. | [Row boundary tests](tests/hw_probes/vi_boundary.md) confirmed all 48 synthetic predictions. Preserve the deliberate phase jump as a model-only control. |
| SP | [Row-read and dispatch controls](tests/hw_probes/spram.md) identify all 288 model origins. The conservative rule has 122 unknowns and no wrong predictions. | [Dispatch](tests/hw_probes/sp_dispatch.md) localized changes to the first ACK. The [matched-primer test](tests/hw_probes/sp_flip.md) isolated the first bit. A [branch](tests/hw_probes/sp_skip.md) separates both policies at phase six. [Brief blanking](tests/hw_probes/sp_blank.md) removed all five delays, but a guest flag caught only one of three changes on a fresh input. Test two guest reference positions without host intervention. Keep all 38 physical differences open. |

### Partial-command regression gate

The original 64-edge tests failed five checks on the retirement build.
The [full sweep](tools/timing_candidate/dp_partial.md) put the first
passing edge at 69 without a prefix and 113 with a prefixed reference.
Keep the original checks on the earlier build. For the retirement
experiment, verify both sides of each transition and preserve the
extra post-ACK hold to detect duplicate delivery.

### Completed comparisons

The [frozen DP candidate](docs/validation/dp-retirement.md) reduced
historical errors from 481 to 50 per order and reproduced all 72 delayed
interrupt observations. Eleven schedules fit the development data.
[Selective prefill](tests/hw_probes/dpprime.md) isolated first-trial
I-cache effects. [Pad 12](tests/hw_probes/dpgrid.md) distinguished
the eleven schedules. Keep pad 8 separate and retain every individual
read, including those that disagree with the majority.

The [26 initial cases](tools/timing_candidate/dp_device.md) and
[45 boundary cases](tools/timing_candidate/dp_device_boundaries.md)
account for 41,843 synthetic ticks. The second correction matched them
all and preserved every parent log across both 336-job panels, including
80 failing embedded expectations per order.

[AI observation timing](tests/hw_probes/aioff.md) matched 12,672 model
windows. [Carryover controls](tests/hw_probes/aicarry.md) separated the
pending descriptor from the prefetched samples. [One added instruction](tests/hw_probes/vi_delay.md)
shifted a diagnostic VI sum by 115 clocks, an effect confined to an
artificial split between refresh schedules. No hardware was run.
Timing remains UNPINNED. Continue offline with warm and cold evidence
separate.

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
