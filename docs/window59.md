# Window 59 · Does time before launch change the busy poll?

The directional candidate predicted one poll for all 18 active trials.
The console took one poll four times, two polls thirteen times and three
polls once. Address-only controls took one poll every time. None of the
36 targeted trials matched both polls and elapsed CP0 Count. Timing
equivalence remains blocked.

| Extra instructions | Active polls | Active Count | Control Count |
|---:|---|---|---|
| 0 | 2, 2, 2 | 53, 53, 53 | 39, 38, 38 |
| 5 | 2, 2, 2 | 54, 53, 52 | 38, 38, 41 |
| 10 | 2, 2, 2 | 53, 53, 53 | 39, 39, 39 |
| 15 | 2, 2, 2 | 53, 53, 53 | 41, 38, 39 |
| 50 | 1, 3, 2 | 39, 68, 52 | 38, 38, 39 |
| 115 | 1, 1, 1 | 41, 39, 39 | 39, 39, 39 |

The candidate predicted Count 40 for this packet in both arms. The
50-instruction image alone produced three different active poll counts
on three runs. A fixed constant for this slot cannot match all three.
Earlier slots also showed variation. This experiment does not identify
a particular refresh interval or arbitrate between timing mechanisms.

## Controls and scope

Six active and six control ROMs, three warm trials each, I_synthetic,
Expansion Pak, no input. Slot 9 of the [rotation](window55.md) order
rowx06 reads eight bytes from 0x00200FF8 into SP 0x208. The control
writes the SP address register and does not launch DMA. A five-instruction
loop runs outside the timed interval, before address setup. The launch
PC stays 0x800006F4. The first busy read at 0x800007B8 follows 48 NOPs.
The clock cost of the extra instructions is UNPINNED.

Each run ends after 12 packets and 108 observations, with an emulator
cap of 50 million steps. No cold or game state was sampled and no proof
axiom was added. Over all 432 comparisons, 52 pairs matched and 380
differed. Non-timing checks agreed. Recompute with
`python3 tools/window47/phase.py docs/validation/window59.csv --score`.
See [data](validation/window59.csv) and [pins](../tools/window47/phase.py).
