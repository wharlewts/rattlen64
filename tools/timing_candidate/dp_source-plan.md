# Synthetic DP source-isolation predictions

Use the 23/42 corrected queue. Compare 29 schedules starting in either
RDRAM or XBUS. NTSC 4 MiB I_synthetic, halted RSP, no controller or guest
instructions, empty ROM SHA-256
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`,
no proof axioms. One RCP edge per tick. Compare every edge including
initial state through 360 for five commands and 1368 for 29 commands.
All timing is UNPINNED. No hardware.

Both sources start at physical 0x1ff8. RDRAM commands alternate PipeSync
then SyncFull, DMEM the opposite starting at 0xff8 and continuing from
zero. Expect linear CURRENT even when the source offset wraps.
Predict that both words of each pair use the source selected when
admitted, any later switch leaves admitted work intact and switches
do not change cadence. The same rule applies to the single-word tail.
Use independent alternatives for submission, first transfer edge,
per-word and retirement selection. Measure discrepancies without
promoting a winning hypothesis to silicon truth.

Writes take effect after their named edge. For five commands test
no switch and switches at 11, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32,
33, 34, 41, 68 and 69. Add a transient switch at 25 reversed at 26,
and FREEZE at 25, switch at 28, resume at 32. For 29 commands test
no switch and switches at 80, 111, 112, 114, 115, 153, 154, 155, 156.
The last pair enters at 115, the single tail at 155. Acknowledge DP
at 70 then every 42 edges. Shift ACK times by seven in the frozen case.
An unrelated VI interrupt remains pending.
