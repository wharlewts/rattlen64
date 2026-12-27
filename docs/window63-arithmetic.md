# Window 63 • COP1 arithmetic contracts

All 32 distinct `f32_*` and `f64_*` helpers called directly by
[`cop1.rt`](../crates/vr4300/src/cop1.rt) have explicit result contracts.
This count covers two precisions, including the helpers that classify
operands before arithmetic. It excludes opcode decoding and register access.

| Family | Helpers | Contract scope |
| --- | ---: | --- |
| Classification and sign | 10 | NaN, signaling NaN, subnormal, absolute value and negation on raw encodings |
| Comparison | 2 | Condition bits for unordered, equal and less than, including signed zeros |
| Arithmetic | 10 | ADD, SUB, MUL, DIV and SQRT result encodings and returned cause masks |
| Precision conversion | 2 | S to D widening and D to S rounding with causes |
| Signed conversion | 8 | Word and long in both directions for S and D, including cause masks where returned |

The domain is a single pure helper call on its typed inputs. ROM identity,
boot state, controllers and instruction horizon do not apply. No host floating
point, console timing or game state enters these equations. The argument
depends on the compiler, the AnTT checker, its logic and proof kit, and the
chosen integer specification. A successfully checked contract establishes
agreement with that specification. Independent silicon validation and review
of the specification remain necessary.

## Reading the equations

The [single](../crates/bits/src/lib.rt) and
[double](../crates/bits/src/f64.rt) contracts split off exceptional encodings
and refer to [shared natural-number formulas](../crates/bits/specs/Lib.antt).
The [AnTT proofs](../crates/bits/proofs/Lib.antt) connect implementation
steps to those formulas. For example, division of infinity by signed zero
returns signed infinity with a clear cause mask. Division of a finite nonzero
operand by signed zero returns signed infinity with Z set. Window 57 records
the hardware probes for this distinction.

* `unit` is 2^23 for S and 2^52 for D. `exp64` adds 64 to the normalized
  biased exponent so even the smallest subnormal can use natural arithmetic.
  The reference uses the leading bit position of the fraction.
* `sum` orders operands by unsigned magnitude, aligns the smaller significand
  with a sticky bit, then adds or subtracts. Exact cancellation of nonzero
  operands yields negative zero only for rounding toward negative infinity.
  `product` forms the exact significand product before narrowing. `ratio`
  uses the quotient and a nonzero remainder test.
* For SQRT the step helpers establish `q² + r = N` and
  `q² ≤ N < (q + 1)²`. After scaling, `N` is the input to the 26-step
  helper divided by 4096 with integer truncation, or the input to the
  55-step helper multiplied by 2^46. This identifies the unique integer
  root used by `finite-root`. A nonzero remainder sets the sticky bit.
* `rounded` takes a significand `g` with three extra bits. Nearest-even
  uses `(g + 3 + (g / 8) % 2) / 8` with integer division. Directed modes
  select truncation or rounding up in magnitude according to sign.
  `finish` handles normal results, overflow and tiny results. The modeled
  tiny path reports U and I, while the separate zero-plus-subnormal
  bypass can flush without setting causes.
* `to-int` checks the rounded magnitude and distinguishes rejection by
  cause E. The word path admits the exact signed minimum. The modeled long
  output has a magnitude cap of 2^53 − 1. `from-long` accepts signed
  inputs in [−2^55, 2^55). These limits belong to the exception-returning
  helpers. Standalone convenience wrappers can have different behavior.

The instruction dispatcher can handle NaNs and subnormals before calling
these helpers. It separately selects rounding mode, updates FCSR, checks
exception enables and controls destination writes. These arithmetic proofs
alone do not establish those transitions or complete IEEE 754 conformance.

## Reproduction and negative controls

Run the following from the repository root in a configured proof environment.
Use a new output directory for each mutation run. The witness script also
needs a Rust compiler, selected by `RUSTC` if necessary.

```sh
(cd crates/bits && cargo-rattle prove --no-cache -j 4)
python3 -m unittest discover -s tools/verify_cleanroom -p 'test_transition_mutations.py'
python3 tools/verify_cleanroom/arithmetic_mutations.py
python3 tools/verify_cleanroom/transition_mutations.py /tmp/window63-controls
```

The last command checks the full transition suite. Three controls target
specific arithmetic proofs. T56 swaps the branch results to invert the
sticky bit while keeping the generated proof field name stable. T57 halves
the binary64 root input scale. T58 halves the binary32 division numerator.

| Control | Expected proof failure | Executable witness |
| --- | --- | --- |
| T56 | Remainder-to-sticky equation | SQRT.S of 4 |
| T57 | Scaled root and remainder equation | SQRT.D of 4 |
| T58 | Numerator shift and significand equations | DIV.S of 1 by 1 |

The classifier checks the failing proof location, tactic diagnostic and
crate verdict. Renamed fields, unrelated errors and tactic limits invalidate
the control. A tactic failure does not establish that the mutant is false.
The separate executable witnesses check the changed value or cause bits on
specific reachable arithmetic inputs. The release checks below cover the integrated build.

## Release checks

The [fresh audit](validation/window63.json) at `b17ca3b` verified
12/12 crates, 25/25 main mutations and 8,721 modules per kernel.
Both kernels accepted console tree SHA-256
`a24b8a5a775743277937ecdecad4a33c90e10981f7a45c846fa3e7c41da885dd`.
The allowed logical axioms are Prim.Axiom.ac and Prim.Axiom.lem,
with native char, nat and string. No hardware axiom was added.

The [inventory](validation/windows61-63.csv) records 826 postcondition
blocks on 312 of 787 functions. The remaining 475 have no explicit
postcondition. Coverage measures annotations. A partial contract counts
once, and a verified helper may implement a policy that disagrees with
hardware. The [tiny-result measurements](window62.md) show this directly.

The [supplemental run](validation/window63-mutations.json) rejected
12/12 mutations, including the three previously inconclusive probes.
See [independent executable witnesses](validation/window63-witnesses.json).
Both 249-image inventories and all seven system-test groups reproduced
[Window 58](window58.md), excluding wall time. The 64 masks passed all
36,833,856 software comparisons. All 100 previous emulator probe replays
matched. Nine external images still fail in each mode.
