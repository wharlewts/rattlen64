<p align="center">
  <img src="assets/rattlen64-logo.png" alt="RattleN64" width="680">
</p>

# RattleN64

<p align="center">
  <a href="#how-close-are-we-to-a-11-proof">
    <img src="assets/proof-progress.svg" width="800" alt="20% estimated progress toward a 1:1 hardware proof. One milestone complete, two partial, two open.">
  </a>
</p>

**20% estimated proof progress** · One of [five equally weighted milestones](#how-close-are-we-to-a-11-proof) is complete. The rates below measure separate checks and do not add up to a hardware accuracy score.

| Check | Result | Pass or match rate |
|---|---:|---:|
| [Audited console crates](docs/window26.md#proof-and-regression-gates) | 12 / 12 | 100% |
| [Mutation checks](docs/window26.md#proof-and-regression-gates) | 20 / 20 | 100% |
| [Quick suite](docs/pipeline-validation.md), pipeline | 6,395 / 6,395 | 100% |
| [External images](docs/validation/external.csv), pipeline | 237 / 249 | 95.2% |
| External images, default | 235 / 249 | 94.4% |
| [Differential software vectors](tools/diff_fuzz/README.md), 64 masks | 36,833,856 / 36,833,856 | 100% |
| [Warm RSP schedules](docs/window24.md), pipeline | 19 / 19 | 100% |
| [Warm COP2 attempts](docs/window23.md), pipeline, complete records | 12 / 66 | 18.2% |
| [Warm timer attempts](docs/window22.md), pipeline, complete records | 0 / 42 | 0% |

The warm COP2 and timer probes target known discrepancies. A single differing field counts as a failed attempt. [See the full validation report](docs/window26.md).

## Overview

RattleN64 is a headless Nintendo 64 hardware model written in Rattle. Its 12 core crates use `#![total]`, integer soft-float and explicit contracts. The proofs cover program obligations and stated contracts. Hardware fidelity is a separate testing question.

The goal is a clean, self-contained N64 machine you can both prove properties about and actually run test ROMs on. Everything in `crates/` is pure plain data with no host I/O: VR4300i CPU, integer soft-float COP1, COP0 and 32-entry TLB, 16 KiB I-cache and 8 KiB writeback D-cache, RCP DMA engines, RSP scalar + 128-bit vector unit, RDP command/bounds tracking, PIF/Joybus/EEPROM, VI/AI timing, and a page-diff snapshot/rewind tape.

No copyrighted ROMs, BIOS dumps, or game files are included in this repo. Bring your own legally obtained ROMs or open-source homebrew test ROMs.

## Crates

- `crates/bits` - bitfields, sign extension, big-endian helpers, and integer IEEE-754 f32/f64 soft-float (with VR4300i flush-to-zero and exception rules)
- `crates/bus` - 4 MiB / 8 MiB RDRAM (out-of-bounds reads return 0), cartridge ROM, SP DMEM/IMEM, PIF RAM, IS-Viewer, and MMIO registers
- `crates/vr4300` - NEC VR4300i MIPS III 64-bit CPU, branch delay slots, and COP1 execution
- `crates/cop0_tlb` - COP0 control registers, 32-entry TLB, KSEG0/KSEG1/KSEG2/USEG translation, and exceptions
- `crates/cache` - 16 KiB direct-mapped I-cache (32 B lines), 8 KiB direct-mapped writeback D-cache (16 B lines), and `CACHE` ops
- `crates/rcp_dma` - MI interrupts and PI, SI, SP, and DP DMA engines with address footprint tracking
- `crates/rsp` - Reality Signal Processor scalar core and 128-bit vector unit
- `crates/rdp` - Reality Display Processor command decoder, DP status, and framebuffer/Z-buffer write bounds
- `crates/pif` - PIF RAM state machine, Joybus channel parser, standard N64 controller (`OSContPad`), per-port Controller Pak RAM, 4k/16k EEPROM, and CIC-6102 boot state
- `crates/vi_ai` - Video Interface scanline counter and Audio Interface 2-entry DMA FIFO accounting
- `crates/n64` - top-level `N64::power_on` and `N64::step` machine loop tying the subsystems together
- `crates/history` - 4 KiB page-diff snapshots, CRC-32/FNV-1a checks, exponential-thinning rewind `Tape`, and `.m64` v3 input parser

## How close are we to a 1:1 proof?

**We estimate that the project is about 20% of the way to an end-to-end hardware
equivalence proof.** This counts one complete milestone out of five,
weighted equally. It measures completed proof milestones. The effort required for each milestone varies. There is no measured percentage for equivalence to all N64 hardware.

| Proof milestone | Status | Evidence or work remaining |
|---|---|---|
| Verify the current Rattle model against its stated contracts | Complete for the audited revision | 12/12 crates, 765 functions, 20/20 mutation checks and 8,592 modules replayed per kernel |
| Specify observable hardware behavior independently | Partial | Define the reference state, allowed inputs, reset classes, undefined values and timing tolerances |
| Establish the reference against silicon | Partial | Reconcile timer, COP2 and rendering discrepancies and repeat selected probes from physical cold boot |
| Prove subsystem equivalence | Open | Relate the initial states and show each modeled transition preserves the reference relation |
| Compose a whole-console proof | Open | Cover interleaved CPU, RSP, RDP, DMA, interrupts and peripherals over all admitted execution traces |

The largest gap is the independent hardware specification. A contract can
be proved even when the modeled operation disagrees with a console.
For example, all current proof checks passed while the pipeline missed
the IP7 observation after a Count restore in [Window 22](docs/window22.md).

### Interpreting the results

The RSP change
improved the measured schedules from 10/19 to 19/19, with all 741
records matching over three warm repetitions per image. The broader
image scores stayed unchanged.

See [Window 26](docs/window26.md) for the audited revisions, hashes,
bounds, assumptions, release checks and remaining failures. The
[hardware and FPGA comparison](docs/reference-review.md) and
[source review](docs/window19-recommendations.md) describe independent controls.

- The [pinned upstream base suite](tools/nemu64_runner/README.md) passed 4,742 cases. The combined build passed 4,746 Base cases.
- The historical pipeline comparison cleared 1,483 of 1,485 failure occurrences (99.9%). Two standalone COP0 failures remain.
- All six systembench images completed. Pipeline timing was within 10% for all 34 measurements in the full benchmark. Some latencies were calibrated from this benchmark. The separate RSP slice lacks a hardware timing reference.
- [20 paired probes](tests/hw_probes/README.md) cover CP0, COP2, cache, timing, MI Repeat and COP1. The two reporting modes matched across 193 records.

### Open problems

Two NTSC timing images, four reserved RSP probes and six display or
memory images still fail with `--pipeline`. Default mode also fails VACC and VSAC. The experimental triangle tests also expose
a color-layout disagreement. Hardware timing and the COP2 latch model
remain unpinned. The engine is headless, with partial RDP rasterization
and no desktop audio or video output.

## Quick start

You need an `x86_64` Linux machine with the Rattle / ANTT toolchain (`rattle`, `antt`, `cargo-rattle`) on your `PATH`.

Check and prove all 12 crates:

```sh
make check
make prove
```

Run the per-subsystem smoke tests and host checks with Python 3.10 or newer.

```sh
make smoke
make runner-tests
```

Run a fresh-cache clean-room prove across everything (or run the full proof + mutation-kill audit):

```sh
make recheck
make audit
```

Build and run a test ROM directly:

```sh
(cd tools/nemu64_runner && cargo-rattle build --release)
./tools/nemu64_runner/target/release/nemu64_runner /path/to/nemu64-test.z64 2000000000 --pipeline
```

Omit `--pipeline` for the default timing model. The
[pinned matrix](tools/external_suites/README.md#pinned-cpu-and-rdp-matrix)
checks the image hashes, step limits and complete guest summaries.
With the pinned images built locally, run the 6,395-case suite with
`make pipeline-test SYSTEMTEST_ROMS=/path/to/roms`. Add `GROUP=everything`
to include historical failures and experimental diagnostics.

To build the freestanding C01-C10 VR4300i litmus ROM (requires `mips-linux-gnu-gcc`):

```sh
make -C tests/litmus_roms
```

More notes are in `docs/architecture.md`, `docs/n64-hardware-reference.md`, and `docs/rattle-toolchain-guide.md`.

## Credits

- Rattle and ANTT for the total-Rust compiler and proof checker
- `ratnes` and `glassbox` for the `#![total]` console crate and snapshot tape patterns
- N64brew wiki and the NEC VR4300 User's Manual for hardware documentation
- `thelemmy/nemu64-test`, `PeterLemon/N64`, `Dillonb/n64-tests`, `rasky/n64-systembench`, and `parallel-rsp` for the test suites and oracles

## License

MIT — see [LICENSE](LICENSE).
