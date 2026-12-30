# Multi-Emulator Differential Fuzzing & Physical N64 Silicon Tie-Break (2026-12-29)

This report documents the 4-emulator differential fuzzing sweep (`rattlen64`,
`ares`, `gopher64`, `cen64`) and the subsequent physical N64 warm-reset
silicon verification campaign recorded in
[silicon-tiebreak-2026-12-29.json](silicon-tiebreak-2026-12-29.json).

## Scope and epistemic bounds

* **Domain:** `I_boot`, 8 MiB RDRAM (Expansion Pak installed), warm resets
  only, zero controller inputs. No cold physical boots were pooled with warm
  resets; warm resets retain RCP state.
* **Claim scope:** Every count below is an observational hardware-vs-model
  result over the tested probe ROMs and bounded instruction horizons. Passing
  regression checks is empirical agreement on those test vectors, not a formal
  proof of absence of bugs across unexercised states.
* **Raw artifacts:** ROM images, raw cart dumps, nonces, and host paths remain
  outside Git. Only sanitized hashes, digests, and per-record values are
  archived here.

## Campaign overview

1. **4-emulator differential sweep:** 135 generated fuzz ROMs (14,916
   observations across CPU/COP0/Cache, COP1 FPU, and RSP VU & RCP DMA) plus
   4 handwritten expansion probe packs (483 checks total: `next_alu64`,
   `next_fpext`, `next_tlbext`, `next_rspvu`) were run across `rattlen64`,
   `ares`, `gopher64`, and `cen64`.
2. **Tie-breaker synthesis:** All 14 architectural disagreements surfaced by
   the 4-emulator sweep were distilled into one hardware-safe paired probe ROM
   (`next_tiebreak`, preflight `3499`, cases `3400–3413`, 115 words).
3. **Physical N64 qualification controls:** Before capturing probe data, three
   warm qualification runs verified the capture pipeline at `720x480` with
   `offline_replay_rejected: true`:
   * `self-1` (`self`, 3 records): `pass`
   * `bad-1` (`bad`, 2 records): `mismatch` (expected negative control)
   * `self-cp-1` (`self-cp`, 3 records): `pass`
4. **Physical N64 paired captures:** 30 warm captures (6 each × 5 ROMs:
   3 normal + 3 silent per ROM) were collected with unique echoed 64-bit host
   nonces, sealed captures, paired 24 KiB readbacks, and `720x480` frame
   verification. All four expansion packs passed `tests/hw_probes/audit_pair.py`
   with zero differences.

## Expansion packs: 483 / 483 (100.0%) physical N64 match

Every record across the four newly integrated platform packs matched physical
N64 silicon across all 6 warm captures (3 normal + 3 silent) with zero repeat
drift and `differences: []`:

| Pack | Case IDs | Records | Captures (N+S) | Output SHA-256 Digest | Differences |
|---|---|---:|---:|---|---:|
| `next_alu64` | 4099, 4000–4009 | 127 | 6 (3+3) | `830f6bdab8ffac7308850ac17e2421ec2c58acd579c6e537681936ba28411017` | 0 |
| `next_fpext` | 4199, 4100–4109 | 119 | 6 (3+3) | `b4182fb952197755423c876da5488d35d5db63b2d716afde0ed678c90fca7112` | 0 |
| `next_tlbext` | 4299, 4200–4209 | 111 | 6 (3+3) | `cbc5434584ece606cc833d1dc6fb67c87da834d76e45a4d06ccd829ffe62fb3f` | 0 |
| `next_rspvu` | 4399, 4300–4309 | 126 | 6 (3+3) | `2013fae5fb5b9c54671a0dc8edafa50a3a94e50caef6ac5df3192ca6b88b62c6` | 0 |
| **Total** | | **483** | **24** | | **0** |

## `next_tiebreak` physical silicon verdicts (14 cases, 115 words)

Physical N64 silicon settled all 14 differential cases cleanly:

* **5 hardware-confirmed `rattlen64` fixes (`3403–3407`):** Fixing RSP
  branch-in-delay-slot (`3403`), RSP `MTC0` read-only SP/DP COP0 registers
  (`3404`), RSP unallocated `SPECIAL` opcodes executing as `SRLV rd, rs, rs`
  (`3405`), SI DMA `RD64B` locked-out PIF ROM reads returning zero (`3406`),
  and `PI_RD_LEN` 8-byte `PI_DRAM_ADDR` alignment (`3407`) lifted `rattlen64`
  exact physical match from **84 / 115** to **104 / 115** on `next_tiebreak`,
  and from **81 / 101** to **101 / 101 (100.0%)** on the deterministic
  architected checks promoted into `next_silicon`
  ([silicon.py](../../tests/hw_probes/silicon.py)).
* **8 cases where real N64 confirmed `rattlen64` against emulator bugs
  (`3400, 3401, 3408–3413`):** On `SC`/`SCD` with `LLBit==0`, CPU
  branch-in-delay-slot exception `EPC`, `BC1*` `FCSR.Cause` preservation,
  dual-cause `O|I` trap sticky-flag suppression, `SUB.S` `exp=10, FS=1`
  cancellation, `Config ($16)` 4-bit `EP` mask, `KX=0` `TLBL Refill`, and
  `*AL $ra` / `LWL`/`LWR`/`LDL`/`LDR` `BadVAddr`, physical silicon matched
  `rattlen64` bit-for-bit and exposed bugs in `ares`, `gopher64`, and/or
  `cen64`.

| Case | Words | Topic | `r64` Before | `r64` After | `ares` | `gopher64` | `cen64` | Silicon Verdict |
|---|---:|---|---:|---:|---:|---:|---:|---|
| `3499` | 1 | Preflight magic `"TB01"` | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | `preflight` (promoted as `4499` `"SI01"`) |
| `3400` | 10 | `SC`/`SCD` with `LLBit==0` + `LL+SC` `rt` preservation | 10/10 | 10/10 | 1/10 | 0/10 | 6/10 | `r64_confirmed_emulator_bug` (`4400`) |
| `3401` | 8 | CPU branch-in-delay-slot exception `EPC - base == 0x4` | 8/8 | 8/8 | 4/8 | 6/8 | 2/8 | `r64_confirmed_emulator_bug` (`4401`) |
| `3402` | 10 | 32-bit `DIV` on non-canonical 64-bit `rt` (+ `DIVU` control) | 3/10 | 3/10 | 4/10 | 3/10 | 3/10 | `open_isa_undefined_div_quirk` (excluded) |
| `3403` | 8 | RSP branch-in-delay-slot (`J+BEQ`, `J+JAL`, `J+JALR`) | 2/8 | 8/8 | 6/8 | 0/8 | 6/8 | `fixed_bug` (`4403`) |
| `3404` | 6 | RSP `MTC0` to read-only SP/DP COP0 regs (`c5,c6,c10,c13` + `c14,c15`) | 0/6 | 4/6 | 4/6 | 2/6 | 2/6 | `fixed_bug` (`4404.0–3`) + `warm_counter_non_clobber` (`c14,c15`) |
| `3405` | 6 | RSP unallocated `SPECIAL` functs -> `SRLV rd, rs, rs` | 0/6 | 6/6 | 6/6 | 6/6 | 0/6 | `fixed_bug` (`4405`) |
| `3406` | 8 | SI DMA `RD64B` at `0x1FC0_07C4` (PIF RAM) & `0x1FC0_07B0` (PIF ROM) | 6/8 | 8/8 | 2/8 | 5/8 | 5/8 | `fixed_bug` (`4406`) |
| `3407` | 6 | `PI_RD_LEN` (`0,1,7`) post-DMA `PI_DRAM_ADDR` & `PI_CART_ADDR` | 4/6 | 6/6 | 0/6 | 6/6 | 6/6 | `fixed_bug` (`4407`) |
| `3408` | 8 | `BC1F/T/FL/TL` preserving `FCSR.Cause` | 8/8 | 8/8 | 0/8 | 8/8 | 8/8 | `r64_confirmed_emulator_bug` (`4408`) |
| `3409` | 12 | Dual-cause `O\|I` trap handler suppressing disabled sticky flags | 12/12 | 12/12 | 0/12 | 0/12 | 0/12 | `r64_confirmed_emulator_bug` (`4409`) |
| `3410` | 12 | `SUB.S` `exp=10, FS=1` exact cancellation with `EN=0/U/I` | 12/12 | 12/12 | 4/12 | 4/12 | 4/12 | `r64_confirmed_emulator_bug` (`4410`) |
| `3411` | 6 | `Config ($16)` 4-bit `EP` writable mask (`BE=1, K0=3`; `BE=0` excluded) | 4/6 | 4/6 | 2/6 | 4/6 | 0/6 | `r64_confirmed_emulator_bug` (`4411.0–3`) + `probe_endian_artifact` (`4–5`) |
| `3412` | 6 | `KX=0` bit-31=0 non-zero upper bits raising `TLBL Refill` | 6/6 | 6/6 | 3/6 | 4/6 | 0/6 | `r64_confirmed_emulator_bug` (`4412`) |
| `3413` | 8 | `BLTZAL/BGEZALL/BLTZALL/BGEZAL $ra` & `LWL/LWR/LDL/LDR BadVAddr` | 8/8 | 8/8 | 1/8 | 8/8 | 6/8 | `r64_confirmed_emulator_bug` (`4413`) |
| **All 115** | **115** | Full `next_tiebreak` capture | **84/115** | **104/115** | **38/115** | **57/115** | **49/115** | |
| **Det. 101** | **101** | Deterministic subset promoted to `next_silicon` (`4400–4413` excl. `4402`) | **81/101** | **101/101** | **34/101** | **54/101** | **46/101** | **101/101 (100.0%)** |

## Open and non-deterministic items (11 of 115 words, excluded from `next_silicon`)

Three items are reported openly and excluded from the deterministic
`next_silicon` regression pack:

1. **`3402` (7 non-matching words + 3 control words) — `open_isa_undefined_div_quirk`:**
   On MIPS III, 32-bit `DIV` is ISA-undefined when either operand is not a
   properly sign-extended 32-bit value in a 64-bit register. Physical VR4300i
   silicon deterministically produced hardware divider bit patterns across all
   6 captures (`0xAAAAAAAB` / `0x5555555D` for `+7 / 0x00000000_FFFFFFFE`,
   `0x00000000` / `0x00000005` for `+5 / 0x00000001_00000000`, etc.) that
   differ from all four emulators (`rattlen64`, `ares`, `gopher64`, `cen64`).
   The `DIVU` control subcase (`3402.8–9`) matched all four emulators. Case ID
   `4402` is left reserved/empty in `next_silicon`.
2. **`3404.4–5` (2 words) — `warm_counter_non_clobber`:**
   On warm-reset N64 hardware, `DPC_PIPEBUSY` (`c14`, observed `368..375`
   across the 6 warm runs) and `DPC_TMEM` (`c15`, observed `3867690`) are live
   hardware counters retained across warm resets. Physical silicon confirmed
   that `MTC0(0x12345678)` does **not** overwrite either counter (before the
   fix, `rattlen64` clobbered both to `0x12345678`; after the fix, writes are
   ignored and cold-reset reads remain `0x00000000`). Because warm-reset
   counter readings vary with prior RCP activity, only the four deterministic
   read-only registers (`c5`, `c6`, `c10`, `c13` — all `0x00000000` across
   cold and warm resets) are included in `next_silicon` case `4404`.
3. **`3411.4–5` (2 words) — `probe_endian_artifact`:**
   Subtest `3411.4` attempted to write `Config.BE=0` (switching VR4300i bus
   endianness mid-stream while executing big-endian code from cached memory).
   On physical silicon this produced `0xFFFFFFFF` and an un-zeroed restore
   difference (`0x7006E463`), whereas all four `BE=1, K0=3` subtests
   (`3411.0–3`) cleanly confirmed the 4-bit writable `EP` mask
   (`0x7006E463`, `0x7F06E46B`, `0x7C06E463`, `0x7006E463`). Only those four
   `BE=1` checks are promoted into `next_silicon` case `4411`.

## Regression integration

The 101 deterministic physical-N64-confirmed checks are integrated as the
`next_silicon` paired platform regression pack (`4499`, `4400–4401`,
`4403–4413`, 2,056 pinned kernel words including embedded RSP microcode):

* Assembly kernel: [next_silicon_asm.S](../../tests/hw_probes/probes/next_silicon_asm.S)
* C driver: [next_silicon_main.c](../../tests/hw_probes/probes/next_silicon_main.c)
* Host oracle: [silicon.py](../../tests/hw_probes/silicon.py)
* Linked-image word pin & mnemonic check: [check_silicon.py](../../tests/hw_probes/check_silicon.py)
* Offline unit & negative-control tests: [test_silicon.py](../../tests/hw_probes/test_silicon.py)
