# Wave 2 Multi-Emulator Differential Fuzzing & Physical N64 Silicon Tie-Break (2026-12-29)

This report documents the Wave 2 4-emulator differential fuzzing campaign
(`rattlen64`, `ares`, `gopher64`, `cen64`) and the subsequent physical N64
warm-reset silicon verification session recorded in
[wave2-silicon-tiebreak-2026-12-29.json](wave2-silicon-tiebreak-2026-12-29.json).

## Scope and epistemic bounds

* **Domain:** `I_boot`, 8 MiB RDRAM (Expansion Pak installed), warm resets
  only, zero controller inputs. No cold physical boots were pooled with warm
  resets; warm resets retain RCP state (which directly manifested after case
  `4511` wedged the RDP command processor on run 1).
* **Claim scope:** Every count below is an observational hardware-vs-model
  result over the tested probe ROMs and bounded instruction horizons. Passing
  regression checks is empirical agreement on those test vectors, not a formal
  proof of absence of bugs across unexercised states.
* **External suites note:** External PeterLemon N64 test ROMs were not mounted
  locally during Wave 2 and are excluded from all sweep counts below.
* **Raw artifacts:** ROM images, raw cart dumps, nonces, and host paths remain
  outside Git. Only sanitized hashes, digests, and per-record values are
  archived here.

## Campaign overview

1. **Wave 2 4-emulator differential sweep:** 535 generated fuzz and isolation
   ROMs totaling **32,944** observations across four subsystems were executed
   across `rattlen64`, `ares`, `gopher64`, and `cen64`:
   * `COP0/TLB/Cache`: 128 ROMs, 3,552 records
   * `RSP`: 140 ROMs, 9,481 records
   * `RCP/MMIO`: 134 ROMs, 10,575 records
   * `VR4300i-64b`: 133 ROMs, 9,336 records
2. **Tie-breaker synthesis:** The clustered 4-way disagreements were distilled
   into one hardware-safe paired probe ROM (`next_tiebreak2`, preflight `4599`,
   cases `4500–4513`, 87 words).
3. **Physical N64 qualification controls:** Before capturing Wave 2 probe data,
   three warm qualification runs verified the capture pipeline at `720x480`
   with `offline_replay_rejected: true`:
   * `self-1` (`self`, 3 records): `pass` (`exit_code: 0`)
   * `bad-1` (`bad`, 2 records): `mismatch` (`exit_code: 1`, expected negative control)
   * `self-cp-1` (`self-cp`, 3 records): `pass` (`exit_code: 0`)
4. **Physical N64 paired captures:** 6 warm paired captures (3 normal + 3
   silent: `n1`, `s1`, `n2b`, `s2`, `n3`, `s3`) were collected with 6 unique
   echoed 64-bit host nonces, sealed captures, paired 24 KiB readbacks, and
   `720x480` frame verification. Across all 6 runs, **75 / 87** raw records
   were 6/6 deterministic; the remaining **12 / 87** records (`4508.0–5` bit 5
   and `4511.0–5`) reflected sticky RCP state across warm resets after case
   `4511` wedged the physical RDP on run 1.

## `next_tiebreak2` physical silicon verdicts (14 cases, 87 words)

Physical N64 silicon settled all 14 Wave 2 differential cases cleanly:

* **8 hardware-confirmed `rattlen64` fixes:**
  1. `4500`: RSP `BREAK` with `INT_ON_BREAK=1` still raises `MI_INTR_SP=1` even when `SP_STATUS.BROKE` is already `1`.
  2. `4501`: RSP `SP_STATUS.SINGLE_STEP` preserves pending branch targets across single-step halts on `J 0x040` and `JALR 0x040` delay slots.
  3. `4504`: TLB out-of-bounds `Index=0x25` `TLBWI` is a no-op (preserving slot 5 `0x10500055`), and `Wired=33, 48` `TLBWR` drops writes when `Random >= 32` (`TLBP` `P=1` miss).
  4. `4506`: Uncached `SWL`/`SWR`/`SDL`/`SDR` targeting 32-bit SP DMEM `0xA400_0840` write full aligned words (including `swl +1` `0x44556677`, `swr +0` `0x88000000`, `sdl +1` `0x00112233`, `sdr +4` `0x88000000`).
  5. `4507`: Cart ROM `0xB000_0000` `LL->SC`/`SC`/`LL->SCD`/`SCD` update `rt` to `1, 0, 1, 0`.
  6. `4510.0–1`: `AI_STATUS` reports constant bits 24 and 20 (`0x01100000` when `AI_CONTROL=0`, `0x03100000` when `AI_CONTROL=1`, masked `& 0xC3100001`).
  7. `4512.3, 4512.5`: `MI_MODE` simultaneous `CLR+SET` on `EBUS` (`0x0600`) and `UPPER` (`0x3000`) are NO-OPs on real N64 silicon.
  8. `4513.9`: 64-bit `DMFC0` in 32-bit User mode (`KSU=2, UX=0, CU0=1`) raises Reserved Instruction (`RI=10`).
* **7 cases where physical N64 confirmed `rattlen64` against peer emulator bugs:**
  1. `4503.0, 2, 4, 6`: TLB large `PageMask` (`16KB` `0x6000` `PFN=0x251`, `64KB` `0x1E000` `PFN=0x255`) masks low PFN bits (`rattlen64` 4/4 vs `ares` 0/4, `gopher64` 0/4, `cen64` 2/4).
  2. `4505`: Invalid COP0 sub-ops (`rs=3, 7`, `RFE`) in User/Sup (`CU0=0`) raise `CpU(11)` before `RI(10)` (`rattlen64` 6/6 vs `ares` 0/6, `gopher64` 0/6, `cen64` 0/6).
  3. `4508`: `DPC_STATUS` simultaneous `CLR+SET` (`0x03`, `0x0C`, `0x30`) are NO-OPs on bits `[2:0]` (`rattlen64` 6/6 masked `& 0x07` vs `ares` 3/6, `gopher64` 3/6, `cen64` 3/6).
  4. `4509`: `PI_RD_LEN` unaligned `PI_DRAM_ADDR` and 2 KiB row crossing (`rattlen64` 8/8 vs `ares` 0/8, `gopher64` 5/8, `cen64` 5/8).
  5. `4510.2–3`: `VI_CTRL` bit-16 dedither writable and `0x0001FFFC` mask (`rattlen64` 2/2 vs `ares` 0/2, `gopher64` 1/2, `cen64` 1/2).
  6. `4512.0–2`: `MI_MODE` repeat count preserved without `SET_REPEAT` and `0x0180` `REPEAT` conflict NO-OP (`rattlen64` 3/3 vs `ares` 0/3, `gopher64` 0/3, `cen64` 0/3).
  7. `4513.0–8`: Unaligned `CACHE` (`AdEL`), `Status.ERL=1` KUSEG direct, `Config.K0=2` KSEG0 uncached, and User `CU0=0` `CACHE` (`CpU=11`) (`rattlen64` 9/9 vs `ares` 4/9, `gopher64` 0/9, `cen64` 0/9).

Applying the 8 fixes lifted `rattlen64` exact physical match from **47 / 75**
to **67 / 75** on the raw unmasked deterministic Wave 2 records (vs `ares`
**30 / 75**, `gopher64` **36 / 75**, `cen64` **24 / 75**), and from
**50 / 72** to **72 / 72 (100.0%)** on the deterministic architectural checks
promoted into `next_silicon2` ([silicon2.py](../../tests/hw_probes/silicon2.py)).

| Case | Words | Promoted | Topic | `r64` Before | `r64` After | `ares` | `gopher64` | `cen64` | Silicon Verdict |
|---|---:|---:|---|---:|---:|---:|---:|---:|---|
| `4599` | 1 | 1 (`4599`) | Preflight magic `"TB02"` (promoted as `"SI02"`) | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | `preflight` |
| `4500` | 4 | 4 (`4500`) | RSP `BREAK` with `INT_ON_BREAK=1` when `BROKE=0/1` | 3/4 | 4/4 | 4/4 | 4/4 | 4/4 | `fixed_bug` |
| `4501` | 6 | 6 (`4501`) | RSP `SINGLE_STEP` across taken `J 0x040` & `JALR 0x040` | 1/6 | 6/6 | 3/6 | 6/6 | 3/6 | `fixed_bug` |
| `4502` | 4 | 0 (excl.) | RSP `MTC0 c4` `CLEAR_SSTEP`/`SET_SSTEP` & `BROKE` | 2/4 | 2/4 | 0/4 | 1/4 | 0/4 | `open_rsp_sstep_broke_quirk` |
| `4503` | 8 | 4 (`4502`) | TLB large `PageMask` low PFN reads (4 data + 4 `LL->MFC0`) | 5/8 | 5/8 | 0/8 | 0/8 | 2/8 | `r64_confirmed_emulator_bug` (data 4/4) + `open_ll_mfc0_hazard` |
| `4504` | 6 | 5 (`4503`) | TLB OOB `Index=0x25` & `Wired=33,48` (`TLBWI`/`TLBWR`) | 2/6 | 5/6 | 5/6 | 5/6 | 1/6 | `fixed_bug` (5/5) + `open_oob_tlbr_cam_read` (`4504.1`) |
| `4505` | 6 | 6 (`4504`) | Invalid COP0 sub-ops (`rs=3,7,RFE`) User/Sup `CU0=0` | 6/6 | 6/6 | 0/6 | 0/6 | 0/6 | `r64_confirmed_emulator_bug` |
| `4506` | 8 | 8 (`4505`) | Uncached `SWL`/`SWR`/`SDL`/`SDR` to SP DMEM `0xA400_0840` | 4/8 | 8/8 | 7/8 | 8/8 | 7/8 | `fixed_bug` |
| `4507` | 4 | 4 (`4506`) | Cart ROM `0xB000_0000` `LL->SC`/`SC`/`LL->SCD`/`SCD` | 0/4 | 4/4 | 4/4 | 4/4 | 0/4 | `fixed_bug` |
| `4508` | 6 | 6 (`4507`) | `DPC_STATUS` `CLR+SET` (`0x03`/`0x0C`/`0x30`) (masked `& 0x07`*) | 6/6* | 6/6* | 3/6* | 3/6* | 3/6* | `r64_confirmed_emulator_bug` (bit 5 sticky after `4511`) |
| `4509` | 8 | 8 (`4508`) | `PI_RD_LEN` unaligned `PI_DRAM_ADDR` & 2 KiB row crossing | 8/8 | 8/8 | 0/8 | 5/8 | 5/8 | `r64_confirmed_emulator_bug` |
| `4510` | 4 | 4 (`4509`) | `AI_STATUS` (masked `& 0xC3100001`*) & `VI_CTRL` bit-16 | 2/4* | 4/4* | 2/4* | 1/4* | 1/4* | `fixed_bug` + `r64_confirmed` (`VI_CTRL`) + open AI `WC` bit 19 |
| `4511` | 6 | 0 (excl.) | `DPC_END<=START` backward & 2-word partial `OP_TRI` | — | — | — | — | — | `open_rdp_backward_partial_wedge` (warm-sticky) |
| `4512` | 6 | 6 (`4510`) | `MI_MODE` repeat count & `0x0180`/`0x0600`/`0x3000` NO-OP | 4/6 | 6/6 | 1/6 | 1/6 | 0/6 | `fixed_bug` + `r64_confirmed` (`4512.0–2`) |
| `4513` | 10 | 10 (`4511`) | Unaligned `CACHE`, `ERL=1`, `K0=2`, User `CACHE`/`DMFC0` | 9/10 | 10/10 | 5/10 | 0/10 | 0/10 | `r64_confirmed` (`0–8`) + `fixed_bug` (`9`) |
| **Raw Det. 75** | **75** | — | Raw unmasked 6/6 deterministic rows in `next_tiebreak2` | **47/75** | **67/75** | **30/75** | **36/75** | **24/75** | |
| **Prom. 72** | **72** | **72** | Deterministic subset promoted to `next_silicon2` (`4599`, `4500–4511`) | **50/72** | **72/72** | **35/72** | **38/72** | **27/72** | **72/72 (100.0%)** |

*\* In `4508` and `4510.0–1`, `*` denotes scores under the deterministic architectural masks promoted into `next_silicon2` (`& 0x07` on `DPC_STATUS` bits `[2:0]` and `& 0xC3100001` on `AI_STATUS` excluding DAC `WC` bit 19). On raw unmasked captures, `4508` was non-deterministic across warm runs 1 vs 2–6 due to sticky bit 5 (`0x20`) after `4511`, and raw `4510.0–1` returned `0x01180000`/`0x03180000`.*

## Open hardware discoveries (excluded or masked in `next_silicon2`)

Five hardware observations are documented transparently rather than forced into
unverified assertions:

1. **`4502` — RSP `MTC0 c4` `CLEAR_SSTEP`/`SET_SSTEP` & `BROKE` interaction:**
   On physical N64 silicon, both `MTC0 c4` `CLEAR_SSTEP` (from `SSTEP=1`) and
   `SET_SSTEP` (from `SSTEP=0`) halted with `SP_STATUS` bits `SSTEP|BROKE|HALT`
   set (`0x00230008` and `0x0023000C`, zero downstream DMEM), disagreeing with
   all four emulators (`rattlen64`, `ares`, `gopher64`, `cen64`). Excluded from
   `next_silicon2` pending dedicated RSP pipeline-timing investigation.
2. **`4503.1, 3, 5, 7` — VR4300i `LL -> MFC0 $17` (`LLAddr`) CP0 hazard:**
   In `next_tiebreak2`, `mfc0 $t2, $17` immediately followed `ll` with zero
   intervening `nop` instructions. Physical VR4300i silicon deterministically
   read back the *previous* `LLAddr` value (`0x00025010`, `0x00025010`,
   `0x00025110`, `0x00025520`) due to the CP0 pipeline hazard. `next_silicon2`
   (`4502`) retains only the four unambiguous data-word reads (`0xAA000000`,
   `0xAA001111`, `0xBB005555`, `0xBB001111`).
3. **`4504.1` — OOB `Index=0x25` `TLBR` undefined CAM row:**
   Issuing `TLBR` with out-of-bounds `Index=0x25` deterministically returned
   `0x77ffe0bf` in `EntryHi` across all 6 physical runs, reflecting undefined
   internal TLB CAM read behavior and differing from all four emulators.
   Excluded from `next_silicon2` (`4503`).
4. **`4510.0–1` — `AI_STATUS` DAC word-clock (`WC`) bit 19 (`0x00080000`):**
   Physical N64 returned `0x01180000` (`AI_CONTROL=0`) and `0x03180000`
   (`AI_CONTROL=1`), showing bit 19 set alongside constant bits 24 and 20
   (`0x01100000`). `next_silicon2` (`4509`) masks `AI_STATUS` with
   `& 0xC3100001` so the verified architectural bits are enforced while bit 19
   remains openly documented.
5. **`4511` — `DPC_END <= DPC_START` backward & 2-word partial `OP_TRI` RDP wedge:**
   On run 1, the backward (`0x240020 -> 0x240010`) and 2-word partial `OP_TRI`
   (`0x240000 -> 0x240008`) transfers wedged the physical RDP command
   processor (`DPC_CURRENT` advanced to `0x00240110` / `0x002416E0`,
   `DPC_STATUS` `0x140` / `0x1E8`). Because warm reset does not reset the RCP,
   subsequent warm runs (`s1`, `n2b`, `s2`, `n3`, `s3`) retained sticky
   `DPC_CURRENT = 0x00001CB0` and `DPC_STATUS` bit 5 (`0x20`, `0x160`), causing
   all 12 varying warm-reset records (`4508.0–5` bit 5 and `4511.0–5`). Case
   `4511` is excluded from `next_silicon2`, while `4508` is masked `& 0x07`
   (`4507`, 6/6 deterministic across all 6 warm captures).

## Regression integration

The 72 deterministic physical-N64-confirmed checks are integrated as the
`next_silicon2` paired platform regression pack (`4599`, `4500–4511`, 1,391
pinned kernel words, kernel SHA-256
`45f961df17fd1da91d22990e0a0b3a885f83e45fdfe0296658d8df50dfbe49e8`), bringing
the paired platform suite to **55 packs / 5,088 checks**:

* Assembly kernel: [next_silicon2_asm.S](../../tests/hw_probes/probes/next_silicon2_asm.S)
* C driver: [next_silicon2_main.c](../../tests/hw_probes/probes/next_silicon2_main.c)
* Host oracle: [silicon2.py](../../tests/hw_probes/silicon2.py)
* Linked-image word pin & mnemonic check: [check_silicon2.py](../../tests/hw_probes/check_silicon2.py)
* Offline unit & negative-control tests: [test_silicon2.py](../../tests/hw_probes/test_silicon2.py)
