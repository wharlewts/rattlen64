# Moving the clean LW test to upper memory

## Decision rule before capture

Initial [bank calibration](critical-bank.md) suggested a shorter
interval when the prime moved to another bank. This is a separate
transfer test, planned after seeing those early trials. Keep every
new request in the upper 4 MiB. Change the priming line by toggling
bit 20 or bit 22 while retaining D-cache index 196. Use offset zero
only. These are logical addresses on an 8 MiB console. The test does
not identify physical chips or assume how a particular board routes
the upper addresses.

| Group | Hot prime and request | Same bank | Split, bit 20 | Remote, bit 22 |
|---|---|---|---|---|
| x, calibration | 0x00600c40 | 0x00602c40 | 0x00702c40 | 0x00202c40 |
| y, held out | 0x00700c40 | 0x00702c40 | 0x00602c40 | 0x00302c40 |

Use the [same assembly](../tools/external_suites/critical_bank.S)
and [paired Count method](critical-pair.md), the new
[inventory](validation/critical-expansion.csv) and
[plan](validation/critical-expansion-plan.json). Verify all emitted
words and effective addresses. The model predicts neutral for all
comparisons. The alternative motivated by the first trials predicts
that both kinds of split are faster than same and that the difference
between them is neutral.

Use only the normal profile, I_boot warm IPL3 on one NTSC 8 MiB console
with Expansion Pak, no controller input, 92 ordered records within three
seconds, pre-run manifests, fresh nonce echoes and matching dual captures.
No new axioms. Timing is UNPINNED. Three repetitions per group rotate
inventory order left by 0, 1, 2. Score x before y, without replacing
any trial. Use separate 2011 and 2015 visits. No cold boots.

* After 32 warmups sum 2,048 intervals. Require zero data and marker
  errors, tally from 0 through 2,048, totals from 4,096 through 524,288,
  hot exactly 18,432 and each conflict excess over hot from 32,768
  through 393,216. Subtract full ranges using opposite endpoints.
* For each target and visit take split minus same, remote minus same
  and remote minus split. Use the same bands on all. The first operand
  is faster at an upper endpoint ≤ −4,096, slower at a lower endpoint
  ≥ 4,096 and neutral if the entire range lies within ±2,048.
* Require all controls and agreement of the first two comparisons over
  both groups and visits for the primary result. Score the third
  comparison independently with the same controls and unanimity across
  both groups and visits. Intermediate or mixed outcomes stay unresolved.
  A partial set cannot establish either joint result.

Use the [same software setup](critical-bank.md#replay) with
`critical_expansion.py` and `critical_expansion_score.py`. All eight
normal and silent pairs ran in both modes. Normal pipeline sums were
18,432 hot and 103,652 on all conflict types. Silent first conflict
sums were 60 lower. The default mode produced marker error 3.

```sh
s=tools/external_suites
python3 -B "$s/critical_expansion.py" build "$K4" "$IMAGES"
python3 -B "$s/critical_expansion.py" replay "$WARM" "$IMAGES" --pipeline
python3 -B "$s/critical_expansion_score.py" reduce "$RUNS" >upper.csv
python3 -B "$s/critical_expansion_score.py" score upper.csv
```

## Supplemental prediction for absolute sums

Before starting the upper-memory runs, use the observed lower-memory
bank trials to make a separate numerical prediction. This is an
exploratory transfer check alongside the frozen comparisons above.
Using 2,048 iterations and the hot reference of 18,432, predict an
additional 41 clocks per iteration in same and 33.5 in both split
and remote. That gives 102,400 and 87,040 respectively. Require the
observed sum to lie within ±1,024 of its prediction for **every**
conflict visit, with all primary controls passing. Score the 36
residuals separately by state and visit. One failure leaves the
numerical transfer unresolved. Compare to the normal pipeline value
103,652. These rounded empirical guesses apply only to these loops.
They are UNPINNED and do not change the model or the primary score.
