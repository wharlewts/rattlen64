# Does the CPU need a readback to see IP2?

This is a prospective test of the [posting hypothesis](github-interrupts.md).
The coordinator reports a straight-line resident transition near gap 11
for MI mask writes and gaps 17–18 for SP source writes. The following
predictions use only those earlier observations and the manuals. All
120 new measurements remain unresolved here. No new image was run to
select a prediction.

Use `next_order` in discovery mode on one warm `I_boot` N64 with an 8 MiB
Expansion Pak configuration, no controller requests and no proof axioms.
Audit three normal and three silent captures separately. Record hashes,
source and every discrepancy in the campaign report. Keep the 50 million
step and 120 second limits per model leg.

## Matched instruction sequences

All four actions use SW at `0x80001448` and the early Cause read at
`0x8000148c`. In each case the index selects MI disable, MI enable,
SP acknowledge or SP assert in that order. The requested level is
therefore 0101 in index order and the old level is 1010.

A JR and its slot lead to a two-instruction test, then a J and its
slot lead to 0, 7 or 14 NOPs before MFC0. This gives 6, 13 or 20
executed intervening instructions. Fill the trial and selected arm
in the I-cache. Within a gap all six load cases use the **same LW**
with different data addresses or cache preparation. Prime two clean
D-lines and invalidate one. For a miss invalidate the measured line.
Otherwise invalidate the neighboring line. Neither arm touches the
stack in this interval.

The [NEC VR4300 manual](https://datasheets.chipdb.org/NEC/Vr-Series/Vr43xx/U10504EJ7V0UMJ1.pdf)
describes buffered stores and the use of an uncached read to empty the
buffer on pp. 120 and 254. Page 524 states that SYNC acts as a NOP.
Table 3-12, p. 76 gives 8 cycles for DMULTU and 37 for DIVU. Assuming
7 and 36 extra clocks respectively, the first two multiply cases should
match the next longer NOP case. Absolute timing, clock phase and the
relative cost of a load and division are UNPINNED. No Count interval
is measured here.

## Predictions frozen before capture

H0 is the immediate model, 0101 throughout. Htime assumes that a long
integer stall can change which level is observed even without a
readback. Each cell shows the case ID and predicted early IP2 bits in
index order. The held cases are predeclared in the same image. Evaluate
them without tuning to any control in this image.

| Two test slots | Gap 6 | Gap 13 | Gap 20 | Role |
|---|---|---|---|---|
| NOP, NOP | 2150 1010 | 2160 0110 | 2170 0101 | Control |
| SYNC, NOP | 2151 1010 | 2161 0110 | 2171 0101 | Control |
| RDRAM D-hit, NOP | 2152 1010 | 2162 0110 | 2172 0101 | Control |
| RDRAM D-miss, NOP | 2153 0101 | 2163 0101 | 2173 0101 | Held |
| RDRAM uncached, NOP | 2154 0101 | 2164 0101 | 2174 0101 | Held |
| MI mask, NOP | 2155 0101 | 2165 0101 | 2175 0101 | Held |
| MI source, NOP | 2156 0101 | 2166 0101 | 2176 0101 | Held |
| SP status, NOP | 2157 0101 | 2167 0101 | 2177 0101 | Held |
| DMULTU, MFLO | 2158 0110 | 2168 0101 | 2178 0101 | Held |
| DIVU, MFLO | 2159 0101 | 2169 0101 | 2179 0101 | Held |

Hread is a competing rule. Only an external read or sufficient ordinary
instruction progress makes the change visible. Predict each arithmetic
row matches the NOP at its own gap. Keep the other rows as in Htime.
An early transition on DIVU would contradict a requirement for an
external read in that trial. Equal outcomes on reads and division cannot
establish equal latency. A discrepancy involving the RDRAM sentinel,
MI command readback or late IP2 is a separate failure.

## Controls and fields

Case 2180.0 checks the uncached sentinel `0x1234`. The other words
retain the mask before and after, SP pending before and after, IP2 before,
early and late, and the result from the two test slots. Expect zero for
NOP and SYNC, `0x1234` for all three RDRAM loads, the final six mask bits
for MI mask, final SP pending for MI source and one for SP status HALT.
The operands are 384 and 3, giving 1152 and 128. The [host table](../../tests/hw_probes/order.py)
defines the bit packing and scoring. Check every word and repeat. Keep
all timing claims open on unexplained discrepancies.
