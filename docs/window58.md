# Window 58 · Startup, exception entry and COP1

[Both configurations](validation/external.csv) pass 240 of 249 external
images. Five reserved vector tests now pass with default timing. The RSP
keeps operand history independently of its issue schedule. Six CPU NOPs
still issue six RSP instructions by default and four in pipeline mode.
[Window 56](window56.md) covers the isolated experiment.

The integrated release at `663756d` reproduced all 249 pipeline records
and the other 244 default records after removing wall time. For VACC,
VEXTN, VEXTQ, VEXTT and VSAC, the guest result, frame and instruction
counts changed. The step limits, image hashes, checks and pinned references
did not. The old [inventory](https://github.com/wharlewts/rattlen64/blob/bd60604/docs/validation/external.csv)
retains the original failures. No reference image or scoring rule changed.

The same revision also [corrects DIV.S and DIV.D](window57.md).
The isolated [DMA timing models](window55.md) remain out of production.

## Formal scope

The [inventory](validation/windows57-58.csv) has 818 postcondition blocks.
304 of 787 functions have explicit postconditions, leaving 483 without.
This counts annotations, including partial contracts.

* COP0 now maps every modeled exception class to its hardware code
  and distinguishes refill, invalid and address-error cases. Exception
  vector selection covers the refill variants, BEV and nested entry.
  The default interrupt path reaches the selected general vector.
  The interrupt Cause contract applies before the timer tick.
* The startup contract establishes that the RSP operand history is on.
  It does not establish equivalence for unobserved instruction schedules.
* Single and double arithmetic helpers now cover returned values and
  cause bits across special values, subnormals, directed rounding and
  tiny results. These are proofs of the integer model's policy.
  [Hardware underflow observations](window62.md) conflict with it.
  Hardware equivalence is suspended for the affected cases.

## Release checks

The [fresh audit](validation/window58.json) verified 12/12 crates
and rejected 25/25 main mutations. Both independent kernels accepted
8,722 modules from console SHA-256
`dfab75f42deb05bf8c580309e243e80aa9e7ecced26b10b60e3c2cdbd5a929aa`.
The allowed logical axioms are Prim.Axiom.ac and Prim.Axiom.lem
with native char, nat and string. The run added no hardware axiom.

The 64 software masks passed 36,833,856 comparisons. Seven system-test
groups reproduced all 16 prior results, including the historical failures.
All 100 earlier warm and cold emulator probe replays matched prior digests.
The native six-case SP smoke and the four startup configurations passed.
The runner SHA-256s are
`f51ebcd2447fd59e2113fdc1d78990986e4fbc35142008b7de9c653880e11d9c`
for rom and
`6c752ff3c1d8b9129b86f0863c1aa02163f71e0f26f6f19dc7e59c6f7a24e730`
for nemu. The warm diagnostic runner is separate.

The [supplemental proof controls](validation/window58-mutations.json)
still report 9/12 named rejections. As in [Window 54](windows53-54.md),
the final three lack a qualifying diagnostic. [Independent numerical
witnesses](validation/window58-witnesses.json) detect the payload or
flag error in each case. These are additional to the main audit.

The [integer root checks](windows53-54.md#independent-arithmetic-checks)
repeated with zero differences. The exact-rational MUL/DIV comparison
passed 33,554,432 normal-operand cases and another 33,554,432 with at
least one subnormal operand. Reproduce the latter with
`python3 tools/window47/sqrt.py --products --subnormal --full`.
These synthetic single-operation controls assume the model's pre-round
tiny-result policy. They have no ROM or controller dependency.
[Separate ADD/SUB checks](window61.md) use integer multiples of the
smallest subnormal.
