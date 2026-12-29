# Active video source span and CPU load timing

## Pre-registration

These two independent discovery studies leave video active throughout.
The second is a holdout. Freeze both rules before looking at captures.
Use an NTSC console, 8 MiB, no controller input, warm I_boot, successful
SyncFull primer, DP idle and the same [initialized surfaces and CPU
placements](vibank.md) as the early experiment. Preserve every invalid
attempt separately. Obtain three valid captures per observer per study.
Do not pool observers, studies, reset types or CPUs.

| Study | Cases | Register | Full | Reduced | Other register |
|---|---|---|---|---|---|
| next_viwidth | 2580–2597 | VI_H_VIDEO | 0x006c02ec | 0x006c01ac | VI_X_SCALE 0x200 |
| next_viscale | 2600–2617 | VI_X_SCALE | 0x200 | 0x100 | VI_H_VIDEO 0x006c02ec |

The [common NTSC initialization](common/vi_screen.c) spans 640 visible
clocks, from 108 to 748, with a horizontal increment of 512/1024. Moving
the right edge to 428 or halving that increment reduces the nominal
source span from 320 to 160 pixels. The source stride remains 320.
Both studies keep sync timing and vertical geometry fixed, with 16-bit
VI_CTRL mode 2. Neither kernel writes VI_CTRL. See the
[VI register description](https://n64.readthedocs.io/#video-interface).

**Prediction for each study independently.** For conflict visits let F
equal same bank minus other bank at full span and R equal the corresponding
difference at reduced span. Let D equal F minus R. Require all four
CPU × observer lower bounds above +1,024 for both F and D. A fixed
origin penalty predicts F and R positive and D inside ±1,024. A
uniform cost predicts both full-minus-reduced terms positive but D
inside the band. The model [stores the registers](../../crates/vi_ai/src/vi.rt)
without modeling span-dependent scanout contention. We expect its
pipeline contrasts inside the band.

Keep three paired differences and the minimum and maximum over every
cross-repeat combination of the four cells. Classify an upper bound
below −1,024 as negative, an interval wholly inside ±1,024 as inside
the band, and any other straddling result as unresolved. No fitting
between studies. The holdout tests whether the sign transfers despite
a different visible duty cycle and resampling cadence. Burst rounding,
filtering, prefetch and request timing can alter either contrast.
Neither a halving of transactions nor a physical bank map is assumed.

## Controls

Initialize and verify 256 KiB at each origin, 0x00200000 and 0x00300000.
The cached physical targets are 0x00280c40 and 0x00380c40. Prime the
target itself or toggle bit 13. Verify both loads and the target at +8.
Write origin and the selected register at half-line 516, gate measurement
at 80 and verify readbacks. Wait at most 262,144 reads per gate.
Require an even end from 82 through 510 in **every** mode. Each timed
conflict must end later than its matched hot visit. Restore the original
origin and tested register at 516 or immediately on timeout or failure.

Use the same 44-word Count loop at 0x80000a80, 32 warmups and 2,048
measured iterations per visit. Sum (E0 + E1) − (S0 + S1) modulo 2^32.
Require hot sum 18,432 and hot phase tally 1,024, conflict excess in
[32,768, 393,216], tally ≤ 2,048, zero markers, zero data and register
errors, verified entry and restoration. The default model requires its
distinct fixed-step signature of 32,768, tally 2,048, marker 3.
It carries no physical timing interpretation. A failed control withholds
the study outcome. Retain every raw visit and all drift. Count assumptions
and unresolved padding effects from the earlier studies still apply.
