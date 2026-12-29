# Count phase in the clean LW timing loop

## Physical predictions before capture

The [initial experiment](critical-word.md) failed its hot offset control.
Keep its measurements and decision rule separate. This follow-up tests
whether the hot loop can lock onto one Count half phase. It can measure
an offset contrast at an immediate dependent consumer. It cannot identify
the first bus beat or distinguish early return from whole-line blocking
when both give the same observed time.

The [inventory](validation/critical-phase.csv) pins normal and silent
ROM SHA-256 values, instruction hashes, addresses and layout groups.
Use only normal ROMs for physical trials. Follow the [warm protocol](count-restore-hardware.md)
on one NTSC console with 8 MiB and no controller input. Use I_boot warm
IPL3 with 92 ordered records within three seconds. Require manifests,
fresh nonces, verified reset class and matching dual captures. Never
pool cold and warm results. Complete calibration before held-outs.
Use inventory order, rotated left by 0, 5 and 10 for three calibration
repeats and by 0, 3 and 6 for the three held-out repeats. Retain every
trial, including failed controls. Timing hypotheses are UNPINNED.

Apply the [bounds](validation/critical-phase-plan.json) to 2011 and
2015 separately. After 32 warmups each visit accumulates 2,048 intervals.
Record zero contains the sum T and the marker tally H. Record one contains
the marker error mask and the aggregate load error mask. Require both
masks zero. In unmarked u and v, H must be zero. Marked layouts take
three consecutive Count samples S0, S1, S2. Require S2 − S0 = 1 and
S1 − S0 in {0, 1} using unsigned word subtraction on every iteration.
H sums S1 − S0. The interpretation assumes adjacent samples are one
processor clock apart. These checks can disprove that assumption under
a half-rate counter but cannot certify every read's timing.

| Family | Tag | Marker | Extra NOP after interval | Main check |
|---|---|---|---|---|
| l | A | Yes | No | Hot only, H ≤ 128 or H ≥ 1,920 |
| u | A | No | Yes | Hot and conflict reference |
| m | A | Yes | Yes | Hot and conflict, balanced H |
| p | A | Yes | Yes | Hot only, end read one instruction later |
| v | B | No | Yes | Held-out hot and conflict reference |
| b | B | Yes | Yes | Held-out hot and conflict, balanced H |

All limits below are inclusive, in sums of Count ticks before division.

* Require 2,048 ≤ T ≤ 262,144 throughout. Require 896 ≤ H ≤ 1,152 in
  m, p and b, including conflicts. On hot l, m and b require
  `abs(T - 8192 - H) <= 64`, testing the nine-clock hypothesis. On
  hot u, m, v and b require 8,960 ≤ T ≤ 9,472. On p require
  10,112 ≤ T ≤ 10,368.
* For each layout and visit form a range across repeats. Subtract
  ranges using opposite endpoints. Require the entire p minus m hot
  range at each offset within [768, 1280]. Require marked minus
  unmarked ranges within [−512, 512] for m versus u and b versus v,
  at both offsets in each state.
* For u, m, v and b separately, require hot offset 8 minus hot offset 0
  within [−1024, 1024] and each conflict minus corresponding hot within
  [16384, 196608]. Compute the offset 8 conflict excess minus the offset
  0 excess. The neutral prediction requires the entire range within
  [−512, 512]. An upper-half delay predicts a lower endpoint ≥ 1024.
  A reverse delay predicts an upper endpoint ≤ −1024.

Require all controls and the same prediction across all four contrast
families and both visits. Missing inputs, failed gates or mixed results
leave the general contrast unresolved. No per-trial phase correction
or retrospective weighting is allowed. The controls test a particular
timing interpretation. They provide no proof axioms or confidence level.

## Why count the starts?

[SGI R4300i rev. 0.3, page 12](https://datasheets.chipdb.org/MIPS/R4300i_datasheet.pdf#page=12)
describes Count advancing at half the processor clock. In a nine-clock
interval the counter can advance four or five times. If consecutive
MFC0 samples are one clock apart, S1 − S0 tells which start phase was
observed. Under this hypothesis T is four times 2,048 plus H. The
one-instruction extension in p tests a ten-clock interval, predicting
five ticks regardless of phase. Neither prediction is used to alter
the observed sums.

The [handwritten code](../tools/external_suites/critical_phase.S)
retains the initial setup, scratch lines, priming LW, immediate XOR
consumer, later opposite-half LW and warmup. The l loop has 31 words
including its branch delay slot. All other families insert a NOP at
`80000e30` after accumulating the sum, bringing that total to 32.
A single load interlock could make these 32 and 33 processor clocks
on hits. Branch position and cache stalls can also affect timing,
especially on conflicts. A nearly balanced tally tests the frequencies
of the two start phases. It cannot establish strict alternation,
independence from latency or phase balance at the end of the interval.

The start samples use three different GPRs at `80000de0`, `80000de4`
and `80000de8`. The marked code first consumes S0 and S1 at
`80000dfc`, and S2 at `80000e00` or later. The endpoint MFC0 moves
from `80000e00` to `80000e04` in p by swapping with a subtraction.
Its result is first consumed at `80000e28`. There are no MTC0
instructions. The marker mask accumulates
`((S2 - S0) XOR 1) OR ((S1 - S0) >> 1)` with unsigned 32-bit
differences and a logical shift. Any nonzero mask invalidates H.
The single load error mask ORs all three independent comparisons
across all iterations. It detects any wrong word but loses attribution
to one particular load. The new record meanings apply only to cp images.

## Reproduction and limits

The [builder](../tools/external_suites/critical_phase.py) checks
the original 120-word block, encodes the new words independently,
checks the setup and memory instructions against the previous probe,
and verifies the final ROM hashes. Use the [k4 and warm runner
procedure](count-restore-replay.md). The scorer requires the sealed
normal directories named `<layout>-<repeat>`.

```sh
s=tools/external_suites
python3 -B "$s/critical_phase.py" build "$K4" "$IMAGES"
python3 -B "$s/critical_phase.py" replay "$WARM" "$IMAGES"
python3 -B "$s/critical_phase.py" replay "$WARM" "$IMAGES" --pipeline
python3 -B -m unittest discover -s "$s" -p 'test_critical_phase.py'
python3 -B "$s/critical_phase_score.py" reduce "$RUNS" >phase.csv
python3 -B "$s/critical_phase_score.py" score phase.csv
```

For the initial 36 trials, pass `--calibration-only` to both reduce
and score. The general classification remains unresolved in that mode.
Reduce all 60 trials together for the cross-group nonce check. The
[scorer](../tools/external_suites/critical_phase_score.py) reports
raw sum and tally ranges. Individual misses include layout, repeat,
failed checks and the four measured words. Family candidates are
conditional on the controls. A completed report may be unresolved.

The same warm runner as the [initial experiment](critical-word.md),
SHA-256 `6478c662263ca20b70180808b806ee7ff33676d22c3f025872d2e25a65c46353`,
used I_boot, NTSC 8 MiB, no controller input and up to 50 million
steps per phase. Its primer retains RAM and RCP state without timed
NMI. Both modes replayed all 20 normal and silent pairs with zero
load errors. In default mode all 12 marked layouts correctly triggered
the negative control, returning marker mask 3. The pipeline returned
zero marker errors. The hot l probes reported T = 10,240 and H = 2,048.
Hot m and b reported T = 9,216 and H = 1,024. Hot p reported T = 10,240
and H = 1,024. On all eight pipeline conflict layouts the normal and
silent interval sums differed by up to 60 ticks over 2,048 iterations.
This observer effect remains unresolved. No other records differed.

The initial physical plan above was frozen at 03:14:51 UTC on
2026-12-29. Its text through the newline after “confidence level.”
has SHA-256 `7a33e11fcb84e91a814166f7ffb99cfb8be379058e001dd8ea94a1caeaf94ac4`.

## Console outcome

The [60 warm trials](validation/critical-phase-observations.csv) gave
120 observations, one for each visit per trial. All data and marker
error masks were zero across 245,760 measured iterations. The general
offset contrast remains **unresolved** under the frozen rule.

* In every original-length marked hot loop, H was 0 or 2,048 and the
  sum was 8,192 or 10,240 respectively. Each run sampled a single phase.
* With an extra tail NOP, the marked hot loops at both offsets had
  exactly 1,024 starts in each phase and a sum of 9,216 (4.5 Count
  ticks per iteration). Moving the end read one instruction later
  gave 10,240. The measured hot offset skew was zero for u, m, v and b.
* During the first visit of `cp-m0-miss` repeat 3, H was **1,156**
  against the frozen upper limit of 1,152. The sum was 51,559. This was
  the only missed individual condition. Neither the run nor its
  calibration group was discarded.

| Visit | u | m | v held out | b held out | Visit decision |
|---|---:|---:|---:|---:|---|
| 2011 | −311 to 92 | −233 to 363 | −192 to 76 | −188 to −23 | Unresolved |
| 2015 | −269 to 71 | −240 to 227 | −64 to 80 | 12 to 251 | Neutral |

Entries are the range of offset 8 minus offset 0 conflict excess in
summed Count ticks, with 2,048 iterations per sum. Every range lies
inside the neutral band. The padding, observer and family checks passed.
The single phase failure blocks a joint conclusion. The results support
checking the distribution of start phases before interpreting future
timings. They do not establish the order of transfer on the memory bus.

```sh
python3 -B tools/external_suites/critical_phase_score.py score docs/validation/critical-phase-observations.csv
```
