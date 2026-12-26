# `rattlen64` Architecture

## 1. Design Overview

`rattlen64` is a standalone, formally verified Nintendo 64 hardware model written in total Rattle (`#![total]`, zero `unsafe`, zero `#[partial]`, zero axioms, zero host `f32`/`f64`) and checked with ANTT.

| Layer | Tooling | Role |
| --- | --- | --- |
| **Verified Hardware Model** | **Rattle (`.rt`) + ANTT (`.antt`)** | Pure transition system (`power_on`, `step`) across 12 `#![total]` crates covering VR4300i, COP0/TLB, integer soft-float COP1, I/D caches, RCP/DMA, RSP, RDP, PIF, VI/AI, and snapshot/rewind history |
| **Independent Proof Recheck** | **`antt` / `antt-core` + `maraca`** | Clean-room proof verification (`tools/verify_cleanroom/audit_proofs.py`) ensuring zero axioms, zero `sorry`/`admit`, zero `#[partial]`, and fresh-cache recheck |
| **Differential & ROM Conformance** | **External N64 Test Suites + Diff Fuzzer** | Validates bit-exact behavior against `nemu64-test`, `PeterLemon/N64`, `n64-tests`, `n64-systembench`, C01–C10 VR4300i litmus ROMs, and independent C/C++ CPU/FPU/RSP oracles |

---

## 2. Crate Architecture

All 12 crates under `crates/` are strictly game-independent, `#![total]`, zero-IO plain-data state machines:

```text
crates/
├── bits/        # Bitfields, sign-extension, big-endian helpers, integer IEEE-754 soft-float (f32/f64, FS/EV)
├── bus/         # Physical memory map (4/8 MiB RDRAM with zero OOB reads, MMIO regions, cartridge ROM)
├── vr4300/      # NEC VR4300i MIPS III 64-bit CPU, branch delay slots, COP1 FPU execution
├── cop0_tlb/    # COP0 system control registers, 32-entry TLB, KSEG0/KSEG1/KSEG2/USEG translation, exceptions
├── cache/       # 16 KiB direct-mapped I-cache (32 B lines) + 8 KiB direct-mapped writeback D-cache (16 B lines)
├── rcp_dma/     # MIPS Interface (MI) interrupts and PI/SI/SP/DP DMA engines and address footprints
├── rsp/         # Reality Signal Processor (scalar + 128-bit vector unit, DMEM/IMEM, accumulators)
├── rdp/         # Reality Display Processor command decoder, framebuffer/Z-buffer write bounds, DP status
├── pif/         # PIF RAM, Joybus channel parser, standard controllers (OSContPad), 4k/16k EEPROM, CIC boot state
├── vi_ai/       # Video Interface (VI) scanline timing and Audio Interface (AI) 2-entry DMA FIFO accounting
├── n64/         # Top-level pure transition system: power_on() and step() integrating CPU, caches, and RCP
└── history/     # Verified snapshot/rewind Tape (4 KiB page diffs, FNV/hash checks, M64 v3 controller parser)
```

---

## 3. Memory Coherence & Bus Model

The machine model separates cached CPU execution from uncached/DMA physical memory transactions:

- **Direct-mapped caches:** 8 KiB writeback D-cache (`512 × 16 B` lines) and 16 KiB I-cache (`512 × 32 B` lines), modeling `KSEG0` (cached) vs `KSEG1` (uncached) aliasing and MIPS `CACHE` instructions (`Hit_Writeback_D`, `Hit_Invalidate_D`, `Index_Writeback_Invalidate_D`, `Create_Dirty_Exclusive_D`, etc.).
- **Integer-modeled COP1 FPU:** All IEEE-754 single/double operations are implemented in pure integer arithmetic (`crates/bits`) with explicit rounding modes, MIPS III QNaN/SNaN bit conventions, and VR4300i `FCSR` flush-to-zero (`FS`) and exception-enable (`EV`) semantics.
- **RCP & DMA engines:** PI, SI, SP, and DP DMA engines operate directly against physical RDRAM, preserving exact cache-vs-DMA coherence hazards when software omits writeback or invalidation. VI and AI are modeled as read-only RDRAM consumers with pure register/scanline/FIFO accounting.

---

## 4. Repository Layout

```text
rattlen64/
├── crates/               # 12 formally verified #![total] Rattle hardware crates
├── tools/
│   ├── *_smoke/          # Per-subsystem Rattle smoke harnesses (CPU, TLB, coherence, RSP, RDP, PIF, VI/AI, history)
│   ├── rom_runner/       # Standalone ROM runner + PeterLemon suite harness
│   ├── nemu64_runner/    # nemu64-test runner (IS-Viewer / XLOG output)
│   ├── diff_fuzz/        # Parallel differential fuzzer (CPU, FPU, RSP vs C/C++ oracles)
│   ├── external_suites/  # External N64 test suite manifest & runner (PeterLemon, nemu64-test, n64-tests, n64-systembench)
│   └── verify_cleanroom/ # Clean-room proof & hygiene auditor (zero axioms, zero unsafe, fresh-cache ANTT recheck)
├── tests/litmus_roms/    # Freestanding MIPS VR4300i cache/DMA/FPU/TLB litmus ROM source (C01–C10)
└── docs/                 # Architecture, N64 hardware reference, and Rattle toolchain guide
```
