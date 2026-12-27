# Pipeline validation

**The unmodified quick suite passed 6,395 of 6,395 checks.** The
[original three images](emulator-validation.md#optional-suites-and-remaining-failures)
still have two failures, down from 1,485. All 150 new failure occurrences
from the earlier timing experiment disappeared. The two remaining
failures are software-interrupt checks in the standalone COP0 image.

Use `--pipeline` explicitly. Omitting it selects the original timing model.
The [matrix instructions](../tools/external_suites/README.md#pinned-cpu-and-rdp-matrix)
cover offline builds, strict run checks and comparison of archived logs.

## Scope

The runner builds use console revision `ee01991` and host tools through
`43a32bf`. The ROM domain is `I_boot`, cold NTSC, 8 MiB RDRAM, no
controller input and no warm resets. The two runners have distinct
initial states. `nemu64_runner` starts at `0xA4000040` and executes
IPL3 for systemtest, systembench, paired probes and litmus images.
`rom_runner` constructs a post-IPL3 state at the header entry point
for PeterLemon and n64-tests images. Both skip physical authentication.
Each limit below counts CPU
steps, including guest loops. Every timing estimate remains **UNPINNED**.
There were no physical console runs, game scenarios or new proof axioms.

| Executable | SHA-256 |
| --- | --- |
| nemu64_runner | `6c6737ab3d6c368b56da83ac00275b0f121b9f98e284369941d1cbd8b7b0964c` |
| rom_runner | `4f04a6363183baff0e7181d57b161ded22e31ce0f3ce8764bf2528e6912515f4` |

The [matrix](validation/systemtest.csv), [additional images](validation/additional.csv),
[paired probes](validation/paired.csv) and [external inventory](validation/external.csv)
give ROM SHA-256 values and bounds. Results overlap across images.
The matrix checks image digests, category totals, failure-line counts,
limits and normal termination. The complete matrix exits nonzero when
any diagnostic or historical image fails.

## The original regression

| Image | Earlier failures | Earlier experimental failures | Pipeline failures | Checks |
| --- | ---: | ---: | ---: | ---: |
| Cycle | 9 | 9 | 0 | 9 |
| Timing with seven Compare cases excluded | 1,471 | 1,229 | 0 | 1,623 |
| Standalone COP0 hazards | 5 | 5 | 2 | 5 |
| Total | 1,485 | 1,243 | 2 | 1,637 |

The default mode reproduced the baseline step counts and failure
occurrences on all three images. The [comparison tool](../tools/external_suites/compare_matrix.py)
groups each image by displayed test name and printed arguments, retaining
repetitions. Against that baseline the pipeline removed 1,483 failures
and introduced zero. The earlier experiment removed 392 and introduced
150, including multiply-to-MFLO dependencies. Identical log labels can
describe multiple cases.

The new path accounts for register interlocks, execution latencies,
instruction and data cache fills, COP0 write visibility, delayed interrupts
and clocks during stalls. It also schedules PI and SI completion, tracks
RSP and DP clocks, and models COP2 memory transfers through a shared
64-bit latch. LWC2 samples the aligned doubleword after checking word
alignment. SWC2 uses the low word at both offsets. These latter lane
rules are experimental. Disabled CU2 still takes precedence over an
address fault. Unsupported COP2 register forms still trap.

The full Timing image passes **1,630/1,630**, including all seven omitted
Compare cases. The unmodified combined suite passes 4,746 Base, 1,630
Timing, nine Cycle and five COP0 checks. Enabling the five quirk cases
adds five passes, including a COP2 transfer probe that previously ended
in an exception storm. The upstream 4,742-case base, combined 4,746-case
base and compact 4,746-case image each completed cleanly. All three
focused timer variants passed their seven checks.

A separate [timer boundary sweep](timer-boundary.md) passed 5,991
of 5,997 points. All six misses were at offsets 2 and 3, below the
minimum original offset. Extending the budget to eight billion steps
confirmed six guest failures after Count wrapped.

### Why two standalone checks remain

The standalone IPL3 writes zero to Compare at PC `0xA4000074`,
acknowledging IP7. In CountHazards the first Count write sets it to zero
at PC `0x800C2674`. The model sees equality with Compare and sets IP7
at step 33,736,478 (zero-based), before the later wraparound cases.
Restoring Count at PC `0x800C2698` leaves IP7 set. The subsequent software
interrupt tests expect the entire Cause register to equal `0x0100`.
Both observe `0x8100`. The difference is exactly IP7. The [VR4300
manual, section 6.3.4](https://hack64.net/docs/VR43XX.pdf) describes
clearing the pending timer by writing Compare. Restoring Count does
not perform that acknowledgement.

| Control | Result |
| --- | --- |
| Original standalone image | 3/5 |
| Write the unchanged Compare value after restoring Count | 5/5 |
| Move CountHazards after the software-interrupt cases | 5/5 |
| Unmodified Base plus COP0 | 4,751/4,751 |

A separate instrumented build (SHA-256
`d51215f8d3276fd352d49686d7f3cc1d666150dc88f328abce01d34adff5067d`)
logged Count, Compare and Cause transitions around each CPU step.
Removing the trace lines yielded byte-identical logs for the original,
Compare-restoring and reordered images. Their limits and hashes are in
the two image tables above.

These results isolate a test-order dependency under this model. No
interrupt bits are masked in scoring. The historical image remains
unchanged and fails visibly. The Compare write control is an example of
test teardown that preserves both original Cause assertions.

## Independent checks

The external inventory passes **237/249** with `--pipeline` and **235/249** by default.
[Window 16](window16.md) describes the experimental LQV timing model
behind the additional VACC and VSAC passes. The
three shared improvements over 232/249 are RCPVersion and both directions
of SP DMA alignment. All 52 n64-tests boot variants require a decoded
success message, no failure text, a terminal self-loop and the full
64-bit value −1 in r30. Non-background checks on visual demos establish
only rendering activity at the capture bound.

The full systembench image completed 34 measurements within 10% in
pipeline mode. The four controller poll measurements helped calibrate
the one-time Joybus startup estimate of 3,000 RCP clocks. This limits
their value as independent timing evidence. All six images passed the
functional check. Five passed strict timing. The RSP slice reported
completion through HALT and BREAK flags but has no hardware timing
reference, so strict mode reports it as unresolved.

The paired ROMs matched 193/193 final records across normal and
silent logging in each mode. The C01–C10 litmus ROM
(`6b385f6ed88874f7d35b00dd7eadf94456a754ac3555a61c7e4b83b8306603d7`,
50 million steps) passed 10/10 in both modes. Probe matches establish
repeatability of the emulator.

### Twelve open external images in pipeline mode

- CPU and CP1 NTSC still miss [all 82 exact timing comparisons](../tools/external_suites/timing_roms_analysis.md).
- By default, six [reserved RSP probes](../tools/diff_fuzz/rsp-reserved.md) disagree
  on 28 of 48 accumulator rows. Pipeline mode leaves 16 failed rows
  in V073, VEXTN, VEXTQ and VEXTT. The single-op software replay agrees with the default
  emulator. These cases need independent silicon data.
- InterruptVI and the two scrolling DMA images disagree at the standard
  capture point. All 13 [field-specific checks](video-diagnostics.md)
  passed. InterruptVI matched the PNG at fields 480 and 481. The 32-bit
  scroll matched at field 241. The 16-bit scroll matched the guest data
  but uses a reference with colors outside the RGBA5551 expansion.
- CoverageTest copies all 303,360 source bytes correctly. The RGBA32
  coverage filter reduced the mismatch from 2,149 to 469 of 75,840
  pixels. All remaining mismatches have full coverage.
- RSPXBUSRDP now exercises color format, depth and overlapping rectangles.
  The remaining 816 of 76,800 differing pixels lie at horizontal edges.
  An [alternate display projection](video-diagnostics.md#display-projection-control)
  matches every pixel in this image but worsens three others.
- RDRAMTest reached its final loop in 833,564,842 steps. Nine displayed
  characters differ (138 pixels). The probe uses NOR with an all-ones
  operand, producing zero. Writes beyond installed RAM are ignored and
  reads return zero, so the loop continues through `0xA3EFFF00`. The
  reference displays `0xA0800000`. A [separate XOR control](../tools/external_suites/rdram_control.py)
  complements the word and reaches the final loop in 56,925,218 steps.
  Both modes match all 76,800 reference pixels with that control
  (SHA-256 `443c6d41fa4304c13e5d303e3949964895b19123fc230b16c014521d38bdc81d`,
  same 900 million step bound). The original score stays unchanged.

### Experimental triangles

The separate experimental image adds 12 triangle cases to the quick
suite. Eleven fail. The isolated image also passes only one of twelve.
The guest stores ARGB words in an RGBA interface. Changing only the
color field layout in the isolated diagnostic brings it to 11/12.
The remaining randomized input has top Y 0.25, middle Y 10.5 and bottom
Y 5.25. The guest reference runs the upper edge past the bottom.
The emulator stops at the bottom. This disagreement remains open.

The [four additional controls](validation/systemtest.csv) use the same
isolated RGBA build. Each runs from a fresh boot with a 200 million step
limit. They preserve the first eleven tests. The following results
describe the randomized test, which stops on the first mismatch.

| Control | Change from the isolated RGBA image | Result |
| --- | --- | --- |
| triangles-clipped | Stop the CPU reference at bottom Y | 11/12. Next mismatch has middle Y −0.75 before top Y 2.25. |
| triangles-ordered | Sort the three generated Y values before issuing each command | 11/12. A fractional left edge changes the first covered column. |
| triangles-samples | Order Y and compare each pixel to a separate eight-sample calculation | 12/12 including 100 randomized commands |
| triangles-samples1000 | Extend the same seeded sequence | 12/12 including 1,000 randomized commands |

In the ordered run the left edge is at X ≈ 1.932. The original CPU
reference rounds it down to quarter-pixel index 7 and includes column
1. The last sample position in that column is 1.75. The direct check
tests alternating sample positions in each of the four subrows and
first covers column 2. All slopes are zero in these randomized commands.
The 1,000-command sequence includes the 100-command prefix. These
controls test a sampling assumption. They leave the original score and
the behavior of out-of-order edges on silicon unresolved.

The renderer implements a limited one-cycle unshaded path with constant
blend color and forced full coverage. See the [edge coefficient format](https://hcs64.com/files/RDP_COMMANDS.pdf#page=13)
and [MiSTer rasterizer](https://github.com/MiSTer-devel/N64_MiSTer/blob/main/rtl/RDP_raster.vhd).
The synthetic span check evaluated 1,024 commands against eight sample
positions per pixel on 8×8 targets, with no differences across 65,536
pixels. This uses `I_synthetic`, no ROM, no controllers, 4 MiB and zero
CPU steps. Textured and shaded triangles, full blending and hidden
coverage storage remain outside this implementation.

## Proof and differential evidence

The fresh-cache audit reported 763 proved functions across 12 crates,
zero hygiene violations and 12 of 12 rejected mutations. The additional
[console proof replay](../tools/verify_cleanroom/README.md#replay-the-console-proof-modules)
checked the same 8,583 modules with each AnTT kernel. The replay's
crate tree SHA-256 was
`146a385d3a816b92c9165c155f84c79e640d8707b74e32ff545af2adc2c1b9fe`.
The checker allowed the existing logic axioms `Prim.Axiom.ac` and
`Prim.Axiom.lem` and the `char`, `nat` and `string` native extensions.
These results cover stated program contracts. They do not establish
that the hardware follows the model.

All 13 smoke tools passed. The [differential runs](../tools/diff_fuzz/README.md)
used `I_synthetic`, no ROM or controller input and one operation per
vector. Each of [16 seed masks](validation/differential.csv) ran 192,596
RSP, 249,433 COP1 and 133,500 integer CPU comparisons. All **9,208,464**
comparisons agreed with the software oracles. Fixed edge cases repeat
between seeds. The emulator still lacks an independent silicon
reference for the disputed cases.

The 58 host checks in `make runner-tests` also passed. A second
execution of all 16 matrix images reproduced the guest logs byte for
byte, including the known failures. The [inventory](validation/external.csv)
matched the observed image hashes, PNG hashes, step budgets and
verdicts for both timing modes.
