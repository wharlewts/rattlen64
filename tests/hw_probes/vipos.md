# Horizontal position at fixed VI source span

## Predictions registered before scoring

This standalone emulator experiment moves the visible window within the
original active NTSC range. The [earlier equal-span comparison](viiso.md)
changed horizontal width and X increment together. Here each pair keeps
both fixed. The **position-insensitive prediction** for each study is
that the difference between left and right bank contrasts lies entirely
within ±256 Count units, for both CPU banks and both reporting modes.
A consistently signed interval beyond that band contradicts this
prediction in the corresponding cell. No direction is assumed. A model
that uses the window edges to schedule bus requests may give different
results, even with identical source spans.

| Group | Cases | Left H_VIDEO | Right H_VIDEO | Width | X_SCALE | Nominal pixels |
|---|---|---|---|---:|---|---:|
| next_vipos160 | 2900–2917 | 0x006c01ac | 0x01ac02ec | 320 | 0x200 | 160 |
| next_vipos240 | 2920–2937 | 0x006c024c | 0x010c02ec | 480 | 0x200 | 240 |

At each CPU placement, left and right each denote the conflict sum with
the same VI bank minus that with the other VI bank. Subtract right from
left for the interaction. Also retain the direct left-minus-right changes
for each screen placement. Their difference equals the interaction.
A change common to both placements can cancel in the interaction.

Keep the three ordered paired results and signed extrema across all
81 choices of the four trial observations per observer and CPU bank.
Retain signed values even for an interval entirely within ±256. Report
whether zero is excluded, separately from the band verdict. Any control
failure in an observer's triplet invalidates that observer. A span requires
three valid normal and three valid silent resets and all four interactions
inside the band for support. An interval spanning a band boundary remains
unresolved unless another cell contradicts the universal prediction.
Keep the spans separate. The second span also has a different displacement
(160 clocks versus 320), so the two results do not identify a pure span
effect. The inherited threshold is a comparison convention. It gives no
statistical or causal guarantee.

## Scope and controls

Use the clean-room stub images only with a local runner. No physical
bundle, device transport or regression registration is included. The
primary domain is warm NTSC 8 MiB `I_boot`, one same-image primer per
run, no controller input, 50 million instructions per leg and 120 host
seconds per invocation. Keep cold model output separate. No new axioms
apply. Timing is UNPINNED. All four interaction cells per span remain
unresolved against hardware.

The test uses the [width study's record schema](viwidth.md#record-layout)
and the existing 44-word loop at 0x80000a80. Each visit records complete
masked H_VIDEO. It checks X_SCALE without writing it. The original
geometry, 320-pixel stride, initialized 256 KiB surfaces, CPU conflict
addresses, hot observations, tally, data and marker gates are unchanged.
Update VI_ORIGIN and H_VIDEO at half-line 516. Start at 80 and require
an even finish in 82–510, with conflict later than matched hot. Each
phase wait allows 262,144 reads. Restore H_VIDEO and origin and check
six restoration fields. Entry and source failures before the first
write skip straight to verification. Keep the 66-record checkpoint
for normal only, and 128 final discovery records per image. Default
timing checks controls only. A result using fewer than three samples
per observer is diagnostic.

## Offline commands

From the public repository root, use an absolute temporary directory and
a runner that supports a same-image warm primer.

```bash
h=tests/hw_probes
work=$(mktemp -d)
make -C "$h" -f Makefile -f Makefile.vipos BUILD_DIR="$work" vipos-images
for span in 160 240; do
    python3 -B "$h/vipos_study.py" "$span" model "$RUNNER" "$work" --warm --repeat 3 > "$work/$span.json"
done
(cd "$h" && python3 -B -m unittest test_vipos test_viwidth test_viiso)
```

The JSON includes ROM and runner SHA-256 values, three samples per mode
and observer, control failures, signed bounds, zero exclusion and a
span verdict. The local evidence directory printed on stderr contains
per-leg manifests and full logs. Transport errors stop decoding. Control
failures in either mode give a nonzero exit after emitting the report.
A cold or shortened run is diagnostic only.
