# RattleN64 Wave 5 Overnight Goals (Post-`f4f7459`)

**Starting Commit:** `f4f7459` (`main`, 819/819 functions 100%, 402/402 strict Maraca deps, 85/106 = 80.2% frozen 108-mutant holdout, 308/317 = 97.2% active SP+VI, 282/317 = 89.0% clean commercial runs)  
**Constraints:** Offline only — **DO NOT** touch the physical N64 console. Keep `main` green with clean-room dual-kernel `antt-core` certification (`new` + `proved`) + 25/25 standard mutations before pushing.

---

## Goal 1: Push Frozen Holdout Mutation Kill Rate from 80.2% → >= 90%
- Target the 21 surviving valid mutants in `docs/validation/wave4-mutation-hardening.md` (`85/106` → `>= 96/106`) with zero-executable-change `ensures` clauses across `rsp`, `vr4300`, `n64`, `rdp`, and `pif`.
- Re-verify against a fresh unseen mutation seed so we don't overfit to the 108-mutant panel.

## Goal 2: Triage & Fix the Remaining 9 Non-Booting Commercial ROMs (`308/317` → `>= 314/317`)
- Inspect the 9 remaining ROMs that did not reach active SP+VI in `docs/validation/wave4-commercial.md` (including the 1 remaining CIC-6105 title and any EEPROM/FlashRAM/Controller Pak/Save-type blockers).
- Implement silicon-faithful fixes (e.g., 16 kbit EEPROM / FlashRAM / MemPak stubbing where needed), re-run those 35 non-clean commercial ROMs, and update `docs/validation/wave4-commercial.md` → `wave5-commercial.md`.

## Goal 3: Offline VI Scanline & RDRAM Bank-Conflict Timing Candidate
- Build an offline `tools/timing_candidate/` patch modeling active VI scanline DMA bursts + RDRAM bank-conflict contention to improve the `0/16` active-video contrast and `1/36` paired-conflict metrics without regressing `5,088/5,088` paired platform checks.
- Keep it isolated as a timing-candidate patch (do not break default/pipeline release parity) and document exact model-vs-historical-silicon metrics.

## Goal 4: Clean-Room Dual-Kernel Certification, README Update & Push
- Run full `make source-check`, `make evidence-check`, `make regression` (`5,088/5,088` default & `--pipeline`), `make smoke`, and clean-room dual-kernel `antt-core` replay (`new` + `proved`) + 25/25 mutations.
- Update `README.md` with the new Wave 5 numbers, commit cleanly, and push to `origin/main`.
