# Windows 27–34 · Hardware and regression results

The pipeline passed **240 of 249** external images, up from 237.
The three gains were RSPCP2VEXTN, RSPCP2VEXTQ and RSPCP2VEXTT.
Each went from 4/8 to 8/8. Default stayed at 235/249. Every other
external verdict and result detail was unchanged. The separate
triangle controls below show two regressions against their guest
expectations.

| Investigation | Result |
|---|---|
| [27 · Upstream review](window27-reviews.md) | 100 reviews adjudicated in 102 attempts. [CEN64 and RTL comparison](../tools/cpu_diff/README.md) covers eight Count layouts. |
| [28 · Count](window28.md) | Production pipeline matched 12/45 selected readings. A separate experiment matched 42/45. Neither matched a complete warm trace. |
| [29 · COP2](window29.md) | A read-history hypothesis predicted the selected pairs in 39 captures, including nine earlier runs. The production model remains unresolved. |
| [30 · RSP](window30.md) | Pipeline matched 104/104 tasks per repetition, up from 50/104. Both the flag-read schedule and operand order matter. |
| [31 · RDP](window31.md) | AA selection corrected 25 discrepancies per repetition across 105 records. Both modes matched all 315 records from three repetitions. |
| [32 · DMA and VI](window32.md) | 288 non-timing DMA records agreed. All 36 timing records differed. Display reference capture remains open. |
| [33 · Cache](window33.md) | Six arithmetic contracts now specify the exact result for all 32-bit inputs. |

## Physical scope

One operator used the 8 MiB console, direct warm IPL3 reset and no
controller input. All 141 runs had distinct echoed nonces, manifests
and sealed captures. The 8,291 records include 114 experimental runs
(45 timer, 30 COP2, 27 RSP, nine graphics, three DMA), 26 positive
controls and one deliberate negative control. Only that negative
control triggered an assertion mismatch. Discovery records require
a separate comparison with software. Each capture used a three-second
wait. Image hashes, per-probe bounds and unresolved findings are in
the linked reports. Timing is UNPINNED. No physical cold run was used.
The capture process was released after the final positive control.

## Regression decisions

The [external inventory](validation/external.csv) and [system-test
matrix](validation/systemtest.csv) pin images, limits and verdicts.
The cold I_boot suites use NTSC 8 MiB and no input with each runner's
IPL3 or post-IPL3 entry. The 6,395-case pipeline quick image passed
at 1,188,371,343 steps. The two standalone COP0 hazards still fail.
The 16 matrix images overlap. Counts should not be added across suites.

Two additional matrix images, triangles-samples and triangles-samples1000,
went from 12/12 to 11/12. Both stop on the same draw. Their expected
colors use any of eight sample positions while their commands disable
antialiasing. The physical AA toggle and both independent renderers
support the new behavior. Keep the unmodified controls and both failures.
The original triangle guest still has 11 failures. Its RGBA, ordered
and clipped variants each have one.

Nine external pipeline images remain open. Two are NTSC CPU and CP1
timing. Six are InterruptVI, both VIScrollingBGDMA bit depths,
CoverageTest, RDRAMTest and RSPXBUSRDP. V073 conflicts with the warm
VNULL result. Default additionally fails VACC, VSAC and the three
VEXT images. These are bounded disagreements. A reference conflict
does not turn a failing guest into a pass.

## Proof and release checks

The public baseline was 18f8849. The integrated emulator source was
c7968af. Subsequent host-tool and documentation commits leave its
console crate tree unchanged. The release runner SHA-256 values are
`11f35609eca6ae1af330e349a029c1307469b6a7e696f5388874505a818201e5`
for nemu and
`5bd156e7c6f919a6fee531f977816d3c0dade7209409a0baca5d08311eebd165`
for rom. The warm diagnostic build is separate.

The [clean rebuild](validation/window34.json) replayed 8,592 modules per kernel across 12 crates.
Both antt-core kernels accepted the crate tree with SHA-256
`0883c3b2503756447b6d59ed8181c464a3d1b6e76b2f147dd58562953ca95829`.
The allowed logic axioms were Prim.Axiom.ac and Prim.Axiom.lem,
with native char, nat and string. No hardware axiom was added.
The [audit](../tools/verify_cleanroom/README.md) checks 766 functions
and rejected all 21 mutations. The initial audit missed a changed source anchor,
then classified two explicit omega failures as non-proof errors. The
corrected gate requires a diagnostic for the mutated theorem.
Use the [clean-room commands](window26.md#proof-and-regression-gates)
on a new checkout.

The integrated release passed the smoke programs and 135 host tests.
Both 64-mask software comparisons validated all 36,833,856 vectors.
The 25 rebuilt probe images reproduced all 100 cold and warm emulator
digests. The proof applies to the stated contracts. Full hardware
equivalence, including bus history, interrupts and reset behavior,
remains open.

## Next experiments

1. Repeat the timing outliers with independently varied refresh and VI
   phase. Measure Count and Cause together on both sides of the line.
2. Replay the same COP2 observer path on both targets. Set the prior
   bus words and t2 explicitly, then vary one independently.
3. Measure SP DMA busy transitions with a second independent clock
   source. Retain the matching byte-level and cache controls.
4. Capture field timing and unscaled scanout for the remaining display
   disagreements. Repeat the warm findings under controlled cold power.
