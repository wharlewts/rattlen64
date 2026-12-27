# Synthetic VR4300 Count comparison

Run with trusted, locally supplied Linux x86-64 builds. The tested CEN64
[e0641c8](https://github.com/n64dev/cen64/tree/e0641c8452a3ae8edcd2bf4e46794bb4eaafc076)
configuration uses CMake Unix Makefiles, GCC and a GNU linker. Use GHDL
5.0.1 and the [MiSTer RTL at 5725381](https://github.com/MiSTer-devel/N64_MiSTer/tree/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl).
Keep external builds and generated VHDL outside the repository.

```sh
set -e
work=$(mktemp -d)
(cd tools/cpu_trace && cargo-rattle build --release)
cmake -S "$CEN" -B "$work/c" -G 'Unix Makefiles' -DVR4300_BUSY_WAIT_DETECTION=OFF
cmake --build "$work/c" -j4
python3 tools/cpu_diff/build_cen.py "$work/c"
python3 tools/cpu_diff/build_rtl.py "$MISTER" "$work/v"
python3 tools/cpu_diff/compare.py --pipeline tools/cpu_trace/target/release/cpu_trace \
  --cen "$work/c/diff_cpu" --work "$work/v" --out "$work/raw" > "$work/results"
diff -u docs/validation/window27.csv "$work/results"
```

Each SHA-256 identifies 32 big-endian instructions. I_synthetic, no ROM,
no IPL3, no controller, no added axioms. All tests enter cached KSEG0 at
80000b00 and require a marker write at b4c. The first 16 words match
[Window 22](../../docs/window22.md). Three NOPs replace output and return
instructions before the marker. Output fields are Cause.IP7 and the
Count value read by MFC0, sampled after the marker. Raw trace time units
and initial COP0 states differ. Compare register results by program,
never by raw row number.

* Rattle pipeline uses NTSC 4 MiB, Status 34000000 and at most 64 steps.
* CEN64 starts with Status 34000000, Config 7006e463 and a synthetic
  pipeline latch. Its 2,000-cycle budget includes cache stalls. The bus
  wrapper rejects writes and reads outside the image. Its CACHE Fill I
  handler aborts, so three layouts are explicitly unsupported.
* MiSTer runs 2,000 clk93 cycles at most. The bench supplies a savestate
  PC and disables boot Count compensation. The initial export has a
  bubble, then a zero PC for the first opcode. All 20 opcodes and the
  remaining PCs are checked. All 37 numeric warnings per run arose at
  time zero. The portable RAM models, zero multiplier (unused), clock
  phases, full-cycle completion pulse and read-only memory service are
  assumptions. The clock periods are scaled 24/16/12 ns. DDR delays
  of 4, 8 and 16 double-rate cycles are UNPINNED.

All eight layouts remain open for silicon equivalence. This harness
cannot certify boot behavior, arbitrary CPU programs or physical timing.
