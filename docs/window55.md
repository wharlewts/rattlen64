# Window 55 · Counterbalanced SP DMA

A direction-dependent timing model predicted 757 of 864 poll counts,
up from 585 for the original FIFO. It matched both the poll count and
elapsed Count only 49 times. **815 joint mismatches remain.** All
variants remain isolated under [tools](../tools/sp_dma_rows/README.md).
The emulator's production timing is unchanged and UNPINNED.

| Pipeline experiment | Exact polls | Exact Count and polls | Mean absolute Count error |
|---|---:|---:|---:|
| Disabled | 553 | 0 | 20.249 |
| MMIO only | 553 | 14 | 9.804 |
| Original FIFO | 585 | 47 | 8.595 |
| Per-row | 661 | 27 | 7.804 |
| Per-row plus page boundaries | 664 | 42 | 7.502 |
| Directional | 757 | 49 | 5.830 |

All six models used pinned binaries. The worker choosing the three new
variants used earlier Window 49 and 54 data and did not see the rotation
results until those binaries were frozen. Non-timing record comparisons
passed. The three replicates sometimes differed. Even choosing the most
frequent observed joint result separately for each image and slot would
match 641 of these 864 observations.

## What changes with order and address

The first transfer always returned after one poll. Its mean elapsed
Count was 227.403, compared with 46.598 over the other positions.
The directional model missed Count in all 72 first slots. Removing
those slots leaves 685/792 poll matches and 49/792 joint matches.
The table retains all slots.

With the first position excluded, the same-page three-row read
matched the directional poll prediction only 3/33 times, compared
with 30/33 for the contiguous 24-byte read. At the crossing address
these counts were 30/33 and 25/33. The SP offset, direction and total
payload are the same. These results justify a separate experiment
on launch phase and row boundaries. They do not isolate a unique cost.

## Scope

Each of 24 I_synthetic images ran three warm trials with 8 MiB, SP
halted and no input. Each ends after 12 packets and 108 observations.
The emulator cap was 50 million steps. The MIPS launch store was pinned
at 0x800006F4 with 48 NOPs before the first SP_DMA_BUSY read. All SP
addresses were DMEM 0x208. The x group starts at physical 0x00200FF8,
the s group at 0x00201038. Within each group every packet occupies
each slot once. The two directions each include one row of 8, 16 or
24 bytes, two or three 8-byte rows, and an address-only control.
There is no cold boot, game inference or extra proof axiom.

Run `python3 tools/window47/score_rotation.py docs/validation/window55.csv`
on the [measurements](validation/window55.csv). The [reducer](../tools/window47/rotation.py)
pins image and runner SHA-256 values and checks the private trial evidence.
