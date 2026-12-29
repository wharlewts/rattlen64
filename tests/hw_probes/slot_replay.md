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

## Position replication results

The [second batch](../../tools/timing_candidate/position-repeat.json)
used the same 18 binaries and images with 432 fresh inputs after the
criteria were committed at 868782d. Across the span sweep and both
position batches the private manifests contained 2,592 distinct nonzero
nonce values. No control failed.

* All 72 predictions at 160 and all 48 at 240 held. The 24 fixed-rule
  cells at 240 were excluded by design. All 144 comparisons against
  silicon remain open.
* The repeated extrema differed in 20 of 144 cells. The thresholds
  were unchanged. These checks establish repeatability of the coarse
  distinctions for two batches on this build.

Run `python3 -B tests/hw_probes/position_replication.py` to recompute
the result. To reduce a private second set of NAME-SPAN.json reports
supply `--build DIRECTORY`. The verifier binds the first archive by
digest, decodes each leg and checks threshold boundaries. It cannot
independently verify fresh challenges from the public summaries.

## Does using the half-line at request time fix the disagreement?

The scheduler services earlier requests when the CPU next accesses
RDRAM. It can also look ahead to the end of a stall. Using the current
half-line for all slots may place a burst on the wrong row or the
wrong side of a vertical boundary. The
[one-step tests](../../tools/timing_candidate/line_checks/README.md)
distinguish these alternatives. The event variant projects the current
scan position to the nominal tick using 17,875 ticks per half-line
and a 525-half-line field. It assumes stable video registers, ordinary
NTSC sync, uninterrupted scanout and no 64-bit tick wrap. It leaves
the line origin, long-idle skipping and horizontal request schedule
unchanged. This cannot reconstruct prior register writes.

The [paired comparison](../../tools/timing_candidate/event-replay.json)
covers the same 18 configurations as the position test, both studies,
two spans, default and pipeline modes, both observers and three repeats.
Each of 864 new model legs reuses its corresponding first-batch input
including the model nonce. These are paired replays of the same inputs.
There are no additional hardware observations. All controls passed.

| Set | Legs | Changed decoded vectors | Changed step counts |
|---|---:|---:|---:|
| Equal span, default | 216 | 0 | 0 |
| Equal span, pipeline | 216 | 64 | 68 |
| Position, default | 216 | 0 | 0 |
| Position, pipeline | 216 | 0 | 0 |

Across the two historical visits there are 288 interaction comparisons
per model family. Both have 198 wrong verdicts, two undecided and only
nine overlapping intervals. The summed absolute gap changes from
712,721 to 712,695. Correcting this isolated scheduling inconsistency
does little to reconcile the measured interaction. These 18 builds
remain experimental. All 144 position cells still await silicon.

To reproduce a pair from a private first-batch model directory,
build the variant with `schedule.py LS11 3 "$OUT" --event` and run
`event_trials.py 160 "$RUNNER" "$BUNDLE" "$OLD" "$NEW"` in this
directory. Add `--position` for the position probe. Use only model
manifests. The public delta archive refers to the first archive by
digest and retains changed step counts and output vectors. With
reports under equal-NAME-SPAN and position-NAME-SPAN, and executables
named ENAME, use `event_replay.py --build REPORTS BINARIES`. Run
`python3 -B event_replay.py` to reconstruct all public scores.
