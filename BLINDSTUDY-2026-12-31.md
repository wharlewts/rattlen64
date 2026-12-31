# Blind Study Synthesis: RattleN64 Path to 100% Test Completion (`main @ 7ca736c`)

**Date:** 2026-12-31  
**Protocol:** Blind Round 1 (`blindstudy` skill) — neutral factual brief, read-only independent harnesses, zero leading recommendations.

---

## 1. Reviewer Participation & Provenance

| Harness | Model | Mode | Status | Output |
|---|---|---|---|---|
| **Codex** | `gpt-6.2-sol` | `codex exec --sandbox read-only` | **COMPLETED (`2m19s`)** | `16,073` bytes (`/local/storage/abec/dev/.work/blindstudy/codex.md`) |
| **Grok** | `grok` | `grok -p` (read-only) | **COMPLETED (`7m44s`)** | `19,019` bytes (`/local/storage/abec/dev/.work/blindstudy/grok.md`) |
| **Claude** | `claude` | `claude -p --permission-mode plan` | **TIMED OUT (`>8m`, `0` bytes)** | Cancelled cleanly; never simulated. |

---

## 2. Unanimous Areas of Agreement (Codex + Grok + Lock-In)

1. **Redefine "100%" as a frozen, adjudicated release matrix — not literal 100% across stale/contradictory oracles:**
   - Separate every test into 4 explicit classes: *(a) exact match*, *(b) silicon-ranged*, *(c) historical fixture with silicon-verified oracle override* (e.g., `RSPCP2V073` VNULL), and *(d) unpinnable warm-reset phase variance* (e.g., `Cause.IP2` gaps 18–22).
   - Explicitly decide whether `default` mode is functional-only (removing synchronous PI DMA from the timing gate) or whether both `default` and `--pipeline` must pass timing.
2. **`CP1TIMINGNTSC` (`0/40`), `CPUTIMINGNTSC`, and VI/RDRAM bank conflicts share ONE root cause — VI cadence (`H_SYNC`), NOT COP1 arithmetic:**
   - Do **not** touch COP1 instruction latencies (`114/114` no-VI controls already pass).
   - Both reviewers independently identified that `rattlen64` advances VI from `V_SYNC` alone (`2976` cycles/half-line), producing a short Count window (`~761,847–761,860` vs console `762,658–762,678`), which shifts the VI-dependent loop exit (`ABSD 56,434` vs `56,095`) and breaks downstream bank-conflict alignment.
3. **Keep `vi-bank-conflict.patch` offline:** Both agree `0/36` paired conflicts and `0/6` bit-13 sign mismatch falsify the current overlay. Fix VI cadence first; never tune RDRAM bank rules on top of a wrong scanline period.
4. **Do NOT run broad 317-ROM sweeps, 235-suite RDP imports, or frozen-panel mutation climbs yet:** Run cheap, single-core **first-divergence discriminators** first:
   - **DK64:** Dump `IMEM[0x120..0x140]`, `RDRAM[0x2FE1C0]`, and `SP_WR_LEN=0xFE817000` retirement right after IPL3 on **both DK64 and Banjo-Tooie** (only DK64 checks the `0xAD170014` cookie!).
   - **BattleTanx / Global Assault:** Log the **first** `ExcCode=2` (`TLBL`) `BadVAddr`, `EPC`, `ASID`, and all 32 TLB entries (not just the final idle-thread snapshot).
   - **Namco Museum 64:** Dump main-thread state, SI DMA count, PIF RAM, and test with a `START` pulse (separate input-wait from SI/PIF stall).
5. **Unseen-seed mutation hardening must target `n64` (`2/9`) and `rsp` (`3/9`) via witness-first survivor triage — stop chasing frozen `20261232`.**
6. **ParaLLEl-RDP breadth must be imported family-by-family (`copy` → `1-cycle textured` → `combiner/AA/blender`) with nonzero initial RDRAM/TMEM/hidden-bit round-trip transport checks before widening.**

---

## 3. Novel Independent Discoveries (Surfaced by Blind Review)

- **Stale committed receipts caught by Grok:** `docs/validation/console-audit.json` still records `819` functions / `9,211` modules (Wave 5) while HEAD has `822` functions / `9,216` modules (Wave 7), and `seed 20261235` (`78/107`) has no committed mutant-list/per-crate JSON receipt yet.
- **`RSPCP2V073` is an upstream oracle conflict (Grok):** Physical N64 silicon already proved (`96/96` words) that `VNULL` **retains** the accumulator, whereas the historical `V073` PNG expects a cleared accumulator. Do NOT "fix" `rattlen64` to match the wrong PNG — adjudicate it as an oracle override.
- **BattleTanx scheduling hypothesis (Codex):** Historical Mupen64Plus `CountPerOp` sensitivity in BattleTanx means the early `TLBL` may be an upstream scheduling/interrupt divergence rather than a TLB translation bug — logging the first `TLBL` + upstream producer settles it immediately.
- **Current VI formal proofs pin `2976` (Grok):** Fixing VI cadence to inclusive `H_SYNC=3093` will also require updating the VI postconditions that currently pin `2976`.

---

## 4. Material Disagreements & Preserved Dissent

| Topic | Codex Position | Grok Position | Resolution |
|---|---|---|---|
| **ParaLLEl-RDP / VI intake timing** | Start RDP **and** VI pixel-processing intake now in parallel with timing work. | Start RDP `copy` → `textured` now, but **hold VI scanout suites** until VI cadence (`H_SYNC`) is repaired. | Adopt Grok's gating on VI scanout suites (avoids churn), while starting RDP `copy` family immediately in parallel. |
| **Default-mode PI DMA** | Scope decision required up front: either implement async PI in default mode or explicitly scope default mode as functional-only. | Same scope decision, leaning toward keeping default mode functional-only so pipeline mode owns the 100% timing gate. | Document explicit mode contract in `README.md` (`default` = functional, `--pipeline` = hardware timing) before scoring 100%. |

---

## 5. Revised 6-Step Execution Strategy to Reach True 100%

1. **Step 1 (Quick Hygiene — 15 min):** Freeze the release matrix + oracle classes (adjudicate `RSPCP2V073` as silicon-override, scope `default` vs `--pipeline` timing), refresh `console-audit.json` to `822/9,216`, and commit `seed 20261235` receipts.
2. **Step 2 (Last-4 Commercial Discriminators — <30 min, 1 core):** Run the 3 cheap diagnostic dumps (DK64 vs Banjo IMEM/cookie dump; BattleTanx first-`TLBL` `BadVAddr`+TLB dump; Namco Museum SI/PIF + `START` pulse). Fix any confirmed bugs → target `317/317` active SP+VI.
3. **Step 3 (Shared VI Cadence — `H_SYNC=3093`):** Test inclusive `H_SYNC=3093` against the geometry probe (`Count` in `762,658–762,678`, `ABSD` dropping from `56,434` → `56,091–56,095`) while preserving `114/114` no-VI COP1 controls, then re-run `CP1TIMINGNTSC` & `CPUTIMINGNTSC`.
4. **Step 4 (ParaLLEl-RDP Family-by-Family Expansion):** Add nonzero initial RDRAM/TMEM/hidden-bit transport check, import 4 `copy` cases → reduce first mismatch → `1-cycle textured` → `combiner/AA/blender` (also re-checking the 7 Peter Lemon graphics FAILs).
5. **Step 5 (Unseen-Seed Proof Hardening on `n64` & `rsp`):** Triage `seed 20261235` survivors in `n64` (`2/9`) and `rsp` (`3/9`) by distinguishing witnesses, add general contracts, and verify `>= 85%` (every crate `>= 6/9`) on fresh `seed 20261236`.
6. **Step 6 (Authorized Physical N64 Session — Post-Cadence):** With the power-cycled N64, run paired bit-13 bank-conflict + `Cause.IP2` within-reset controls to either pin bank contention or formally publish the unpinnable interior bracket.
