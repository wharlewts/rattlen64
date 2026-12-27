# Window 61 · Exact integer checks for finite ADD and SUB

At `663756dba283918cd003a066ea365bd0aba50a41`, all **4,065,536**
sampled results agreed on both the encoded value and the helper's
exception cause mask. All 12 isolated source mutations changed their
specified witness. This is bounded software evidence for four raw
helpers. No emulator code changed.

| Format | Ordered magnitude pairs | Checks | No cause | I | U + I | O + I | Mismatches |
|---|---:|---:|---:|---:|---:|---:|---:|
| Binary32 | 18,322 | 1,172,608 | 129,152 | 1,024,824 | 10,272 | 8,360 | 0 |
| Binary64 | 45,202 | 2,892,928 | 465,408 | 2,391,136 | 13,024 | 23,360 | 0 |

## Reproduction

From the repository root with Python 3.10+ and rustc supporting the
2021 edition, run

```sh
python3 -m unittest discover -s tools/window61
python3 tools/window61/check.py --pinned
python3 tools/window61/mutations.py --pinned
```

Omit `--pinned` to use the working tree. The historical replay requires
the Git object above. Both variants use the [Window 53 annotation
remover](../tools/window53/check.py) to compile temporary copies of
[lib.rt](../crates/bits/src/lib.rt) and [f64.rt](../crates/bits/src/f64.rt)
with overflow checks. The [driver](../tools/window61/driver.rs) calls
the actual add and subtract functions. It returns one little-endian
64-bit result and 32-bit cause mask per check. No dependencies are fetched.
The script exits nonzero for a mismatch or incomplete replay.

Tested with Python 3.12.3 and rustc 1.100.1. Both source selections
gave byte-identical sweep JSON. The default reports had SHA-256 values
`e81f3919079e5f6a9e77188fbb3e80e413c1f480042500b49de32aa7bd79a32c`
for the sweep and
`22c79f83a7731e2714255650854cea46fe42dc5b121648e6f200a4f1b9e0c14e`
for the mutation witnesses.

## Independent arithmetic and scope

The [oracle](../tools/window61/oracle.py) measures values in units of
the minimum positive subnormal, 2⁻¹⁴⁹ or 2⁻¹⁰⁷⁴. For fraction width
p, biased exponent e and fraction t, an unsigned normal has integer
magnitude (2ᵖ + t) × 2^(e−1). A subnormal has magnitude t. Apply signs,
add or subtract with unbounded Python integers, then divide by the
spacing of the resulting binade. The exact remainder selects the single
rounding decision. On a tie, the nearest mode chooses an even retained
significand. This avoids reusing the implementation's operand sorting,
sticky shifts, leading-zero count or guard bits.

Each ordered magnitude pair covers all four sign pairs independently,
ADD and SUB, nearest-even, toward zero, toward positive and toward
negative, each with FS off and on. The [corpus](../tools/window61/check.py)
includes both zeros, subnormal boundaries, every finite normal exponent,
cancellation within and across binades, half-ULP neighbors, rounding
carry and overflow. It adds 8,192 pseudorandom magnitude pairs per
width with seed 0x61ADD plus the width, then removes duplicates.
The JSON records source and ordered signed input hashes.

The exception policy is an explicit helper assumption. A nonzero tiny
sum of two nonzero operands sets U and I (0x3000), even when the value
is exact. The zero-operand shortcut returns no flags. For example,
binary32 0x00800001 minus 0x00800000 and 1 plus 0 (raw bit patterns,
FS off) both return 1. Only the former sets 0x3000. FS flushes tiny
values to signed zero except for directed rounding away from zero,
which yields signed minimum normal. Overflow uses O and I (0x5000)
and chooses infinity or maximum finite by sign and mode. The
[CPU dispatcher](../crates/vr4300/src/cop1.rt) can raise an unimplemented
exception on subnormal inputs before reaching these helpers.

An independent [six-bit test](../tools/window61/test_oracle.py) selects
the nearest or directed value from an explicit lattice. It agrees with
the generic oracle on all 50,176 cases for one sign bit, three exponent
bits and two fraction bits. That enumeration applies only to this
small format.

I_synthetic, no ROM (SHA-256 inapplicable), no controller, k = one
helper call per sample with zero CPU steps. No timing, boot or hardware
assumptions, no new proof axioms. The checks assume the translation,
compiler and integer runtime preserve the relevant semantics. Zero
unresolved mismatches within this sample. Unsampled pairs, nonfinite
inputs, CPU trap and register semantics, hardware flags and full-width
formal equivalence remain outside its scope.

## Mutation witnesses

Every [mutation](../tools/window61/mutations.py) is applied to one
temporary source copy. Each witness must first agree on clean code
and then produce a different value or flag packet on the mutant.
A missing source anchor, build failure or crash fails the run.
Inputs and outputs are hexadecimal. Each output includes bits and
cause. RM values 0–3 follow the order listed above.

| Mutation | Operation | A | B | RM | FS | Expected | Mutant |
|---|---|---|---|---:|---:|---|---|
| nearest-parity | ADD.S | 3F800000 | 33800000 | 0 | 0 | 3F800000 / 1000 | 3F800001 / 1000 |
| wide-sticky | ADD.D | 3FF0000000000000 | 0000000000000001 | 0 | 0 | 3FF0000000000000 / 1000 | 3FF0000000000000 / 0000 |
| alignment-tail | ADD.D | 3FF0000000000000 | 3CA0000000000001 | 0 | 1 | 3FF0000000000001 / 1000 | 3FF0000000000000 / 1000 |
| subtrahend-sign | SUB.S | 3F800000 | 40000000 | 0 | 0 | BF800000 / 0000 | 40400000 / 0000 |
| cancellation-sign | ADD.D | 3FF0000000000000 | BFF0000000000000 | 3 | 1 | 8000000000000000 / 0000 | 0000000000000000 / 0000 |
| flush | SUB.D | 0010000000000000 | 000FFFFFFFFFFFFF | 2 | 1 | 0010000000000000 / 3000 | 0000000000000001 / 3000 |
| tiny-cause | SUB.S | 00800001 | 00800000 | 0 | 0 | 00000001 / 3000 | 00000001 / 2000 |
| zero-shortcut-cause | ADD.S | 00000000 | 00000001 | 1 | 1 | 00000000 / 0000 | 00000000 / 3000 |
| rounding-carry | ADD.D | 3FFFFFFFFFFFFFFF | 3CA0000000000000 | 0 | 0 | 4000000000000000 / 1000 | 3FF0000000000000 / 1000 |
| overflow-limit | ADD.S | 7F7FFFFF | 7F7FFFFF | 1 | 0 | 7F7FFFFF / 5000 | 7F7FFFFE / 5000 |
| renormalize | SUB.D | 3FF0000000000001 | 3FF0000000000000 | 0 | 0 | 3CB0000000000000 / 0000 | 3CC0000000000000 / 0000 |
| directed-sign | ADD.S | BF800000 | B3800000 | 2 | 1 | BF800000 / 1000 | BF800001 / 1000 |
