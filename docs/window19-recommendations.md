# Window 19 source review recommendations

The review covers public revision `78de63d9d05ee5206537551eae21950a4127e135`.
Its inputs are source excerpts and existing diagnostic tables. These are
software-only checks with no ROM execution, guest steps, controller input,
reset or new axiom. Timing remains UNPINNED. The recommendations carry
no hardware verdict, score change or proof credit.

## Which controls to keep

| IDs | Source observation | Next discriminating experiment |
|---|---|---|
| 011–020, 086, 089 | The fourth Count read regresses at longer Count waits. Acknowledgement placement changes the Cause failures separately. | Cross a Count read on a cache hit and a line fill with fixed Compare order. Record divider phase. |
| 021–040, 088, 095 | Immediate and delayed host predictions differ in the low slice in 36 of 210 schedules. VNULL retains the seed. | Omit VMUDM and vary gaps 0, 1 and 2. Check all accumulator slices, aliased destinations and preserved V0 and V1 across a separate restart. |
| 041–060, 090–092, 094 | Draw 119 starts pixel (0,6) at quarter row 24. The bottom bound is 21 and the guest first section runs to 42. The earlier 128 color differences affect pixels covered on both sides. | Compare a Y-ordered neighbor and trace the last included sample before packing. Keep both sampling controls and verify sentinel words after reopening an empty scissor. |
| 061–075, 093 | Full coverage skips filtering. A 1/32 vertical shift still changes 2,560 pixels in the full synthetic frame. | Compare DMA input, VI output and capture at the first residual row. Preserve all 469 original discrepancies and all 13 field checks. |
| 001–010 | A 34-operation ALU fit reverses all four held-out integer divide errors. | Alternate VI reads and register copies with an independent loop counter. Cross both issue phases and retain DIV and DIVU as holdouts. |
| 076–085, 087 | A zero read can follow a dropped write. SP DMA keeps the bank bit through wrapping and applies skip only between rows in the pinned model. | Pair nonzero sentinels at the last installed and first uninstalled words. Compare both DMA directions and cached versus uncached reads before and after explicit eviction. |
| 096–100 | One run can only report its own differential mask. A complete regression gate needs an inventory across runs. | Require each mask 0–63 exactly once, verify track seeds and totals, and reject missing references. Keep unrelated compile failures outside mutation success counts. |

## Measurements that distinguish the hypotheses

The [timing table](../tools/external_suites/timing_roms_counts.csv) gives
an ALU median correction of 0.1636597 clocks. Applying the [fixed-window
calculation](vi17.md) predicts 24,123 for DIV and DIVU versus 24,177,
and 16,096 for DDIV and DDIVU versus 16,108. A shared delay therefore
fails its held-out test.

The [coverage pattern](../tools/external_suites/coverage_patterns.py)
with blue fixed at 128 still changes 6,608 pixels under partial coverage
and zero with full coverage. The unmodified pattern changes 7,490 and
zero respectively. This isolates the response to the remaining ramps.
For the boundary check, use four consecutive red values 0, 0, 20, 20 and
a reference of 0, 0, 19, 20. Hold green and blue at zero. The third pixel
has a darker left neighbor in a 4×1 frame and none in a 2×2 frame.
The [residual classifier](../tools/external_suites/coverage_control.py)
reports left counts of one and zero respectively.

Consult the [pinned source comparisons](reference-review.md) for the
limits of cross-emulator agreement, RAM mapping and RTL models.

In the [continuous vector probe](../tools/external_suites/rsp_probe.vhd),
the seeded sources are 1 and 8. Loaded sources are 4 + i and 32 + i
for lane i. Gap-zero VSUM therefore distinguishes both stale (9), only
V1 stale (33 + i), only V2 stale (12 + i), and both fresh (36 + 2i).
All four are distinct within each lane. Compare the accumulator low
slice before interpreting any destination overwrite.

The [boundary case](../tools/rom_runner/test_capture.py) writes ABCD4567
at 0xA07FFFFC and 0xA0800000, then expects ABCD4567 and zero on readback
in both timing modes. Those two reads discriminate the endpoints.
They cannot alone distinguish a dropped out-of-range write from a forced
zero read. Vary the sentinels independently to expose aliasing.

## Review accounting

All 100 unique questions received structured responses and individual
dispositions. The first pass returned 94 responses. Four more arrived
on attempt two and two on attempt three. Eight timeouts brought the
total to 108 attempts across eight workers, with zero jobs pending,
invalid or exhausted. Wall time from first dispatch through final response
was 39 minutes 58 seconds. Median attempt time was 104.048 seconds.
No console defect was accepted solely from a review.
