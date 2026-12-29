# Does endpoint padding behave consistently inside one visit?

Both [calibration](validation/critical-page-lock.json) visits passed the
hot control exactly. For a clean conflicting prime, subtracting across
separate runs gave intervals of 2,004–3,180 and 1,682–3,463. Both exceed
the upper limit of 3,072. Cross-run subtraction combines the largest
padded observation with the smallest unpadded one. The [original control](critical-page.md)
remains failed.

## Decision rule before upload

In [six layouts](validation/critical-interleave.csv), alternate two
equal-length arms inside one visit. Keep the scratch lines at 0x200c40
and 0x202c40. A hot arm primes the request itself. A conflicting arm
primes bit 13. Both arms use request offset zero. Run 32 warmup pairs,
clear all four accumulators, then execute 2,048 pairs. The
[assembly](../tools/external_suites/critical_interleave.S) moves one NOP
from after to before the end triple when padding an arm. The two sums
occupy the first record. The second contains combined sticky marker
and load error masks. There is no separate start tally in this probe.

| Order | First arm | Second arm | Contrast | Inclusive range |
|---|---|---|---|---|
| 00 | plain | plain | second − first | −1,024 through 1,024 |
| 01 | plain | padded | second − first | 1,024 through 3,072 |
| 10 | padded | plain | first − second | 1,024 through 3,072 |

Require every hot sum to be exactly 18,432 plain or 20,480 padded. Each
conflict excess over the corresponding nominal hot value must be 32,768
through 393,216. Both masks must be zero. Score both visits independently.
One failed bound freezes dependent interpretation. Even if all contrasts
pass, this changes the loop length, branch pattern and memory service
history. It cannot identify the source of variation in the earlier test.

Use one NTSC 8 MiB Expansion Pak console in warm I_boot with no controller
input, no new axioms and the [same protocol](count-restore-hardware.md).
Require manifests, fresh nonce echoes, separate reset checks, 92 ordered
records in three seconds, matching dual captures and stale replay rejection.
Run normal images only, three passes in inventory order rotated left by
0, 1 and 2. Retain all 18 observations. Timing remains UNPINNED.

The [legacy negative control](validation/critical-interleave-default.jsonl)
and [pipeline replay](validation/critical-interleave-pipeline.jsonl) use
the same software scope and runner as the [single-bit experiment](critical-page.md).
Each primer and probe is capped at 50 million steps. In pipeline mode the
three conflict layouts retain the later record 2020 discrepancy. Measure
both profiles separately. Software differences cannot establish retail timing.

```sh
s=tools/external_suites
python3 -B "$s/critical_interleave.py" build "$K4" "$IMAGES"
python3 -B "$s/critical_interleave.py" replay "$WARM" "$IMAGES" --diagnostic
python3 -B "$s/critical_interleave.py" replay "$WARM" "$IMAGES" --pipeline --diagnostic
python3 -B "$s/critical_interleave_score.py" reduce "$RUNS" >arms.csv
python3 -B "$s/critical_interleave_score.py" score arms.csv
```

## Results on this console

All 36 visit contrasts in [18 valid warm runs](validation/critical-interleave-observations.csv)
fell inside the predeclared bounds. Both masks were zero in every visit.
Hot totals exactly matched 18,432 and 20,480 as appropriate. The table
retains all three repeats in capture-pass order.

| Prime and arm order | Visit 2011 | Visit 2015 |
|---|---|---|
| Hot 00 | 0, 0, 0 | 0, 0, 0 |
| Hot 01 | 2048, 2048, 2048 | 2048, 2048, 2048 |
| Hot 10 | 2048, 2048, 2048 | 2048, 2048, 2048 |
| Conflict 00 | −57, −53, −51 | −57, 52, −43 |
| Conflict 01 | 1996, 2003, 1933 | 2001, 2095, 1989 |
| Conflict 10 | 2037, 2106, 2103 | 1990, 2108, 1993 |

The conflict gain lies between 1,933 and 2,108. This is consistent
with the one-clock padding prediction under the paired-read assumptions.
It leaves the earlier cross-reset excess and the small differences
between unpadded arms unexplained. A matched video-mode experiment can
test whether those differences depend on scanout.

One additional attempt, `ci-hot-10` repeat 1, lost TCP RTSP during
screen capture. The lab marked it invalid. Its files are retained
privately. Repeating the same slot with a fresh nonce before advancing
the schedule produced the first valid entry for that layout. The 19
attempts comprise 18 valid and one invalid, with no missing slots.
