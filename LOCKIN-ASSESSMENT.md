# Lock-In Independent Reassessment: RattleN64 & FrameZero

**Date:** 2026-12-30  
**Mode:** Assessment Mode (`lockin`) — independent ground-truth verification, adversarial critique, and revised critical path.

---

## 1. Mission & Definition of Done

Two coupled projects share one core engine:
1. **RattleN64 (`wharlewts/rattlen64`, `main @ 3710477`):** A formally proved, hardware-faithful N64 console model in Rattle. **Done** = 100% contract coverage with high unseen-mutant resilience (`>= 85%` on fresh seeds), `>= 99%` commercial boot (`>= 314/317`), clean release gates (`5,088/5,088`), and honest documentation of remaining physical timing limits.
2. **FrameZero + `framezero-turbo` + `aot`:** A high-IPC, bit-for-bit exact N64 discovery engine capable of settling the 24 N64 myths in `investigations/n64.csv` — headlined by **GoldenEye 007 Dam Agent `00:51` (`<= 3,119` ticks)** via legal controller inputs verified by `--independent` cold-boot replay and physical N64 hardware.

---

## 2. Independently Verified Current State

| Component | Classification | Verified Ground Truth |
|---|---|---|
| `rattlen64` Wave 5 (`3710477`) | **PROVEN / VERIFIED** | `819/819` (100%) function postconditions, `402/402` strict Maraca deps, `5,088/5,088` paired platform checks, `313/317` (**98.7%**) commercial active SP+VI, `286/317` (**90.2%**) clean, `101/106` (**95.3%**) frozen 108-mutant panel. |
| `rattlen64` Unseen-Seed Generalization | **VERIFIED (GAP)** | Fresh seed `20261234` killed **`81/107` (75.7%)** — `rsp` is **3/9 (33.3%)** and `vr4300` is **5/9 (55.6%)**. |
| `rattlen64` Offline VI/RDRAM Timing | **DISPROVEN (CURRENT MODEL)** | `vi-bank-conflict.patch` scored **0/36** paired conflicts (regressed from `1/36`) and **0/6** bit-13 conflicts. |
| `frameZero` (`d1e9de2`) | **VERIFIED** | First controller-only full Dam Agent completion (`4,398` ticks, `1,279` ticks above `0:51`), full RAM telemetry, 128-worker gate search. |
| `frameZero-turbo` | **VERIFIED** | `13.57M` steps/s single-core (`+32%`), `86.3 ms` instant binary checkpoints (**2,200× faster** than cold boot, 100% bit-for-bit exact), `dam_beam.py` chaining 2,880 exact trials in `3m45s` across 480 threads. |
| `frameZero-turbo/aot` | **VERIFIED (UNWIRED)** | 512 native blocks (`blocks.rs`) executing **75.78%** of all GoldenEye steps with **100% bit-for-bit lockstep parity** across all 1,565 polls / 1.65B steps. Discovered **56.96%** of all fetches are a 2-instruction idle loop (`0x7000071c`/`0x70000720`). |
| 24 N64 Myths (`investigations/n64.csv`) | **VERIFIED (3/24 SETTLED)** | `#06` 007 look-down (**CONFIRMED**, 3.71×), `#16` PD 4MB vs 8MB (**IDENTICAL** in shared mode), `#08` OoT Running Man (**IMPOSSIBLE**); `#03` DK64 (**BLOCKED** on DK64 boot); `#01` Dam 0:51 (**IN PROGRESS**). |

---

## 3. Critical Findings (Adversarial Reassessment)

1. **Highest-leverage speedup is sitting unwired on disk (`framezero-aot`):** `aot/blocks.rs` is already lockstep-verified and proved that **56.96% of all GoldenEye CPU fetches** are a single 2-instruction idle self-branch loop (`0x7000071c`/`0x70000720`). Wiring `aot` + exact idle-loop fast-forwarding (jumping cycles to the next VI/MI/timer event without breaking `Count`/cache/VI parity) into `framezero-turbo` gives an immediate **3×–10× exact speedup** before any further search.
2. **Discontinue blind offline VI/RDRAM timing parameter guessing:** `vi-bank-conflict.patch` went backwards (`1/36 → 0/36`). Without a targeted physical N64 arbitration probe, further offline parameter tweaking is low-value busywork.
3. **Stop overfitting `rattlen64` contracts to the frozen 108-mutant panel:** Frozen panel hit `95.3%`, but unseen seed `20261234` dropped to `75.7%` because `rsp` (`3/9`) and `vr4300` (`5/9`) still have weak general contracts. Future hardening must target `rsp` and `vr4300` broadly and be graded strictly on fresh unseen seeds.
4. **One single ROM fix (`Donkey Kong 64`) unblocks two projects at once:** DK64 is the last remaining CIC-6105 blocker in `rattlen64` (1 SP task, 0 VIs) — fixing it pushes `rattlen64` to **`314/317` (99.1%)** AND immediately unblocks **FrameZero Myth #03 (DK64 memory leak)**!
5. **`rattlen64/README.md` is 1 commit behind Wave 5:** Still displays Wave 4 numbers (`80.2%`, `308/317`, `282/317`) instead of Wave 5 (`95.3%` frozen / `75.7%` unseen, `313/317 = 98.7%` active, `286/317 = 90.2%` clean).

---

## 4. Revised Prioritized Objectives

| ID | Priority | Project | Objective | Acceptance Criteria |
|---|---|---|---|---|
| **OBJ-1** | **P0** | `frameZero-turbo` | **Wire `aot/blocks.rs` + exact idle-loop fast-forward into `framezero-turbo`** | `bench` on `fast-4370-3.pad` matches `2,768,745,914` cycles / `1,384,372,954` Count / `1,749` VI IRQs bit-for-bit with **>= 3× speedup**; deployed to `DGX-1` + `DGX-2`. |
| **OBJ-2** | **P0** | `rattlen64` | **Unblock `Donkey Kong 64` (and `Namco Museum 64` / `BattleTanx`)** | Lockstep-bisect DK64's 2-PC register-comparison stall against Ares/Gopher64, apply silicon-faithful fix, dual-kernel certify, reaching **`>= 314/317` (99.1%)** active SP+VI — unblocking Myth #03. |
| **OBJ-3** | **P1** | `frameZero` | **Run 5-split `dam_beam.py` anchored on `mission.pad` (`4,398` ticks) with AOT engine** | Cut Dam Agent verified completion time below **`3,600` ticks (1:00)** → **`3,240` (0:54)** → hunt **`<= 3,119` (0:51)** using `--load-ckpt`, `--pitch -80`, and boost/gate stratification. |
| **OBJ-4** | **P1** | `rattlen64` | **Harden `rsp` (`3/9`) and `vr4300` (`5/9`) contracts + update `README.md` for Wave 5** | Fresh unseen mutation seed `>= 85%` (with `rsp >= 7/9`, `vr4300 >= 7/9`), dual-kernel certified, `README.md` synced to Wave 5/6. |
| **OBJ-5** | **P2** | `frameZero` | **Settle Wave 2–3 myths (`#24` Dam determinism, `#03` DK64 leak post-OBJ-2, `#02`/`#11`/`#12` SM64)** | Machine-verified verdicts + reproducible commands/witnesses added to `investigations/n64.csv` scoreboard. |

---

## 5. Critical Path & Immediate Next Action

1. **Parallel Track A (`OBJ-1` → `OBJ-3`):** Wire `aot/blocks.rs` + exact idle-loop fast-forward into `framezero-turbo` (3×–10× exact speedup), then unleash `dam_beam.py` across 480 threads on `mission.pad`'s 5 splits.
2. **Parallel Track B (`OBJ-2` → `OBJ-4`):** Lockstep-bisect DK64's boot stall in `rattlen64` (unblocking both `314/317` and Myth #03) + harden `rsp`/`vr4300` contracts and sync `README.md`.
3. **Discontinue:** Blind offline VI/RDRAM timing parameter guessing (`vi-bank-conflict.patch`) until a physical N64 arbitration probe is scheduled.

---

## 6. Copy-Ready Execution Prompt for Highest-Priority Objective (`OBJ-1`)

```text
Wire `/local/storage/abec/dev/frameZero-turbo/aot/blocks.rs` and an exact idle-loop fast-forward for GoldenEye's 2-instruction idle self-branch loop (`0x7000071c`/`0x70000720`, 56.96% of all fetches) into `/local/storage/abec/dev/frameZero-turbo/framezero-turbo/`.
Requirements:
1. Preserve 100% bit-for-bit parity with `rattlen64` on `fast-4370-3.pad` (`2,768,745,914` cycles, `1,384,372,954` COP0 Count, `18,513,007` cache fills, `1,749` VI interrupts, `1,772` VI frames, and all 14 trace columns).
2. Measure single-core speedup vs the `13.57M` steps/s baseline and multi-core `dam_beam.py` throughput on `DGX-1` + `DGX-2`.
3. Deploy the verified release binary to `/tmp/fz-turbo/framezero-turbo` on both `DGX-1` and `DGX-2`.
4. Do not modify `/local/storage/abec/dev/rattlen64/crates/` or touch the physical N64 console.
```
