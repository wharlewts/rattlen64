# Held I-cache placement sweep

This extends [the original IP2 predictions](ip2-predictions.md) at
`1c97832`. No hardware results from the new session were used to select
these cases. All 100 trial words remain open here. Record the actual
ROM hashes, source, repeat order and measurements separately. Use
`I_boot`, one warm N64 with an 8 MiB Expansion Pak configuration, no
controller requests and no proof axioms. Use three normal and three
silent runs. Keep each word of each repeat, especially at gap 11.
The model bounds are 50 million steps and 120 host seconds per leg.

## Controls

The CPU writes MI_INTR_MASK to disable the pending SP interrupt. The
trial records the early Cause.IP2 level in bit 10. The other fields
should total `0x201`, with IP2 high before the write, SP still pending,
all masks clear and IP2 low at the late read. A nonzero discrepancy
outside bit 10 is a separate control failure. Case 1455.0 is the
preflight signature `0x4f465331`.

Each case uses one fixed SW and early MFC0 for four calls. Fill ten
consecutive I-cache lines before each call. Index 0 leaves both lines
after the SW line resident. Index 1 invalidates the following line,
index 2 invalidates the second following line and index 3 invalidates
both. Use a NOP in each unused invalidation slot. The SW line remains
resident. A computed jump after the ordering MI read skips a different
number of unused NOPs for each SW placement. This keeps eight executed
instructions between the ordering read and SW, including three NOPs
at the jump target. The SW-to-MFC0 gap counts intervening NOPs only.
Elapsed clocks and clock phase are UNPINNED.

## Predictions fixed before capture

H0 predicts `0000` on every row. H1 starts from the distance in words
between the SW and each invalidated line's first word. It predicts a
clear early bit when the gap is at least 12 or a distance falls between
4 and gap + 2 inclusive. The table lists sets of five consecutive cases
in ascending ID order. Within each four-bit prediction, read indices
0 through 3 from left to right.

| Cases | SW byte offset | Following line distance | Gaps in order | H1 early bits in order |
|---|---:|---:|---|---|
| 1430–1434 | 0 | 8 | 5, 6, 7, 11, 12 | 1111 1010 1010 1010 0000 |
| 1435–1439 | 4 | 7 | 4, 5, 6, 11, 12 | 1111 1010 1010 1010 0000 |
| 1440–1444 | 12 | 5 | 2, 3, 4, 10, 11 | 1111 1010 1010 1010 1000 |
| 1445–1449 | 20 | 3 | 0, 1, 2, 8, 9 | 1111 1111 1111 1111 1100 |
| 1450–1454 | 24 | 2 | 0, 1, 2, 7, 8 | 1111 1111 1111 1111 1100 |

Two competing cutoffs test how close a miss can be to the SW while
still affecting the early read. L3 lowers the minimum distance to 3,
changing cases 1446–1449 to `1010 1010 1010 1000`. L2 also admits
distance 2, changing 1450–1454 to `1010 1010 1010 1010 1000` in
addition to those four changes. Compare each rule separately.
Keep any deterministic prediction with a counterexample out of the
timing model. Even perfect agreement on this sweep would leave the
earlier variable 11-NOP boundary unresolved.

See NEC VR4300 manual U10504EJ7V0UM00 pp. 403–404 for CACHE Fill and
Hit_Invalidate and Nintendo SDK 5.2
[rcp.h](https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm)
for SP and MI commands. The distance cutoffs are hypotheses.
