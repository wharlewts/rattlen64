# Single-bit priming experiment

Starting revision `62de27f`. This is a test of predictions for a clean
data replacement. Timing is UNPINNED. No console changes or new axioms.
The [inventory](validation/critical-page.csv) fixes both ROM hashes
and the 120 emitted words per layout. An independent decoder checks
the signs of the address offsets, the two tag invalidations, four
initialization stores and all three loads. The linked load segment ends
at physical 0x4380, the framebuffer below 0x125800, and the stack starts
at 0x3fe000. All scratch accesses fall in [0x200000, 0x310000) or
[0x600000, 0x710000), separate from cart telemetry. Repeat addresses
are intentional controls. Only the upper target and index test transfer.

Use the [paired protocol](critical-pair.md) for warm I_boot on one NTSC
8 MiB console with Expansion Pak and no controller input. Use normal ROMs
only. The hardware horizon is 92 ordered records in three seconds with
matching dual captures and a fresh echoed host nonce. Each visit measures
2,048 iterations after 32 warmups. Require pre-run manifests, reset
verification and stale replay rejection. Run three passes per group in
CSV order rotated left by [these counts](validation/critical-page-plan.json).
Run 54 calibration trials then six padding controls. Freeze predictions
before any of the 60 held trials. Retain failures and score both visits
independently. Apply the paired marker, value, tally and hot checks and
the original inclusive conflict and padding bounds. Any failed control
freezes dependent interpretation, including inference of page geometry.

## Predictions before capture

* Predict hot 18,432, padded hot 20,480 and a padding gain of 1,024–3,072
  over the full cross-repeat interval. Predict unpadded same-bank conflicts
  at 102,650 and split at 86,850 with a ±1,024 summed-clock tolerance.
* For transfer fit separate medians to calibration bits 13–19 and bit 20.
  Compare a second model splitting the first group at the first bit of a
  putative new page. Try thresholds 14 through 19, minimize total absolute
  error, prefer the lowest tied threshold and round medians down. Treat
  bits 20 and 22 as split banks in both models. Score all 54 held conflicts
  per visit, keeping hot checks separate. Report signed observed minus
  predicted sums. Similar errors cannot identify a page size.
* The warm software primer and probe each have k ≤ 50,000,000 steps.
  The legacy negative control must flag marker 3. In pipeline mode the
  normal and silent runs disagree outside the measured visits at record
  2020 on all 18 held conflict layouts. Preserve this discrepancy. Model
  comparisons are diagnostic only. No inference relies on observer
  equivalence, or on a cold boot.

## Software checks before validation

Rebuild using the [paired primer](critical-pair.md) and the private
Window 20 controls. The executable SHA-256 is
`6478c662263ca20b70180808b806ee7ff33676d22c3f025872d2e25a65c46353`.
The 40 [default](validation/critical-page-default.jsonl) and 40
[pipeline](validation/critical-page-pipeline.jsonl) rows each contain
normal 2011 and 2015, then silent 2011 and 2015. Each sample contains
the sum, tally, marker and load mask. Both passes of a separate replay
agreed on those samples. All default negative controls flagged marker 3.
All pipeline masks were zero. In 35 conflict layouts, the normal 2011
sum exceeds silent by 60. No 2015 sums differ. In 18 upper-address
conflict layouts, the **later** record 2020 index 0 also differs.
Its detail is 16,414 normal and 16,444 silent. These 18 comparisons
remain unresolved. Strict replay stops at the first unexpected record.
Diagnostic mode retains those disagreements and still checks every mask.

```sh
s=tools/external_suites
python3 -B "$s/critical_page.py" build "$K4" "$IMAGES"
python3 -B "$s/critical_page.py" replay "$WARM" "$IMAGES" --diagnostic
python3 -B "$s/critical_page.py" replay "$WARM" "$IMAGES" --pipeline --diagnostic
python3 -B "$s/critical_page_score.py" reduce "$RUNS" --calibration-only >cal.csv
python3 -B "$s/critical_page_score.py" score cal.csv --calibration-only
```

Use the original capture volume for reduction. The reducer checks the
order of original manifest timestamps before checking the sealed records.
The score command can run on the reduced CSV alone. The full score checks
the calibration digest and held predictions against the published lock.

The [instrumented replay](critical-page-trace.md) explains the later
30-tick difference in software. The silent telemetry buffer shares a
D-cache index with the lower target. A telemetry store changes the
model's memory service phase before the last instruction fetch. The
trace accounts for the observed difference without resolving the
hardware question.

## What transferred to the upper target?

The bank-only fit landed inside the declared band on **98 of 108
conflict observations (90.7%)**. All ten misses were shorter than
predicted and involved same-bank primes. Both offsets had misses. The
simple page split also landed inside on 98 of 108. It increased the sum
of absolute errors from 23,281 to 23,313. **No page boundary is identified.**
Keep timing UNPINNED. The two visits share a boot, so these are 108
observations from 54 conflict trials, not 108 independent boots.

![Signed bank-only prediction errors for both visits](../assets/clean-lw-held.svg)

The [calibration data](validation/critical-page-calibration.csv) and
[predictions](validation/critical-page-lock.json) were published in
`00063f5` before validation. The initial fixed guesses missed 3/48 and
4/48 lower conflicts respectively. Fitting gave same/split predictions
102,756/86,812 at visit 2011 and 102,754/86,784 at 2015. The best page
threshold changed between visits, from bit 14 to bit 15. It reduced
calibration absolute error by just 14 and 2 summed clocks respectively.

| Predictor | Visit | Outside ±1,024 | Median absolute error | Largest absolute error |
|---|---:|---:|---:|---:|
| Bank | 2011 | 6/54 | 37.5 | 1,408 |
| Bank plus page | 2011 | 6/54 | 37.5 | 1,408 |
| Normal pipeline | 2011 | 23/54 | 906 | 17,304 |
| Silent pipeline | 2011 | 23/54 | 846 | 17,244 |
| Bank | 2015 | 4/54 | 13 | 1,486 |
| Bank plus page | 2015 | 4/54 | 12.5 | 1,487 |
| Normal pipeline | 2015 | 18/54 | 909 | 16,885 |
| Silent pipeline | 2015 | 18/54 | 909 | 16,885 |

The [120 sealed warm trials](validation/critical-page-observations.csv)
include 54 calibration, six padding controls and 60 validation boots.
All marker and data masks were zero. Hot sums and tallies passed.
Padded minus plain hot was exactly 2,048. Across repeats the conflicting
padding gain spanned 2,004–3,180 and 1,682–3,463. Both upper ends
exceed 3,072. **Both visits fail this control.** All estimates remain
diagnostic. The [matched padding test](critical-interleave.md) changes the
measurement to isolate this failure.

The [score](validation/critical-page-score.json) contains signed residuals
for both empirical fits. The [pipeline table](validation/critical-page-residuals.csv)
gives every sum and repeat-matched hot difference for both software
profiles. For the held comparisons the hardware profile is always normal.
No silent software result is a second physical observation.

```sh
s=tools/external_suites
v=docs/validation
python3 -B "$s/critical_page_score.py" score "$v/critical-page-observations.csv" | cmp - "$v/critical-page-score.json"
d=$(mktemp -d)
python3 -B "$s/critical_page_compare.py" "$v/critical-page-observations.csv" \
  "$v/critical-page-pipeline.jsonl" --rows "$d/rows.csv"
cmp "$d/rows.csv" "$v/critical-page-residuals.csv"
python3 -B "$s/page_chart.py" | cmp - assets/clean-lw-held.svg
```
