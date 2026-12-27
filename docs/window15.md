# Window 15 verification

The quick suite still passes **6,395/6,395** in pipeline mode. Two
standalone COP0 checks still see Cause `0x8100` where the guest expects
`0x0100`. We kept that observation and the default timing model intact.

## Reproduction scope

The [pipeline report](pipeline-validation.md#scope) defines the cold
`I_boot` states, including the different IPL3 paths, NTSC, 8 MiB RDRAM
and no controller input. ROM SHA-256 values and step limits are in the
[matrix](validation/systemtest.csv), [additional cases](validation/additional.csv),
[probe table](validation/paired.csv), [external inventory](validation/external.csv)
and [timer sweep](timer-boundary.md). Timing remains **UNPINNED**.
There were no physical console runs or new proof axioms.

| Build | SHA-256 |
| --- | --- |
| Console source tree, replay digest | `85d143ac7a109a9727a5670f874a6d5d023d0b9c739a5410c52794220cc161f7` |
| nemu64_runner | `f003be0d53f5a32e4f36920cafc3588398797fe720bf6135be7391588c62ee11` |
| rom_runner | `af5e2c6be629089fc66bd74ad55ae3b414312345a0c4e3433fadac3252dfd905` |

All 16 matrix logs matched the previous runs byte for byte. The
original three images retain 1,485 failures by default and two with
`--pipeline`. The experimental triangle slice still fails 11/12.
The timer sweep reproduced all 5,997 results including six misses at
offsets 2 and 3. The six extended runs failed again after wraparound.
Do not add overlapping suites together.

Regenerating the external inventory from public metadata yielded the
same 249 images. Both modes retained 235 passes and 14 unresolved
outcomes. The framebuffer checksums were unchanged. Both modes matched
193 paired probe records each. The pipeline litmus image from the
[pipeline report](pipeline-validation.md) passed 10/10 in 461,177
steps under a 50 million step bound.

## Findings and controls

* Writing Compare now has a contract for acknowledging IP7 while
  preserving all other Cause bits. Two deliberate violations were
  rejected. The [COP0 fixtures](../tools/cop0_hazards_smoke/src/main.rt)
  distinguish Count equality at zero from a crossing, and check early
  Random visibility. These are synthetic states without a ROM or
  controller. The clock test issues no CPU instructions and the early
  read test issues three. The correct silicon boundary remains open.
* Raw capture now rejects a nonzero origin outside installed RDRAM.
  Reserved Y_SCALE bit changes no longer stop execution early.
  [Capture fixtures](../tools/rom_runner/test_capture.py) specify the
  synthetic programs, modes and bounds.
* The [external runner](../tools/external_suites/README.md) reports
  missing core images and separate outcome counts. It validates PNG
  checksums and scanlines. The timer tool checks telemetry length and
  identity. The matrix comparator preserves labels containing `failed:`.
* Removing destination matches from the load dependency check for
  opcodes 8–15, 24–25, 32–39, 48, 52 and 55 caused **21 new failures**
  in timing_no_cmp2 (previously 0/1,623). For example, LB followed by
  ADDI to the same register measured two cycles instead of three.
  Both builds passed cycle_only 9/9 and cop0hazard_only 3/5. All
  three paired controls used pipeline mode and a one billion step
  limit per image. The proposed change was discarded.
* Changing the PI page size exponent from PGS + 2 to PGS + 7 gave
  the same strict systembench verdicts, 5/6. The RSP slice lacks a
  timing reference. These results cannot select an exponent. Keep
  the existing estimate pending a page-crossing test.

## Independent checks

For seed XOR masks 0 through 31, the [differential driver](../tools/diff_fuzz/README.md)
compared 18,416,928 synthetic vectors with software oracles. There
were zero mismatches. Repeated inputs can occur across masks.
These are per-operation checks without guest boot or controllers.

The [clean-room audit](../tools/verify_cleanroom/README.md) passed
763 functions across 12 crates, rejected 14 mutations and reported
zero hygiene violations. Three isolated replays checked 8,583 modules
per kernel. The final replay reconciled checked and duplicate inputs
across 59 directories. The allowed logic axioms remain `Prim.Axiom.ac`
and `Prim.Axiom.lem`. The proof scope is the expressed contracts.
A partial audit with mutations disabled reported successful requested
checks and left overall certification false.

## Additional negative controls

Three isolated builds used the same timing_no_cmp2 image and pipeline
state as the load dependency experiment.

| Change | Observation |
| --- | --- |
| Add a stall cycle for MFHI and MFLO | 53/1,623 timing failures in the one billion step budget |
| Track floating-point loads by base register instead of target | 0/1,623 timing failures in the same budget, but [interlock checks](../tools/interlocks_smoke/src/main.rt) failed for dependencies and paired registers |
| Require both kernel privilege and 64-bit mode for 64-bit instructions | At 40 million steps the control had reached timing tests. The altered build had Cause `0x28` and EPC `0xFFFFFFFFA40002EC` without guest test output |

The [TLB smoke suite](../tools/tlb_smoke/src/main.rt) now tests the
delay-slot EPC helper at PC zero and four. These five synthetic calls
use no ROM, CPU steps or controller input. The original eight groups
still passed when a temporary mutation replaced the wrap at PC zero
with zero. The ninth group caught the error and the smoke target failed.
All 13 smoke suites passed on the unchanged console. The helper's
formal contract still omits the non-nested delay-slot case.

## Interrupt masks and floating-point inputs

The [coherence smoke test](../tools/coherence_smoke/src/main.rt) writes
all 4,096 mask commands against each of 64 initial masks. Pending bits
start equal to the initial mask. The test compares mask readback,
pending bit preservation and interrupt eligibility in all 262,144
combinations. Simultaneous set and clear assume set wins, **UNPINNED**.
These direct register calls use no CPU steps, ROM or controller.
Misrouting the DP set bit to PI failed only the new group.

The [pipeline smoke test](../tools/pipeline_smoke/src/main.rt) issues
one MUL.S with inputs `0x007FFFFF` and `0x40000000` in each timing
mode with FS clear and set. These synthetic cases use NTSC, 4 MiB,
no ROM and no controller. The C arithmetic oracle returned `0x00FFFFFE`
at round-to-nearest in both FS settings. The modeled CPU raised FPE,
set the unimplemented-operation cause and preserved the destination.
Bypassing the first operand check left the previous 12 groups green
and failed this new one. All 13 smoke suites passed without mutations.

## Page masks, RSP state and triangle direction

* The [TLB test](../tools/tlb_smoke/src/main.rt) checks all 4,096
  PageMask fields against independent pair extraction. Bit 24 is
  retained and copied to bit 23. This is a direct helper check with
  no instructions, ROM or controller. Translation of noncanonical
  page sizes remains outside this check.
* The [RSP test](../tools/rsp_smoke/src/main.rt) issues two VRCPLs
  after one VRCPH. Reusing the high half on the second low instruction
  failed the new test. A separate sweep of 256 SQV/SRV pairs checks
  every DMEM byte for each starting alignment and element offset.
  An incorrect element rotation at offset 15 failed this test.
  Both are synthetic RSP programs without a ROM, CPU or controller,
  bounded at five and three RSP instructions respectively.
* Reversing the major edge selection at bit 55 failed 12/12 checks
  on each of triangles, triangles-rgba, triangles-samples and
  triangles-samples1000. Their unchanged failure counts are 11, 1,
  0 and 0. All four use the [matrix](validation/systemtest.csv) images
  with pipeline timing and a 200 million step limit each. The original
  discrepancy remains unresolved.
