# Window 25 offline differential controls

The [case table](validation/window25.csv) keeps the original verdicts.
No production change, hardware capture, proof or new axiom. Forward the
[original inventory](validation/external.csv) and [system tests](validation/systemtest.csv)
to Window 26 unchanged. Window 17 recorded 237/249 pipeline and 235/249
default. The experiments here rerun selected controls only.

## Replay

The new [driver](../tools/window25/src/main.rt) uses console source
`f43a54b`, cold NTSC 4 MiB pipeline, no input, `I_synthetic`, empty ROM
(SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`).
Each independent case executes one RDP command, at most seven CPU steps,
or one SP DMA of at most 16 bytes. Timing is **UNPINNED**. Build once
with `(cd tools/window25 && cargo-rattle build --release)`. The tested
binary SHA-256 was `917b46ea1e0099162c8fa552839398df9a8cb9dc050ee6d921930dc41027d70e`.
Each command checks all 64 records and prints the selected track.

Original guests use [Window 17](window17.md) `a750fa6`, cold NTSC
`I_boot`, 8 MiB, no controller, pipeline. See linked tables for exact
hashes. Triangle cases begin in IPL3 with 200 million steps each.
Coverage, timing and memory start post-IPL3 with bounds 20, 180 and
900 million respectively. For VI set COVERAGE to the upstream CoverageTest
directory and RUNNER to the [Window 16](window16.md#scope) rom_runner.
The scripts read locally supplied inputs and do not distribute them.

## Draw 119

The following mask counts describe the historical Window 25 model.
[Window 31](window31.md) records the warm hardware correction and
the updated checker for the current model.

Run `python3 tools/window25/check.py rdp`. From the printed coefficients,
the reduced command has YH, YM, YL of 1, 42, 21 in quarter-lines.
Decoded signed 16.16 XH, XM, XL are 919850, −124888, 725860. All
three per-quarter increments are zero. The clip spans [0,32) on both
axes. Even subrows sample X offsets 0 and 2, odd ones 1 and 3. For
pixel (0,6) the first candidate is (0,24). X lies inside the upper
span but Y already reached the exclusive bottom. Direct enumeration
predicts masks FC, FF, FF, FF, FF, 03, 00, 00 for column zero, two bits
per quarter-line from the low end. The model writes full ZAP coverage
for any nonzero mask. It produced 48 blue words 0000FFE0 and 16 zeros.
Only packed words are observed. The masks are reconstructed and the
guest supplies no subpixel oracle.

Swapping YM and YL alone still covers 48 pixels. At 21 the new left
edge XL lies beyond the right scissor. Extending only YL to 43 instead
covers all 64, as the lower edge switch now lies past the clip. Zero
scissor height suppresses all writes. Keep the explicit pipeline_smoke
empty-scissor test and both [12/12 sample controls](rdp17.md) (209 and
1,109 draws). The guest may walk to YM even past YL. The 16 mask
differences are separate from all 128 nonzero word disagreements across
the 11 original color cases. No evidence here settles malformed edges
on silicon or warrants changing channel packing.

## CoverageTest

Run `python3 tools/external_suites/coverage_rows.py "$COVERAGE" "$RUNNER"`.
The supplied make.sh converts FB.png to RGBA and builds the image.
The guest DMAs that frame. The script gives no procedure for producing
CoverageTest.png. After 5,402,825 pipeline steps, raw bytes equal FB.rgba
and native filtering equals the independent sorted-tap calculation.
At (40,128), first of 29 errors on that row and 469 total, raw and
filtered RGBA are 000000FF, reference RGB 010100. Below is BBA600.
None of the 32 nearest-rounded linear interpolation phases between
these two samples gives the reference. The smallest positive step already
gives 060500. Other filtering or capture stages remain possible.

A diagnostic host sampler separates even and odd output rows, starts
at phase zero and clamps at the bottom. Scale 1024 reproduces both
parities exactly. Changing to 512 changes 12,174 / 12,762 RGB pixels
on the original, 37,760 / 37,440 on full-coverage ramps and sharp edges,
37,752 / 37,489 on partial coverage. These are synthetic output fields.
There is no independently sourced host capture or measured interlaced
phase. Keep all 13 prior [field checks](window17.md) separate and retain
the original PNG verdict.

## CPU and CP1

Run `python3 tools/window25/check.py cpu`. Each of ADD, ABS.S and
CVT.S.D has nine pairs crossing one to three leading NOPs with zero
to two NOPs before LW VI_CURRENT or OR t6,t5,zero. All instructions
fit the first cache line. Trace words give arithmetic step exit,
follower entry, follower exit and next PC. Following the 46-clock fill,
arithmetic issue costs zero, zero and one extra clock respectively.
The follower has no fetch or issue stall. Service start and sample
are inferred from the current [VI path](../crates/n64/src/mem.rt)
and the [prior instrumented trace](vi17.md). Service starts at issue
unless clock modulo three equals one, then starts one later. Sampling
is 21 clocks later and exit one further clock. OR always takes one.

For lead 3 and gap 2, ABS.S reaches LW at 52, CVT.S.D at 53.
Both start service at 53 and retire at 75. Copies retire at 53 and
54. This isolates the lost clock in the model. Keep all 82 exact
checks open. DIV and DIVU stayed outside the experiment. The prior
fixed delays worsened aggregate accuracy and no replacement is proposed.

## RDRAM

Run `python3 tools/window25/check.py dma`. Output words are primed
cache, stale cache, raw bus, cache after invalidation, first outside
word and word zero. In the 4 MiB model, 003FFFFC initially contains
13579BDF. A DMEM source at offset zero writes 55555555 to the last
word for both 8 and 16 bytes starting at 003FFFF8. The latter crosses
the boundary. Switching only the bank to IMEM writes 77777777. Two
eight-byte rows from 003FFFF0 hit the last word with zero skip and
leave the sentinel intact with eight-byte skip. Starting at 00400000
also leaves it intact. The stale cache retains its sentinel until
invalidation. Word zero stays 76543210 and the outside read is zero
in all six cases. These controls exercise the software bus directly.

In the original 8 MiB guest, NOR with all ones at file offset 1354
always writes zero. At physical 00800000 a zero read can therefore
falsely accept an absent word. The fresh replay stopped at step 833564842.
The first mismatch at (149,24) was white instead of black. Keep the
original 138 pixel errors and
the [temporary XOR control](../tools/external_suites/rdram_control.py)
with zero errors distinct. Live scratch ownership and bounded recovery
are unverified. No live transfer is proposed.
