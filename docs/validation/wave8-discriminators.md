# Wave 8 Single-Core Discriminators: Last-4 Commercial ROMs

**Date:** 2026-12-31  
**Mode:** Read-only on `crates/`; physical N64 console untouched.  
**Harness:** Temporary standalone Rust runner (`/local/storage/abec/dev/.work/wave8_disc/disc_runner`) linked against `rattlen64_n64` (`PowerOn::ipl3_8mb_for_rom`, default functional mode, 20,000,000 steps per ROM).

---

> **Correction from the [full handoff trace](../../tools/boot_trace/README.md).**
> The empty-IMEM conclusion below is superseded. On both images at step 5,386,
> both complete banks contained 12 nonzero bytes. The RSP fetched 0x7C1C97C0
> at PC 0. The zero sample and missing cookie remain reproducible. Both games
> read the cookie address. A read alone does not establish how a game uses it.

## Summary of Verdicts

| Discriminator | Titles Tested | Verdict | Confirmed / Falsified Hypotheses |
|---|---|---|---|
| **1. CIC-6105 Cookie & RSP 2D DMA** | Donkey Kong 64 (USA), Banjo-Tooie (USA) | **Answer (a): Cookie missing (`0x00000000`) on BOTH; `SP_WR_LEN=0xFE817000` NEVER retired on either.** | **Confirmed:** IPL3 RSP/IMEM bug (`rsp.imem` is zeroed at `SP_TASK_START`, so RSP executes NOPs and never runs the CIC-6105 RSP program). **Falsified:** (b) DK64-only `osInitialize` overwrite and (c) cookie present on DK64. |
| **2. First `ExcCode=2` (`TLBL`)** | BattleTanx (USA), BattleTanx: Global Assault (USA) | **NULL+0x10 dereference (`BadVAddr=0x0000000000000010`) with zero KUSEG TLB mappings.** | **Falsified:** KUSEG overlay TLB refill/invalid translation bug (`TLB[00..30]` are unprogrammed). **Confirmed:** Upstream scheduling / initialization / null-pointer divergence in the main thread (`EPC=0x80121854` / `0x801111D4`). |
| **3. SI/PIF & `START` Pulse** | Namco Museum 64 (USA) | **`si_dma=0`, `ctrl_poll=0`, `pi_dma=1`, `sp_task=0`; `START` pulse (`0x1000_0000`) produces zero change.** | **Falsified:** Both "waiting for START button input" and "SI/PIF Joybus reply stall" (`pif.ram` is untouched since CIC-6102 boot). Game never initiated SI DMA or a second PI DMA after VI init. |

---

## 1. Donkey Kong 64 (USA) vs. Banjo-Tooie (USA) (`CIC-6105`, `cic_seed=0x91`)

Both titles were run for `20,000,000` steps, logging `bus.sp_imem[0x120..0x140]`, `rsp.imem[0x120..0x140]`, `RDRAM[0x2FE1C0]`, and whether `SP_WR_LEN = 0xFE817000` (`bus.sp.wr_len` or `rsp.cop0[3]`) ever retired.

### Exact Measurements

| Event | Metric | Donkey Kong 64 (USA) | Banjo-Tooie (USA) |
|---|---|---|---|
| **`SP_TASK_START`** | `step` / `cpu_pc` | `5,386` / `0x80000004` | `5,386` / `0x80000004` |
| | `rsp_halted` / `rsp_pc` | `false` / `0x004` | `false` / `0x004` |
| | `bus.sp_imem[0x120..0x140]` | `00000000 × 8` | `00000000 × 8` |
| | `rsp.imem[0x120..0x140]` | `00000000 × 8` | `00000000 × 8` |
| **`RSP_HALTED`** | `step` / `cpu_pc` | `7,234,786` / `0x800001A4` | `7,217,977` / `0x800001A4` |
| | `rsp_pc` | `0xF60` | `0x8BC` |
| | `bus.sp.wr_len` / `rsp.cop0[0..3]` | `0x00000000` (all) | `0x00000000` (all) |
| | `RDRAM[0x2FE1C0]` | `0x00000000` | `0x00000000` |
| **`POST_IPL3_GAME_ENTRY`** | `step` / `cpu_pc` | `7,240,978` / `0x80000400` | `7,224,169` / `0x80000400` |
| | `bus.sp_imem[0x120..0x140]` | `A4002000 × 8` | `A4002000 × 8` |
| | `rsp.imem[0x120..0x140]` | `00000000 × 8` | `00000000 × 8` |
| | `RDRAM[0x2FE1C0]` | `0x00000000` | `0x00000000` |
| **`FINAL` (`20M` steps)** | `cpu_pc` | `0x80000A08` (stalled) | `0x80032180` (booted) |
| | `saw_wr_len_fe817000` | **`false`** | **`false`** |
| | `final_rdram_2FE1C0` | **`0x00000000`** | **`0x00000000`** |
| | `vi_intr` / `sp_task` | `0` / `1` | `24` / `1` |

### Conclusion
**Answer (a) is confirmed:** `RDRAM[0x2FE1C0]` is `0x00000000` (cookie `0xAD170014` missing) on **both** DK64 and Banjo-Tooie, and `SP_WR_LEN = 0xFE817000` never executes on either title. Because `rsp.imem` is all zeroes when the IPL3 SP task unhalts at `step = 5,386`, the RSP simply spins through zeroed IMEM (`NOP`s) until IPL3 halts it at `step ~7.2M`. Banjo-Tooie boots anyway because it does not check `0xA02FE1C0 == 0xAD170014`; DK64 stalls in `boot()` (`0x80000A04..0x80000A08`).

---

## 2. BattleTanx (USA) & BattleTanx: Global Assault (USA)

Both titles were run for `20,000,000` steps, logging the first `ExcCode = 2` (`TLBL`) exception transition (`!prev_exl && exl && exccode == 2`) and all 32 TLB entries.

### First `ExcCode=2` (`TLBL`) Snapshot

| Field | BattleTanx (USA) | BattleTanx: Global Assault (USA) |
|---|---|---|
| **`step`** | `8,626,878` | `9,757,182` |
| **`BadVAddr`** | **`0x0000000000000010`** | **`0x0000000000000010`** |
| **`EPC`** | `0xFFFFFFFF80121854` | `0xFFFFFFFF801111D4` |
| **`vec_pc`** | `0xFFFFFFFF80000000` | `0xFFFFFFFF80000000` |
| **`BD`** | `0` | `0` |
| **`Status`** | `0x2000FF02` | `0x2000FF02` |
| **`Cause`** | `0x00000008` (`ExcCode=2`) | `0x00000008` (`ExcCode=2`) |
| **`EntryHi` / `ASID`** | `0x0000000000000000` / `0x00` | `0x0000000000000000` / `0x00` |
| **`Wired`** | `0` | `0` |
| **Total `TLBL`s in 20M steps** | `2` (`#2` at `step=8,627,054`, `prev_pc=0x80111E60`) | `2` (`#2` at `step=9,757,358`, `prev_pc=0x80105770`) |
| **`FINAL` (`20M` steps)** | `pc=0x80077AB4`, `vi_intr=0`, `sp_task=0` | `pc=0x8009EE84`, `vi_intr=0`, `sp_task=0` |

### All 32 TLB Entries at First `TLBL` (Identical on Both Titles)

| Index | `PageMask` | `EntryHi` | `EntryLo0` | `EntryLo1` | `G` |
|---|---|---|---|---|---|
| `TLB[00..30]` | `0x00000000` | `0xFFFFFFFF80000000` | `0x0000000000000000` | `0x0000000000000000` | `false` |
| `TLB[31]` | `0x00000000` | `0xC00000FFC0000000` | `0x0000000002000017` | `0x0000000000000001` | `true` |

### Conclusion
**KUSEG overlay TLB refill/invalid bug is falsified.** Neither title has programmed any KUSEG overlay entries (`TLB[00..30]` are all reset defaults; only libultra's `TLB[31]` is present). Both titles fault on an identical **`NULL + 0x10` dereference (`BadVAddr = 0x0000000000000010`)** in the main thread (`EPC = 0x80121854` / `0x801111D4`). This classifies both BattleTanx stalls as an **upstream scheduling / initialization / uninitialized-pointer divergence**, not a TLB translation bug.

---

## 3. Namco Museum 64 (USA)

Run for `20,000,000` steps both with no input (baseline) and with periodic `START` (`0x1000_0000`) pulses on controller 0 (`500,000` steps active every `2,000,000` steps starting at `step = 4,000,000`).

### Exact Measurements (Baseline vs. `START` Pulse — Bit-for-Bit Identical)

| Step | `pc` | `status` | `cause` | `epc` | `vi_intr` | `sp_task` | `dp_sync` | `pi_dma` | `si_dma` | `ctrl_poll` | `vi_ctrl` / `origin` / `width` |
|---:|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| `5,000,000` | `0x80000154` | `0x34000000` | `0x30000000` | `0xFFFFFFFF` | `0` | `0` | `0` | `1` | `0` | `0` | `0x00000000` / `0x00000000` / `0` |
| `10,000,000` | `0x800989BC` | `0x0000FF01` | `0x80000000` | `0x800989C4` | `12` | `0` | `0` | `1` | `0` | `0` | `0x0000311E` / `0x00000280` / `320` |
| `15,000,000` | `0x80004C04` | `0x2000FF01` | `0x00000000` | `0x80004C00` | `28` | `0` | `0` | `1` | `0` | `0` | `0x0000311E` / `0x00000280` / `320` |
| `20,000,000` | `0x80089600` | `0x2000FF00` | `0x00000400` | `0x80004C00` | `45` | `0` | `0` | `1` | `0` | `0` | `0x0000311E` / `0x00000280` / `320` |

### `PIF_RAM` at `20,000,000` Steps (`pif.ram` and `bus.pif_ram` Identical)
```text
00: 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
10: 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
20: 00 00 00 00 00 00 3F 3F 00 00 00 00 00 00 00 00
30: 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
```

### Conclusion
**Both "input-wait for `START`" and "SI/PIF Joybus reply stall" are falsified.** Namco Museum 64 executed **`si_dma = 0`** and **`controller_poll_count = 0`** across all 20M steps, leaving `PIF_RAM` completely untouched since CIC-6102 boot (`0x26..0x27 = 3F 3F`), and pulsing `START` (`0x1000_0000`) had zero effect. Notably, `pi_dma = 1` (only IPL3's initial 1MB cart load) and `sp_task = 0`: after initializing VI (`width = 320`, `origin = 0x280`, `ctrl = 0x311E`) before step 10M, the main thread went idle (`0x80004C00`) without ever issuing a second PI DMA, SI DMA, or SP task.
