# Windows 53 and 54 · RSP state and numerical contracts

The [review](window53-reviews.md) found two reproducible defects. A
CPU-initiated DMA while the RSP was running could replace a pending
branch target with the sequential PC. A halt combined with a status
change could restore stale status bits. Preserving both PCs around
the memory refresh and applying the status update before the halt
snapshot fixed the focused regressions. The native smoke test went
from 1/6 to 6/6 and the Rust tests from 21/24 to 24/24.

The [DMA experiment](window54.md) remains separate. Its best original
FIFO model predicted both polling and elapsed Count in just two of 144
additional observations. Those failures block a timing claim.

## Formal scope

The [function inventory](validation/windows53-54.csv) records 716
postcondition blocks on 297 of 787 functions (37.7%). Window 52 had
264 of 785 (33.6%). The remaining 490 functions still need observable
behavior contracts. A contract may cover only part of a function.

* The SP memory refresh preserves both the current and next RSP PC.
  Payload ordering and cycle accuracy remain open.
* The interrupt path in N64 step samples the lines and enters an
  exception. Its default-mode acceptance contract covers pending load
  cancellation, delay state, next PC relative to handler PC, EPC
  including a branch delay slot, EXL, register zero, elapsed cycles
  and Count. Separate contracts cover nested exceptions and ERET.
  Handler selection and pipelined device timing remain open here.
* Integer square root has floor bounds and a remainder identity.
  Normal positive SQRT.S and SQRT.D include rounded payloads and
  inexact flags. Normal MUL and DIV inputs have integer reference
  contracts covering flags and non-tiny results. Further contracts
  cover selected exceptional cases, conversions and unpacking.
  Full ADD/SUB, tiny payloads, subnormal arithmetic, exception
  enable handling and FCSR integration still have gaps.

### Independent arithmetic checks

Run the following from the repository root with a recent Rust compiler.

```sh
python3 tools/window47/sqrt.py --full
python3 tools/window47/sqrt.py --products --full
```

The first command compares each positive finite nonzero binary32 input
in four modes with an exact integer square and midpoint test, FS off.
All 8,556,380,156 single and 8,388,608 sampled double comparisons passed.
The second checks 33,554,432 products and quotients across widths,
rounding modes and FS settings, using exact rational rounding. Its input
generator targets normal operands, including values near exponent and
significand boundaries. It uses the model's tiny-result flag convention.
These are one-operation synthetic tests without ROM or controller input,
with zero observed differences in those domains. They do not establish
silicon behavior.

## Release checks

The [clean-room audit](validation/window54.json) covered all twelve
crates, 25/25 main mutations and 8,711 modules per kernel. Both kernels
accepted the same freshly rebuilt tree with SHA-256
`bf9ba62e058ff2f7634820863958b93d8b0d1617b481b840e021e4ab6a16e852`.
The allowed logical axioms are Prim.Axiom.ac and Prim.Axiom.lem,
with native char, nat and string. No hardware premise was added.

The audited console source is revision `752911a`. Tools and reports
added afterwards leave the console crates unchanged.

The software checks reproduced all 16 cases across seven system-test
groups and both sets of 249 external results, excluding elapsed time.
That leaves 14 default and nine pipeline failures in this revision.
All 64 differential masks passed 36,833,856 comparisons. All 100
earlier warm and cold emulator replays reproduced their prior digests.
The release runner SHA-256s are
`6f4623cf537749a943ee4d23295d094c9594de84df74e8409a62b9d04180ca78`
for rom and
`f15809ead4c589bd32f22b6ca4ad8482b8ec9b9b21360091b85972d3992471d3`
for nemu.

The [additional mutation run](validation/window54-mutations.json)
recognized nine of twelve formal rejections, including loss of a pending
RSP branch, skipping the interrupt tick and clearing the wrong ERET bit.
It exited nonzero. T56 renamed a generated proof field. T57 exhausted
a tactic search limit. T58 failed inside an explicit lemma without the
required named diagnostic. None of those three counts as a certified
mutation rejection. The [executable witnesses](validation/window54-witnesses.json)
independently detect all three defects using the square root of four
and one divided by one. Run `python3 tools/verify_cleanroom/arithmetic_mutations.py`
to reproduce them. They are separate from the 25 main audit mutations.

See also the [balanced DMA measurements](window55.md), the
[external failure analysis](window56.md) and the [division probes](window57.md).
