# Nintendo 64 Hardware Reference & Silicon Litmus Matrix

## 1. Core Architectural Parameters (VR4300i + RCP)

| Subsystem | Specification | Verification Notes |
| --- | --- | --- |
| **CPU** | NEC VR4300i (MIPS III 64-bit, big-endian), **93.75 MHz** | 5-stage pipeline, branch delay slots, `C0_COUNT` increments at **46.875 MHz** (CPU/2; 32-bit wrap ~91.6 s) |
| **RCP** | SGI Reality Coprocessor (RSP + RDP), **62.5 MHz** | Clock ratio VR4300 : RCP = **3 : 2** |
| **I-Cache** | **16 KiB** direct-mapped, **512 × 32 B** lines | Tracks `CACHE` invalidation ops |
| **D-Cache** | **8 KiB** direct-mapped, **512 × 16 B** lines, writeback | Direct-mapped index `(addr >> 4) & 0x1FF`; dirty lines racing DMA are tested in C01–C07 |
| **COP1 FPU** | IEEE-754 single/double + VR4300 quirks | Supports `FCSR` flush-to-zero (`FPCSR_FS`) and exception enables (`FPCSR_EV`); modeled in integer soft-float |
| **RDRAM** | **4 MiB** base + **4 MiB** Expansion Pak (9-bit RDRAM) | Out-of-range reads (>8 MiB) return `0` (no mirroring, per `nemu64-test`). 9th bit used for AA/Z-buffer |
| **Memory Segments** | `KSEG0` (`0x80000000`, cached) / `KSEG1` (`0xA0000000`, uncached) | Both alias physical `0x00000000–0x1FFFFFFF` (e.g. `0x8024D240` ↔ `0xA024D240` ↔ phys `0x0024D240`) |
| **DMA & Bus** | PI (Cart ↔ RDRAM), SI (PIF/Joybus ↔ RDRAM), SP (DMEM/IMEM ↔ RDRAM), DP (RDP → RDRAM) | VI & AI are read-only RDRAM consumers. DMA requires 16 B line discipline (`osWritebackDCache` before RDRAM→dev; `osInvalDCache` before dev→RDRAM) |
| **Boot / Reset** | PIF-NUS + CIC-NUS (`0x80371240` header; CIC-6102 seed `0x3F`) | Warm reset (pre-NMI → 500 ms grace → NMI) does not reset RCP; RDRAM persists across reset |

---

## 2. Reference Real-N64 Silicon Cycle Timings

Typical hardware timings measured with `n64-systembench` on physical NTSC N64 + Expansion Pak hardware:

| Operation | Typical Cycles | Clock Domain / Notes |
| --- | ---: | --- |
| Uncached RDRAM read (U8 / U16 / U32) | **~34** | CPU cycles |
| Uncached RDRAM read (U64) | **~37** | CPU cycles |
| Uncached RDRAM 16 B seq / rand | **~134** | CPU cycles |
| Uncached RDRAM banked | **~135** | CPU cycles |
| RCP I/O register read | **~24** | CPU cycles |
| PI DMA (Cart SDRAM, 8 B) | **~195** | RCP cycles |
| PI DMA (Cart SDRAM, 128 B) | **~1,593** | RCP cycles |
| PI DMA (Cart SDRAM, 1 KiB) | **~12,167** | RCP cycles |
| PI DMA (Cart SDRAM, 64 KiB) | **~777,750** | RCP cycles (~5.0 MB/s) |
| PI I/O Read / Write | **~144 / ~134** | RCP cycles |
| SI DMA write (RAM / ROM) | **~4,040 / ~2,145** | RCP cycles |
| Joybus (1 controller poll) | **~38,315** | RCP cycles |

---

## 3. VR4300i Cache, DMA, FPU & TLB Litmus Matrix (C01–C10)

The freestanding litmus ROM in `tests/litmus_roms/` is written in handwritten MIPS III assembly (`-march=vr4300 -mfix4300`) targeting a synthetic physical D-cache line (`0x0024D240–0x0024D24F`, D-cache index `292` / `0x124`):

| ID | Litmus Test | What It Validates |
| --- | --- | --- |
| **C01** | Stale D-cache vs `KSEG1` uncached write | Confirms dirty/cached D-cache line does not silently observe uncached RDRAM updates |
| **C02** | `Hit_Writeback_D` over `KSEG1` update | Confirms dirty line writeback commits cached data to RDRAM |
| **C03** | `Hit_Invalidate_D` drops dirty line | Confirms invalidation discards dirty cache contents without writeback |
| **C04** | `Create_Dirty_Exclusive_D` | Verifies line allocation without RDRAM fill/merge |
| **C05** | Same-index D-cache eviction (`+0x2000`, index `292`) | Confirms conflict eviction writes back dirty line to RDRAM |
| **C06** | Non-coherent PI DMA vs dirty D-cache | Verifies hardware hazard when PI DMA writes under a dirty cached line |
| **C07** | Bracketed PI DMA with `Hit_Invalidate_D` | Verifies clean DMA transfer visibility after proper invalidation |
| **C08** | VR4300i FCSR FTZ + subnormal input trap + QNaN | Verifies `FPCSR_FS`, `FPCSR_EV`, subnormal input `FPE` (`E=1`), and canonical MIPS QNaN `0x7FBF_FFFF` |
| **C09** | TLB write + `KUSEG` translation | Checks virtual indices 36 and 292 mapping to the same physical line |
| **C10** | Delay-slot `SYSCALL` and `LL`/`SC` | Checks BD/EPC and reservation cancellation across ERET |

---

## 4. Authoritative External References

- **N64brew Wiki:** https://n64brew.dev/wiki/Main_Page (`VR4300`, `Memory_map`, `Reality_Coprocessor`, `Reality_Signal_Processor`, `Reality_Display_Processor`, `RDRAM_Interface`, `MIPS_Interface`, `Peripheral_Interface`, `Serial_Interface`, `Video_Interface`, `Audio_Interface`, `PIF-NUS`, `CIC-NUS`, `Joybus_Protocol`)
- **NEC VR4300 User's Manual (`U10504EJ7V0UMJ1`):** https://datasheets.chipdb.org/NEC/Vr-Series/Vr43xx/U10504EJ7V0UMJ1.pdf
- **MiSTer N64 FPGA RTL (VHDL):** https://github.com/MiSTer-devel/N64_MiSTer
- **Primary Test ROM Suite:** https://github.com/thelemmy/nemu64-test
- **Bare-Metal Silicon Test ROMs:** https://github.com/PeterLemon/N64 (`CPUTest/`, `CP1/`, `RSPTest/`, `RDRAMTest/`, `Interrupt/`)
- **Cycle-Accurate C/C++ Oracles:** https://github.com/ares-emulator/ares (`ares/n64/`), https://github.com/n64dev/cen64
