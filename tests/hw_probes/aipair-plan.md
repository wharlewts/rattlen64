# Two LEN reads after enabling AI

Freeze a discriminator for the [first-beat study](aiservice.md).
Use [the paused assembly](probes/next_paused_asm.S) with its original
instruction addresses, bounded waits, 18 trials and quiet data region.
Replace only the MI load at 0x8000082c with another LEN. The sham masks
that result to bit 2 as before. The paired guest shifts LEN left 12 at
0x80000834 instead. Pin both words and verify every other instruction
in a temporary copy. These two arms do not observe MI in that sample.
Keep the original unmodified guest as a distinct MI control.

Test both pipeline read orders, normal and silent reporting, on the
original 8,192-iteration hold and one iteration. Use fresh challenges
31 and 32 in the carryover namespace. The plain and passive diagnostic
logs must agree for every baseline. Check the short hold as a separate
blocked control. Predict that all long-hold eligible first reads will
report one completed beat, with no further beat by the second read.
Predict that the short-hold primed cases can keep both readings at
256 without a bus delay. Paired and sham arms should agree on all
other guest fields.

On the long paired arm only, alter a **single** measured trial,
2404, 2411, 2413 or 2416. Hold the image, primer and all earlier steps
fixed. Run each of the following interventions independently on
both challenges, observers and read orders.

* Sample the first LEN nine CPU clocks early on a private copy,
  without moving actual device time.
* At enable, delay only the first eight-byte service by 9, 29, 30,
  31 or 40 CPU clocks. Do not change instruction timings.

Predict the first LEN always returns eight more than baseline.
Predict the early sample and 9-clock delay give the same second LEN
as baseline. Predict a 40-clock delay adds eight to the second LEN.
For boundary controls predict a second change exactly when 37 plus
the delay exceeds the second load end minus one clock. Use a held
negative for every other trial and every other reported word. Keep
failed predictions distinct from observer failures.

Synthetic warm NTSC I_boot, 8 MiB, pipeline, no controllers, 50
million steps per leg, 120 seconds per invocation. Only the warm leg
is scored. No physical runs, proof assumptions or calibrated timing.
Ten historical AI differences remain unresolved. Timing UNPINNED.
