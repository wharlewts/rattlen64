# Differential output audit

The two model builds produced **identical output bytes on all 192
streams**. Both differ from the existing COP1 software oracle on 2,930
comparisons. The ordinary release validator fails. No expected values,
seeds or acceptance criteria changed.

The baseline was `eddb5f65ad4388acdd1f2ada20dd9c8717bdd460`. The
cache candidate used the same four crates consumed by the harness
(`bits`, `bus`, `rsp`, `vr4300`). Its `dcache.rt` SHA-256 was
`4d18aaa58573b0c279f669ebe9d47d68263db1db3d7f10bea8d36ed814ba14d3`.
These vector tests do not exercise cache code. Use the separate cache
contracts and full-console ROM comparisons for cache coverage.

| Track | Comparisons | Model-to-model differences | Software oracle differences |
|---|---:|---:|---:|
| RSP vector unit | 12,326,144 | 0 | 0 |
| COP1 results | 15,963,712 | 0 | 2,930 |
| VR4300 integer | 8,544,000 | 0 | 0 |
| Total | 36,833,856 | 0 | 2,930 |

The [per-mask inventory](validation/mask-streams.csv) pins each input
and output stream by SHA-256. Every row uses I_synthetic with no ROM,
no controllers and one helper operation per vector. Masks 0 through 63
include repeated edge inputs. The comparisons assume the native compiler,
host arithmetic environment, harnesses and software references. No new
axioms or physical measurements were used. Flags and exception delivery
are outside the comparison. The 2,930 differing observations remain
unresolved against the software oracle.

## Eight distinct witnesses

[Warm console trials](cop1-boundary.md) subsequently matched the model on all eight input lines. The software comparison below is unchanged.

| Input line | Both current models | C oracle | Occurrences |
|---|---|---|---:|
| `ceil_w_d c1e0000000000001` | `80000000` | `7fffffff` | 467 |
| `cvt_w_d c1e0000000000001 0` | `80000000` | `7fffffff` | 452 |
| `cvt_w_d c1e0000000000001 1` | `80000000` | `7fffffff` | 482 |
| `cvt_w_d c1e0000000000001 2` | `80000000` | `7fffffff` | 467 |
| `round_w_d c1e0000000000001` | `80000000` | `7fffffff` | 482 |
| `trunc_w_d c1e0000000000001` | `80000000` | `7fffffff` | 452 |
| `mul_d 3fefffffffffffff 8010000000000000 0 1` | `8000000000000000` | `8010000000000000` | 64 |
| `mul_d 8010000000000000 3fefffffffffffff 0 1` | `8000000000000000` | `8010000000000000` | 64 |

Rebuilding the same COP1 harness with the earlier `bits` implementation
at `a4488aa2360dac96be1891a428f0feaf68ca8756`, the parent of `997a121`,
reproduced the C result on each of these eight distinct lines. That
earlier-build check covered just these witnesses.

* The conversion input equals −2³¹ − 2⁻²¹. The
  [C reference](../tools/diff_fuzz/fpu_oracle.c) checks the lower bound
  before rounding. Each listed operation rounds to −2³¹ in the
  [current implementation](../crates/bits/src/f64.rt), which checks
  range after rounding.
* The product is negative minimum normal times the predecessor of one,
  in nearest-even mode with FS enabled. Its magnitude is half a subnormal
  ulp below minimum normal. SSE2 first rounds to the minimum normal
  encoding. The model tests [tininess at full precision](experimental-mul-tininess.md)
  and returns signed zero.

## Reproduction

Use the same compiler and parallel-rsp checkout for the two builds.
The observed compiler was cargo-rattle 0.1.0-preview.3 at `5e4eded2ac55`.
In each source tree, use a fresh absolute build directory and retain it
with `--keep-build`. The seed-zero command exits 1 after reporting 52
COP1 differences. Check that it produced its report and all six binaries.

```sh
python3 tools/diff_fuzz/run_diff_fuzz.py --workers 4 --seed-xor 0 \
  --parallel-rsp-dir "$PARALLEL_RSP" --build-dir "$BUILD" \
  --report "$BUILD.json" --keep-build
```

Run the audit from the updated tree. It refuses different reference
binaries, differing model bytes or incomplete streams. With the pinned
results it writes both CSV files, prints the oracle difference count
and exits 1. Compare the CSV even when the command exits 1.

```sh
python3 tools/diff_fuzz/stream_audit.py --workers 4 \
  --baseline "$BASE_BUILD" --candidate "$CACHE_BUILD" --out "$NEW_OUT"
cmp "$NEW_OUT/streams.csv" docs/validation/mask-streams.csv
sha256sum "$NEW_OUT/differences.csv"
```

The full differences CSV, including zero-based vector positions, had
SHA-256 `8b64af7a68c1745932c11f762e5286ac646ae2859e05f3398e474bb72313de48`.
