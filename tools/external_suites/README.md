# External N64 Hardware Conformance Suites (`tools/external_suites/`)

Unified staging catalog, ROM builders, and parallel `ProcessPoolExecutor` conformance runner for 4 independent open-source N64 hardware test suites.

---

## Checking coverage

The [cross-emulator issue corpus](../../docs/validation/emulator-issues.md)
links tracker reports to existing fixtures, new regressions and pending hardware
or game replays.
The [diagnostic wave runbook](../../docs/validation/diagnostic-waves.md) adds pinned SDK, memory, recovery, and RDP workloads and a two-mode bulk replay recipe.
The [finite Memtest matrix](../../docs/validation/troubleshooting-roms.md#finite-memtest-bank-and-pattern-matrix)
checks all 18 upstream patterns on samples from eight RDRAM banks and
verifies data restoration in both execution modes.

The generator reads core image metadata from `peterlemon_core.csv` unless
a local `tests/peterlemon_catalog.json` overrides it. It warns on missing
core images and lists their paths under
`summary.peterlemon_disk_inventory.missing_core_roms`. Check that list
before comparing scores across runs. The CSV contains no image data.

Use `status_counts` to distinguish guest outcomes from reference or runner
errors. The aggregate `total_fail` remains available for compatibility.
Malformed or unsupported reference PNGs can affect individual cases.
Preserve the original image and inspect the diagnostic before interpreting
a mismatch as a console defect.

## Supported Suites Summary

No ROM binaries are committed to this repository (ignored by `.gitignore` via `*.z64`, `*.n64`, `*.v64`). Clone or build the upstream open-source test suites locally, generate `suite_manifest.json` with `generate_manifest.py`, and run `run_external_suites.py`.

| # | Suite | Upstream Repo | Staged ROMs | Subtests / Vectors | Pass/Fail Detection | Default Runner |
| --- | --- | --- | ---: | --- | --- | --- |
| 1a | `peterlemon` (core) | `PeterLemon/N64` | **125** | 125 ROMs (`CPUTest/` + `CP1/`) | 8×8 Green `PASS` / Red `FAIL` framebuffer decode + ref PNG | `rom_runner` |
| 1b | `peterlemon_extra` | `PeterLemon/N64` | **65** | `COP1FullMode` (1), `RSPTest` (56), `RDPTest` (2), `RDRAMTest` (1), `Interrupt` (3), `RCP` (2) | Green `PASS` / Red `FAIL` + ref PNG pixel match | `rom_runner` |
| 2 | `nemu64` | `thelemmy/nemu64-test` | **1** | 118+ subtests (`n64-systemtest v3.0.0`) | EMUX `XLOG` / IS-Viewer + `XIOCTL_EXIT` (`emux_exit`) | `nemu64_runner` |
| 3 | `n64-tests` (+ `simpleboot`) | `Dillonb/n64-tests` (built with `ARM9/bass` + `chksum64`) | **26** (+ **26** simpleboot = **52**) | **722,800** base case vectors (**3,196,000** instruction executions) across `basic` + 25 exhaustive ALU/shift ROMs | `320×240` RGBA32 framebuffer (`"Passed all tests!"`) + `$r30 == -1` + `halt=self_loop` | `rom_runner` |
| 4 | `n64-systembench` | `rasky/n64-systembench` (built with `mips-linux-gnu-gcc -mabi=n32`) | **6** (1 full + 5 slices) | **34** `main.c` hardware timing benchmarks + **1** `rsp_bench.S` RSP benchmark (**35 active**) | IS-Viewer (`0xB3FF_0020` / `0xB3FF_0014`) + RDRAM sentinel `0x53595342` at `0xA03F_FF00` + `emux_exit` | `nemu64_runner` |

---

## Files in `tools/external_suites/`

- [`run_external_suites.py`](run_external_suites.py) — Parallel conformance runner (`concurrent.futures.ProcessPoolExecutor`) with structured JSON report output.
- [`build_systembench.py`](build_systembench.py) — Reproducible freestanding VR4300i (`-mabi=n32`) builder compiling unmodified upstream `rasky/n64-systembench/src/main.c` + 5 subsystem slices (`rdram`, `rcp_io`, `pi`, `si_joybus`, `rsp`) into `.z64` ROMs with IPL3 loader and CIC-6102 checksum.
- [`generate_manifest.py`](generate_manifest.py) — Generates `suite_manifest.json` with SHA-256 digests from your local test-suite checkouts.
- [`timing_roms_analysis.md`](timing_roms_analysis.md) — Cycle-accurate VR4300i pipeline notes on `CPUTIMINGNTSC.N64` and `CP1TIMINGNTSC.N64`.

---

## Running the Conformance Suites

```bash
# 1. Generate suite_manifest.json from your local checkouts
python3 tools/external_suites/generate_manifest.py \
  --refs-root /path/to/refs \
  --rattlen64-root . \
  --out tools/external_suites/suite_manifest.json

# 2. Run n64-tests + n64-systembench in parallel
python3 tools/external_suites/run_external_suites.py \
  --suite n64-tests,n64-systembench \
  --workers 16 \
  --json-out /tmp/external_suites_report.json

# 3. Run all 4 core suites (peterlemon + nemu64 + n64-tests + n64-systembench)
python3 tools/external_suites/run_external_suites.py \
  --suite core \
  --workers 16 \
  --json-out /tmp/core_suites_report.json

# 4. Run the 65 additional PeterLemon RSP/RDP/RDRAM/Interrupt hardware test ROMs
python3 tools/external_suites/run_external_suites.py \
  --suite peterlemon_extra \
  --workers 16

# 5. Enforce strict +/-30% hardware timing accuracy on n64-systembench
python3 tools/external_suites/run_external_suites.py \
  --suite n64-systembench \
  --strict-timing
```


## Run the Rasky PI DMA regression

The opt-in `rasky-pi-dma` suite runs a public homebrew test with timing,
data, and register observations captured on a physical N64. Stage the [pinned
upstream fixture](https://github.com/rasky/n64_pi_dma_test/tree/fea460b063f6f3069c67ff8c6c200455f2224db0)
in a separate staging root so the published 249-image inventory remains reproducible.

```sh
pi_suite_root=$(mktemp -d)
pi_fixture_dir="$pi_suite_root/tests/external_suites/roms/rasky-pi-dma"
mkdir -p "$pi_fixture_dir"
curl -fL https://raw.githubusercontent.com/rasky/n64_pi_dma_test/fea460b063f6f3069c67ff8c6c200455f2224db0/pi_dma_test.z64 \
  -o "$pi_fixture_dir/pi_dma_test.z64"
python3 tools/external_suites/generate_manifest.py \
  --rattlen64-root "$pi_suite_root" --out "$pi_suite_root/manifest.json"
(cd tools/nemu64_runner && cargo-rattle build --release)
python3 tools/external_suites/run_external_suites.py \
  --manifest "$pi_suite_root/manifest.json" --suite rasky-pi-dma \
  --json-out "$pi_suite_root/default.json"
python3 tools/external_suites/run_external_suites.py \
  --manifest "$pi_suite_root/manifest.json" --suite rasky-pi-dma --pipeline \
  --json-out "$pi_suite_root/pipeline.json"
```

The manifest generator and suite runner verify the pinned ROM hash. A pass requires all
64 offset blocks, an explicit guest success summary and a runner exit at
the step budget. The guest stops timing checks after eight timing
failures. That cutoff still fails the suite. Incomplete guest output
is a runner or fixture error. Increase `--cycles` and, if needed,
`--timeout` when testing a timing change that runs past the original
budget. The fixture repeats timing checks four times per vector until
the cutoff, then uses one run. The normal-runner baseline reached the
timing cutoff in both modes. [Baseline evidence](../../docs/validation/pi-dma-suite-baseline.json)

## Reproduce the 249-image inventory

```sh
python3 tools/external_suites/run_external_suites.py \
  --manifest tools/external_suites/suite_manifest.json \
  --suite all --pipeline --workers 8 \
  --require-inventory docs/validation/external.csv \
  --json-out /tmp/external-pipeline.json
```

Use `--suite all` to include every suite in the manifest, including
the 26 simpleboot variants. Omit `--pipeline` to repeat the default run.
The optional inventory check rejects missing, extra or duplicate IDs,
changed ROM or PNG hashes, changed detection methods and different step
limits. It ignores the recorded verdicts. The runner hashes the local
files and scores each guest again. A run with failures exits nonzero.
The [published reports](../../docs/pipeline-validation.md) list the
open failures. All 52 n64-tests images need the success message, an
all-ones register 30 and the terminal self-loop. Timing images also
require complete [digit capture](timing_roms_analysis.md).

## Pipeline step limits

Regenerate the manifest to enable the 180 million step limit for the six PeterLemon timer and VI ROMs under `--pipeline`. The default stays at 90 million steps without that flag. The pipeline increments Count every two PClocks. For example, the four waits in `ExceptionCompareDisabled` require 134,217,728 PClocks before setup and display work.

A positive `--cycles` value overrides both limits. Manifests without `pipeline_cycles` keep their existing `default_cycles`. Each JSON result records the selected `step_budget`.

## Reading systemtest results

Regenerate older manifests to use the 500 million step default for nemu64-test. The previous 200 million step budget ended before the full base suite completed. The runner requires one complete category summary and one subsequent EMUX exit. It reports failed and total counts per category, rejects incomplete logs and propagates process errors. A benchmark with no timing measurements fails under `--strict-timing`.

Run the parser regressions without ROMs using `python3 -m unittest discover -s tools/external_suites`.

## RSP slice protocol v2

Rebuild the benchmark ROMs with `python3 tools/external_suites/build_systembench.py --src /path/to/n64-systembench` and regenerate the manifest. The earlier RSP slice set single-step mode and could report completion after one instruction. Its output is rejected.

The v2 slice reports `SP_STATUS` after the microcode halts. The checker requires HALT and BROKE with single-step clear, a positive Count measurement and a consistent pair of 24-bit DP clock samples. Pipeline runs also require a nonzero DP clock delta. The default model advances this clock on DP commands only. The slice has no independent timing target, so `--strict-timing` continues to fail it even on successful completion.

## VI reference geometry

The framebuffer runner reports the live VI control, width, video windows and scale registers as `VI_GEOMETRY`. Native PNG comparisons still check the entire framebuffer. A vertically doubled reference must match both copies of every row.

For a different display size, the checker accepts only unambiguous progressive RGBA32 geometry with zero subpixel offsets, an exact source stride and an integral number of active rows. It compares the VI active area directly or maps it to the full horizontal video span and twice the allocated height by sampling pixel centers. Every reference RGB pixel is checked exactly. Unsupported dimensions, downscaling, missing register data and color differences fail the comparison. This checks framebuffer content and display dimensions. VI filtering, coverage reconstruction and frame phase remain unresolved.

### Diagnostic captures

After the five positional arguments to `rom_runner`, use `--vi-field N` to stop at the first instruction boundary at or beyond positive VI field number N. This overrides the early self-loop and Y-scale stopping rules. The step budget still applies. If the target is missed, the runner emits `ROM_ERROR` without writing a frame.

Use `--vi-rgba` to read the live VI origin and format, expanding RGBA5551 into RGBA8888 or preserving RGBA8888. The requested width must equal the VI stride. This diagnostic does not emulate coverage or display filtering. Both flags work with `--pipeline`. The external suite uses neither flag, so alternate phase and pixel format experiments cannot change its strict results.

Use the [field sequence and display controls](../../docs/video-diagnostics.md)
to compare the counter transition, DMA data, scroll wrap and active
display raster. These checks report PNG differences separately.

Run `python3 tools/rom_runner/test_capture.py` after a release build to check DMA and RSP completion, field limits and RGBA5551 expansion on synthetic programs.

## Pinned CPU and RDP matrix

Use a trusted checkout of n64-systemtest revision
`f53165dafa82e8fccf516527f797e8a7a9e4988d` with its Rust toolchain,
`nust64` and locked dependencies cached locally. The builder uses
`cargo run --offline --locked --release` in disposable source copies.
It verifies each binary against the SHA-256 in
[systemtest_matrix.py](systemtest_matrix.py). No ROM is distributed.

```sh
(cd tools/nemu64_runner && cargo-rattle build --release)
matrix=tools/external_suites/systemtest_matrix.py
runner=tools/nemu64_runner/target/release/nemu64_runner
work=$(mktemp -d)
python3 "$matrix" --build-from /path/to/n64-systemtest --roms "$work/roms" --group everything
python3 "$matrix" --runner "$runner" --roms "$work/roms" --out "$work/quick"
python3 "$matrix" --runner "$runner" --roms "$work/roms" --out "$work/all" --group everything
```

The default `quick` group includes Base, Timing, Cycle, CP0-hazards and
Poorly-understood-quirk. The other groups are useful for checking order
dependence or reproducing old failures.

| Group | Contents |
| --- | --- |
| combined | Same source without the five quirk cases |
| quirks | Only the five quirk cases |
| historical | Cycle, standalone COP0 hazards and Timing with seven Compare cases excluded |
| controls | All Timing cases, standalone COP0 with Compare restored after Count writes, Base plus COP0 |
| experimental | Full quick suite with experimental triangles, isolated triangle tests and an RGBA diagnostic |
| triangle-controls | Four separate diagnostics for Y ordering, edge clipping and sample coverage |
| everything | Every image above, including quick |

The runner always requests pipeline timing and checks acknowledgement,
category totals, failure lines, step bounds and a single clean EMUX exit.
An interrupted run leaves an incomplete entry. A completed group with
any failed test exits nonzero. The historical, experimental and
triangle-controls groups retain [known failures](../../docs/pipeline-validation.md). Changes to
the test list, packing, generated coordinates or CPU reference are
restricted to the explicitly labeled diagnostics. Rebuild the full
image directory before using `everything` with the expanded matrix.

With two archived directories containing `HWDIFF_INPUT_SHA256` and
`HWDIFF_RUNNER_EXIT` records, compare repeated failure labels per image.

```sh
python3 tools/external_suites/compare_matrix.py /path/to/baseline /path/to/experiment "$work/all"
```

## Capture and inventory checks

Regenerate the manifest after changing images or reference files. Each
result records the actual ROM SHA-256. Schema 1.1 distinguishes single
and double precision fractal IDs and pins available PNG digests. Stale
inputs cause errors before the guest starts.

Exact PNG checks use `--vi-filter` for the live VI format. In RGBA32
antialiasing modes 0 and 1, this applies a six-neighbor coverage filter.
It leaves fully covered pixels unchanged. The raw `--vi-rgba` diagnostic
remains available. Neither option models hidden RGBA16 coverage bits,
divot processing or gamma. No reference comparison searches across
fields, crops or offsets to improve the score.

## RDRAM range control

The original RDRAMTest uses NOR with all ones. A zero read beyond
installed memory therefore looks like a successful write. To compare
with a nonzero pattern, run this diagnostic on a temporary copy.

```sh
python3 tools/external_suites/rdram_control.py \
  --rom /path/to/PeterLemon-N64/RDRAMTest/RDRAMTest.N64 \
  --runner tools/rom_runner/target/release/rom_runner
```

The script verifies the original image and PNG, changes one instruction
to XOR in memory, verifies the new image digest and compares every pixel
in both modes. It requires the original NOR run to take longer and miss
the reference while the XOR run matches. Identical frames invalidate
the contrast. This experiment stays outside the suite.
The original image and PNG stay untouched. The synthetic boundary test
in `tools/rom_runner/test_capture.py` independently writes a nonzero
word to addresses on either side of the 8 MiB limit.

## Window 16 controls

Pass `--require-inventory docs/validation/external.csv` to both
`generate_manifest.py` and `run_external_suites.py` for the full checkout.
The generator checks the inventory before writing. A missing suite
must be investigated before comparing totals.

Use the [timer boundary procedure](../../docs/timer-boundary.md) with
`--timer-trace` on `timer_grid.py` to record up to 256 events per point.
For a single guest, append `--pipeline --timer-trace` to the runner
command. The trace goes to stderr.

To separate framebuffer copying from coverage filtering, run

```sh
python3 tools/external_suites/coverage_control.py \
  --folder /path/to/PeterLemon-N64/RCP/VI/CoverageTest \
  --runner tools/rom_runner/target/release/rom_runner
```

The script checks four input digests and compares source and output bytes
in both modes. A successful diagnostic can still report pixel mismatches.
See [Window 16](../../docs/window16.md) for the unresolved differences.

## Window 17 controls

Build the pipeline-capable runner and supply the pinned
`cop0hazard_only.z64` and `count-last.z64` from the
[order experiment](../../docs/validation/timer-order.csv). Choose a
new output directory. The driver keeps both original images intact.
It writes the Compare instruction to temporary copies only.

```sh
python3 tools/external_suites/timer_order.py \
  --roms /path/to/probes --runner tools/nemu64_runner/target/release/nemu64_runner \
  --out /tmp/order-run
```

Exit zero means all eight outcomes matched the predictions, including
the expected guest failures. Check `summary.json` for the observed
Cause pairs, steps, hashes and IP7 transitions.

An independent ROM-free control uses GHDL with VHDL-2008 and a local
[N64_MiSTer checkout](https://github.com/MiSTer-devel/N64_MiSTer/tree/5725381706e0710c1eb6d38b46f6675fc05a12ce).
Run `python3 tools/external_suites/rtl_timer.py /path/to/N64_MiSTer`.
The script checks all five source hashes, substitutes a zero output for
the unused TLB RAM, and simulates COP0 in a temporary directory. Output
columns are rising edge, destination register (zero for no write), data,
Count and Compare in hex, IP7 and IRQ. See [the report](../../docs/window17.md)
for assumptions and the separate [VI pattern checks](../../docs/rdp17.md).

Add `--compare-boot-count` to repeat those 86 edges with first-write
calibration enabled. The [Window 27 source checks](../../docs/window27-reviews.md)
also cover MiSTer instruction tags and isolated CPU paths from external
ares and CEN64 checkouts. All three probes run without ROMs.

## Replay the 242 runner comparisons

[The paired inventory](../../docs/validation/runner-pairs.csv) records the
SHA-256 of the ROM, raw stdout and full framebuffer, plus dimensions,
requested budget, observed steps and halt reason. The two historical
executables agreed on these bytes. To check a fresh release build against
those observations, use the same staged images as the external suite.

```sh
(cd tools/rom_runner && cargo-rattle build --release)
python3 tools/external_suites/verify_runner_pairs.py \
  --manifest tools/external_suites/suite_manifest.json \
  --runner tools/rom_runner/target/release/rom_runner \
  --workers 4 --out "$(mktemp -d)/pairs"
```

The verifier uses the paired limits, including 20 million steps for
RDRAMTest. The broader external suite gives that image 900 million steps
and uses VI filtering for some other images. These are separate checks.
The paired run uses I_synthetic, NTSC 8 MiB post-IPL3 state, neutral
controller input without updates and the default UNPINNED clock model.
It excludes pipeline mode and the seven nemu64_runner images. A matching
replay checks deterministic output only. It adds no theorem or axiom and
does not resolve any discrepancy with silicon.

The output directory contains a manifest and one JSON line per case in
`results.jsonl`. The command exits nonzero on mismatches or errors. The
ordinary external suite also records `stdout_sha256` before text parsing
and `frame_sha256` for captured framebuffer bytes. Compare like modes,
images, detection methods and step budgets when reviewing changes.
