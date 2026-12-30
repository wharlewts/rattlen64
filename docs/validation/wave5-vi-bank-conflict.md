# Wave 5 scanline and bank-conflict candidate

The [isolated overlay](../../tools/timing_candidate/vi-bank-conflict.patch)
applies after the B1 tandem timing patch. Each 64-byte VI burst uses its
own physical address within the active scanline. A burst beyond the
configured scanline byte width is skipped. The candidate retains the
existing 11/16 MClock VI bus occupancy for row hits/misses and tests
an 11/24 MClock bank-occupancy assumption. CPU fills retain the B1
6/10 MClock bus and 6/24 MClock bank intervals. The bank and row
selectors are bits 20–22 and 11–19. No parameter was fitted to the
archived contrast or conflict sums.

The [offline scorer](../../tools/timing_candidate/vi_bank_conflict_score.py)
projects the measured loop, using 32 warmups and 2,048 iterations for
17,875 possible initial phases on the PClock grid. A scanline is 35,750
scheduler ticks. PClock and MClock are six and nine ticks, respectively.
The 54 MClock refresh starts at tick 2,958 and holds all banks. The
320-pixel scanout uses 640 bytes per line at physical origin
`0x00100000`. The ten burst opportunities are at 2,958 and then 4,992
plus multiples of 2,958 ticks. The projection assumes a 262-line field
with scanout during its first 240 lines. It uses 44 PClock instructions
per iteration before RDRAM waits and places the measured request 12
PClocks after the prime wait. Hot cacheline requests acquire no RDRAM
service.

| Archived VI contrast | Predicted active minus blank | Same-pass observations in band |
| --- | ---: | ---: |
| Hot | 0 | 6/6 |
| Bit 13 conflict | −2,354 to 3 | 0/6 |
| Bit 20 conflict | −2,763 to 617 | 3/6 |

The VI score counts three matched passes on each of the two archived
visits. The two conflict layouts therefore supply 12 paired contrasts.
The zero-contrast prior model matches 0/12 on this definition. The
overnight plan refers to a 16-case denominator, so the reported
3/12 uses the explicitly recoverable archive comparison. The candidate
misses the repeatable positive bit-13 effect.

The paired-conflict score is **0/36** for both blank and active
projections, compared with **1/36** in the recorded baseline. Both
candidate configurations preserve **36/36** hot controls. These are
finite predictions under an unpinned arbitration, scanline and
initial-phase model. The candidate remains isolated from both release
timing modes. [Exact model bands and observations](wave5-vi-bank-conflict.json)

Reproduce with NumPy and `python3 -B tools/timing_candidate/vi_bank_conflict_score.py`.

The isolated overlay passed a fresh compiler proof on the overlap tree.
