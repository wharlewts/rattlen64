# `rattlen64` Overnight Goal Plan — Wave 4 & Remaining Roadmap (`goals-overnight.md`)

**Starting Baseline (Certified & Pushed at `b4d6bb1` on private `wharlewts/rattlen64`):**
- Formal contracts: **`797 / 797 (100.0%)`** (`2,535` postconditions, `389/389` strict Maraca public deps, 5-tree dual-kernel `antt-core` certified).
- Blinded mutation kill rate: **`90.6%`** (`seed=20261230`), **`72.4%`** unseen (`seed=20261231`; `82.7%` across 9 crates, bottlenecked by `rsp`/`n64`/`vr4300`).
- Platform probes: **`55 / 55` packs (`5,088 / 5,088` checks, `100%`)**; `dillonb` `52/52`, `nemu64-base` `4,742/4,742`, `nemu64` COP1 stress `12/12`, `Dillonb/rsp-ruination` unlocked.
- Commercial N64 library (`317/317` audited via `swarm.py`): **`301/317 (95.0%)`** active SP+VI, **`277/317 (87.4%)`** running cleanly.
- Pre-proved staged patches ready in `/local/storage/abec/dev/.rn-emulators/roadmap_swarm/`:
  - `A2_cic6105_paks_watchlo.patch` (all `8/8` `CIC-6105` games boot into active SP+VI, `WatchLo`, Rumble Pak, 32 KiB SRAM)
  - `phase_b/B1_overlap_calibrated.patch` (silicon-calibrated `overlap` + `tandem` from `next_timing_cal`)
  - `C1_mut_tier23_95pct.patch` (11 Tier-2/3 `ensures` clauses)
  - `phase_c2/C2_rdp_write_bounds.patch` (proved RDP RDRAM write-bounds noninterference footprint)

**Non-Negotiable Rules (`AGENTS.md` + `swarm/SKILL.md`):**
- **100% software/compute overnight** — do NOT touch the physical N64 console unattended (queue any new silicon probes for morning).
- Never modify `crates/` on emulator consensus without physical N64 confirmation (all fixes in `A2`/`B1`/`C1`/`C2` are already silicon-confirmed or pure contract/noninterference additions).
- Keep `crates/` `#![total]`, `<= 60` total lines/fn, `<= 40` match arms, wrapping arithmetic, zero host `f32`/`f64`, zero game-specific constants, zero GPL/LGPL code, zero ROMs/private paths in Git (`make source-check` = `0` rejected).
- Keep `goals-overnight.md` untracked (never commit internal LAN IPs/paths).

---

## Phase 1: Merge, Dual-DGX Certify & Push Wave 4 (`A2 + B1 + C1 + C2`) + General Timing Fix
1. Merge `A2_cic6105_paks_watchlo.patch`, `C1_mut_tier23_95pct.patch`, and `C2_rdp_write_bounds.patch` cleanly onto `main` (`b4d6bb1`), plus:
   - Fix `n64.ai.step_ai(vi_cyc)` in `crates/n64/src/lib.rt` so AI & VI share the exact `1` PClock/tick domain in `pipeline_timing` mode (FrameZero general timing fix).
   - Add `PowerOn::ipl3_8mb_pipeline()` (`pipeline_timing: true, vi_line_period: 2976` → exact `781,200` `COP0 Count` ticks per 525-half-line NTSC field).
   - Apply `B1_overlap_calibrated.patch`'s calibrated constants into `tools/timing_candidate/tandem.patch` (and refresh any context lines in `tools/timing_candidate/{tandem,drain}.patch`, leaving `dp-retirement/*-base.patch` untouched).
2. Integrate sanitized `next_silicon3..8` + `next_timing_cal` regression packs into `tests/hw_probes/` (`55` → `61+` packs) and sanitized validation summaries into `docs/validation/`.
3. Wire reversible version patch (`tools/lw_sw_witness/wave4-cic6105-watchlo-rdpbounds.patch`) into `prove_repeat_lw.py`, `test_repeat_paths.py`, `test_repeat_archives.py`, and `tools/proof_mutation/rdp_contracts.py` (`32/32` witness tests PASS).
4. Run **5-tree parallel Dual-DGX Clean-Room Dual-Kernel `antt-core` (`new` + `proved`) certification** (`DGX-1` 248T: `main`, `overlap`, `overlap-lane` with `-j 64` / `--workers 16`; `DGX-2` 256T: `wait`, `wait-lane` with `-j 64` / `--workers 16`).
5. Update `README.md` (incl. fixing line 386's `792/792` → current `100%` count, adding `317/317` commercial matrix & `8/8` CIC-6105), `goals.md`, and coverage SVG.
6. Pass ALL 4 release gates (`make source-check` `0` rejected, `make evidence-check`, `make regression-images`, certified `make smoke` + `boundaries/check.py` + `tests/hw_probes/run.py --platform` default & `--pipeline`), commit cleanly, and `git push origin main`.

---

## Phase 2: Bisect the 17-Game IRQ Storm & Re-Swarm the 40 Non-Clean Commercial ROMs (`87.4% → 95%+`)
1. Rebuild `rattlen64-trace` and `rattlen64-tas-runner` from Wave 4 `main` in `/local/storage/abec/dev/.rn-emulators/avenues/wave4_verify/`.
2. Re-run all **40 previously non-clean commercial ROMs** from `/local/storage/abec/dev/.rn-emulators/avenues/full_317_swarm/results_317.json` (audited via `swarm/scripts/swarm.py audit`) — verifying all `8/8` `CIC-6105` games now run cleanly!
3. Lockstep-bisect 4 representative IRQ-storm titles (*1080° Snowboarding*, *Body Harvest*, *Indiana Jones*, *Doom 64*) and 2 stalls (*Resident Evil 2*, *Chameleon Twist*) to pinpoint the exact unacknowledged `MI_INTR`/`AI` interrupt bit; draft a hardware-safe `next_tiebreak9` probe ROM if any new silicon ambiguity appears (do NOT flash unattended).
4. Re-verify `rasky/n64_pi_dma_test`, `Dillonb/rsp-ruination`, and `Mr-Wiseguy/N64-Cache-Emulation-Tests` on Wave 4 `main`.

---

## Phase 3: Push Unseen Blinded Mutation Kill Rate `72.4% → 85%+` (DGX-1 248T)
1. Harden the exact 3 bottleneck crates from `seed=20261231` (`rsp` `2/9`, `n64` `3/8`, `vr4300` `4/8`) with meaningful functional `ensures` clauses (zero executable changes, `<= 60` total lines/fn, `0` hygiene violations across all 5 trees).
2. Run a fresh unseen 108-mutant blinded sweep (`seed=20261232`, 64 workers on DGX-1) targeting **`>= 85%` unseen kill rate** overall (`>= 7/9` on `rsp`, `n64`, and `vr4300`).

---

## Phase 4: Active VI Scanline RDRAM Contention (`critical-pair`) & `rattlen64-rs` Refresh
1. In an isolated timing-candidate patch, model **active VI scanline RDRAM bus-steal + RDRAM refresh phase** alongside `B1_overlap_calibrated`, and score offline against `docs/validation/critical-pair-observations.csv` to measure how many of the 36 conflict trials (`1/36` baseline) now fall inside the predicted band (documenting exact parameters for a fresh held-out physical N64 capture in the morning).
2. Re-run `strip_rattle.py` on Wave 4 `main`, rebuild `rattlen64-rs` (`rustc` `LLVM -O3`), verify bit-exact parity + IPS benchmark on *Super Mario 64* and *Ocarina of Time* (`CIC-6105`), and confirm `rattlen64-frontend` builds cleanly.

---

## Phase 5: Final Certification, Push & Morning Published Report
1. If Phase 3 hardened `crates/`, run final 5-tree Dual-DGX clean-room `antt-core` certification + all 4 release gates and push cleanly to `origin/main`.
2. Publish a comprehensive morning report to `https://data.ai.abe.cx/pages/<YYYY-MM-DD>-rattlen64-overnight-wave4/` (verified inside `deploy/data-abe-cx`, SSO-gated) and mark `<!-- GOAL_COMPLETE -->`.
