# Window 16 verification

Pipeline mode passes **237 of 249** external images, up from 235.
VACC and VSAC account for both gains. The default mode remains at
235. The [16-image matrix](validation/systemtest.csv) reproduces
[Window 15](window15.md) byte for byte, including 6,395/6,395 quick
checks and the same two standalone COP0 failures. The original
three-image run still has 1,485 failures with default timing.

## Scope

Use the [pipeline boot definitions](pipeline-validation.md#scope) for
cold `I_boot`, NTSC, 8 MiB, no controller, including the different
IPL3 paths. The [inventory](validation/external.csv) pins ROM and
reference hashes, limits and verdicts by mode. The matrix above pins
the system-test hashes and bounds. The timer sweep has its own
[image construction and limits](timer-boundary.md). Timing remains
**UNPINNED**. These are software results. No hardware run was made.

| Build | SHA-256 |
| --- | --- |
| Console source tree, replay digest | `25ca66e9951a4936436dc079df471fe525de29b2149f0f37aea7117e38b1c1f5` |
| nemu64_runner | `282f3375cc0c102c421056251e213f1882b56502c2a8ec573546225f3b4210ad` |
| rom_runner | `3e043e343406ec8b23427075def2a2e065e1c7684d7ab2f50aea33666374ad39` |

## Why the RSP change is experimental

The [reserved vector probes](../tools/diff_fuzz/rsp-reserved.md)
load two vectors with LQV immediately before the disputed operations.
For V30, V31 and VSUM the expected low accumulator lanes fit the
sum of the two operands from before those loads. The
[system tests](https://github.com/thelemmy/nemu64-test/blob/f53165dafa82e8fccf516527f797e8a7a9e4988d/src/tests/rsp/op_vector_arithmetic.rs#L798-L805)
insert three NOPs for these functions. The author suggests a preceding
multiply could still write the accumulator. Spacing alone cannot
distinguish that explanation from a delayed operand read.

Pipeline mode retains the pre-load values of the two most recent
issue slots for these three operations only. A COP2 instruction or
another type of vector load clears the prior history after dispatch.
Scalar instructions consume slots. There is no ROM or PC check.
This hypothesis was calibrated on the disputed rows. It needs a
separate test varying both the preceding multiply and the load gap.

| Scratch model | Reserved images passing out of 12 | Quick regressions |
| --- | ---: | ---: |
| One slot for all six sum operations | 6 | 3 |
| Two slots for all six | 11 | 3 |
| Two slots across all vector operations | 1 | 57 |
| Two slots for six and clearing VNULL low | 12 | 4 |
| Two slots for V30, V31 and VSUM only | 8 | 0 |

The broader change broke VINST, VINSQ and VINSN. VNULL also
regressed when clearing its accumulator. All four remain open in
the external suite, 16 rows total. The [spacing test](../tools/rsp_smoke/src/main.rt)
covers six operations, zero through three NOPs and both modes. Each
`I_synthetic` case runs at most 12 RSP instructions without CPU, ROM
or controller. It checks the modeled sums and register contents.
Two more four-instruction cases broadcast lane seven after a duplicate
load or an intervening MTC2. The test rejected both preferring the newer
history slot and retaining stale data across MTC2. Single-instruction
differential tests cannot resolve the timing.

## Timer and interrupt results

The [timer sweep](timer-boundary.md) reproduced 5,991 passes and six
budget stops at five million steps. All six still fail the extrapolated
guest checks after wrap at eight billion steps. The trace records the
divider phase, Count, Compare, inhibition and IP7 around each event.
Neither offset 2 nor 3 has an independent hardware expectation.
The standalone tests still see Cause `0x8100` instead of `0x0100`.

* At offsets 2–27, sampling after increment changed 72 passes and
  six budget stops to 47 passes, 24 failures and seven budget stops.
* Flipping the divider phase after writing Count failed 990 of 1,623
  timing tests and three of five standalone hazard tests.
* Freezing Compare inhibition during a Count write kept the short sweep
  unchanged but violated the [timer test](../tools/cop0_hazards_smoke/src/timer_matrix.rt).
  It samples 16 clocks per case, from Count zero and `0xFFFFFFFC`, for
  deltas 0–7, both phases and both write orders one clock apart.
  These 64 `I_synthetic` cases use no ROM, guest instructions or input.

No timer variant was adopted. For the two [NTSC timing images](../tools/external_suites/timing_roms_analysis.md),
we also tried warming 512 instruction lines, 512 data lines or both
from physical address `0x1000` without advancing clocks after boot.
At 180 million pipeline steps per image, data alone did not change
counts. Warming instructions with or without data changed 21 CP1
and 16 CPU counts by at most two and four iterations respectively.
Across the cold and three modified starts, zero of 328 counts matched.

A separate sensitivity test initialized only the VI cycle accumulator
after boot to 0, 1, 372, 744, 1116, 1488, 1860, 2232, 2604 or 2975
of 2976 clocks per half-line. With the same two images and limits,
zero of 820 counts matched. The largest shifts from zero phase were
two CP1 iterations and three CPU iterations. This bounds the effect
only at the sampled starting phases.

## Display and memory

An explicit empty SetScissor now prevents rectangle writes. Previously
the rectangle path treated zero bounds as an unprogrammed scissor.
The [MMIO regression](../tools/pipeline_smoke/src/main.rt) draws before,
during and after an empty clip for 16- and 32-bit buffers in both
modes. This is `I_synthetic`, NTSC, 4 MiB with no ROM, input or CPU
steps. The previous implementation failed the check. The experimental
triangle image still fails 11 of 12 triangle cases.

The [coverage check](../tools/external_suites/coverage_control.py)
pins four inputs and runs up to 20 million steps per capture. Both
modes copied 303,360 bytes exactly. Filtering left 469 of 75,840
pixels different from the reference, down from 2,149. All residuals
have full coverage in rows 128–220. All 631 differing channels move
one level toward the pixel below (305 up in value and 326 down).
As a diagnostic, adding the rounded difference to the next row
divided by 256 from row 128 onward left 21 pixels different.
The programmed vertical scale is unity. There is no established
reason to apply that adjustment, so the comparison remains exact.

The [RDRAM control](../tools/external_suites/rdram_control.py) now
runs NOR and XOR together and rejects identical frames. The original
still misses 138 pixels while the temporary XOR version matches.
The other [display limitations](pipeline-validation.md#twelve-open-external-images-in-pipeline-mode)
remain open. Inventory checks can now reject incomplete staging before
writing the manifest. Capture checks also reject inconsistent run modes,
lengths, termination records and contradictory guest summaries.

## Verification record

The [14 additional images](validation/additional.csv) matched their
archived logs byte for byte, including the guest summaries
and exit step counts. We checked ROM digests separately. Some filtered images
print a full-suite feature banner even though only one category runs.
For example, `high` reports eight Base cases. We compared the pinned
logs directly and retained the stricter full-suite category checks.
The [litmus image](pipeline-validation.md#independent-checks) passed
10/10 in 461,177 pipeline steps under its 50 million step bound.

The [20 paired probes](../tests/hw_probes/README.md) reproduced all
193 records between normal and silent logging in each timing mode.
The [current probe table](validation/paired-window16.csv) identifies
the pre-nonce images, nonce values, limits and steps. All four normal
builds have different hashes from the older table. Their hashes
match the Window 15 build artifacts. Silent hashes are unchanged.
These comparisons establish repeatability within each pair.

All 13 smoke suites and 83 host tests passed. The [software differential
runner](../tools/diff_fuzz/README.md) matched 36,833,856 vector
comparisons across seed XOR masks 0–63, 575,529 per mask. These are
synthetic, single-operation comparisons without a ROM or controller.
Repeated values across masks are possible.

The [clean-room audit](../tools/verify_cleanroom/README.md) proved
765 functions in 12 crates and rejected all 20 mutations. A separate
fresh build replayed 8,594 modules per kernel, including the slow
`antt-core` check. The logic axioms remain `Prim.Axiom.ac` and
`Prim.Axiom.lem`. New checks cover Compare acknowledgement, Count
sampling, IP7, delay-slot EPC wrapping and the scissor command flag.
These checks establish the stated contracts. The operand timing
hypothesis and console fidelity remain open.
