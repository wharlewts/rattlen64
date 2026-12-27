# Experimental MUL tininess check

This branch changes only the FS-enabled, nonpositive biased exponent path
of MUL.S and MUL.D. The existing packer still handles all products with
FS disabled and all positive biased exponents. ADD, SUB, DIV, conversion,
instruction dispatch and FCSR commit logic are unchanged.

## Rule under test

Let the exact product lie below the smallest normal by a distance of
`x` subnormal ulps. In the binade immediately below that boundary, one
full-precision ulp is half a subnormal ulp. Round at full precision before
deciding whether the product is tiny.

* Nearest-even reaches the smallest normal for `x ≤ 1/4`. The tie goes
  to the even significand.
* Rounding outward reaches it for `x < 1/2`. At exactly `1/2`, the product
  is already representable at full precision with an extended exponent.
* A carry to minimum normal reports I. Otherwise the result flushes to
  signed zero or, for outward rounding, signed minimum normal with U and I.

The [specification](../crates/bits/specs/Lib.antt) compares the rounded
significand with twice the hidden-bit value. The implementation instead
checks guard, round and sticky thresholds. The [proofs](../crates/bits/proofs/Lib.antt)
connect the two for a normalized product. This is a model hypothesis.
The hardware evidence below covers only the sampled inputs.

## Warm calibration

These two handwritten probes used `I_boot:ipl3_warm_8mb`, Expansion Pak,
warm reset, no controller input, FS set, no enabled exceptions and four
rounding modes. Each run had a three-second capture bound and 36 operations
with 108 telemetry rows. No CPU-step horizon was imposed. Probe timing is
UNPINNED. The lab assumes separate cart input and output slots. There are
no additional probe axioms.

| ROM | SHA-256 |
| --- | --- |
| tinymuls | `eefaaa8dbd2fb9d8473a7f4cce466c704ce76fc2d8c49a7282db36bc013b7a5c` |
| tinymuld | `87aebf1b71b4e8d6c60e65915a34f3e780b456adb49b8d6773d279bd32e9cdd9` |

The operand pairs in each format were minimum normal times one half,
minimum normal times the predecessor of one, the successor of minimum
normal times the second predecessor of one, largest finite times two,
and one times two. The first four pairs used both signs of the first
operand. Each format ran three times. Comparing host helper output and
cause masks with sealed warm captures gave six mismatches per 36 cases
on `b17ca3b` and zero unresolved for the candidate in each run. These
are calibration cases. Repetition does not increase input coverage.

## Independent integer check

Run with a Rust compiler on PATH or set `RUSTC` explicitly.

```sh
python3 tools/verify_cleanroom/mul_boundary.py
(cd crates/bits && cargo-rattle prove --lib --no-cache -j 4)
```

The [host harness](../tools/verify_cleanroom/mul_boundary.py) uses u128
products to compute distances directly from two normal encodings.
For hidden-bit value `m` and encoding of one `one`, the pair
`(m+t, one-d)` gives `x = (2m² − (m+t)(2m−d)) / (2m)`.
The harness checks both signs, operand orders, FS settings and all four
rounding modes. It also checks the existing non-FS result and cause policy
as a regression constraint. No hardware claim is made for FS disabled.

Both precisions passed 394,464 checks each, including repeated inputs.
Lowering the binary32 nearest threshold by one caused 4,584 mismatches.
Raising the binary64 outward threshold by one caused 16. Both mutations
also broke explicit arithmetic proofs in the MUL helpers. The helper proof
and host comparisons do not establish complete instruction behavior or
replace whole-program and independent kernel replay.
