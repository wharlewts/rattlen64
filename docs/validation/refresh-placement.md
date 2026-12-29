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
