# Matched VI source spans

## Pre-registration

Within each warm reset compare two configurations that nominally cover
the same number of source pixels per line. The wider visible window A
uses a smaller VI_X_SCALE and the shorter window B keeps the original
increment. See [the previous experiment](viwidth.md) and the
[VI register reference](https://n64.readthedocs.io/#video-interface).

| Profile | Cases | A (H_VIDEO, X_SCALE) | B (H_VIDEO, X_SCALE) | Nominal span |
|---|---|---|---|---|
| next_viiso160 | 2720–2737 | 0x006c02ec, 0x100 | 0x006c01ac, 0x200 | 640 × 256/1024 = 320 × 512/1024 = 160 |
| next_viiso240 | 2740–2757 | 0x006c02ec, 0x180 | 0x006c024c, 0x200 | 640 × 384/1024 = 480 × 512/1024 = 240 |

**Primary prediction.** Let A and B each denote the same-bank minus
other-bank conflict sum for the indicated configuration. At 160 pixels
we predict A − B exceeds +256 for both CPU placements in both observers.
Use the minimum over all 81 independent choices of three runs in the
four cells. At 240 pixels predeclare the same test separately as a
transfer prediction. A failed transfer leaves the 160 test unchanged.

The earlier [separate 160-pixel runs](../../docs/validation/hourly-span.json)
gave conservative A bounds 1,055–1,106 and B bounds 524–636. Their
subtraction spans 419–582. The ±256 band exceeds the prior warm model
interaction magnitudes (at most 120) and is below the smallest prior
separation. This is a prospective discrimination threshold for the
new matched comparisons only. The earlier ±1,024 rule is unchanged.
A source-span-only explanation predicts the new interaction inside
±256. A larger A could also reflect request timing, horizontal duty
cycle, filter taps, prefetch or burst rounding. No inference of exact
fetch count or physical bank map follows.

Keep the three ordered paired differences and all cross-repeat extrema.
Classify a lower bound above +256 as positive, an upper bound below
−256 as negative and an interval wholly within ±256 as inside the band.
Keep all others unresolved. A prediction needs all four positive
interaction bounds. A single wholly inside-band or negative result
contradicts that universal prediction for that fixture. Preserve mixed
outcomes and control failures. Never pool observers, CPUs or studies.

## Gates and recovery

Use NTSC, 8 MiB, no controller input, warm I_boot after successful
SyncFull priming and three authenticated normal plus three authenticated
silent runs for each span. Verify nonce, image, matched source, dual dumps
and frame dimensions. Keep invalid attempts separately and preserve all
raw drift. The silent build retains video and skips only the checkpoint.

Use the same addresses, initialized surfaces, gates and 128-word
record layout as [the width study](viwidth.md#record-layout).
At 516, write origin, H_VIDEO, then X_SCALE every visit, even if
unchanged. At 80, verify both masked geometry registers, control and origin.
After timing, verify geometry, control, stride and origin. Require no
DP busy bits on entry or exit. Restore H_VIDEO, X_SCALE and origin
at 516 or immediately on a gate failure. Wait at most 262,144 reads
per gate. No blank requests or writes to control, stride or sync.

Keep the 44-word loop at 0x80000a80, with 32 warmups and 2,048
paired intervals. Require every end even in 82–510, timed conflict
ending later than matched hot, hot sum 18,432, hot tally 1,024,
conflict excess over hot in [32,768, 393,216], tally ≤ 2,048,
no marker, no data or register errors and six zero restore fields.
Default model alone requires sum 32,768, tally 2,048, marker 3
and no relative end test. Timing remains UNPINNED.

Completion is 0x56494931 at 160, 0x56494932 at 240. Each visit's
third word packs H end in bits 0–9 and the observed X increment
above bit 9. Both registers are compared over their full defined
masks before and after. In the preceding study's cell table replace
full with A and reduced with B. Adjacent visits use AB or BA at the
same addresses. Reverse relative cell order for the second CPU bank.

## Offline commands

Use separate physical bundles and corresponding capture paths for
160 and 240. Never upload the emulator images. The audit returns
nonzero for raw drift or failed controls. Preserve its JSON.

    h=tests/hw_probes
    make -C "$h" viiso-images
    span=160
    python3 -B "$h/viiso_study.py" "$span" model "$RUNNER" "$h/build"
    python3 -B "$h/viiso_study.py" "$span" build "$LIBDRAGON_ROM" "$LIBDRAGON_LICENSE" "$BUNDLE"
    python3 -B "$h/viiso_study.py" "$span" model "$WARM_RUNNER" "$BUNDLE" --warm --repeat 3
    python3 -B "$h/viiso_study.py" "$span" audit "$BUNDLE" warm "$N1" "$N2" "$N3" "$S1" "$S2" "$S3"
