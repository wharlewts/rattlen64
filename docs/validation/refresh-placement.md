# Refresh placement experiment

## Frozen before scoring

Start from the [schedule sweep](../../tests/hw_probes/slot_replay.md)
archived on public revision `4fcd348`. In that model the first opportunity
for RI refresh and the extra video fetch share the +2,958 tick deadline.
Test one alternative. Make the existing line anchor the refresh deadline
and keep the extra fetch at +2,958. Retain refresh enable, the 54 memory
clocks of service, all data fetches, request addresses and nominal video
deadlines. Preserve the existing handling of skipped idle lines. This is
a diagnostic of arbitration, not a proposed physical timing constant.
All timing remains UNPINNED.

Use the same 18 F/L/M × B/S × phase 0/3/6 schedules with both features
enabled. Compare each with its own parent. Reuse the [equal-span](../../tools/timing_candidate/slots.json)
model challenges for that study and the [first packaged position](../../tools/timing_candidate/position-transfer.json)
challenges for **all four** boot and payload combinations. Use the original
image hashes in those records and the [crossed images](position-cross.md).
Run both spans, both observers, default and pipeline, three repetitions
per combination. This gives 432 equal-span legs and 1,728 position legs
per model. Repeat challenges only for these offline comparisons.

Scope is warm NTSC 8 MiB I_boot, same-image primer, no controller input,
k ≤ 50 million steps per primer and measured leg, 120 host seconds per
invocation. No new axioms, hardware sessions or cold results. Require all
controls and complete manifests. Any invalid panel blocks promotion.

**Prediction.** Separating service reduces the absolute contribution of
case 2925 to the silent MB116 bank 2 boot-by-payload interaction below
518 on all three challenges, and returns the packaged interaction
strictly below −256. Score these separately. Retain the original
[position thresholds](position-transfer.md) and report every lost or
gained prediction and all unscored cells.

For each historical equal-span visit report the sum of absolute gaps
between interaction intervals, the number touching or overlapping,
wrong verdicts and undecided verdicts across all 18 schedules. Require
strictly smaller summed gaps on **both visits**, no fewer overlaps, no
increase in wrong verdicts and no increase in undecided verdicts per
visit. Report individual regressions even if the aggregate passes.
No phase selection. The two visits are historical, so even a passing
result still needs independent physical qualification. All 576 position
cells remain open against silicon.

## Results

**Reject the change.** Both visits lost every overlapping interval.
A few large improvements lowered the sum of absolute gaps even though
most of the 144 cells per visit got worse. Each row compares one visit
against the same two model panels, with warm resets only.

| Historical visit | Total gap, parent → proposed | Overlaps | Wrong | Undecided | Larger gap |
|---|---:|---:|---:|---:|---:|
| hourly-iso | 353,551 → 331,378 | 5 → 0 | 99 → 87 | 1 → 0 | 93 |
| hourly-geometry | 359,170 → 333,238 | 4 → 0 | 99 → 87 | 1 → 0 | 89 |

Case 2925 met the first prediction on all three inputs. Its contribution
fell from +518 to +158. The packaged silent interaction moved from −228
to +163, missing the second prediction of strictly below −256. The four
signed boot-by-payload contributions changed from [24, 140, 518, 141]
to [−82, 13, 158, 149]. Their sum is a difference of differences
across four images, distinct from the packaged image's own interaction.

Across 120 frozen predictions per image, stub plain went from 120 to
90, stub observer from 120 to 89, ELF plain from 120 to 87 and ELF
observer from 119 to 89. There were 124 losses and no gains. All 576
position cells still lack silicon scores.

### Where the schedules first separate

In all 24 paired MB116 pipeline runs, the first bus change of the primer
already differs. The stub first touches the modeled bus at step 166288
and the ELF at step 53 (zero-based). The line anchor equals the incoming
tick, the bus is free and the new refresh runs before the CPU request.
Both the bus deadline and outgoing tick move forward by 432 ticks
(72 CPU clocks). This is the observed net shift in this model.
The configured refresh duration is 486 ticks.

Case 2925 reaches the phase wait a half-line earlier (169 instead of
170) in the silent runs. Both schedules subsequently reach half-lines
516 and 80 and begin the load loop at 81. The table reports cumulative
CPU clocks relative to the parent, unchanged across the three silent
inputs at each marker. At warm entry the differences still vary by input.

| Image | Wait entry | After 516 | After 80 | First load loop iteration |
|---|---:|---:|---:|---:|
| Stub plain | −1911 | +129 | +99 | +42 |
| Stub observer | −2037 | +63 | +63 | +42 |
| ELF plain | −2247 | +33 | +3 | +60 |
| ELF observer | −2253 | +57 | +57 | +3 |

Synchronizing on the same half-line leaves different positions within
that line. The traces do not isolate the first refresh as the sole cause.
The rule applies throughout boot and measurement. A useful next control
would change placement only after the phase wait, preserving the entire
incoming state, then compare it to a boot-only change.

### Reproduction

Run `python3 -B tests/hw_probes/refresh_compare.py --pairs` for every
gap, verdict and changed prediction, and `python3 -B tests/hw_probes/refresh_trace.py`
for the reconstructed contributions. The [reduced trials](../../tools/timing_candidate/line-refresh.json)
pin the image and runner hashes. The [trace reduction](../../tools/timing_candidate/refresh-trace.json)
retains timing markers and load exceptions. No raw logs or images are included.

For a private repeat, use the [schedule generator](../../tools/timing_candidate/schedule.py)
in a full checkout. Apply `tools/timing_candidate/line-refresh.patch` in
each generated directory before building its runner. All 18 generated
pipelines matched that operation byte for byte. Use
[refresh_trials.py](../../tests/hw_probes/refresh_trials.py) with the original
private inputs and the comparator's `--build` option. All 2,160 expected
legs were present once, with 864 distinct input challenges across the
two studies. The four position images shared challenges by design.

For MB116 apply `position-trace.patch` then `refresh-trace.patch` to
both runners. Use the [trace helper](../../tests/hw_probes/position_loads.py)
with the same private images and manifests. Save stderr as
`{old,new}-CORNER-PROFILE-INDEX` for `refresh_trace.py --build DIRECTORY`.
All 48 repeats matched the respective original stdout including step
counts. All 393,216 loads reconciled with the 192 guest totals.

### Follow-up with identical history through the phase wait

Switching placement only after the case 2925 phase wait reproduced
the silent +158 contribution. Starting with early placement and
switching back gave +432. The normal observer was sensitive to both
parts of the run. This exploratory comparison followed the rejection
above. It supplies no new validation of the frozen prediction.

| Before the wait | Subsequent line anchors | Silent contribution | Normal contribution |
|---|---|---:|---:|
| Parent | Parent | +518 | +13 |
| Parent | Early | +158 | −2 |
| Early | Parent | +432 | −188 |
| Early | Early | +158 | +2 |

For example, on the first silent input the four totals in corner order
were 100523, 100450, 100402 and 100487 for parent → early. With early
placement throughout they were 100447, 100447, 100402 and 100560.
The last corner differs by 73 clocks. That difference cancels in
the four-way contrast. Matching the contrast does not imply matching
individual loads.

The [generator](../../tools/timing_candidate/refresh_split.py) stages
the new rule at PC 0x80000c40 after the second wait. It takes effect
at the next line initialization, including fast-forward over idle lines.
The pending event on the current line stays untouched. The new placement
then persists, so exclude case 2926 from this attribution. No changes to
the guest, the reset procedure or the release model.

Use the same MB116 span-240 inputs, images, scope and controls as above.
Run the generator with two boolean arguments and a new output directory.
False denotes parent placement and true denotes early placement. Build
the four runners. All 48 constant-rule runs reproduced stdout and
the complete instrumented stderr from the two parents byte for byte.
For each of 48 changed-rule repeats, check nonce, sequence, controls
and step budget with the warm pipeline decoder. All recorded trace
prefixes through the switch matched the corresponding constant-rule
run. The first two guest totals stayed fixed in all 48 comparisons.
These are model-internal observations. No new silicon cells were scored.

Save stderr as in the previous study, using 00, 01, 10 and 11 instead
of old and new. Place the four guest totals from decoded visits 2–5,
field 3, beside each file as a JSON array with suffix `.json`.
Run `python3 -B tests/hw_probes/refresh_crossover.py --build DIRECTORY`
or omit the arguments to rescore the [public records](../../tools/timing_candidate/refresh-split.json).
