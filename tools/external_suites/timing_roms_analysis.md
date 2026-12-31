# PeterLemon NTSC instruction timing

Both ROMs still fail every exact comparison. The experimental VI read model reduces the mean absolute count error from 7,036 to 323 iterations for CPU and from 11,068 to 595 for CP1 relative to the previous pipeline model. All **82 comparisons remain unresolved**.

## Scope and reproducibility

Both images ran in `rom_runner` from the 8 MiB NTSC post-IPL3 state at the ROM entry point `0x80001000` (`I_boot`, no controller inputs). Neither test measured a physical console. All timing and phase assumptions remain UNPINNED. No proof axioms were added.

| Image under PeterLemon-N64/CPUTest | SHA-256 | Exact checks |
| --- | --- | ---: |
| CPU/TIMINGNTSC/CPUTIMINGNTSC.N64 | `3ca89bda16376f8796825b4f29d8f91b35bc4cff0cc10519dc7d040596269e35` | 42 |
| CP1/TIMINGNTSC/CP1TIMINGNTSC.N64 | `c558d6f0a1684681a6e3494441d31c3b1215ace23ec46e6c1d9e88d04b1dc354` | 40 |

Each run stopped at the runner's `vi_loop` condition. The [per-instruction table](timing_roms_counts.csv) gives the ROM target, actual iteration counts and average CPU clocks per measured iteration. The two earlier runs used the same runner built from `d36b1d6`. The VI experiment used `d096aef` with the VI changes in this revision. Each column uses a different execution of the same unmodified input image.

| Mode | Step limit | CPU steps | CP1 steps | CPU mean absolute error | CP1 mean absolute error |
| --- | ---: | ---: | ---: | ---: | ---: |
| Default | 90,000,000 | 15,598,415 | 19,973,133 | 9,040.57 | 8,181.82 |
| Pipeline before VI changes | 90,000,000 | 22,831,035 | 22,789,510 | 7,035.64 | 11,067.77 |
| Pipeline with VI changes | 180,000,000 | 13,272,062 | 12,984,543 | 323.26 | 594.77 |

Runner SHA-256 values were `8736f43626cac289a4817eb76143ca9ede2758733df44677bd755f8a57d41b10` for the two earlier runs and `24ac1c35f899476ea0b0f80415703d6451a449ae8731ecc079d9ea35f99cfc7d` for the VI experiment. Run `tools/external_suites/run_external_suites.py --suite peterlemon --filter TIMINGNTSC` with the appropriate manifest and runner. Add `--pipeline` for experimental timing.

To recover counts, match each displayed hexadecimal digit against the ROM's black 8×8 font using all 256 bytes per RGBA tile. The 640×480 framebuffer starts at physical `0x00100000`. Use the count coordinates in each assembly source's `PrintValue` calls. Compare with the corresponding `*COUNT` constants. A separate host trace counted reads at each `WAITEND` load PC and calculated elapsed CPU clocks between the first and last reads divided by the number of intervals. Every count agreed with the decoded image. The traced and unmodified runners produced byte-identical framebuffers for each mode and image.

## What the loops measure

Both ROMs configure VI with `V_SYNC = 525` and `H_SYNC = 3093`. They poll `VI_CURRENT` until zero, then repeat a tested instruction, a VI register load, SYNC, a branch and a delay-slot counter increment until the read returns 512. Each guest check compares the counter for equality. The ranges below group separate exact targets and do not introduce tolerances.

| Loop family | Cases | Guest targets | Pipeline with VI changes | CPU clocks per iteration |
| --- | ---: | ---: | ---: | ---: |
| CPU arithmetic, logic, shifts | 34 | 56,091–56,095 | 56,433–56,434 | 27 |
| MULT, MULTU | 2 | 49,986–49,988 | 50,790 | 30 |
| DMULT, DMULTU | 2 | 46,007–46,010 | 46,173 | 33 |
| DIV, DIVU | 2 | 24,177 | 24,186 | 63 |
| DDIV, DDIVU | 2 | 16,108 | 16,124 | 94.5 |
| CP1 ABS, NEG, CVT.D.S | 5 | 56,092–56,095 | 56,433–56,434 | 27 |
| CP1 MUL, DIV, SQRT and other conversions to floating point | 11 | 55,991–55,997 | 56,433–56,434 | 27 |
| CP1 ADD, SUB | 4 | 53,172–53,175 | 53,463–53,464 | 28.5 |
| CP1 conversions and rounding to integers | 20 | 49,984–49,988 | 50,790–50,791 | 30 |

The default model advances VI by `floor(2976 / 512) = 5` integer timing units per retired instruction. Its nominal measurement window therefore spans `512 × 2976 / 5`, or about 304,742 instructions. The five-instruction loops typically reach 60,949 iterations. Entering partway through scanline zero shortens the window. Earlier pipeline timing retained that accelerated VI clock while adding arithmetic stalls, which disproportionately reduced the multiply and divide counts.

The experimental model uses one VI timing unit per elapsed CPU clock, including stalls. A VI register read waits for an RCP edge and takes 14 RCP clocks of additional service at the assumed 2:3 RCP to CPU ratio. The nominal window covers 1,523,712 CPU clocks. This same rule moved the separate systembench RCP I/O read from 3 to its expected 24 CPU clocks. The calibration is provisional.

## Remaining discrepancy

A sensitivity run using 3,093 video clocks per scanline and the nominal 48,681,812 Hz video clock extended the window to about 1,524,841 CPU clocks. VI_CURRENT advances in half-lines, so the conversion is `(512 / 2) × 3093 × 93,750,000 / 48,681,812`. That increased mean absolute error to 362 CPU and 634 CP1 iterations. Both images still failed every comparison. Two other trials added fixed delays of 22 and 23 CPU clocks to each VI read with the nominal 1,523,712-clock window. Neither passed a comparison.

The residuals differ substantially across instruction families. In particular the current model gives the same 27-clock loop to two CP1 groups with distinct guest targets. Next measure bus arbitration, issue overlap and VI fetch timing independently across several operands and initial phases. The guest targets alone cannot resolve their contributions. The [VI](https://n64brew.dev/wiki/Video_Interface) and [VR4300](https://n64brew.dev/wiki/VR4300) references describe the interfaces. These emulator runs do not establish silicon equivalence.

## Pipeline rerun at ee01991

The runner now checks the two pinned images by decoding all eight
hexadecimal digits per row in addition to the guest PASS/FAIL markers.
A partial glyph, missing instruction row or premature capture fails the
check. The JSON `timing_counts` array records each target, actual count
and signed difference. This adds an independent way to detect changes
that a binary pass count would hide.

With the same images and boot assumptions above, the 180 million step
pipeline runs stopped at `vi_loop` after 13,266,531 CPU and 12,977,393
CP1 steps. Mean absolute errors were 322.24 and 593.67 iterations. The
`pipeline_ee01991` column contains the measurements. The 90 million step
default reruns reproduced all 82 values in the original `default` column.
The capture runner SHA-256 was
`4f04a6363183baff0e7181d57b161ded22e31ce0f3ce8764bf2528e6912515f4`.
All 82 comparisons remain open in each mode.

## Initial VI phase experiment

Changing only the scan position in the model did not produce any
exact matches in **52,152** measurements. These are 82 instructions
observed at 636 starting positions. The [per-instruction ranges](../../docs/validation/vi-phase.csv)
give the minimum and maximum observed iteration counts. The smallest
overshoot was seven iterations for CPU and 220 for CP1. The largest
change across phases was 121 iterations for CPU and 119 for CP1.
The mean absolute error across instructions at a single phase ranged
from 319.50 to 322.33 for CPU and 590.70 to 593.73 for CP1.

This diagnostic used the same two ROM hashes, cold post-IPL3
`I_boot` state, no controller inputs, 8 MiB NTSC, UNPINNED pipeline
and 180 million step limit per image as above. The only initial
state change was to call `n64.vi.step_vi(p)` once immediately after
power-on, before the first CPU step. All runs reached `vi_loop`.
The instrumented binary SHA-256 was
`4996761df28acca80e559439bacf9a7700bf8015c866cc3400456c0134ea755a`.
Phase zero reproduced all 82 pipeline counts. No axioms were added.

The set of initial offsets in processor clocks was generated as follows.

```python
phases = sorted({2976 * i for i in range(525)}
                | set(range(30))
                | {2976 * i + d for i in range(0, 525, 25)
                   for d in (1, 2, 1488, 2975)})
```

The sweep samples each half-line boundary and selected sub-line
positions. It leaves the read service time and arbitration model
unchanged. Other starting states and hardware timing remain open.

## COP1 and VI read separation

The [standalone COP1/VI probe](../../tests/hw_probes/cop1-vi.md) pairs
hot loops with the same COP1 work and includes either a VI_CURRENT read
or a NOP in the same slot. The extended pair also tests the in-place
zero-operand MUL, DIV, and SQRT shapes found in CP1TIMINGNTSC. This
isolates the register-read contribution while keeping scanout off, and
uses its own capture and replay envelope. Continue using the exact
40-count fixture as the joint COP1 and VI timing regression.

## Active scanout field window

The [full-field discovery probe](../../tests/hw_probes/vi-field-timing.md)
measures both elapsed CP0 Count and iteration count on the console and
in the pipeline. ADDU and ABS.D observations reproduce their guest
targets. A matched empty vertical active interval brings the isolated
loop costs together while preserving the measured scan period. The
H_SYNC/LEAP contrast identifies a separate scan cadence error. These
capture-backed comparisons leave all 82 original checks open and give
independent targets for the VI cadence and active-display loop cost.
