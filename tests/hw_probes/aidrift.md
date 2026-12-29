# How much phase change rescues the paused pair?

**At least 50 clocks on wait-first and 54 on overlap** in this
bounded test. These are displacements relative to the [hypothetical
AI bus calendar](aiservice.md). No physical clock drift was measured.
The ten historical LEN differences remain unresolved.

Both 2404 and 2411 in paused repeat 6 returned eight more bytes
than predicted. Their model triggers are separated by 910,722 CPU
clocks on overlap and 910,572 on wait-first. In the first test,
move every window after one selected boundary by the same signed
number of clocks relative to the calendar. Only this comparison
changes. The original reads, queue, local DAC phase and timings within
each window stay fixed. In a separate test move each later window
by its elapsed time since 2404 times a fixed integer rate in parts
per million, rounded to the nearest clock with ties away from zero.

| With refresh and all controls | Smallest absolute step in CPU clocks | Smallest absolute rate in ppm |
|---|---:|---:|
| Overlap, no video | +830 | +911 |
| Wait-first, no video | +980 | None within ±1,000 |
| Overlap, 11 memory clocks per fetch | +62 | +68 |
| Wait-first, 11 | +57 | +63 |
| Overlap, 16 | +61 | ±72 |
| Wait-first, 16 | +50 | +55 |
| Overlap, flexible video | +54 | +59 |
| Wait-first, flexible video | +50 | +55 |

All seven boundary choices allow the same minimum with flexible
video, which allows an idle slot, hit or miss independently per
window. With fixed 16-clock video on overlap, the +61 minimum requires
a step after 2409 or 2410. Moving the boundary back to 2404 raises
the first positive fit to +74. The endpoint sensitivity test raises
the flexible-video minima to +55 and +51 clocks respectively.
Neither minimum is the extra service delay of an individual AI beat.

## Checks

The [plan](aidrift-plan.md) fixes a single common initial line phase
and memory edge per acquisition. The [scorer](aidrift.py) rotates the
line phase by six ticks for every added clock and shifts the edge
residue by the same number of ticks modulo nine. The [direct checks](test_aidrift.py)
instead change the absolute trigger clocks and recompute admission
at the boundary and one step closer to zero. Both paths agree.

The [receipt](aidrift-results.json) uses keys for lane and read
convention, then refresh, video duration and whether later controls
apply. The two directions are negative then positive. Step arrays
correspond to boundaries immediately after 2404 through 2410.
Each entry gives the first signed displacement or rate and the
number of compatible phase pairs there. Null means none found up to
5,958 clocks or 1,000 ppm in that direction. Use all 18 trials including
three without eligible beats. Only the silent branch of the original
warm image corresponds to repeat 6. Two lanes describe that one
observation. A phase displacement leaves the rest of the machine
frozen, so this cannot establish a consistent sequence of CPU stalls.

```sh
python3 -B aidrift.py --check
python3 -B -m unittest test_aidrift test_aiservice
```

Scope follows the [archived warm jobs](../../tools/timing_candidate/ai-window.json)
and [ledger](../../tools/timing_candidate/matched-jobs.csv). NTSC I_boot,
8 MiB, no controllers, pipeline mode, 50 million steps per leg.
No new hardware runs, timing selection or proof axioms. Timing
remains UNPINNED.
