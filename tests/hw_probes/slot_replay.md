# Scheduling VI requests within a horizontal window

This is an offline diagnostic of [the candidate](../../tools/timing_candidate/README.md).
Source is pinned to 71740da with the overlap, lane and warm-entry changes.
The [scheduler patch](../../tools/timing_candidate/schedule.patch) is
unproved. None of these experiments selects release timings. No hardware
was operated. The 8 MiB NTSC warm I_boot models use no controller input,
50 million CPU steps per leg and no additional proof axioms. Reset
preparation, geometry, registers and measured loops follow the
[span](viiso.md) and [position](vipos.md) protocols. Timing stays UNPINNED.

## Factors

Each name has five characters. For example, LS113 uses left edges,
stepped addresses, one extra fetch, refresh enabled and phase 3.

| Position | Meaning |
|---|---|
| 1 | F uses the existing fixed spacing. L divides the window into equal intervals and issues at each left edge. M uses the midpoints. |
| 2 | B uses the line base each time. S advances 64 bytes per data slot before decoding bank and row. |
| 3 | 1 keeps the extra base fetch in slot zero. 0 omits that fetch. |
| 4 | 1 respects the programmed refresh enable. 0 suppresses refresh service. |
| 5 | Initial tick 0, 3 or 6. |

All three schedules request the same number of modeled bytes for a
given window, scale and extra-fetch setting. In 16-bit mode the data
slot count is the ceiling of width times X increment divided by 32,768.
The 160 and 240 pairs each use 5 and 8 data slots respectively. The
optional extra fetch repeats the base address. F starts at tick 4,992
with spacing 2,958. L and M use 2,958 ticks per 64 dots rounded to
the nearest tick. The diagnostic preserves the old schedule outside
the supported geometry. In particular it leaves the first RDRAM
access as the line clock anchor. No filter or burst size was inferred
from the experiment.

## Historical comparisons

[The archive](../../tools/timing_candidate/slots.json) retains image
and runner hashes, step counts and lossless word vectors for 1,728
equal-span model legs. The 72 builds each contribute eight cells
compared separately with each of two existing visits. All controls
passed. There were 234 matching verdicts, 898 disagreements and 20
undecided comparisons. Only 21 of 1,152 interaction intervals touched
or overlapped. Repeated observations are dependent.

LB113 minimized the sum of absolute distances between interaction
intervals across those 16 comparisons at 9,502 Count units. All 16
intervals still missed, and eight verdicts were wrong. LB013 matched
all 16 verdicts yet missed all 16 intervals. Both selections use
hindsight. No schedule qualifies as a physical model.

## Position replication plan

With both extra fetch and refresh enabled, 18 builds ran the new
position probe for 432 legs. The table pools extrema over CPU banks,
observers, address rules and all three phases only to propose bounds.
Each model cell is evaluated separately. No physical observation
exists for any of the 144 model cells.

| Rule | 160 interaction | 240 interaction |
|---|---:|---:|
| F | −481 to 394 | −447 to 649 |
| L | 884 to 1,510 | −3 to 4,721 |
| M | −421 to 164 | −1,636 to −436 |

Before another nonce batch, freeze two tests. For **160** every L
interval must lie strictly above +640, and every F and M interval
strictly below +640. For **240** every M interval must lie strictly
below −256, and every L interval strictly above −256. There is no
prediction for F at 240. Test each of the same 18 builds with three
fresh samples per mode and observer. Require all controls and count
any touching or crossing interval as a miss. Keep all cells and
report misses separately. This checks stability under new inputs on
the same binaries. A future physical comparison needs its own paired
images and independent qualification.

## Reproduction

From a checkout including the base revision, use a new output path.

```sh
python3 -B tools/timing_candidate/schedule.py LS11 3 "$OUT"
(cd "$OUT/tools/nemu64_runner" && cargo-rattle build --release)
python3 -B tests/hw_probes/slot_replay.py
python3 -B tests/hw_probes/slot_replay.py --cells
(cd tests/hw_probes && python3 -B -m unittest test_slot_replay)
```

The last three commands work without a compiler or private files.
For a new archive, put the binaries in bins/NAME, the four stub
position images under positions and the three-repeat JSON reports
under results/NAME-SPAN.json and posout/NAME-SPAN.json respectively.
Use the original span image hashes and the position build instructions.
Run slot_replay.py with --build followed by that directory. The checker
reconstructs words, controls, visits and signed intervals. It cannot
authenticate the transport, nonce uniqueness or the original execution.
