# Cross-checking the remaining failures against other N64 implementations

The strongest disagreement concerns the two-slot RSP operand model.
MiSTer's simulated RSP used the new operands in **210 of 210** synthetic
schedules. The two-slot prediction matched 174. The two extra pipeline
ROM passes for VACC and VSAC remain useful observations but do not
establish a load delay. We kept the default and experimental models
separate. No guest assertion or production emulator code changed.

This review starts at `bea430b`. See [Window 17](window17.md) for
the previous 237/249 pipeline and 235/249 default results. These are
the previous inventory scores. The new runs below are targeted controls.
No physical console or FPGA board was used. Timing is **UNPINNED**.
No new proof or axiom is involved.

## Running the MiSTer RSP

Run [rtl_rsp.py](../tools/external_suites/rtl_rsp.py) with GHDL 5.0.1
and a local checkout of [N64_MiSTer at 5725381](https://github.com/MiSTer-devel/N64_MiSTer/tree/5725381706e0710c1eb6d38b46f6675fc05a12ce).

```sh
python3 tools/external_suites/rtl_rsp.py /path/to/N64_MiSTer > rsp-results.txt
```

The driver verifies seven file digests, compiles the original RSP RTL
in a temporary directory and runs a [synthetic instruction stream](../tools/external_suites/rsp_probe.vhd).
Each continuous result row gives the hexadecimal function, NOP count, destination,
VMUDM slot, then V1, V2, V3 and high, middle and low accumulator slices
as read by VSAR. Each vector contains eight big-endian halfwords.
Missing stores, partial masks, duplicates, unknown values and missing
BREAK invalidate the observation.

The ROM-free `I_synthetic` bench has no CPU, controller or DMA. It
runs 50 rising edges for continuous schedules or 80 for restart
schedules, including four with reset asserted. The
clock spacing is arbitrary. The inputs use synchronous instruction
and data reads. The store monitor observes writes without feeding
them back, since all loads precede all stores. The [vendor register RAM](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/RamMLAB.vhd#L31-L48)
is replaced with zero-initialized clocked writes and asynchronous
reads. Its physical mixed-port collisions are unspecified. GHDL
reports initial metavalue warnings during reset and fetch. The
driver checks their times and rejects unknown output data. This
control cannot resolve FPGA collision behavior or silicon timing.

For each of seven functions we varied the gap from zero through four
NOPs, the destination between V1, V2 and V3, and the multiply position
between slots 6 and 11. The two LQVs at slots 12 and 13 replace 1 and 8
with 4+i and 32+i in lane i. VMUDM sets the prior accumulator to
`FFFF FFFE AFFD`. All 210 schedules stored six complete vectors.

| Operations | Schedules | Immediate prediction matches | Two-slot prediction matches |
| --- | ---: | ---: | ---: |
| VSUM, V30, V31 | 90 | 90 | 54 |
| VINST, VINSQ, VINSN | 90 | 90 | 90 |
| VNULL | 30 | 30 | 30 |

The 36 distinguishing cases differ in the low slice only. For lane
zero it was 36, versus a delayed prediction of 9 at gap zero or 12 at
gap one. This agrees with the [sequential controls](rsp17.md) under
the stated conditions. The [MiSTer decoder](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/RSP_core.vhd#L1170-L1175)
groups the six sum operations and treats VNULL as a no-op. The
[ares decoder](https://github.com/ares-emulator/ares/blob/620acad1fa87ad7e04abc1994621e21932693064/ares/n64/rsp/interpreter.cpp#L311-L346)
and [sum implementation](https://github.com/ares-emulator/ares/blob/620acad1fa87ad7e04abc1994621e21932693064/ares/n64/rsp/interpreter-vpu.cpp#L1501-L1517)
support the same arithmetic. Comparing the actual VSAR and V1–V3 outputs to the saved Window 17
lane records gave 1,680/1,680 matches for default and 1,392/1,680 for
pipeline. The two tests have different initialization and padding.
The comparison pairs corresponding input values, gaps, destinations
and multiply layouts, not identical clock histories.

### Restart control

A second set of 35 programs covers all seven functions and five gaps.
The first task seeds V0 with a prior low sum of 9 and V1 with 8.
The bench checks both stores, detects BREAK, holds clock enable low
for eight edges and restarts from zero with a new instruction stream.
The second task reuses V0 as source, destination and VSAR target as in
[the original probes](https://github.com/PeterLemon/N64/blob/7085543e4a19d8c539fc9e0a4d2869e788b4ed4b/RSPTest/CP2/RESERVED/VEXTQ/RSPCP2VEXTQ.asm#L2093-L2102).
Rows prefixed `restart` give function, gap, V1, destination word vector,
both pre-break vectors and high, middle and low slices.

All 35 matched the immediate prediction. VNULL preserved 9 in the
low slice. This rules out a simple restart explanation in this bench.
The CPU, SP DMA and full task loader are still outside its scope.
The [four pipeline and six default images](../tools/diff_fuzz/rsp-reserved.md)
remain unresolved on hardware. The next independent measurement should
capture V0, V1 and all accumulator slices across a real SP task switch.

## Timer counterexample

[ares advances a 33-bit clock](https://github.com/ares-emulator/ares/blob/620acad1fa87ad7e04abc1994621e21932693064/ares/n64/cpu/cpu.cpp#L68-L80)
and checks whether it crossed a future Compare target. A zero distance
does not itself trigger the timer. [Writing Compare clears IP7](https://github.com/ares-emulator/ares/blob/620acad1fa87ad7e04abc1994621e21932693064/ares/n64/cpu/interpreter-scc.cpp#L171-L185).
We tested just the crossing rule in isolated builds. At a single
eligible PClock the divider must be in its second half and the next
wrapping Count must equal Compare. The surrounding CPU, interlocks
and write waits were RattleN64's. We did not run the ares emulator.

Cold NTSC `I_boot`, 8 MiB, IPL3, no controller, pipeline. The
[78 timer points](validation/timer-boundary.csv) have a five million
step limit each. [Standalone COP0 and restore-compare](validation/systemtest.csv)
and [count-last](validation/additional.csv) have 200 million each.
Full timing has one billion. Wait lengths include the write clock.

| Count / Compare waits | Sweep pass / fail / budget | Standalone failures | Runner SHA-256 |
| --- | --- | ---: | --- |
| 2 / 2 | 45 / 24 / 9 | 2 | `f53aaf1fa9f41c1e15b2bc3510bc8a50ccf66192ac5dd6d560f4534bce161515` |
| 2 / 1 | 47 / 24 / 7 | 2 | `878b607a4389f13beb1540c6026c4c02bb210203c418c658c80f36604ae4b3bb` |
| 1 / 1 | 47 / 24 / 7 | 1 | `205738192bdf48cc1d9ad8b1c0810142f306c4ecb6ad939c5226bac308935057` |

The [unchanged baseline](window17.md#wait-sensitivity) passed 72 with
six budget stops. Every crossing variant exhausted the full timing
budget during Compare signalling 2. With 1/1 the two Cause checks
passed but the third Count readback failed in all three standalone
orders. With 2/1 and 2/2 the order and acknowledgement controls
passed. We rejected all three variants. The two original Cause
failures and six early sweep misses stay visible.

## Where the images disagree

- **Triangle colors.** [Angrylion's 32-bit store](https://github.com/ata4/angrylion-rdp-plus/blob/9c8b9ed3e7d7f00dff8bc872ccdd3fba1a3673fc/src/core/n64video/rdp/fbuffer.c#L102-L114)
  puts RGB in the upper three bytes and coverage in the upper bits of
  the last byte. [The guest color type](https://github.com/thelemmy/nemu64-test/blob/2084333b19399632d9f33a734b3c053392d60b65/src/graphics/color.rs#L104-L118)
  puts alpha in the first byte. This accounts for the direction of the
  [128 word differences](rdp17.md). Swapping the emulator output to
  match those eleven tests would contradict this independent packing.
- **Triangle 119.** [paraLLEl-RDP](https://github.com/Themaister/parallel-rdp/blob/1cecd042b2619bc505c12bfdc713808386f2b54d/parallel-rdp/shaders/binning.h#L112-L124)
  caps the sampled range at bottom Y. [Angrylion](https://github.com/ata4/angrylion-rdp-plus/blob/9c8b9ed3e7d7f00dff8bc872ccdd3fba1a3673fc/src/core/n64video/rdp/rasterizer.c#L2283-L2334)
  excludes rows at or beyond the clipped lower bound. The
  [guest reference](https://github.com/thelemmy/nemu64-test/blob/2084333b19399632d9f33a734b3c053392d60b65/src/tests/rdp/filled_triangle.rs#L53-L57)
  traverses the first section up to middle Y. For middle 10.5 and
  bottom 5.25 the first disputed pixel at (0,6) starts at subrow 24,
  already beyond the exclusive end 21. This favors the emulator's
  empty row for this out-of-order input. Hardware behavior remains open.
- **CoverageTest.** Both [paraLLEl-RDP](https://github.com/Themaister/parallel-rdp/blob/1cecd042b2619bc505c12bfdc713808386f2b54d/parallel-rdp/shaders/vi_scale.frag#L113-L144)
  and [Angrylion](https://github.com/ata4/angrylion-rdp-plus/blob/9c8b9ed3e7d7f00dff8bc872ccdd3fba1a3673fc/src/core/n64video/vi.c#L151-L162)
  derive the vertical interpolation fraction from bits 5–9. With zero
  start and a unit step of 1024 it stays zero on every row. Neither
  supports a shift beginning at row 128. The 469 differences remain.
- **RDRAMTest.** The [ares identity mapping](https://github.com/ares-emulator/ares/blob/620acad1fa87ad7e04abc1994621e21932693064/ares/n64/rdram/rdram.hpp#L41-L94)
  also reads zero outside installed memory and drops writes. A NOR
  with all ones produces zero, so the [original test](pipeline-validation.md#twelve-open-external-images-in-pipeline-mode)
  cannot distinguish that read from a successful write of zero.
  Keep the XOR control separate. None of these source comparisons
  establishes the origin of a reference PNG or a console verdict.
