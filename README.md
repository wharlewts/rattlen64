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

The opt-in `--pipeline` model passes **6,395/6,395** checks in the
unmodified quick suite. The earlier three-image run went from 1,485
failures to two. Both remaining failures depend on timer state in
standalone COP0. See the [pipeline validation report](docs/pipeline-validation.md)
for images, limits, order controls and unresolved results, and the
[earlier validation report](docs/emulator-validation.md) for the baseline.
See [Window 26](docs/window26.md) for the latest integration and hardware results, [the emulator and FPGA review](docs/reference-review.md) for the new RSP simulation, [Window 17](docs/window17.md) for earlier timing and rendering controls and [Window 16](docs/window16.md) for the proof replay.

- The upstream and combined base suites passed 4,742 and 4,746 checks respectively.
- The external inventory passed 237/249 images with `--pipeline` and 235/249 by default. Pipeline passes include 123/125 core PeterLemon tests, 55/65 extra tests and all 52 n64-tests boot variants.
- All six systembench images completed. Pipeline timing was within 10% for all 34 measurements in the full benchmark. Some latencies were calibrated from this benchmark. The separate RSP slice lacks a hardware timing reference.
- [20 paired probes](tests/hw_probes/README.md) cover CP0, COP2, cache, timing, MI Repeat and COP1. The two reporting modes matched across 193 records.
- [Differential tests](tools/diff_fuzz/README.md) matched 575,529 software reference vectors across RSP, COP1 and CPU.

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
