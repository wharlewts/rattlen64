# Window 56 · External failures and display controls

The pinned PeterLemon subset reproduced all 14 default and nine pipeline
failures. **CoverageTest's 469 mismatched pixels can all be reproduced by
a small vertical blend followed by reduced precision.** We derived the
transform after inspecting this single reference. The original verdict
is still FAIL. Resolving capture provenance or predicting a second,
independently generated screenshot is necessary before accepting it.

## Strict baseline

We ran all 190 PeterLemon and PeterLemon Extra images at
`b1ce5af22044ddf699c5580e1dfd0cb917508cdd`. The release rom_runner
SHA-256 was `bb79ea86285001285b9f808944e5677f73c4256fe452e9efcacbb5c1cc1cf86f`.
Default passed 176/190 and pipeline passed 181/190. All image and reference
digests, budgets and statuses matched the [historical inventory](https://github.com/wharlewts/rattlen64/blob/95d7e2f1a9ad9334ac9413ab8240af56e7904560/docs/validation/external.csv).
The other 59 images were run in a separate batch below.

These are post-IPL3 cold NTSC I_boot cases with 8 MiB, no input and
per-mode step bounds k in that inventory. No console work or new proof
axioms. Timing remains UNPINNED. Values below are failed comparisons
for timing, differing pixels for visuals and failed guest rows for RSP.

| Image | Default | Pipeline |
|---|---:|---:|
| CPUTIMINGNTSC / CP1TIMINGNTSC | 42 / 40 | 42 / 40 |
| InterruptVI | 21 | 14 |
| VIScrollingBGDMA 16 / 32 bpp | 76,800 / 76,772 | 76,800 / 76,766 |
| CoverageTest | 469 | 469 |
| RDRAMTest | 138 | 138 |
| RSPXBUSRDP | 816 | 816 |
| RSPCP2V073 | 4 | 4 |
| RSPCP2VACC / VSAC | 8 / 4 | 0 / 0 |
| RSPCP2VEXTN / VEXTQ / VEXTT | 4 each | 0 each |

## CoverageTest capture hypothesis

Both runs reached a terminal loop at 55 default and 5,402,825 pipeline
steps under a 20 million step cap. All raw bytes matched the pinned
FB.rgba. All filtered bytes matched an independent sorted-neighbor
calculation. The 320 × 237 PNG still differs in 631 RGB channels.
Every difference is one level, first appearing at row 128. This extends
the [previous vertical interpolation control](window25.md#coveragetest).

Let a be the native filtered channel at zero-based row y and b the same
channel one row below, repeating the bottom row at the edge. Use phase
`p = floor((y + 128) / 256)`, equivalent here to a single transition
from 0 to 1. Compute the normalized channel

```text
(256 a + p (b − a)) / (256 × 255)
```

Truncate to the next representable binary16 value at or below this value.
Multiply by 255 and round to nearest integer, half up. The diagnostic
uses integer arithmetic. The first mismatch at (40,128) changes black
to (1,1,0) given (187,166,0) below. At (240,132), blue 229 with 112
below becomes 228. Without truncation that channel stays 229.

| Diagnostic applied to each native frame | Differing pixels | Differing channels |
|---|---:|---:|
| None | 469 | 631 |
| Reduced precision alone | 469 | 631 |
| Blend alone | 21 | 21 |
| Blend and reduced precision | 0 | 0 |
| Blend toward row above with reduced precision | 939 | 1,262 |
| Uniform 1/256 downward blend with reduced precision | 1,256 | 2,138 |

Two separate post-execution controls left the stopping steps unchanged
in each timing mode. Flipping H_START bit 0, V_START bit 3, Y_SCALE bit
10 and field bit 0 together left all output bytes unchanged. Setting
CTRL bit 9 instead disabled the AA filter and restored the raw image,
changing 1,680 pixels. These mutations isolate the dump path after
guest execution. They do not test VI interrupt delivery.

Both timing modes supply identical image data, so this remains one
fitted example. It cannot identify the original renderer, establish
an N64 filter stage or justify changing the runner or scoreboard.

## Isolating RSP history

The separate 59-image baseline extension passed all
checks in both modes. The [replay instructions](../tools/window56/README.md)
describe the two isolated experiments and the startup comparison. Keep
the original image and reference hashes and the exact step limits k.
All are I_boot, cold NTSC, 8 MiB, no controller. The nemu64 runner
executes IPL3 and rom_runner starts post-IPL3. Timing is UNPINNED.
Systembench uses the inventory's completion check without a timing gate.

In a temporary baseline runner, setting only
`n64.rsp.pipeline_timing = true` immediately after construction
changed exactly five default results among 190 PeterLemon images.
VACC passed all eight rows, up from zero. VSAC and the three VEXT
images each reached 8/8 from 4/8. All 190 pipeline records were
unchanged. The RSP flag enables LQV snapshots and reserved operand
selection. The machine's issue and timer paths read a separate
`power_on.pipeline_timing` field. See the [warm controls](window30.md)
for the measured subset and VNULL exception.

Moving the same flag to N64 construction gave **240/249 in default
mode**, up from 235/249. Every result matched the history-only run
plus the 59-image baseline extension after excluding host elapsed time.
The startup pipeline suite printed 240/249, equal to its baseline total.
Temporary storage was lost before the detailed startup pipeline report
could be archived. The 190 pipeline history-only results and all baseline
records were retained. Individual startup pipeline results require a new
run before claiming that all 249 outcomes are unchanged.

## Fractional timing control

A different temporary runner accumulated 525 units per PClock, crossing
a half-line every 1,562,500 units for V_SYNC 525. This retains the
nominal field budget without dropping 100 clocks. It worsened every
exact pipeline comparison in both NTSC timing images. The sum of
absolute iteration errors increased from 13,534 to 13,675 for CPU
and from 23,747 to 23,884 for CP1. Individual CPU errors grew by
one to six iterations and CP1 errors by three to five. Keep both
images and all 82 exact checks unresolved.

## Runner SHA-256 values

| Build | SHA-256 |
|---|---|
| Baseline nemu64 | `d2e397bf29b2d6e5b07c152740b8be450cd4cc732089d17425b4a98a6010ae5b` |
| History-only rom | `c9851d4528027300e0cc8d699423e6893afe01968a701673b25e9fc4b0b47654` |
| Startup rom | `43b6bd488d628e46cee172d01d2e779fa36bcbe6af1d2f2e4f4f125890b486d2` |
| Startup nemu64 | `852caa09e0e9740471b82b2dd97dd1131a30c25a8ce518f7692b469f152a5a1b` |
| Geometry control | `c5b559838973ed7db2f19b036a9ef12c4ddf75c4eabf4c8dbf6b340d5b7abdb7` |
| AA bypass | `15c2aa552711cce79da2905d8bd1ce7708d66b4810eaba9bc10b22e0d09ed5a0` |
| Fractional VI rom | `c4eb378c9bce3317103a5a11adcf6ef80c22863bc55422790fa1de48e3bbb4fb` |

## Review ledger

All 15 fresh Hermes jobs returned on their first attempt. Six workers
ran at peak. All 15 receipts were checked against the requests and
adjudicated with source inspection and executable controls. Zero
unexpected or unresolved reviews. Some worker predictions were wrong.

| Review | Verified behavior or correction |
|---|---|
| 56a | First CURRENT 512 from zero occurs at 1,526,272 / 1,523,712 / 1,520,640 clocks for V_SYNC 524 / 525 / 526 respectively. |
| 56b | With V_SYNC 525, changing H_SYNC from 3093 to 3010 changes readback alone in the threshold test. |
| 56c | Corrected RCP phase. A pipeline LW issued at clock 1 waits one clock. Issue at 2 does not. Both sample at 23 while issue at 0 samples the earlier line at 21. |
| 57a | With serrate, V_SYNC 524 toggles field each wrap. Odd 525 resets it to zero even from field one. |
| 57b | V_INTR 1 masks to zero. From half-line 523 of 525 the IRQ occurs after 5,952 clocks. The one-clock-short control stays clear. |
| 57c | The RGBA dump ignores display start and scale once source geometry and origin are fixed. Keep [field controls](video-diagnostics.md) separate. |
| 58a | Full coverage bypasses correction. Center 16 with one eligible diagonal tap of 2 stays 16. Two such taps with alpha 128 at the center yield 11. |
| 58b | With all ones as the second operand, NOR yields zero, matching absent memory. A nonzero write reads back only at the last installed word. See the [original probe](window25.md#rdram). |
| 58c | VNULL preserves a nonzero destination and accumulator. Function 3E clears the destination and writes the low sum. The [V073 conflict](window30.md) remains. |
| 59a | A scalar gap retains the first LQV snapshot. VNOP removes it. Default execution skips load history. |
| 59b | With VD equal to VT and CFC2 following, 3E uses fresh data. Function 1E retains the earlier operand. |
| 59c | Three LQVs to the same register loading 2, 3 and 4 select pre-load 1 on the early path. |
| 60a | Corrected drift. 525 × 2,976 omits 100 clocks per nominal field. At 30 × 1,562,500 clocks the model has advanced one additional half-line with 24 clocks left. |
| 60b | CURRENT is at offset 0x10. Offset 0x18 reads V_SYNC. Writing CURRENT clears IRQ and preserves half-line. |
| 60c | With 32-bit AA filtering selected, the two horizontal taps are at x ± 2. The synthetic center changes while the above and below values stay fixed. See [XBUS controls](window32.md#vi-field-boundaries-and-xbus). |

## Reproduction

The native smoke checks use I_synthetic, NTSC 8 MiB where applicable,
empty ROM (SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`),
no controller and zero guest CPU steps. Each case uses at most one
direct CPU load, four RSP issues or 46,875,000 VI clocks. All eight
printed groups should be true. These are software execution checks.
The Python tests independently enumerate every binary16 encoding from
zero to one to check all 65,281 possible blend numerators.

```sh
(cd tools/window56 && cargo-rattle run)
python3 -m unittest discover -s tools/window56
python3 tools/window56/capture_model.py "$COVERAGE" "$RUNNER"
```

COVERAGE is the local CoverageTest directory. RUNNER is a built
rom_runner. The [input verifier](../tools/external_suites/coverage_control.py)
pins all four files. For the strict baseline, use the [local manifest](../tools/external_suites/README.md)
and fresh output paths. Each invocation exits 1 because failures remain.

```sh
git show 7dc6906:docs/validation/external.csv | grep -E '^(id,|peterlemon(_extra)?/)' > subset.csv
for mode in '' --pipeline; do
    python3 tools/external_suites/run_external_suites.py --manifest "$MANIFEST" \
      --suite peterlemon,peterlemon_extra --rom-runner "$RUNNER" --workers 3 \
      --timeout 450 --require-inventory subset.csv --json-out "base$mode.json" $mode
done
```

## N64 startup controls

The startup change enables RSP operand history at N64 construction in
both CPU timing modes. The standalone RSP fixture can still switch it
off. No clock setting is changed. The startup line in the native smoke
test should show four true groups, covering both 4 and 8 MiB in each
mode. Before the change the two default groups failed.

These separate I_synthetic controls use the same empty image, NTSC and
no inputs, with k = 6 uncached CPU NOPs. After each step we check CPU
clocks, SP PC and accumulator lane zero. The default RSP issues six
instructions. The pipeline RSP issues four, on clocks 2, 3, 5 and 6.
A single LQV changes v2 lane zero from 1 to 4. Reserved functions 1C
and 3E read 1, VADD reads 4 and VNULL preserves 0x55. The startup
contract covers enabling the history flag. Instructions and schedules
are bounded execution tests, with timing still UNPINNED.
