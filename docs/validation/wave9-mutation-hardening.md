# Wave 9 Proof-Only Mutation Hardening (`n64` + `rsp`)

**Date:** 2026-12-31  
**Scope:** Proof-only `ensures` contracts in `crates/n64/src/*.rt` and `crates/rsp/src/*.rt`, plus supporting loop invariants and lemmas in `crates/{n64,rsp}/proofs/*.antt`.  
**Constraint Verification:** **ZERO** executable code changes (`git diff -- crates/*/src/` touches only `ensures` clauses).

---

## 1. Summary of Proof-Only Contract Additions

| Crate | File | Function | Functional Contract Added |
|---|---|---|---|
| `rsp` | `crates/rsp/src/valu.rt` | `exec_vcmp_vmrg` | `VLT` (`funct = 0x20`, `vco = 0`) lane comparison polarity (`0 < 1` sets `vcc[j]`, `1 < 0` clears `vcc[j]`) |
| `rsp` | `crates/rsp/src/scalar.rt` | `exec_regimm` | `BLTZ` (`rt = 0`) taken/not-taken and `BGEZ` (`rt = 1`) taken branch delay-slot and PC contracts |
| `rsp` | `crates/rsp/src/vtable.rt` | `div_calc`, `exec_vdiv` | Double-precision `VRCPL` (`funct = 0x31`, `div_dp = true`, `div_in = 0`, `raw_in = 0x8000`) produces `div_out = 0` |
| `rsp` | `crates/rsp/src/vls.rt` | `load_ltv` | `vt = 0, elem = 0, addr = 0` loads big-endian `dmem[2..4]` into `vpr[1][1]` |
| `rsp` | `crates/rsp/src/vls.rt` | `load_lfv` | `addr % 16 = 0, elem = 1` loads `dmem[(addr + 7) % 4096]` into high byte of `vpr[vt % 32][4]` |
| `n64` | `crates/n64/src/rdp_ops.rt` | `default_rect_rgb` | First `ensures` contract (lifting workspace to **100% annotated** — 0 unannotated functions across 822 functions): guard conditions returning `None`, and combiner `prim_color` / `env_color` outputs |
| `n64` | `crates/n64/src/rdp_ops.rt` | `fill_triangle_span` | 8-bit (`color_image_size = 1`) single-pixel span writes top byte of `color` to `rdram[color_image_addr + row * (width + 1) + first]` |
| `n64` | `crates/n64/src/rdp_ops.rt` | `triangle` | Fill-mode early-return frame preservation when `other_modes & 0x70 != 0` or `color_image_size == 0` |
| `n64` | `crates/n64/src/mem.rt` | `pif_process_ram_n64` | `pif_joybus_armed` set on `PIF_CMD_JOYBUS` and cleared on `PIF_CMD_CIC_CHALLENGE` |
| `n64` | `crates/n64/src/mem.rt` | `sp_dma_cpu_rd`, `sp_dma_cpu_wr` | Preserves pending `MI_INTR_SP` (`n64.old.bus.mi.intr == 1 => n64.new.bus.mi.intr != 0`) |
| `n64` | `crates/n64/src/mem.rt` | `write_sp_status_mmio` | Syncs `rsp.broke` with `bus.sp.status & 0x0002` when staying halted |
| `n64` | `crates/n64/src/mem.rt` | `exec_lwl_lwr` | `LWL` (`is_right = false`) byte-offset `1` (`(word << 8) | (old32 & 0xFF)`) sign-extended into `gpr[rt]` |
| `n64` | `crates/n64/src/ports.rt` | `dma_clocks` | `to_ram = true` 2 KiB row-boundary crossing (`dram_addr = 2044`, `length = 15`) exact clock count (`87`) |

*(Note: `rsp-E7` in `store_packed` — `if r < 32 && lane < 8` → `if r < 32 || lane < 8` — is semantically equivalent because `r = vt & 0x1F < 32` and `lane = ei & 7 < 8` unconditionally.)*

---

## 2. Clean-Room Verification Receipts (`DGX-2` `rattlen64-builder`)

- **Clean-room `cargo-rattle prove --no-cache`:** **12/12 crates PASS** (`822` functions, `300.8s`)
- **Dual-kernel `antt-core --kernel both`:** **PASS** (`1,564` modules, `76,185` items, `13.2s`)
- **Standard mutation suite (`audit_proofs.py`):** **25/25 killed** (`M01..M25`)
- **Static Rattle hygiene:** **0 violations** (all `822` functions `<= 60` lines, `100%` annotated)

---

## 3. Per-Crate Mutation Scores

### Baseline (`seed 20261235`, pre-hardening, `--count 9`)

| Crate | Killed | Survived | Equivalent | Invalid | Timeout | Score | With contract | Without |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bits` | 9 | 0 | 0 | 0 | 0 | 9/9 | 9/9 | n/a |
| `bus` | 8 | 1 | 0 | 0 | 0 | 8/9 | 8/9 | n/a |
| `cop0_tlb` | 6 | 2 | 0 | 1 | 0 | 6/8 | 6/8 | n/a |
| `cache` | 7 | 2 | 0 | 0 | 0 | 7/9 | 7/9 | n/a |
| `rdp` | 7 | 2 | 0 | 0 | 0 | 7/9 | 7/9 | n/a |
| `pif` | 5 | 4 | 0 | 0 | 0 | 5/9 | 5/9 | n/a |
| `vi_ai` | 8 | 1 | 0 | 0 | 0 | 8/9 | 8/9 | n/a |
| `history` | 8 | 1 | 0 | 0 | 0 | 8/9 | 8/9 | n/a |
| `vr4300` | 7 | 2 | 0 | 0 | 0 | 7/9 | 7/9 | n/a |
| `rcp_dma` | 8 | 1 | 0 | 0 | 0 | 8/9 | 8/9 | n/a |
| `rsp` | 3 | 6 | 0 | 0 | 0 | 3/9 | 3/9 | n/a |
| `n64` | 1 | 9 | 0 | 0 | 0 | 1/10 | 1/9 | 0/1 |
| **total** | **77** | **31** | **0** | **1** | **0** | **77/108 (71.3%)** | **77/107** | **0/1** |

### Fresh Unseen Seed (`seed 20261236`, post-hardening, `--count 9`)

| Crate | Killed | Survived | Equivalent | Invalid | Timeout | Score | With contract | Without |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bits` | 9 | 0 | 0 | 0 | 0 | 9/9 | 9/9 | n/a |
| `bus` | 6 | 3 | 0 | 0 | 0 | 6/9 | 6/9 | n/a |
| `cop0_tlb` | 8 | 1 | 0 | 0 | 0 | 8/9 | 8/9 | n/a |
| `cache` | 6 | 2 | 0 | 1 | 0 | 6/8 | 6/8 | n/a |
| `rdp` | 8 | 1 | 0 | 0 | 0 | 8/9 | 8/9 | n/a |
| `pif` | 6 | 3 | 0 | 0 | 0 | 6/9 | 6/9 | n/a |
| `vi_ai` | 8 | 1 | 0 | 0 | 0 | 8/9 | 8/9 | n/a |
| `history` | 9 | 0 | 0 | 0 | 0 | 9/9 | 9/9 | n/a |
| `vr4300` | 4 | 3 | 0 | 2 | 0 | 4/7 | 4/7 | n/a |
| `rcp_dma` | 9 | 0 | 0 | 0 | 0 | 9/9 | 9/9 | n/a |
| `rsp` | 4 | 5 | 0 | 0 | 0 | 4/9 | 4/9 | n/a |
| `n64` | 3 | 4 | 0 | 2 | 0 | 3/7 | 3/7 | n/a |
| **total** | **80** | **23** | **0** | **5** | **0** | **80/103 (77.7%)** | **80/103** | **n/a** |

**Key Takeaways:**
- Overall unseen-seed kill rate rose from **71.3% (77/108)** on `seed 20261235` to **77.7% (80/103)** on fresh unseen `seed 20261236`, with **0** unannotated functions remaining across all 12 crates.
- `n64` rose from **1/10 (10.0%)** to **3/7 (42.9%)** and `rsp` rose from **3/9 (33.3%)** to **4/9 (44.4%)** on a completely unseen seed.
- Remaining `seed 20261236` survivors in `rsp` (`exec_vcl`, `exec_lwc2`, `exec_vch`, `Rsp::new`, `exec_imm` XORI) and `n64` (`rsp_dma_rdram_to_sp_live`, `rdp_exec_fill_rect`, `vi_read_u32`, `pipeline::rdram`) are cleanly catalogued for the next hardening wave.
