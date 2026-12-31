# COP1 timing with a VI register load

The pinned Peter Lemon CP1TIMINGNTSC homebrew still matches 0 of 40 counts in either mode. The ABSD target is 56,095 iterations, against 60,948 in default mode and 56,434 in pipeline mode. The fixture combines a COP1 instruction with a VI_CURRENT read, SYNC, a branch testing the VI result, and a counter increment. It uses in-place arithmetic for DIV, MUL and SQRT. The relevant original operand words at file offsets `0x8ae0` through `0x8af7` encode +0 and +1 in both precisions. The long DIV and SQRT latencies for ordinary operands therefore cannot explain this fixture directly. [Fixture and previous results](../../tools/external_suites/timing_roms_analysis.md)

The existing Wave 4 COP1 calibration measured isolated arithmetic, including zero-dividend DIV and power-of-two MUL, and captured ten matching model predictions across six hardware observations per record. The new contrast measures the extra cost of a VI_CURRENT read in a hot CPU loop with and without COP1 work. Both arms retain SYNC and replace only one NOP with a load. VI scanout is disabled to isolate register access from display DMA. These loops branch on a fixed iteration count, so they do not measure the fixture's VI-dependent branch or field window. [Prior console data](../../docs/validation/wave4-silicon-observations.csv)

## Replay and capture

Use the normal and silent images from a discovery build. The script requires the existing local libdragon reference and license and checks the linked kernel in both packaged images. It performs no device I/O.

```sh
python3 -B tests/hw_probes/cop1_vi.py build "$LIBDRAGON_ROM" "$LIBDRAGON_LICENSE" "$BUNDLE"
python3 -B tests/hw_probes/cop1_vi.py replay "$WARM_RUNNER" "$BUNDLE" --warm
python3 -B tests/hw_probes/cop1_vi.py audit "$BUNDLE" "$N1" "$N2" "$N3" "$S1" "$S2" "$S3"
```

For a normal cold model runner, omit `--warm`. The experimental warm runner primes the same packaged image before emulated warm entry. For the separate fixture-shaped extension, pass `--extended` before each subcommand. Its images add single-precision zero cases for MUL, DIV and SQRT, with the output fed back as the next operand, like the fixture. Its profile is `next_cop1_vi_extended`. The generic pair is `next_cop1_vi`. Supply three independently nonce-bound warm captures of each observer profile to the audit. Each count is the difference between two CP0 Count reads spanning exactly 64 iterations. Report the raw control and VI counts and their difference. If the difference changes by instruction, compare the same instruction across modes and retain any variation across warm captures.

## Model results

Normal and silent profiles match within each mode. Default mode returns 386 Count ticks in both arms of every generic case. Pipeline mode distinguishes instructions and shows a 672–704 tick penalty when adding only the VI read in the generic pair. The fixture-shaped zero cases in the extension take 225 ticks with the NOP control and 912–913 with the VI read.

| Operation | Pipeline control | Pipeline VI read | Difference |
| --- | ---: | ---: | ---: |
| NOP | 193 | 865 | 672 |
| ABS.S | 193 | 865 | 672 |
| ADD.S | 257 | 961 | 704 |
| MUL.S, ordinary operand | 321 | 1,009 | 688 |
| MUL.S, power-of-two multiplier | 225 | 913 | 688 |
| DIV.S, ordinary operands | 1,089 | 1,777 | 688 |
| SQRT.S, ordinary operand | 1,089 | 1,777 | 688 |
| CVT.W.S | 321 | 1,009 | 688 |
| MUL.S, +0 × +1, in place | 225 | 913 | 688 |
| DIV.S, +0 ÷ +1, in place | 225 | 912 | 687 |
| SQRT.S, +0, in place | 225 | 913 | 688 |

The table combines generic inputs from the generic profile and zero cases from the extension. Kernel layout and run order are pinned separately for each profile. Treat these as model measurements, with hardware timing assessed by the warm-capture audit.

## Physical console results

The initial six warm captures of the generic profile all completed, with three normal and three silent observer images. The 48 control reads agreed exactly with the warm pipeline model. Across the 48 VI-load measurements, 35 agreed exactly and the other 13 differed by at most two Count ticks. Each of the model's 16 control and VI-load predictions falls within the corresponding observed console range.

| Operation | Console control | Console VI read |
| --- | ---: | ---: |
| NOP | 193 | 865–867 |
| ABS.S | 193 | 865 |
| ADD.S | 257 | 961 |
| MUL.S, ordinary operands | 321 | 1,008–1,009 |
| MUL.S, power-of-two multiplier | 225 | 913–915 |
| DIV.S, ordinary operands | 1,089 | 1,777 |
| SQRT.S, ordinary operand | 1,089 | 1,776–1,778 |
| CVT.W.S | 321 | 1,009–1,011 |

These measurements support the current pipeline behavior for this short, scanout-off workload. They leave the active-display timing, field boundary, and VI-dependent branching in CP1TIMINGNTSC unresolved. A constant adjustment to COP1 arithmetic latency would break matching controls. [Capture receipt and fresh fixture results](../../docs/validation/cop1-vi-console.json)

The extended pair also completed three normal and three silent warm captures. All 66 control measurements agree exactly with the warm pipeline model, including all 18 zero-operand controls. Of 66 VI-load counts, 42 agree exactly with the corresponding observer variant in the model. Every difference is at most two Count ticks. There is no observer difference in any control. The normal and silent VI ranges overlap for every instruction, though some individual counts vary.

| Fixture-shaped operation | Console control in both variants | Console VI read | Warm pipeline VI read |
| --- | ---: | ---: | ---: |
| MUL.S, +0 × +1, in place | 225 | 913–914 | 913 |
| DIV.S, +0 ÷ +1, in place | 225 | 913 | 912 |
| SQRT.S, +0, in place | 225 | 912–913 | 913 |

The one-tick in-place DIV discrepancy over 64 iterations is much smaller than the CP1TIMINGNTSC fixture discrepancy. The full fixture stays open, and these captures give no basis for changing the isolated arithmetic timing. [Extended capture receipt](../../docs/validation/cop1-vi-console.json)
