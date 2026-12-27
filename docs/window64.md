# Window 64 · Cancellation and multiplication boundaries

## Exact cancellation

On this console, exact cancellation of nonzero equal magnitudes produced
underflow and inexact below a boundary in the biased exponent. With FS
enabled and exception enables clear, the observed boundary was the same
for addition of opposite signs and subtraction of identical values.

| Format | Tested exponents with U and I | Tested exponents without U or I |
|---|---|---|
| Single | 22 through 25 | 26 through 30 |
| Double | 55 through 57 | 58 through 63 |

This [focused sweep](validation/window64-cut.csv) uses a positive first
operand with every fraction bit set. All four rounding modes and three
warm repetitions agreed on the flag boundary. Below it, nearest and
toward-zero returned positive zero, upward returned the minimum positive
normal and downward returned the minimum negative normal. Both baseline
modes differed from hardware on 168 of 432 comparisons. A separate
[sparse sweep](validation/window64.csv) in nearest mode used both powers
of two and other significands. There the baseline missed 300 of 432
cancellation observations. No result here specifies every significand,
signed-zero shortcut, trap or input class. The current production
cancellation behavior remains unresolved.

## Independent multiplication test

The [Window 62](window62.md) inputs suggested that rounding at full
significand precision precedes flushing. In a separate sweep let
`m = 2^p`, where p is the number of fraction bits. Multiply the
minimum normal scaled by `1 + t/m` by `1 - t/m`. The exact product
falls short of the minimum normal by `t²/m` subnormal units. The
hypothesis predicts rounding to the minimum normal with inexact alone
when `4t² ≤ m` in nearest mode or `2t² < m` in the direction away
from zero. Otherwise both underflow and inexact should be set.

Nine integer t values per width exercise both boundaries, both signs,
nearest and outward rounding. [Both baseline modes](validation/window64.csv)
matched 42/108 single and 36/108 double comparisons. The independently
computed prediction and [isolated experiment](validation/window64-experiment.csv)
each matched 216/216, leaving zero observed differences over these
packets. This does not establish the rule for all inputs.

## Scope and reproduction

I_synthetic, 8 MiB, FR enabled, no controller, warm reset. Every ROM
uses a pinned 20-word MIPS kernel and 36 inputs. Three records per
operation, 108 total, 50 million emulator step ceiling. Each image ran
three times on hardware. All repeats agreed. No cold, game or enabled
exception observations and no added proof axioms. The baseline is the
warm runner built from `663756d`. The experimental runner is pinned in
[experiment.py](../tools/window47/experiment.py). Image SHA-256s and
packet generators are in the two scoring scripts.

```sh
python3 tools/window47/boundary.py docs/validation/window64.csv --score
python3 tools/window47/cutoff.py docs/validation/window64-cut.csv --score
python3 tools/window47/experiment.py docs/validation/window64-experiment.csv --baseline docs/validation/window64.csv
```
