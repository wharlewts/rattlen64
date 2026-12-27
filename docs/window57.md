# Window 57 · Division exception flags

On hardware, dividing infinity by signed zero returned infinity with
the XOR of the operand signs and left the FCSR divide-by-zero cause and
flag clear. Both emulator modes returned the same value but reported
0x01008020 instead of 0x01000000. This happened for all four sign
combinations in both widths on all three warm trials.

The [baseline table](validation/window57.csv) contains 36 single and
36 double operand pairs. Each mode matched 192 of 216 observed triples
(high word, low word, FCSR). The remaining 24 differences were all
infinity divided by zero. All replicates agreed. Finite one divided by
zero is a separate positive control for the divide-by-zero exception.
The single-precision low word is a zero-initialized output pad.

Handwritten MIPS kernels set FCSR to 0x01000000 before each operation,
loaded both operands, executed DIV.S or DIV.D, stored the result and
read FCSR. The builder pinned the 20 instructions in each kernel.
Each image uses the sign cross product of nine input pairs. It stops
after 36 divisions with a guard and two discovery records per pair.
Scope is I_synthetic, 8 MiB, warm reset, FR enabled, no input and a
50 million step emulator cap. No proof axiom was introduced. The
[reducer](../tools/window47/division.py) pins image digests. Enabled
traps, other rounding modes, NaN inputs and cold boots are outside
this sample. An equivalence claim for the baseline is blocked.

## Correction in 663756d

Handle an infinite dividend before checking for a zero divisor, after
excluding NaN and invalid operations. The formal helper contract now
limits the divide-by-zero cause to finite nonzero dividends over zero.
A fresh warm runner replay matched **216/216** results including FCSR
in each mode. No discrepancy remains within this sample. The [paired
data](validation/window57-paired.csv) retain the old and new values
next to each hardware repetition. Recreate with
`python3 tools/window47/division.py LAB_ROOT` using private captures.
