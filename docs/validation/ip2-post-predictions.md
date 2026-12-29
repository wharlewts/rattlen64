# Can one resident timing rule cover MI and SP writes?

These predictions follow the coordinator's report of six stable
`next_edges` runs. Cases 1414.4, 1414.6, 1415.4 and 1415.6 disagreed
with [H1](ip2-predictions.md). With resident instructions the SP source
acknowledgement and assertion still showed the old level at 12 and 16
intervening NOPs. Changing the MI mask at the same SW and Cause sample
addresses already showed the new level. The NEC VR4300 manual
U10504EJ7V0UM00 §4.9, p. 120 describes continued CPU execution while
an uncached store waits for the external interface. It does not specify
how quickly either command reaches CP0 Cause.

All 240 measurement words in the two new pairs are unresolved here.
Use the warm `I_boot` configuration with 8 MiB including the Expansion
Pak, no controller requests and no proof axioms. Limit model execution
to 50 million steps per leg and 120 host seconds. Audit three normal
and three silent captures per pair. Record ROM hashes, source identities
and every run separately in the campaign report. Use discovery builds
for hardware. Clock phase, elapsed time and branch cost remain UNPINNED.

## Discovery and fixed hypotheses

`next_post` cases 1800–1829 use these straight-line NOP gaps in order.

```
0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 18 20 22 24 26 28 29 30 31 32 36 48 64
```

Within each case retain the SW and early MFC0 addresses. Indices 0–3
disable MI.SP with SP pending, enable it with SP pending, acknowledge SP
with MI.SP enabled, and assert SP with MI.SP enabled. Preserve the
[transition word layout](ip2-predictions.md#next_edges-and-next_predict)
and keep all readbacks. Fill 14 consecutive instruction lines starting
at the trial before each call. Cases with gaps 0, 3, 4, 10, 12 and 16
retain the original `next_edges` measured code and addresses. Case
1830.0 is the signature `0x504f5331`.

Predict the early IP2 bit only. All other bits must match the original
model, including the pre-read, mask and pending source before and after,
and the late read. H0 predicts the new level at every gap. H1 predicts
the old level until gap 12 for both commands. The new hypothesis uses
separate thresholds. Predict the following four bits in index order
on both panels, including odd gaps.

| Intervening instructions | H0 | H1 | Separate thresholds |
|---|---|---|---|
| 0–11 | 0101 | 1010 | 1010 |
| 12–19 | 0101 | 0101 | 0110 |
| 20–64 | 0101 | 0101 | 0101 |

The point prediction for SP is 20, with a separate **estimated range
of 17–24 instructions**. An SP transition before 17 or an old SP bit
at or beyond 24 contradicts that range. Gaps 17–23 still count against
the point prediction when wrong. The range is exploratory. It uses
the previous 16-NOP observation and an assumed short additional delay.

## Conditional holdout

Hold all `next_sled` hardware runs until discovery has been audited and
the conditional thresholds recorded. Cases 1840–1869 use the following
gaps. Case 1870.0 is the signature `0x534c4431`.

```
2 4 6 8 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 36 48 64
```

The first two intervening instructions are JR and a delay-slot NOP.
The target skips unused NOPs in a resident instruction sequence. The
SW and early MFC0 stay at `0x80001788` and `0x8000188c` for all 120
measurements. Count executed instructions. Predict no extra branch
cost. Compare the 24 shared gaps separately from **six held gaps
17, 19, 21, 23, 25 and 27**. The latter comprise 24 held words.

For each command family, combine its two directions only if all six
discovery runs agree at every gap on whether the old or new level was
read. Require all control bits to match, an old level at zero, a new
level at 64 and one monotonic transition. If those gates pass, predict
the new level beginning at the **first tested new gap**. Keep the full
interval from one past the last old gap to the first new gap. In a
two-instruction interval this predicts old at the intervening odd gap.
If any gate fails for a family, retain the fixed point prediction of
12 for MI or 20 for SP and explicitly mark that family uncalibrated.
Do not vote across runs or tune thresholds to addresses. Report every
failure, including at gap 11. A matching sweep cannot resolve timing
under cache misses, other sources or arbitrary pipelines.
