# NTSC cadence and fetch experiment

Frozen before candidate replay at 0091d7af6ed1d68b3e07af519871b87e374ed70a.
No parameter training. All observations are previously published discovery data.
The split tests geometric extrapolation only. It cannot supply unseen silicon evidence.

* Use the normal and silent scanout and empty V_VIDEO pairs at H_SYNC 3093
  as diagnostics. Reserve the matching LEAP / H_SYNC 3101 arm across both
  observers as the geometry holdout. Join every record in
  [the geometry bundle](../../docs/validation/vi-field-timing.json) by
  record digest, arm, repetition (0 or 1) and operation. Keep both
  iterations and Count. Compare predictions to each operation's own
  archived interval. Also enforce aggregate Count 762658–762678 for
  active 3093, 762657–762672 for empty and 764629–764646 for 3101.
  Preserve the first bundle's skipped pixel-type arm as unmeasured.
* Use the two [NTSC images](../external_suites/timing_roms_analysis.md)
  at cold post-IPL3, 8 MiB, no inputs, pipeline, default initial phase,
  180000000 budget. Require vi_loop and exact counts on 40 CP1 and 42 CPU
  operations. Use signed prediction minus reference and MAE in iterations.
  Compare with the unchanged same-parent runner. Reproduce the cadence-only
  regression in both suites. No phase search, COP1 latency edits or offsets.
* Score all 228 short-loop rows in [the control receipt](../../docs/validation/cop1-vi-console.json)
  against the matching warm observer. Scanout is disabled, so carry the
  historical predictions separately as controls. Require 114/114 exact
  no-VI and preserve every previously exact VI-load result. Keep all
  discrepancies visible including the in-place DIV.S. Give no credit
  for a new candidate run in the absence of a new observation.
* Reject any lost control, exact miss or failed interval. Missing, extra,
  repeated or changed inputs invalidate the receipt. Keep every result
  isolated pending independent adjudication and proof.

Apply [cadence](ntsc-cadence.patch) first. At V_SYNC 525 with H_SYNC
programmed, use 24340906 units per CPU cycle and (H_SYNC + 1) × 23437500
per half-line. Feed each crossing to the existing 2976-unit step.
Add [contention](ntsc-contention.patch) second. Assume evenly spaced 64-byte
bursts over each active line, each occupying 11 MClocks as in the
[earlier row-hit model](../../docs/validation/wave5-vi-bank-conflict.md).
An overlapping VI register request waits for the burst and the next RCP edge.
Assume no bank misses, row changes, horizontal crop or refresh effects.
This tests port serialization, without identifying a physical transaction.

For the warm geometry projection use one deterministic phase. Start at
half-line zero with Count and RCP phase zero and sample at the end of
each 27-clock read loop. Use the pre-read edge at clock 6 and a
21-clock service, followed by a new edge check on every wait.
Use elapsed nominal half-line time rounded to nearest Count for cadence.
VI_CTRL 0x243, width 640, vertical interval [37,511) or [37,37).
Keep projections separate from guest execution and warm observations.
The shortened DIV.S and the fixture DIV.S have separate oracles.
