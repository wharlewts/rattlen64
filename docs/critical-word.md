# Does a clean LW miss expose an offset penalty?

## Physical predictions before capture

[SGI R4300i rev. 0.3, page 8](https://datasheets.chipdb.org/MIPS/R4300i_datasheet.pdf#page=8)
describes returning the requested eight bytes first during a 16-byte
D-cache refill. The CPU might still wait for both halves. This experiment
can distinguish repeatable **visible timing asymmetry** at a dependent
consumer from a bounded offset-neutral result. Equal times are compatible
with both early return and waiting for the whole line. An asymmetry
could also come from the memory system. No result here establishes bus
beat order, a per-cycle stall rule, SW timing or dirty eviction behavior.

The [inventory](validation/critical-word.csv) pins normal and silent ROM
SHA-256 values, program hashes, physical addresses and group membership.
Use only normal images on the console. Follow the
[warm protocol](count-restore-hardware.md) on one NTSC console with
8 MiB, no controller input and I_boot warm IPL3. Each trial requires
92 ordered records in three seconds, an independent manifest, a fresh
nonce, verified reset class and matching dual captures. Do not pool
cold data. The [decision bounds](validation/critical-word-plan.json)
are UNPINNED experimental definitions with no proof axioms.

Complete the eight calibration layouts in table order, rotated left
by 0, 3 and 6 places for successive repeats. Then use the four held-out
layouts rotated left by 0, 1 and 2 places. Keep every repeat. For each
of 2011 and 2015 independently, record zero aux is the sum of 2,048
Count intervals after 32 discarded warmups. Record zero detail and
record one aux and detail are bitwise ORs of XOR errors on priming,
requested and opposite-half reads, respectively. Require all three
zero in every run. Any disagreement blocks timing conclusions.

Each value below uses Count ticks per iteration. The scorer compares
integer sums before division by 2,048. For each layout take the minimum
and maximum across three repeats. Subtract ranges using opposite
endpoints, covering every combination of repeats. Do not assume that
repeat numbers in separate images identify one physical event.

* Require all means in [1, 128]. For each A, padded A and B family,
  require the entire hot offset 8 minus hot offset 0 range within
  [−0.5, 0.5]. For each offset require the miss minus corresponding
  hot range within [8, 96]. These check for an observable miss cost.
* The padded A layouts move two NOPs into the interval without changing
  the loop length. At each offset and for both states require the entire
  padded minus unpadded range within [0.5, 1.5]. This is a sensitivity
  control for one nominal Count tick. It cannot calibrate a bus beat.
* For each family compute the offset 8 miss excess minus the offset 0
  miss excess, including its full range. The offset-neutral prediction
  requires the range inside [−0.25, 0.25]. A competing upper-half delay
  predicts a lower bound of at least 0.5. A reverse delay predicts an
  upper bound of at most −0.5. Other outcomes are unresolved.

Require the same classification across both calibration families,
the held-out family and both visits, with every control passing.
A disagreement, failed gate or incomplete input leaves the general
contrast unresolved. Report the individual ranges even on a miss.
These bounds do not imply statistical confidence or exclude smaller
effects. The design assumes ordinary cached KSEG0 access, clean line
replacement after warmup, no unexpected interrupts, one Count tick
per two processor clocks and no wrap of the accumulated interval sum.

## Layout and controls

The plan above was fixed at 03:05:33 UTC on 2026-12-29. The preceding
text through the newline after “sum.” has SHA-256
`1c210c662ac6dcf0f23446a22b5238df09c341b91c4c4e0f64cb38db593c2f75`.
The [builder](../tools/external_suites/critical_word.py) pins the JSON
digest and verifies the inventory, emitted words and image identities.
Each profile starts from its reviewed Window 20 k4 image. The replacement
is confined to `80000d40..80000f1f` and the header checksum words.
[This assembly](../tools/external_suites/critical_word.S) uses no MTC0.

The two 16-byte lines are at physical `00200c40` (A) and `00202c40`
(B). They differ by 8 KiB and share D-cache index `0c4`. Both are
separate from the linked payload and BSS, the VI framebuffer ending
below `00125800`, the probe stack near `003fe000`, the exception
scratch space and the cart telemetry windows. Hit Invalidate D targets
the two scratch tags. Four uncached setup stores initialize the word
at offsets 0 and 8 of each line, followed by SYNC. The only other stores
write the caller's four results after the loop. No store occurs in
the measured loop. This excludes a deliberate dirty victim.

The priming LW at `80000dc0` reads offset zero of the target tag for
a hot control and the other tag for a conflict. A and padded A request
tag A. The held-out B layouts reverse the roles. Each full iteration
ends with the target tag resident under the clean direct-mapped model.
Warmup uses the same loop and clears the sums and error masks before
measurement. A pre-existing BSS line can occupy the same index, especially
in the silent profile, but has a different tag. There is no recorder
traffic inside the loop. Residency is an assumption checked indirectly
by the measured miss excess.

Count reads bracket a fixed LW at `80000df0` and a dependent XOR at
`80000df4`. The first Count PC is `80000de0`, the last `80000e00` or
`80000e08`. A later LW at `80000e18` checks the other half outside
the interval. The expected words at offsets 0 and 8 are `1357` and
`2468` in A, `369a` and `48cd` in B, all zero-extended. The checker
ORs the XOR mismatches across iterations, preventing opposite errors from
canceling. A valid sum alone cannot identify the point when data became
available within a refill.

## Reproduction

Use the k4 inputs and the [warm primer](count-restore-replay.md).
The build calls big-endian MIPS binutils for VR4300 and checks all
120 words in each image. The only scratch stores allowed by the
address check are the four words above.

```sh
s=tools/external_suites
python3 -B "$s/critical_word.py" build "$K4" "$IMAGES"
python3 -B "$s/critical_word.py" replay "$WARM" "$IMAGES"
python3 -B "$s/critical_word.py" replay "$WARM" "$IMAGES" --pipeline
python3 -B "$s/critical_word.py" replay "$WARM" "$IMAGES" --pipeline --shared
python3 -B -m unittest discover -s "$s" -p 'test_critical_word.py'
```

The emulator ran I_boot, NTSC 8 MiB without controllers, for at most
50 million steps per phase. The same-image primer retains RAM and RCP
state and omits a timed NMI. The runner from `496aab1` with that primer
had SHA-256 `6478c662263ca20b70180808b806ee7ff33676d22c3f025872d2e25a65c46353`.
All 12 default and 12 pipeline pairs had zero data errors. Default
reported 8 ticks per iteration, 10 with padding, including on conflicts.
The pipeline reported 5 hot ticks, 6 padded. The unpadded normal conflict
sums were 52,880 and 52,850 for 2011 and 2015 respectively, for both
offsets and both tags. Padded A added 2,048 ticks. In the six conflict
layouts the two profile sums differed by up to 60 ticks per 2,048
iterations. Those differences persisted across three additional
pipeline replays per layout sharing the nonce within each emulator pair.
No other records differed. This observer effect remains unresolved.

The [physical scorer](../tools/external_suites/critical_word_score.py)
requires the sealed directories named `<layout>-<repeat>`. The general
Count reducer omits 2011 record one, which is required here.

```sh
python3 -B "$s/critical_word_score.py" reduce "$RUNS" >critical.csv
python3 -B "$s/critical_word_score.py" score critical.csv
```

Add `--calibration-only` to both commands to check only the opening 24
trials. The general classification remains unresolved in that mode.
Reduce all 36 together for the final check of nonce uniqueness. Scores
include unscaled range endpoints and the denominator. Invalid input
fails the command. A completed report can still be unresolved.

## Proposed follow-up on Count phase

This proposal does not change the frozen experiment. The loop from
`80000dc0` through the delay slot at `80000e38` has 31 instructions.
The [load interlock described on page 4](https://datasheets.chipdb.org/MIPS/R4300i_datasheet.pdf#page=4)
could add one processor clock to the immediate LW consumer. If this
gives a 32-clock hot loop and the unpadded timer spans nine clocks,
a [half-rate Count](https://datasheets.chipdb.org/MIPS/R4300i_datasheet.pdf#page=12)
could sample the same phase every time. Either 4 or 5 ticks per iteration
could then describe an identical duration, yielding sums of 8,192 or
10,240. Other stalls could change both periods.

A next experiment could compare the original loop with one extra NOP
after the sum and before the loop decrement, keeping the load and both
timer PCs fixed. This would make a 32-clock loop odd if the other costs
remain unchanged. Check that assumption with a marked version of each
loop. Use the spare instruction at `80000de4` for a second Count read.
Check that each successive start pair differs by zero or one and tally
the number of ones. Validate the one-clock spacing assumption separately
with three adjacent reads and a known extra-cycle control. Keep an
explicit failure bit for every checked load and reject invalid phase
samples. No additional memory access should enter the measured interval.

Require a balanced phase tally in each trial before interpreting a
balanced mean. Compare the marked and unmarked durations to check
observer effects, including on conflict paths. A changed branch position
may itself change fetch behavior. Phase bias, an altered control or
unknown read spacing would leave the latency comparison open. Freeze
new image hashes, balance tolerances, sensitivity gates and held-outs
before any such collection. No follow-up images are part of this review.

## Console outcome

[All 36 warm trials](validation/critical-word-observations.csv) completed.
The original decision rule gives **unresolved** for both visits. The
three independent data checks reported zero errors across 147,456
measured iterations (36 trials × 2 visits × 2,048 iterations).
The miss penalty was detectable at both offsets. The controls could
not reliably resolve the difference between them.

| Visit | Family | Hot skew, Count ticks per iteration | Offset 8 minus offset 0 miss excess, sums over 2,048 | Family controls |
|---|---|---|---|---|
| 2011 | A | 0 to 1 | −2,077 to 191 | Fail |
| 2011 | Padded A | −1 to 0 | −207 to 2,039 | Fail |
| 2011 | B, held out | −1 to 0 | −197 to 2,032 | Fail |
| 2015 | A | −1 to 1 | −2,089 to 2,078 | Fail |
| 2015 | Padded A | −1 to 0 | −104 to 2,102 | Fail |
| 2015 | B, held out | 0 | −32 to 60 | Pass |

The two-NOP calibration also failed on hot lines. For example at
offset zero the gain ranged from one to two Count ticks per iteration
on each visit, exceeding the upper bound of 1.5. The held-out family
on visit 2015 alone met the neutral bound. That single result cannot
establish offset neutrality or refill order. Keep the original
thresholds and test Count phase separately.

```sh
python3 -B tools/external_suites/critical_word_score.py score docs/validation/critical-word-observations.csv
```
