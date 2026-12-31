# Lock-In Reassessment #2: Uncommitted Wave 7 Breakthroughs & Ecosystem Sync

**Date:** 2026-12-30  
**Mode:** Assessment Mode (`lockin`) — independent ground-truth audit across `rattlen64`, `trueN64`, and `gameReplays`.

---

## 1. Independently Verified Ground Truth

| Repo | State | Verified Accomplishments |
|---|---|---|
| **`rattlen64`** (`HEAD @ 36c3806`, **DIRTY**) | **18 modified + 70+ untracked files** | Massive **Wave 7** silicon + conformance campaign sitting uncommitted: **PI DMA** passes **`24,512/24,512` (100%)** hardware-golden cases; **ParaLLEl-RDP / Angrylion** fill/rect conformance repaired from **`0/20` → `20/20` (100%)** full 4 MiB RDRAM hash match and confirmed on physical N64; **VNULL** verified `96/96` words; **COP1** matches `191/228` (`114/114` no-VI controls, max `<= 2` Count ticks on VI reads). |
| **`trueN64`** (`main @ 36c5ac9`, **CLEAN**) | **v0.1.0-preview.1 + 2 commits** | Built **SDL2 desktop frontend**, sped up VI/AI timer ticks without changing timing, added `--json` CLI output and multi-controller `.m64` P1 extraction. Currently pinned to `rattlen64 @ 36c3806` (does not yet have Wave 7's RDP/PI fixes). |
| **`gameReplays`** (`main @ de75582`, **CLEAN**) | **Complete & validated** | Expanded N64 replay corpus, mapped library coverage, optimized `.m64` extraction, and verified N64 playback evidence. |
| **Physical N64 (`0:15`)** | **Needs power-cycle** | Warm reset did not clear a wedged controller poll state (`frame 2/600`); keep physical console untouched until power-cycled. |

---

## 2. Critical Findings

1. **Highest-Risk Gap — Massive Uncommitted Wave 7 in `rattlen64`:** `24,512/24,512` PI DMA timing, `20/20` ParaLLEl-RDP/Angrylion conformance (silicon-confirmed), and `96/96` VNULL verification are all sitting uncommitted on disk without a clean-room dual-kernel `antt-core` commit or `origin/main` push. **Land and certify this immediately before starting any new edits.**
2. **`trueN64` is 1 sync away from inheriting Wave 7's RDP & PI DMA fixes:** As soon as Wave 7 lands on `rattlen64` `main`, running `python3 scripts/sync_core.py` in `trueN64` brings all 20/20 RDP fill/rect fixes and 24,512/24,512 PI DMA timing fixes straight into the playable SDL2 emulator.
3. **Keep physical N64 offline until power-cycled:** Do not queue any hardware probes until the user power-cycles the console.

---

## 3. Revised Prioritized Objectives

| ID | Priority | Repo | Objective | Acceptance Criteria |
|---|---|---|---|---|
| **OBJ-W7-CERT** | **P0** | `rattlen64` | **Certify, commit, and push Wave 7 to `origin/main`** | Clean-room dual-kernel `antt-core` (`new` + `proved`) PASS, `25/25` standard mutations, `5,088/5,088` paired regression, `20/20` ParaLLEl-RDP replay, `make source-check` PASS, `README.md` updated, committed & pushed (excluding scratch `goals-*.md` / `LOCKIN-ASSESSMENT.md`). |
| **OBJ-TRUEN64-SYNC** | **P1** | `trueN64` | **Sync `trueN64` core to Wave 7 & run `gameReplays` regression** | `python3 scripts/sync_core.py` updates `core/PIN.json`, `cargo test --workspace` + `cargo build --release` PASS, deterministic replay verified against `gameReplays`. |
| **OBJ-RDP-EXPAND** | **P2** | `rattlen64` | **Expand ParaLLEl-RDP conformance (`RDP-IMPORT-02`) + unblock `DK64`** | Add copy/textured/combiner RDP suites to `tools/renderer_diff/` and resolve DK64's CIC-6105 IPL3/RSP mismatch (`314/317 = 99.1%`). |

---

## 4. Copy-Ready Execution Prompt for `OBJ-W7-CERT` (P0)

```text
Certify, commit, and push the uncommitted Wave 7 work in `/local/storage/abec/dev/rattlen64` (offline only — do not touch the physical N64 console):
1. Run `make source-check`, `make check`, `make prove`, `audit_proofs.py` (0 hygiene violations, 25/25 standard mutations), clean-room dual-kernel `replay_core.py` (`new` + `proved`), `5,088/5,088` paired platform regression (default & `--pipeline`), and `20/20` ParaLLEl-RDP fill/rect replay.
2. Update `README.md` with the Wave 7 breakthroughs (24,512/24,512 PI DMA timing, 20/20 ParaLLEl-RDP/Angrylion fill+rect conformance confirmed on silicon, 96/96 VNULL).
3. Stage all Wave 7 source, probe, tool, and validation files (excluding untracked `goals-*.md` and `LOCKIN-ASSESSMENT.md`), commit cleanly on `main`, and push to `origin/main`.
4. Then run `python3 scripts/sync_core.py` in `/local/storage/abec/dev/trueN64`, verify `cargo test --workspace`, and commit the Wave 7 core sync on `trueN64` `main`.
```
