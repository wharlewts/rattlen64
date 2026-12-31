# Wave 9: ParaLLEl-RDP `copy` → `1-cycle textured` Conformance Expansion (Read-Only Intake)

**Date:** 2026-12-31  
**Scope:** Step 4 of `BLINDSTUDY-2026-12-31.md` — generalized ParaLLEl-RDP capture with nonzero initial RDRAM/TMEM transport verification and baseline replay against `rdp_reference_replay` (`crates/` strictly read-only).

## Provenance & Build

- **ParaLLEl-RDP revision:** `1cecd042b2619bc505c12bfdc713808386f2b54d`
- **Angrylion-RDP-Plus submodule:** `31bdb1f0a79dd726017a38432540c6b5db0fa117`
- **Capture workspace:** `/local/storage/abec/dev/.work/wave9_rdp/` (`prepare_capture.py` + `n64-rdp-capture` + `capture_and_replay.py`)
- **RattleN64 replay binary:** `/var/tmp/rn64-rdp-repair/rdp_reference_replay` (exact post-repair release binary from `parallel-rdp-fill-repaired-replay.json`, `sha256: bbf25e72b9616fc75c146cf5c341067269f47b360869dcc34bc45f22ed058447`)
- **Machine-readable receipt:** `/local/storage/abec/dev/.work/wave9_rdp/wave9-rdp-results.json`

## Nonzero Initial RDRAM / TMEM Transport & Deliberate Mismatch Verification

The generalized exporter snapshots three artifacts per case before and after upstream two-renderer agreement (`====== PASSED ======`):
1. `*.dpc` — big-endian 32-bit DP command stream (`216`–`384` bytes).
2. `*.init_rdram.gz` — full 4 MiB RDRAM immediately prior to primitive submission (byte-swapped `i ^ 3` to big-endian).
3. `*.init_tmem.gz` — full 4 KiB TMEM immediately prior to primitive submission.
4. `*.rdram.gz` — expected final 4 MiB RDRAM after ParaLLEl-RDP and Angrylion agree.

All 8 cases passed gzip round-trip equality checks. Deliberate 1-bit corruption checks on `copy-16bpp-fb4-0` (which exercises both randomized 4 MiB RDRAM and randomized 4 KiB TMEM) confirmed exact mismatch detection:

| Artifact | Nonzero Bytes | Deliberate 1-Bit Flip Detected | Reported Diff Bytes | First Byte |
|---|---:|---|---:|---:|
| `init_rdram` | `4,177,918` | **YES** | `1` | `0` |
| `init_tmem` | `4,079` | **YES** | `1` | `0` |
| `expected_rdram` | `4,163,380` | **YES** | `1` | `0` |

## Replay Results (`0/8` Pass, `0` Runner Errors)

All 8 cases completed XBUS DP submission in `rdp_reference_replay` (`RDP_REFERENCE_REPLAY_OK`, `DPC_CURRENT == DPC_END`, `dp_sync_count == 1`), but all 8 produced **0 nonzero RDRAM bytes** (`actual_rdram_sha256 = bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8`, all-zero 4 MiB).

| Family | Case | DPC (B) | `commands_sha256` (12) | `expected_rdram_sha256` (12) | Init RDRAM NZ | Init TMEM NZ | Exp NZ | Act NZ | Diff Bytes | First Diff (`addr`: exp → act) |
|---|---|---:|---|---|---:|---:|---:|---:|---:|---|
| `copy` | `copy-16bpp-fb16-0` | 376 | `f80594c74405` | `42a14157848f` | 0 | 4,079 | 33,625 | 0 | 33,625 | `0x671e` (`26398`): `0x40` → `0x00` |
| `copy` | `copy-8bpp-fb8-0` | 376 | `65a686f2cb30` | `3314398a3e3d` | 0 | 4,079 | 2,113 | 0 | 2,113 | `0x2958` (`10584`): `0x82` → `0x00` |
| `copy` | `copy-16bpp-fb4-0` | 376 | `4c52e1b991c3` | `5bb06e7c412d` | 4,177,918 | 4,079 | 4,163,380 | 0 | 4,163,380 | `0x0000` (`0`): `0xff` → `0x00` |
| `copy` | `tex-rect-0` | 216 | `6a55c74a3507` | `66c1dd8526c5` | 0 | 4,079 | 14,091 | 0 | 14,091 | `0x2088` (`8328`): `0x82` → `0x00` |
| `1cycle-textured` | `tex-rect-i8-0` | 216 | `b010a78a3e5c` | `a48b73bcc90d` | 0 | 4,079 | 6,899 | 0 | 6,899 | `0x1185` (`4485`): `0xae` → `0x00` |
| `1cycle-textured` | `tex-rect-i8-1` | 368 | `100930fdc97e` | `933d6ac09448` | 0 | 4,079 | 47,058 | 0 | 47,058 | `0x1183` (`4483`): `0x2c` → `0x00` |
| `1cycle-textured` | `interpolation-color-texture-rgba4-0` | 376 | `7f4ac574f587` | `98893bd957b5` | 0 | 4,079 | 45,536 | 0 | 45,536 | `0x2e7c` (`11900`): `0xce` → `0x00` |
| `1cycle-textured` | `texture-convert-1cycle-RGBAplain-0` | 384 | `ac83531d83ad` | `970b188a027b` | 0 | 4,079 | 606 | 0 | 606 | `0x4770` (`18288`): `0x7c` → `0x00` |

## First-Mismatch Reduction & Architectural Blockers

1. **No 4 KiB TMEM backing store or initial-state seeding in RattleN64 / replay runner:**
   - `crates/rdp` only models the 24-bit `DPC_TMEM` counter (`n64.rdp.tmem`), with no 4 KiB TMEM array.
   - `tools/renderer_diff/replay/src/main.rt` always initializes 4 MiB RDRAM to zero (`n64.bus.write_u32(0x318, 0)`) and has no CLI flags to load `init_rdram` or `init_tmem`. On `copy-16bpp-fb4-0`, this alone causes immediate divergence at byte `0` (`0xff` vs `0x00`).
2. **Missing draw effects for `copy` and `1-cycle textured` primitives:**
   - `crates/n64/src/rdp_ops.rt` consumes `OP_TEX_RECT` (`0x24`), `OP_TEX_RECT_FLIP` (`0x25`), and textured `0x0f` triangles (advancing `DPC_CURRENT` to `DPC_END` and raising `SyncFull`), but emits zero pixel writes to RDRAM.
3. **Recommended next implementation order (once `crates/` is unlocked):**
   - **RDP-TMEM-01:** Add 4 KiB TMEM state + `LoadTile`/`LoadBlock`/`LoadTlut` + extend `rdp_reference_replay` to accept optional `--init-rdram` and `--init-tmem` arguments.
   - **RDP-COPY-01:** Implement `CycleType::Copy` draw path for `tex-rect-0` (`0x24`/`0x25`) and `copy-16bpp-fb16-0` / `copy-8bpp-fb8-0` (`0x0f`).
   - **RDP-TEX1-01:** Implement `CycleType::Cycle1` textured sampling (`tex-rect-i8-0/1`, `interpolation-color-texture-rgba4-0`, `texture-convert-1cycle-RGBAplain-0`).
