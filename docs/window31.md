# Window 31 · Which samples write a triangle pixel?

For the measured opaque one-cycle blend with CVG_DST_ZAP, **with
antialiasing disabled, the upper-left sample determines whether a
pixel is written**. Enabling AA permits any of the eight staggered
samples. The prior model used the eight-sample rule when AA was off
and rejected the AA-on command. The candidate in
[rdp_ops.rt](../crates/n64/src/rdp_ops.rt) separates these paths,
retaining subrow edge updates between eligible samples.

## Hardware observations

One physical N64, warm I_boot, 8 MiB, no controller input. The exclusive
operator captured three resets per image with a pre-run manifest, fresh
echoed nonce, increasing sequence, CRC and matching copies. No cold
boots pooled. Each draw clears an 8×8 RGBA32 target, checks two guard
words and waits at most 65,536 polls for SyncFull. The resulting
nonzero mask uses bit 8y+x. Two additional words report pixels (0,5)
and (0,6). These observations do not measure individual coverage bits.
Timing is UNPINNED. No additional proof axiom.

| Image | SHA-256 | Draws | Records per boot | Prior differences | Candidate differences |
| --- | --- | ---: | ---: | ---: | ---: |
| dp31 | 318b2f31bb092ccc6b8d03bd80b97c2b3fcef26849c7517993476ea5f8487939 | 7 | 21 | 6 | 0 |
| edge31 | 8f59dba152e28316472821d9861fa04054b25db7069054890fa97d775241a082 | 16 | 48 | 9 | 0 |
| sample31 | 68f850a8b59a23167118838ee85ef161912fac4b464bcd5be27a35771bc1c1ce | 12 | 36 | 10 | 0 |

Both timing modes produced those counts on each comparison. The
[warm replay](window20-warm.md) primes the same image to guest exit
before re-entry, with a 50 million step bound for each phase.
The reference runner SHA-256 is
`611449be1c9877e5e50fbb5783298e6d76f144c0f2fb33aa733f002d7f731800`.
The candidate runner is
`95fa9ea3f4bd12f90911e27d1c3ec2fb35add8321fb70b86d196e5e650e2a02c`.
An initial cold emulator result submitted to the warm checker failed
reset validation and is excluded.

[Draw 119](window25.md) has YH=1, YM=42 and YL=21 in quarter-lines.
With modes 804C0200, both hardware and the external renderers returned
0000FFFFFFFFFF00. The top row contains covered samples but its first
sample is above the triangle. Row 5 writes 0000FFE0. Row 6 is empty.
Swapping YM and YL gives the same mask. Extending only YL to 43 gives
FFFFFFFFFFFFFF00. An empty scissor gives zero. The color controls
produced FFFF00E0, 00FF00E0 and 000000E0, supporting the model's
packing in [the earlier comparison](rdp17.md). The edge sweep moves
each of four edges alone through offsets 0, ¼, ½ and ¾. The first
positive offset removes the top row or left column, or adds the
bottom row or right column, as applicable.

### Guest disagreement

The two [sample controls](pipeline-validation.md#experimental-triangles)
**regress from 12/12 to 11/12 each**. Both use the same randomized
prefix and first disagree at draw 110. The left edge XH=7.02586
excludes the integer sample at x=7. The guest's
[eight-position reference](../tools/external_suites/systemtest_matrix.py)
expects pixels (7,1), (7,2), (7,3) even though AA is off. Hardware
returned mask 0 for this draw. Changing only AA returned 80808000,
exactly the guest expectation. A separate scratch runner forcing
804C0208 in place of 804C0200 for just these diagnostic runs restored
both to 12/12. That diagnostic does not replace either result.

The [pinned system-test table](validation/systemtest.csv) records
the earlier baseline. Cold NTSC I_boot, IPL3, pipeline, no input, 8 MiB
and a 200 million step cap per isolated image. With candidate runner
`720fe9ba120872cd198467ef7f6c031594eac2c2985a1851df135a99c32aed7e`,
triangles retained 11 failures and triangles-rgba, triangles-clipped
and triangles-ordered retained one each. First mismatches may move.
The original guest scores remain separate from hardware agreement.

## External renderer replay

The [adapter](../tools/renderer_diff/offline.cpp) runs 35 reduced
commands through [paraLLEl-RDP](https://github.com/Themaister/parallel-rdp/tree/1cecd042b2619bc505c12bfdc713808386f2b54d)
and its [Angrylion reference](https://github.com/Themaister/angrylion-rdp-plus/tree/31bdb1f0a79dd726017a38432540c6b5db0fa117).
Their shared development lineage limits independence. No external
code is vendored or linked into the console. The comparison uses
one synthetic command per clean target and no ROM or CPU instructions.
Both renderers matched all predicted pixels and measured masks.

Use a disposable working directory and a Vulkan implementation.
The recorded run used Mesa 26.2.4 llvmpipe, LLVM 22, GCC, CMake 4.2
and Ninja. Set COVERAGE to the folder with the two pinned files
FB.rgba and CoverageTest.png. The driver writes only temporary frames.

```sh
adapter=$PWD/tools/renderer_diff
work=$(mktemp -d)
git clone https://github.com/Themaister/parallel-rdp "$work/pr"
git -C "$work/pr" checkout 1cecd042b2619bc505c12bfdc713808386f2b54d
git -C "$work/pr" submodule update --init --recursive
cmake -S "$work/pr" -B "$work/b" -GNinja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_PROJECT_INCLUDE="$adapter/adapter.cmake" \
  -DCMAKE_CXX_FLAGS_RELEASE="-O1 -DNDEBUG"
cmake --build "$work/b" -j4 --target n64-differential
python3 "$adapter/compare.py" "$work/b/n64-differential" "$COVERAGE"
```

The [VI comparison](../tools/renderer_diff/compare.py) uses three
320×237 frames, control 3 or 515, vertical scale 1024 or 512, and
both V_CURRENT parity values. These are progressive frames. NTSC
HStart=108, VStart=37, XScale=512 and a half-line origin of 34 map
source (x,y) at unit vertical scale to scanout (2x,y+1). No fit to
a PNG was performed. All 24 pairs agreed on the complete 640×240
RGB scanout. On the original CoverageTest input with control 3,
the sampled 75,840 pixels matched the native model. The same 469
PNG errors remain, beginning at (40,128). The synthetic edge and
ramp frames differ from direct source projection in 1,657 pixels
at unit scale, confined to columns 0–3 and 317–319. Keep border
blanking separate from interior filtering. The PNG capture process
remains unresolved.
