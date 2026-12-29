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

## Record layout

Every record carries a raw auxiliary word with reserved detail zero.
Each build emits 128 discovery words. The normal observer publishes a
66-word checkpoint after measurements. The silent observer skips the
checkpoint and retains identical video initialization.

- Base case 2580 or 2600 contains completion 0x56495731 or 0x56495331,
  masked control, saved origin, width, framebuffer verification errors,
  DP busy bits, V_SYNC, H_SYNC, H_VIDEO and X_SCALE. Exit codes 1 and 2
  denote entry and buffer errors. Codes 3, 4 and 5 denote a timeout at
  the origin, measurement or final restoration gate. Codes 6 and 7
  indicate failed pre-loop or post-loop checks.
- Cases base+1 through base+16 contain origin, packed phases and mode,
  selected register, paired sum, tally, Count marker, and load or
  readback errors. The packed fields are start in bits 0–9, end in
  10–19 and final VI_CTRL masked by 0x30f in 20–29. H_VIDEO uses mask
  0x03ff03ff and X_SCALE 0x0fff0fff. Before measurement, check both
  geometry registers, control and origin. After measurement, verify
  geometry, origin and stride and retain the control bits.
- Case base+17 stores final control, origin and width differences, DP
  busy mask, and differences for H_VIDEO and X_SCALE. Require six zeroes.

| CPU bank | Prime | Same full | Other full | Same reduced | Other reduced |
|---|---|---|---|---|---|
| 2 | Hot | +1 | +8 | +2 | +7 |
| 2 | Conflict | +3 | +6 | +4 | +5 |
| 3 | Hot | +16 | +9 | +15 | +10 |
| 3 | Conflict | +14 | +11 | +13 | +12 |

## Offline reproduction

Use a distinct directory and matching six capture paths per study.
Set study to width then scale. Never upload the emulator images.
Both physical builds use the separate approved loader reference and
license. The audit exits nonzero on raw drift even with valid controls.
Preserve that report and every paired sum.

    h=tests/hw_probes
    make -C "$h" viwidth-images viscale-images
    study=width
    python3 -B "$h/viwidth_study.py" "$study" model "$RUNNER" "$h/build"
    python3 -B "$h/viwidth_study.py" "$study" build "$LIBDRAGON_ROM" "$LIBDRAGON_LICENSE" "$BUNDLE"
    python3 -B "$h/viwidth_study.py" "$study" model "$WARM_RUNNER" "$BUNDLE" --warm --repeat 3
    python3 -B "$h/viwidth_study.py" "$study" audit "$BUNDLE" warm "$N1" "$N2" "$N3" "$S1" "$S2" "$S3"
