# Guest check of DP counter clears during FREEZE

Freeze predictions before running either image. Compare the original
[retirement proposal](../../tools/timing_candidate/dp-retirement.patch)
at startup/service 23/42 with the two cumulative device corrections
[through v2](../../tools/timing_candidate/dp_device_boundaries.md).
Use both overlap and wait-first orders, normal and silent transports,
and offline challenge ordinals 0, 1 and 2. Warm NTSC I_boot with 8 MiB,
same-image primer, no input, 50 million model steps per leg, timeout
120 seconds per job. No hardware, cold pooling, or new proof axioms.
All timings UNPINNED.

Reuse the guarded 70-command terminal list. It has 69 PipeSync commands
followed by one SyncFull. Pause it after the first 64-iteration delay.
Compare an inert zero status write with clearing PIPE, CMD and both
counters while frozen. Reverse this sequence in a second image.
Read CURRENT, STATUS, MI.DP and both raw counters on either side.
Release unconditionally before any poll. Require final idle, completed
IRQ acknowledgement, recovery SyncFull and all guards.

In both models predict a masked STATUS of 0x162, both raw counters one,
CURRENT advanced but short of END, and MI.DP low before the intervention.
Predict both counters follow their clear masks independently, MI.DP
stays low and CURRENT stays put throughout the pause. Predict these
masked STATUS values immediately after each write.

| Status write | Initial | Corrected |
|---|---:|---:|
| 0 | 0x162 | 0x162 |
| 0x80 | 0x142 | 0x162 |
| 0x100 | 0x122 | 0x162 |
| 0x180 | 0x102 | 0x162 |

After release predict CURRENT advances and the long hold reaches END
with MI.DP asserted. Do not require identical pre-pause CURRENT across
orders or positions. Report all observer differences separately from
counter and status prediction mismatches. No parameter fitting.
