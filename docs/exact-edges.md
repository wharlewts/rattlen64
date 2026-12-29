# Exact integer checks for two COP1 boundaries

On revision `8ee5ea3`, all 58,720,260 calls agreed on the returned bits
and helper exception mask. Zero mismatches remain in this comparison.
The [fixed C comparison](mask-streams.md) still fails on 2,930 rows.
The [warm console observations](cop1-boundary.md) cover 160 packets.
This larger host sweep supplies no additional silicon evidence.

| Helper | No cause | I | E | U and I |
|---|---:|---:|---:|---:|
| CVT.W.D | 4 | 5,242,878 | 3,145,730 | 0 |
| MUL.D | 64 | 17,825,664 | 0 | 32,505,920 |

## Reproduce

Run from the repository root with Python 3.10+ and Rust 2021 support.

```sh
python3 tools/diff_fuzz/exact_edges.py --jobs 1 2 4 6 --mutate
```

Each job uses one native process and one hashing thread. The default is
one job and no mutations. As in the cleanroom arithmetic witness tool,
the driver strips ghost imports, crate attributes and contracts from
temporary copies of the bits sources. It compiles the helper bodies and
[integer reference](../tools/diff_fuzz/exact_edges.rs) together with
overflow checks. This assumes the host projection preserves the Rust
bodies, rustc implements integer arithmetic correctly, and the rounding
and flag conventions below hold. Scope is `I_synthetic`, no ROM or
controller, k = one helper call, no axioms added, no theorem or timing
claim. Timing remains UNPINNED.

## Conversion interval

Every binary64 encoding in the closed interval [−2³¹−1, −2³¹] has
magnitude 2³¹ + n/2²¹ with integer n from 0 through 2²¹ inclusive.
Testing all four effective rounding modes gives 8,388,612 calls.

* RN accepts n ≤ 2²⁰ because the midpoint rounds to the even endpoint.
* RZ and RP accept n < 2²¹.
* RM accepts only n = 0.

Accepted conversions yield word `80000000` with I for nonzero n.
The others yield helper sentinel `7fffffff` with E. Fixed rounding
instructions select the corresponding effective modes. Instruction
decoding and ambient mode override are outside this sweep.

## Product grid

The [earlier boundary check](../tools/verify_cleanroom/mul_boundary.py)
samples tiny results. Here both sides of the transition are included.
Let M = 2⁵². Unsigned operand encodings M+t and 1023M−d give an exact
product of (M+t)(2M−d)/(2M) minimum subnormal units. For each t take
d = floor(2Mt/(M+t)) and its next three integers. The first product is
normal, the others tiny before rounding. All intermediate numerators
fit in 128 bits.

Use three ranges of 65,536 consecutive t values beginning at 0,
2²⁵−32,768 and floor(√(M/2))−32,768. With d = 2t the deficit is t²/M,
so the latter ranges bracket the quarter-unit and half-unit thresholds.
All four sign assignments, both operand orders, all four modes and
both FS settings give 50,331,648 calls.

For a normal product round to whole units and set I for a nonzero
remainder. For a tiny product first test whether rounding to half units
would carry into M. A carry returns M with I. Otherwise set U and I,
including for exact tiny products under this model. With FS clear round
the original rational to whole units. With FS set return M for rounding
away from zero in the sign's direction and zero otherwise. Preserve
the product sign throughout. This tests the
[experimental tininess rule](experimental-mul-tininess.md).

Two distinct ties help detect flag errors. At t = 2²⁵ and d = 2t,
RN carries on the half-unit lattice. At t = 0 and d = 1, the exact
product lies halfway between adjacent whole units and has no such
carry. Under RN with FS set the second case gives signed zero and U
plus I. With FS clear it gives signed M and the same causes.

## CPU delivery limits

Masks I, U and E are `1000`, `2000` and `20000` in hex.
[CPU exception handling](../crates/vr4300/src/cop1.rt) suppresses
destination writes on E. It also converts U to E if FS is clear or
either U or I is enabled. An enabled ordinary cause traps without adding
sticky flags. Otherwise the CPU writes the result and accumulates sticky
flags. Thus a returned sentinel or tiny helper value may never reach
the destination. This tool only exercises helpers.

## Integrity and sensitivity

Each lane uses its index modulo 64 to partition n and the range offset.
It emits 30 bytes per checked call, big endian, as three u64 words
(a, b, returned bits), u32 cause, u8 mode and u8 FS. Conversion uses
b = 0, FS = 0 and a zero-extended result. The SHA-256 of the 64 raw
lane digests in index order is
`4c3f0be79a3906bf77c66f84e4d6c68401e41eac25e8caae4d38bdf820757b56`.
The verifier checks this digest, lane lengths and count totals.

One DGX2 CPU pod run of the same x86-64 executable built with rustc
1.100.1 took 3.794, 1.930, 0.974 and 0.702 seconds for 1, 2, 4 and
6 jobs respectively, including hashing and excluding compilation.
All four streams matched. Each run repeats the same cases.

Six separate temporary helper mutations each triggered a concrete
lane-zero mismatch. These dropped the right operand sign, rejected
negative fractions before rounding, lost conversion I, excluded the
nearest carry tie, included the outward carry endpoint, or lost U on
flush. The last three produced flag differences even when the returned
bits agreed. The command prints the first witness for each mutation.
