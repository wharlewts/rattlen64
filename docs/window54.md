# Window 54 · Independent DMA timing test

The deferred model predicted the poll count in 108 of 144 warm trials.
It got both the poll count and elapsed CP0 Count right twice. Keep timing
**UNPINNED**. All 142 remaining joint discrepancies freeze timing claims.
No change to production latency is justified by this experiment.

| Mode | Polls exact | Count exact | Both exact | Mean absolute Count error |
|---|---:|---:|---:|---:|
| Default | 52 | 1 | 0 | 36.972 |
| Pipeline | 52 | 0 | 0 | 30.326 |
| Experiment off | 52 | 0 | 0 | 30.326 |
| MMIO only | 52 | 0 | 0 | 17.118 |
| Deferred with FIFO | 108 | 2 | 2 | 7.493 |

The three console measurements of a packet sometimes disagree. Picking the
most frequent observed pair independently for every image and packet would
match only 117 of the 144 observations. A deterministic model keyed solely
by image and packet would miss at least 27 of **these observations**. The
data do not establish the source of the variation.

## Scope and reproduction

Four additional synthetic images use the [Window 49](window49.md) warm
probe, halted SP, Expansion Pak (8 MiB), no controller input. Each runs
12 transfers through the final observation, 108 records, with a 50 million
step emulator cap. This is bounded I_synthetic evidence, with the observed
warm initial conditions and no proof axioms. There is no game or cold boot
in this sample. The binaries were frozen before scoring. See
[image and runner SHA-256 pins](../tools/window47/holdout.py) and the
[baseline runner](../tools/window47/polling.py).

The launch address stays at 0x800006F4. Each image moves part of a
96-NOP pad from after the return to before the first busy read. Both
directions cover 24 bytes at SP 0x208 as one row or three eight-byte
rows, 24 bytes at 0xFF0 and 0x1FF0, and eight and sixteen bytes at
0x1100. Fetch alignment changes with the delay. All non-timing observation
fields checked by the reducer agree across these images and modes.

| NOPs before first read | Deferred polls exact / 36 | Both exact | Mean absolute Count error |
|---:|---:|---:|---:|
| 0 | 26 | 1 | 8.694 |
| 24 | 28 | 0 | 8.417 |
| 48 | 22 | 1 | 10.278 |
| 80 | 32 | 0 | 2.583 |

Recalculate from the [public data](validation/window54.csv) with
`python3 tools/window47/score_holdout.py docs/validation/window54.csv`.
Operators with private captures can regenerate the CSV with
`python3 tools/window47/holdout.py LAB_ROOT`. The reducer checks hardware
seals, fresh nonces, sequence numbers and binary identities.
