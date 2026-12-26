<p align="center">
  <img src="assets/rattlen64-logo.png" alt="RattleN64" width="680">
</p>

# RattleN64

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

## Where things stand

See the [verification report](docs/emulator-validation.md) for the exact builds, proof scope, emulator results and unresolved hardware questions.

What passes today:
- `nemu64-test` (`n64-systemtest` v3.0.0): 4,742 upstream subtests passed. The separate combined build passed 4,746
- `PeterLemon-N64` core CPU and CP1 suite: 123 of 125 ROMs pass (all 123 functional ROMs pass)
- `PeterLemon-N64` extra hardware ROMs (RSP, RDP, RDRAM, Interrupt, RCP): 50 of 65 pass (including `COP1FullMode`, `RDPTest`, and the core `RSPTest/CPU` and `RSPTest/CP2` suites)
- `n64-tests` (and `simpleboot`): all 52 ROMs pass (~3.2M instruction executions)
- `n64-systembench`: all 6 ROMs run cleanly to completion with zero exceptions
- [20 paired probes](tests/hw_probes/README.md) cover CP0, COP2, cache, timing, MI Repeat and COP1. Run `make -C tests/hw_probes run` after building the runner.
- `tests/litmus_roms/`: custom freestanding VR4300i C01-C10 cache, DMA, FPU, LL/SC, and TLB litmus ROM passes 10/10
- `tools/diff_fuzz/`: ~515k differential vectors across RSP VU (vs `parallel-rsp`), COP1 FPU (vs C `fenv`/SSE2), and VR4300i CPU (vs C reference) with 0 mismatches

What is still rough:
- [Optional suites](docs/emulator-validation.md#optional-suites-and-remaining-failures) reported 9 cycle failures, 5 COP0 hazard failures and 1,471 timing failures. Seven Compare cases were excluded.
- Cycle timing is not hardware-accurate yet. The 2 remaining core `PeterLemon-N64` failures are `CPUTIMINGNTSC` and `CP1TIMINGNTSC`, and `n64-systembench` passes functionally but does not yet hit real-N64 cycle counts within 30% (see `tools/external_suites/timing_roms_analysis.md`).
- 15 of the 65 extra PeterLemon ROMs (mostly reserved RSP opcodes and edge-case interrupt/DMA tests) still fail.
- RDP currently tracks commands and RDRAM write bounds rather than full pixel rasterization, so this is a headless hardware/verification engine, not a playable desktop emulator with video and audio output.

## Quick start

You need an `x86_64` Linux machine with the Rattle / ANTT toolchain (`rattle`, `antt`, `cargo-rattle`) on your `PATH`.

Check and prove all 12 crates:

```sh
make check
make prove
```

Run the per-subsystem smoke tests:

```sh
make smoke
```

Run a fresh-cache clean-room prove across everything (or run the full proof + mutation-kill audit):

```sh
make recheck
make audit
```

Build and run a test ROM directly:

```sh
(cd tools/nemu64_runner && cargo-rattle build --release)
./tools/nemu64_runner/target/release/nemu64_runner /path/to/nemu64-test.z64
```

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
