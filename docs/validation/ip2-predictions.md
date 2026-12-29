# IP2 predictions before the new captures

The starting evidence is [platform-followup](platform-followup.md) at
`659c23afed5a6271340aa25390fa84d30b443b4b`. These are preregistered
hypotheses. The console results, hashes and pass counts belong in a
separate report. All 336 trial words are unresolved here. The three
preflight words check probe identity and, for DP, successful arming.

Use `I_boot`, 8 MiB with Expansion Pak, warm resets on the same console,
no controller requests, no proof axioms. Audit each variant and repeat
separately. Cap each model leg at 50 million steps and 120 host seconds.
Use the [physical build and audit procedure](../../tests/hw_probes/README.md#physical-builds-and-offline-comparison)
for all three pairs. Hold back **all of next_predict**, including the
new SW offset, the gap-11 trials there and the DP source, until the two
control pairs are recorded. The older gap-11 controls remain in scope.

## Candidate rule

H0 is the current model. Every early read observes the final logical
IP2 level. H1 tests whether instruction fetch can stall a Cause read
after an uncached write has started to propagate. Count the SW as word 0,
and the early MFC0 as word `g + 1` for a gap of `g` NOPs. Predict the
new level when either condition holds.

* At least 12 NOPs separate SW and MFC0.
* An invalidated line starts at word distance **4 through g + 2**,
  inclusive, from SW. This allows a stall on the instruction after MFC0.
  A miss one word after SW may stall the store itself.

Predict the old level otherwise. The lower cutoff of 4 is a testable
extrapolation between previous distances 1 and 6. The threshold of 12
is deliberately strict even on the variable 11-NOP boundary. Earlier
11-NOP exceptions already limit this rule. All timings and clock phase
are UNPINNED. H1 predicts no dependence on pre-store NOP count, write
direction, source or repeat. Keep all of its errors, even at gap 11.
One failure refutes a deterministic prediction for that row. Do not
promote a timing change from aggregate accuracy.

## next_cross

Each case preserves [next_phase](../../tests/hw_probes/phase.py)'s six
trial addresses and instruction bodies. Fill ten consecutive I-lines
starting at the trial before each measurement. Divide index by five.
The quotient selects 0, 1, 2 or 0 extra NOPs by changing the computed
jump target from byte 48 to 44, 40 or 48. Between the ordering MI load
and SW, the four paths execute 8, 9, 10, 8 instructions at SW offset
8 and 13, 14, 15, 13 at offset 28. The remainder selects no invalidation,
SW line, following line, second following line or all three. Each absent
invalidate is replaced with a NOP. Read each bit string in remainder
order, identically for all four quotients. H0 predicts all zeros.

| Case | SW offset | Gap | H1 early IP2 |
|---|---:|---:|---|
| 1400 | 8 | 3 | 11111 |
| 1401 | 8 | 4 | 11010 |
| 1402 | 28 | 6 | 11111 |
| 1403 | 28 | 7 | 11100 |
| 1404 | 8 | 11 | 11010 |
| 1405 | 28 | 11 | 11100 |

A pre-read of one, a pending SP, a zero mask and a late zero give
`0x201` plus `0x400` when the early bit is high.

## next_edges and next_predict

Every row fills ten trial lines. Even indices execute a NOP and odd
indices invalidate the line following SW in the same slot. Divide the
index by two to select the action. Actions 0–3 disable or enable a pending
SP through MI, then acknowledge or assert SP with its mask set.
Actions 4–7 on next_edges repeat these commands with their intended
effects already in place. Actions 8–9 acknowledge and assert SP with its
mask clear. On next_predict, actions 4–7 instead disable, enable, disable
again from disabled and enable again from enabled, all with DP pending
from one SyncFull. The poll limit is 524,288 MI reads. Reject a timeout
or a missing prerequisite independently of the early read.

Each string is in action order. H0 always predicts the last row of
the corresponding table. H1 predicts the following.

| Case | SW offset | Gap | Even | Odd |
|---|---:|---:|---|---|
| 1410 | 8 | 0 | 1010010100 | 1010010100 |
| 1411 | 8 | 3 | 1010010100 | 1010010100 |
| 1412 | 8 | 4 | 1010010100 | 0101010100 |
| 1413 | 8 | 10 | 1010010100 | 0101010100 |
| 1414 | 8 | 12 | 0101010100 | 0101010100 |
| 1415 | 8 | 16 | 0101010100 | 0101010100 |

| Held case | SW offset | Gap | Even | Odd |
|---|---:|---:|---|---|
| 1420 | 16 | 0 | 10101001 | 10101001 |
| 1421 | 16 | 2 | 10101001 | 01010101 |
| 1422 | 16 | 3 | 10101001 | 01010101 |
| 1423 | 16 | 10 | 10101001 | 01010101 |
| 1424 | 16 | 11 | 10101001 | 01010101 |
| 1425 | 16 | 16 | 01010101 | 01010101 |

The transition words contain pre-mask in bits 24–29, selected pre-source
in 16–21, late, early and pre IP2 in 11, 10 and 9, post-mask in 1–6 and
selected source pending after SW in bit 0. Predict every field other
than bit 10 from the stated setup and command. Compare the full word
before attributing any discrepancy to timing.

The NEC VR4300 manual U10504EJ7V0UM00 pp. 403–404 defines I-cache Fill
and Hit_Invalidate. Nintendo SDK 5.2
[rcp.h](https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm)
defines the SP and MI commands, DP status and interrupt acknowledgement.
Neither reference establishes this latency rule.
