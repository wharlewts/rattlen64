# Window 17 triangle and coverage controls

All runs used cold NTSC `I_boot`, 8 MiB RDRAM and no controller input.
Timing remains **UNPINNED**. No hardware run, new proof axiom or change
to the suite verdicts is involved.

## First mismatching triangle pixels

The [matrix](validation/systemtest.csv) pins the ROM hashes and limits.
The pipeline runs start in IPL3 at `0xA4000040`. The isolated
`triangles`, `triangles-rgba`, `triangles-samples` and
`triangles-samples1000` images each have a 200 million step limit.
The combined `all-rdp` image has a two billion step limit.

A diagnostic runner built from `a750fa6`, SHA-256
`46bc9652f254f15670ced418a4223602ad900d89ce1a7872c0ce54fb1c7d9344`,
recorded the blend word and an 8×8 mask per accepted unshaded draw.
In [zap_span](../crates/n64/src/rdp_ops.rt) the first covered X
sample of the span is the parity-adjusted start. Subsequent pixels
start at `4*x + (subrow & 1)`. We retained the first sample per
pixel before writing it. The guest prints actual and expected words
at its first failing frame in each case. We compared those grids in
row-major order and matched the actual nonzero mask to the trace.
The guest supplies no independent subpixel mask.

After removing the added observations, all five guest logs matched
their original logs byte for byte. The combined and isolated images
produced the same eleven first differences.

The table uses zero-based pixel coordinates and **absolute quarter-pixel**
sample indices. Draw numbers start at one. A case can submit several
draws before the first difference.

| Case | Draw | First pixel | First sample | Color group | Differing pixels |
| --- | ---: | --- | --- | --- | ---: |
| Degenerate rectangle | 1 | 1,1 | 4,4 | A | 12 |
| Right major with flat top | 2 | 1,1 | 4,4 | B | 10 |
| Scissor left | 4 | 1,1 | 4,4 | B | 10 |
| Scissor top | 5 | 1,0 | 4,0 | B | 10 |
| Scissor right | 8 | 1,1 | 4,4 | B | 4 |
| Scissor right subpixel | 14 | 1,1 | 4,4 | B | 4 |
| Scissor bottom | 17 | 1,1 | 4,4 | B | 4 |
| Scissor bottom subpixel | 23 | 1,1 | 4,4 | B | 4 |
| Negative Y | 24 | 1,0 | 4,0 | A | 16 |
| Negative X | 25 | 0,2 | 0,8 | C | 14 |
| Randomized | 31 | 3,0 | 14,0 | C | 40 |

| Group | Blend word | Actual | Expected |
| --- | --- | --- | --- |
| A | `FFFF0000` | `FFFF00E0` | `E0FF0000` |
| B | `00FF0000` | `00FF00E0` | `E0FF0000` |
| C | `000000FF` | `000000E0` | `E00000FF` |

All 128 differing words in these eleven frames were nonzero in both
grids. No pixel changed between covered and empty. The only passing
case, right major, produced an empty mask on draw 3. This explains
why the [color layout control](pipeline-validation.md#experimental-triangles)
helps without settling the rasterizer. The RGBA variant instead first
fails on draw 119 at pixel (0,6), with no covered sample where the
guest expects `0000FFE0`. The mask differs at 16 pixels. Both independent
sampling controls passed all 12 cases, with 209 and 1,109 total draws
respectively. The original eleven failures remain open.

## Independent VI coverage calculation

[coverage_patterns.py](../tools/external_suites/coverage_patterns.py)
uses the four [pinned inputs](../tools/external_suites/coverage_control.py).
It replaces only the DMA source in disposable image copies for the two
generated cases. These copies are for the emulator's post-IPL3 path only.
Both have horizontal and vertical ramps and perpendicular high-contrast
edges on a 320×237 frame. The second varies the three coverage bits
while retaining identical RGB values.

The reference sorts the full-coverage taps together with two copies
of the center channel and weights the second extrema. It independently
implements the same sampling assumption as the native filter. A negative
control shifts the reference by a uniform 1/32 toward the row below
with nearest-integer rounding. The last row is unchanged.

| Frame | Pixels changed by filtering | Shifted pixels vs native | Image SHA-256 |
| --- | ---: | ---: | --- |
| Original | 1,680 | 4,347 | `1b60cbc74306218312b198c1902069be789ce9f01c2f744e646f1b50ee0207a3` |
| Full coverage | 0 | 2,560 | `4068983967b792e60e58612de6a132acfd62956ea3ff6d21be952e3ee3ef75b7` |
| Partial coverage | 7,490 | 4,923 | `e6c07413bf23b548242b14e040142827ac1919a948c1c4c1f4e711b3434997cf` |

The [Window 16 rom_runner](window16.md#scope) ran all three images with
a 20 million step bound. Every capture reached the terminal loop after
55 default or 5,402,825 pipeline steps. All six raw captures matched
the input and all six filtered captures matched the sorted reference
byte for byte. The original PNG still disagrees at **469 pixels**.
This narrows the investigation to shared modeling assumptions and
reference generation. It does not justify a row-dependent correction.

```sh
python3 tools/external_suites/coverage_patterns.py \
  --folder /path/to/PeterLemon-N64/RCP/VI/CoverageTest \
  --runner tools/rom_runner/target/release/rom_runner
```
