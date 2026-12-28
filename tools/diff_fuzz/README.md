# `rattlen64` Parallel Differential Fuzzer (`tools/diff_fuzz`)

Multi-core randomized + edge-case bit-exact differential fuzzer cross-checking `rattlen64`'s formally verified Rattle crates (`crates/rsp`, `crates/bits`, `crates/vr4300`) against independent C/C++ reference implementations.

## Tracks

1. **Track 1 — RSP Vector Unit (`crates/rsp`) vs. `parallel-rsp` (`192,596` vectors, 64 VU opcodes)**
   - Compiles `rsp_oracle.cpp` directly against a local checkout of `parallel-rsp` (`rsp/vfunctions.cpp`, `rsp/reciprocal.cpp`, `arch/simd/rsp/rsp_core.cpp`).
   - Includes [reserved vector operations](rsp-reserved.md) and VNULL. The six unresolved external ROM failures are tracked separately.
   - Compares `vd[0..7]`, `acc_hi[0..7]`, `acc_md[0..7]`, `acc_lo[0..7]`, `VCO`, `VCC`, `VCE`, `div_in`, `div_out`, and `dp_flag` **bit-for-bit** across all `e = 0..15`, edge lanes (`0x0000`, `0x0001`, `0x7FFF`, `0x8000`, `0x8001`, `0xFFFF`), 48-bit accumulator corners, register aliasing (`vd == vs`, `vd == vt`, `vs == vt`), and exhaustive `(div_in, raw_in)` double-precision reciprocal/rsqrt corners.
2. **Track 2 — VR4300i COP1 `f32`/`f64` Soft-Float + Conversions (`crates/bits`) vs. C `<fenv.h>`/SSE2 + FTZ (`249,433` vectors, 40 ops)**
   - Compiles `fpu_oracle.c` with `gcc -O0 -frounding-math -fno-builtin -mfpmath=sse -msse2` and hardware `_mm_sqrt_ss`/`_mm_sqrt_sd`.
   - Fuzzes `ADD`/`SUB`/`MUL`/`DIV`/`SQRT`/`ABS`/`NEG` (`.S`/`.D`), `CVT.S.D`/`CVT.D.S`, `CVT`/`TRUNC`/`ROUND`/`CEIL`/`FLOOR` (`.W`/`.L` x `.S`/`.D`), `CVT.S/D.W/L`, and `C.cond.S`/`C.cond.D` (all 16 `cond = 0..15`) across all 4 rounding modes (`RN`/`RZ`/`RP`/`RM`) and both `FS=0` and `FS=1`, focusing on subnormals, binade boundaries and interior values (`-6144.0f`, `-4096.0f`, `-2048.0f`, `-1537.75f`), signed zeros, `±Inf`, SNaN/QNaN (`0x7FBF_FFFF`), and `INT32`/`INT64` conversion overflows.
3. **Track 3 — VR4300i Unaligned Load/Store & 64-bit ALU/Shift/Mul/Div (`crates/vr4300`) vs. `ares`/VR4300i C reference (`133,500` vectors, 37 ops)**
   - Compiles `cpu_oracle.c` implementing NEC VR4300 User's Manual / `ares` big-endian semantics.
   - Fuzzes `LWL`/`LWR`/`LDL`/`LDR`/`SWL`/`SWR`/`SDL`/`SDR` across all alignments `0..7` (including non-sign-extended upper 32 bits of `rt` and `r0` invariance), `DADDIU`/`DADDI`/`DADD`/`DADDU`/`DSUB`/`DSUBU` (including overflow exceptions), 32/64-bit shifts (`DSLL`/`DSRL`/`DSRA`/`DSLL32`/`DSRL32`/`DSRA32`/`DSLLV`/`DSRLV`/`DSRAV`/`SLL`/`SRL`/`SRA`/`SLLV`/`SRLV`/`SRAV`), and `DMULT`/`DMULTU`/`DDIV`/`DDIVU`/`MULT`/`MULTU`/`DIV`/`DIVU`.

## Usage

The runner copies `crates/{bits,bus,rsp,vr4300}` read-only into an isolated `/tmp/diff_fuzz_build_<pid>/` directory, compiles all 6 binaries there, executes all shards across worker processes, writes a JSON report, and removes the temporary build directory on exit:

```bash
python3 tools/diff_fuzz/run_diff_fuzz.py \
  --workers 16 \
  --parallel-rsp-dir /path/to/parallel-rsp \
  --report diff_fuzz_report.json
```

## Files

- `run_diff_fuzz.py` — Parallel differential fuzzer orchestrator, vector generators, and report writer.
- `rsp_oracle.cpp` / `rattle_rsp_fuzz.rt` — Track 1 (`parallel-rsp` C++ oracle & Rattle harness).
- `fpu_oracle.c` / `rattle_fpu_fuzz.rt` — Track 2 (C `<fenv.h>`/SSE2 FTZ oracle & Rattle harness).
- `cpu_oracle.c` / `rattle_cpu_fuzz.rt` — Track 3 (VR4300i/`ares` C oracle & Rattle harness).

## Repeat with different seeds

The default mask is zero. The runner XORs `--seed-xor` into the
original RSP, COP1 and CPU seed values and writes all three resulting
seeds into the JSON report. Keep one report per run. To reproduce a
specific run, use its mask and `rsp_per_op` value with the same sources
and toolchain. The revised synthetic COP1 operands preserve the number
of cases per operation but change the input stream. Historical COP1
digests apply only to the generator revision used for those runs.

```sh
reports=$(mktemp -d)
for mask in $(seq 0 15); do
  python3 tools/diff_fuzz/run_diff_fuzz.py --workers 8 \
    --parallel-rsp-dir /path/to/parallel-rsp --rsp-per-op 3000 \
    --seed-xor "$mask" --report "$reports/$mask.json" || exit 1
done
```

A mismatch exits 1 after writing the report. Infrastructure errors also
exit nonzero. If you specify `--build-dir`, supply a new directory name.
The runner removes the directory it creates unless you use `--keep-build`.
Store the reports outside this temporary build directory.

Each comparison uses `I_synthetic`, one operation per vector, no ROM,
no controllers and software oracles. The fixed edge cases repeat
between seeds. The total comparison count includes those repetitions.

### COP1 result scope

The arithmetic track compares result bits. It does not issue guest
instructions or check FCSR and exception delivery. For example, an
operation with a subnormal input can yield a normal product in the
value oracle while COP1 raises an exception before writing the result.
See the [single-instruction control](../../docs/window15.md#interrupt-masks-and-floating-point-inputs).

## Check a complete release run

Store one report per mask in a dedicated directory, using the default
3,000 RSP vectors per opcode and masks 0 through 63. Then run

```sh
python3 tools/diff_fuzz/check_masks.py "$REPORTS"/*.json
```

This checks the report contents independently of filenames. It rejects
missing or duplicate masks, changed track seeds, omitted opcodes, count
drift and recorded failures. The [per-opcode counts](release_counts.csv)
come from the Window 26 baseline and were checked on both complete
inventories. Keep the individual run exit codes and build and reference
hashes alongside the reports. The checker only validates the supplied data.

To compile the six binaries once for the complete release run, supply a
new report directory and keep the sources and reference checkout fixed.

```sh
python3 tools/diff_fuzz/run_diff_fuzz.py --workers 4 \
  --parallel-rsp-dir /path/to/parallel-rsp \
  --release-masks "$(mktemp -d)/reports"
```

The driver writes 64 reports and passes them to the same inventory
validator. A comparison mismatch preserves the report and lets the
remaining masks run. The final validation fails on any mismatch.
Infrastructure errors can stop the run early. Per-mask elapsed times
exclude the shared build. The original single-mask command still
includes the build in its elapsed time.
