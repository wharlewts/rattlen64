# External N64 Hardware Conformance Suites (`tools/external_suites/`)

Unified staging catalog, ROM builders, and parallel `ProcessPoolExecutor` conformance runner for 4 independent open-source N64 hardware test suites.

---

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

Run `python3 tools/rom_runner/test_capture.py` after a release build to check DMA and RSP completion, field limits and RGBA5551 expansion on synthetic programs.
