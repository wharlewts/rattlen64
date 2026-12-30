# Wave 6 Diagnosis: Last 4 Non-Booting Commercial ROMs

Read-only diagnosis of the four remaining Wave 5 commercial blockers using the latest `tools/nemu64_runner/target/release/nemu64_runner` binary (20M-step runs) and direct ROM disassembly. No files under `crates/` were modified and the physical N64 console was not touched.

## Summary Table

| Title | CIC | 20M-step `final_pc` | `status` | `cause` | `epc` | `vi_intr` | `sp_task` | Root-Cause Class |
| --- | --- | --- | --- | --- | --- | ---: | ---: | --- |
| Donkey Kong 64 (USA) | 6105 (`0x91`) | `0x80000A08` | `0x34000000` | `0x30000000` | `0xFFFFFFFFFFFFFFFF` | 0 | 1 | CIC-6105 RSP 2D DMA (`0xA02FE1C0 != 0xAD170014`) |
| BattleTanx (USA) | 6102 (`0x3F`) | `0x80077AB4` | `0x0000FF01` | `0x00000008` | `0x8011BC54` | 0 | 0 | Main thread faulted with **TLBL** (`ExcCode=2`), fell back to idle thread |
| BattleTanx: Global Assault (USA) | 6102 (`0x3F`) | `0x8009EE84` | `0x0000FF01` | `0x00000008` | `0x8010FA64` | 0 | 0 | Main thread faulted with **TLBL** (`ExcCode=2`), fell back to idle thread |
| Namco Museum 64 (USA) | 6102 (`0x3F`) | `0x80089600` | `0x2000FF00` | `0x00000400` | `0x80004C00` | 45 | 0 | Active VI interrupts; idle thread (`0x80004C00`) spinning with 0 SP tasks |

---

## 1. Donkey Kong 64 (USA) — Highest Priority

### Exact Stall Loop (`0x800009E0..0x80000A08`)
In `boot()` (`0x800009D0`), immediately after calling `osInitialize()` (`0x80005310`), Donkey Kong 64 executes:

```mips
0x800009E0: lui  a0, 0xA02F
0x800009E4: ori  a0, a0, 0xE1C0     ; a0 = 0xA02FE1C0 (uncached RDRAM 0x002FE1C0)
0x800009E8: lw   t6, 0(a0)
0x800009EC: lui  v1, 0xAD17
0x800009F0: ori  v1, v1, 0x0014     ; v1 = 0xAD170014
0x800009F4: beq  v1, t6, 0x80000A0C ; pass -> write 0xF0F0F0F0 to 0xA02FE1C0 and call 0x80000980
0x800009F8: lui  t8, 0xF0F0
0x800009FC: lui  t7, 0xA030
0x80000A00: lw   v0, -7744(t7)      ; 0xA02FE1C0
0x80000A04: bne  v1, v0, 0x80000A04 ; <-- Wave 5 "Two-PC register-comparison loop"
0x80000A08: nop
```

### Hardware Mechanism (Why Real Silicon / CIC-6105 Has `0xAD170014` at `0x002FE1C0`)
1. `0xAD170014` is literally the instruction at ROM/DMEM offset `0x750` (`0xA400_0750: sw s7, 0x0014(t0)`) inside CIC-6105 IPL3 (`ipl3_crc = 0x98BC2C86`).
2. During CIC-6105 IPL3, `0xA400_050C` sets `SP_PC = 0` and `0xA400_0550` writes `0xAD` to `SP_STATUS` (`0xA404_0010`), unhalting the RSP (this is the `sp_task = 1` recorded by `rattlen64`).
3. The CIC-6105 RSP program (`0xA400_07D4..0xA400_0870`) acquires `SP_SEMAPHORE` (`mfc0 t0, c7`), waits until VR4300 clears `SP_SEMAPHORE` at `0xA400_0600`, DMAs `0x400..0x1400` to DMEM, runs a vector loop, and then executes a 2D strided SP DMA (`0xA400_0848..0xA400_0864`):
   - `SP_MEM_ADDR` (`c0`) = `0xB120 & 0x1FF8` = `0x1120` (IMEM `0x120`)
   - `SP_DRAM_ADDR` (`c1`) = `0xB12F_B1F0 & 0x00FF_FFF8` = `0x002F_B1F0`
   - `SP_WR_LEN` (`c3`) = `0xFE81_7000` (`row_len = 8`, `count = 24`, `skip = 0xFE8 = 4072`)
   - Row 3 of this 2D DMA writes `0x002F_B1F0 + 3 * (8 + 0xFE8) = 0x002F_E1C0` from `IMEM[0x138..0x140]`.

### Minimal Silicon-Faithful Fix / Verification Target
- `crates/rcp_dma/src/sp.rt:16-39` (`sp_dma_row_len`, `sp_dma_row_count`, `sp_dma_skip`) and `crates/n64/src/rsp_ops.rt:192-234` (`rsp_dma_sp_to_rdram_live`) already decode `row_len = 8, count = 24, skip = 0xFE8` and address `0x002F_E1C0`.
- `crates/n64/src/lib.rt:214-219` (`load_ipl3_image`) copies ROM `0x0000..0x1000` into `bus.sp_dmem` only, leaving `bus.sp_imem` zeroed.
- **Actionable next check**: Instrument `rsp_dma_sp_to_rdram_live` (`crates/n64/src/rsp_ops.rt:192`) and `step_rsp_n64` (`crates/n64/src/rsp_ops.rt:316`) for DK64's single IPL3 SP task to verify:
  1. Whether the RSP program at `0xA400_07D4` reaches `0xA400_0864` (`mtc0 v1, c3`), and
  2. What value is present in `n64.rsp.imem[0x138..0x13C]` when `SP_WR_LEN = 0xFE81_7000` executes.
- Unblocking `0x002FE1C0 == 0xAD170014` directly unblocks Donkey Kong 64 (bringing commercial active rate to **314/317 = 99.1%**).

---

## 2. BattleTanx (USA) & BattleTanx: Global Assault (USA)

### Exact Stall Loop
Both titles share the 3DO engine and stall identically in the standard libultra idle thread (`priority 0`) immediately after `osStartThread(main_thread)` and `osSetThreadPri(NULL, 0)`:

- **BattleTanx**: `0x80077AA8: jal 0x8011BB90 (osSetThreadPri)` -> `0x80077AB0: j 0x80077AB0` / `0x80077AB4: nop`
- **BattleTanx: Global Assault**: `0x8009EE78: jal 0x8010F9A0 (osSetThreadPri)` -> `0x8009EE80: j 0x8009EE80` / `0x8009EE84: nop`

### Root Cause Clue
Both runs exit with `cause = 0x00000008` (**`ExcCode = 2 = TLBL`**, TLB Load exception) and `status = 0x0000FF01` (`IE=1, EXL=0`). The main thread (`priority 10`, entry `0x80077AD0` in BattleTanx) took a TLBL exception before initializing VI or SP, causing libultra's exception handler to fault-stop the main thread and schedule the idle thread permanently.

### Minimal Silicon-Faithful Fix / Verification Target
- Inspect TLB entry programming and translation in `crates/cop0_tlb/src/lib.rt` (`TLBWI`/`TLBWR`, `PageMask`, `EntryHi`/`EntryLo0`/`EntryLo1` `G`/`V`/`D` bits, and `osMapTLB` handling) and `crates/n64/src/mem.rt` (TLB refill/invalid dispatch).
- Log the first `ExcCode::TlbLoad` (`BadVAddr`, `EPC`, and TLB entries) in BattleTanx to pinpoint the exact TLB mismatch.

---

## 3. Namco Museum 64 (USA)

### Exact Stall Loop
- `final_pc = 0x80089600` (`status = 0x2000FF00`, `cause = 0x00000400` = IP2/RCP) is inside libultra's `__osException` handler reading `MI_MASK_REG` (`0xA430_000C`), which is the 6-PC window observed in Wave 5 (`0x800895F4..0x80089614`).
- The interrupted PC (`epc = 0x80004C00`) is the libultra idle thread (`0x80004BF4: osSetThreadPri(NULL, 0)`):
  ```mips
  0x80004BFC: lw   v0, 0x71E8(s2)
  0x80004C00: beql v0, zero, 0x80004C00
  0x80004C04: lw   v0, 0x71E8(s2)
  0x80004C08: jalr v0
  ```
- Unlike BattleTanx and DK64, Namco Museum 64 is actively taking VI interrupts (`45` in 20M steps; `3,181` in 1B steps) with `0` SP tasks.

### Minimal Silicon-Faithful Fix / Verification Target
- Verify whether the main thread is blocked on a PIF/SI/Controller Pak message queue (e.g., `crates/pif/src/lib.rt`) or whether Namco Museum 64's initial boot/menu renders via CPU framebuffer writes with 0 SP tasks until controller input is supplied.
