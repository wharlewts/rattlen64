# Active VI origin and clean LW timing

This standalone discovery experiment follows the [source review](../../docs/validation/github-timing.md)
and the [active versus blank control](../../docs/critical-vi.md). Both
builds use the existing active NTSC 320 × 240 RGBA5551 initialization.
Only the normal build publishes a checkpoint, after all measurements.
The kernel changes VI_ORIGIN alone. It never requests a blank mode.

## Predictions and controls

A scanout-bank interaction predicts a positive same-minus-other contrast
at **both** CPU placements when moving the origin. A fixed CPU-address
penalty alone predicts no reversal. The 1 MiB grouping, consecutive Count
read assumptions and timing are experimental. Earlier padding failures
remain open.

| Item | Fixed protocol |
|---|---|
| VI buffers | Fill and verify 256 KiB from each of 0x00200000 and 0x00300000 with the same color |
| CPU loads | Target 0x00280c40 or 0x00380c40, prime the same word or toggle bit 13, verify both loads and the word eight bytes after the target |
| Phase | Gate the origin write at VI_CURRENT 516 and start at 80, ignoring the field bit. Each wait has a limit of 262,144 reads. End must advance within active scanout through half-line 510 |
| Timing | One 44-instruction loop at 0x80000a80 for every visit. Run 32 warmups then 2,048 iterations. Accumulate the paired interval (E0 + E1) minus (S0 + S1) modulo 2^32 |
| Controls | Zero data and Count markers, tally ≤ 2,048, hot sum 18,432, conflict minus hot in [32,768, 393,216], correct buffer and register checks, DP idle on entry and exit |
| Default model | Require its separate fixed-step signature of 32,768, tally 2,048 and Count marker 3. Exclude this mode from physical timing interpretation |

In each observer variant, CPU placement and traversal direction, subtract
the other-bank sum from the same-bank sum. Keep the three ordered
differences and all cross-repeat extremes. Require the lower bound above
+1,024 in all eight comparisons for a directional same-bank result.
An upper bound below −1,024 supports the opposite direction in that
comparison. An interval wholly inside ±1,024 is inside the band.
Keep any straddling or mixed result open. Do not pool the variants.
Preserve failures and drift. Failed controls invalidate the affected
observer's comparison.

## Records

Every auxiliary word is an observation, with zero reserved detail.
These records contribute no fixed regression passes.

- 2300 stores the completion marker 0x56494231, masked control, saved
  origin, width, buffer error, DP busy bits, V_SYNC and H_SYNC. A first
  word of 1 or 2 means the entry or buffer check failed. Codes 3 and 4
  identify timeouts at the origin or start gate. Both timeout paths
  restore the original origin.
- 2301–2308 use CPU and screen banks (2,2), (2,3), (3,3), (3,2), each
  hot then conflict. 2309–2316 reverse the entire order. Each row stores
  origin readback, first and last half-line, raw Count sum, start-phase
  tally, Count marker and load error mask.
- 2317 stores XORs against saved control, origin and width plus final
  DP busy bits. All four must be zero.

## Reproduce

Run from the repository root. Build emulator images locally, then use
the standalone adapter to validate both timing modes. Do not flash these
emulator images. The physical build uses the same local reference and
license as the [paired guide](README.md#physical-builds-and-offline-comparison).

    h=tests/hw_probes
    make -C "$h" vibank-images
    python3 -B "$h/vibank_study.py" model "$RUNNER" "$h/build"
    python3 -B "$h/vibank_study.py" build "$LIBDRAGON_ROM" "$LIBDRAGON_LICENSE" "$BUNDLE"
    python3 -B "$h/vibank_study.py" model "$WARM_RUNNER" "$BUNDLE" --warm --repeat 3
    python3 -B "$h/vibank_study.py" audit "$BUNDLE" warm "$N1" "$N2" "$N3" "$S1" "$S2" "$S3"

The adapter reports raw measurements for each nonce-checked run. Its
hardware audit exits nonzero on observer or repeat drift, even when
all controls pass. Keep the original six observations and phase information.
Do not substitute rounded or majority results.

## Pre-registered mid-frame transfer test

The independent `next_vimid` pair uses cases **2320–2337** with the same
record layout, order and scoring rule as above. Before any mid-frame
captures, we predict the same-bank penalty transfers to **all eight**
observer × CPU × direction comparisons. Every lower bound must exceed
+1,024 and every control must pass. We do not predict the magnitude
from the first experiment. A bound straddling the band is unresolved.
One interval wholly inside the band or on the opposite side defeats
the prediction of universal transfer for this fixture. Preserve drift
and score each comparison separately.

Move both 256 KiB source regions, including initialization and readback,
by 64 KiB to 0x00210000 and 0x00310000. Start each visit at half-line
256, still changing origin at 516. Retain the same active image, CPU
target and alias addresses, 44-word loop, 32 warmups, 2,048 measured
intervals, end guard through 510, restore checks and separate observers.
The offset moves the source to other RDRAM addresses within the same
hypothesized 1 MiB grouping. A physical row map is not assumed. This
joint change cannot separate phase from row placement. VI_CURRENT brackets
the loop and does not expose individual bus transactions. Results scope
only these placements, active mode, timing loop and reset class.

Use a fresh bundle and separate captures. Add `--mid` **before** the
subcommand for each invocation above, including the physical build.

    make -C "$h" vimid-images
    python3 -B "$h/vibank_study.py" --mid model "$RUNNER" "$h/build"
    python3 -B "$h/vibank_study.py" --mid build "$LIBDRAGON_ROM" "$LIBDRAGON_LICENSE" "$MID_BUNDLE"
    python3 -B "$h/vibank_study.py" --mid model "$WARM_RUNNER" "$MID_BUNDLE" --warm --repeat 3
    python3 -B "$h/vibank_study.py" --mid audit "$MID_BUNDLE" warm "$N1" "$N2" "$N3" "$S1" "$S2" "$S3"
