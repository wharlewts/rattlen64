# RattleN64 2-Hour Dual-Cluster Sprint Plan (512 CPU Threads)

**Baseline commit:** `8bc63c5` (`crates_sha256 = 4acbc2cea9c1838d89b90cfd5f298c279beb252762d15db0bf40ba750c6ec55e`)  
**Starting metrics:** `431 / 792` functions with postconditions (`54.4%`, `1,702` clauses), `277 / 389` strict public dependency names (`71.2%`, `112` uncovered), `28 / 28` called dependency names (`100%`), `8,978` dual-kernel `antt-core` modules/kernel (`9,013` on all 4 live timing builds), `5,016` platform regression checks across `54` paired probes (`100%` default & `--pipeline`).  
**Compute budget:** Two Kubernetes compute clusters (`256` CPU threads each = **512 threads total**), running containerized builder and worker pods in the dedicated `rattlen64` namespace.

---

## Target Outcomes at T+120 min

| Metric | Start (`8bc63c5`) | 2-Hour Target | How It Is Verified |
|---|---:|---:|---|
| Strict public dependency coverage (`Maraca 0.1.17`) | 277 / 389 (71.2%) | **334 / 389 (85.9%)** | `coverage_inventory.py` across 5 newly completed 100% crates (`vr4300`, `cop0_tlb`, `cache`, `pif`, `rcp_dma`) |
| Functions with explicit postconditions | 431 / 792 (54.4%) | **~490 / 792 (61.9%+)** | `console-functions.csv` + `check_dashboard.py` |
| Untimed `N64::step` instruction coverage | 30 LW/SW + MI Repeat | **+6 `imm6` opcodes promoted + ≥1 new step case** | Dual-kernel `antt-core` + `imm6` & directed fault rejections |
| Wave 2 multi-emulator differential fuzzing | 135 ROMs (14,916 recs) | **+500 ROMs (~50,000+ recs) + 9 external ROM triage** | 4-emulator fleet (`rattlen64`, Ares, Gopher64, CEN64) across 256 threads (~900 runs/s) |
| Physical N64 silicon verification | 30 warm captures (483 + 115) | **Wave 2 tie-break + 4 new expansion packs** | Paired warm captures (3 normal + 3 silent), controls + `audit_pair.py` |
| Platform regression suite (`make regression`) | 5,016 checks (54 packs) | **5,500+ checks (58–59 packs)** | `100%` pass in both default & `--pipeline` modes on certified runner |
| Clean-room dual-kernel `antt-core` certification | 5 trees certified | **All 5 updated trees + directed mutation audit** | `audit_proofs.py` (`25/25`) + `replay_core.py` (`new` + `proved`) + `make evidence-check` |

---

## Non-Negotiable Stop Rules

1. **Emulators never override silicon.** Never modify `crates/` semantics on emulator consensus alone — every Wave 2 bug lead MUST be confirmed on our physical N64 before merging a behavioral fix.
2. **Physical lab hygiene.** Run `self-1` (rc=0), `bad-1` (rc=1), and `self-cp-1` (rc=0) before any new captures; record pre-run manifest + echoed fresh host nonce + warm/cold separation; stop immediately on any control failure.
3. **Timing stays UNPINNED.** Do not tune timing constants from emulator disagreement; keep timing candidates (`overlap`, `overlap-lane`, `wait`, `wait-lane`) isolated from default semantics.
4. **Proof hygiene (`AGENTS.md`).** All crates stay `#![total]`, game-independent (zero SM64 constants), functions `<= 60` lines, `match <= 40` arms, mandatory wrapping arithmetic, zero host `f32`/`f64`, zero GPL-3.0 code copied into MIT crates.
5. **Reversible version chain.** Every `crates/` release update appends a reversible patch to `tools/lw_sw_witness/prove_repeat_lw.py` so all historical `BASE`..`SILICON_FIXES` and 8 DP-retirement certificates remain offline-verifiable.
6. **Zero private artifacts in Git.** `make source-check` must pass with `0` rejected before commit/push.

---

## Minute-by-Minute Execution Schedule

### Phase 0 (`00–10 min`): Dual-Cluster 512-Thread Bring-Up & Baseline Lock
- **Cluster 1 (256 threads):** Deploy the digest-pinned `rattlen64` builder container in Kubernetes namespace `rattlen64` with full CPU/RAM allocation; stage the 4-emulator headless fleet (`rattlen64`, `ares`, `gopher64`, `cen64`, `sweep_all.py`) and `maraca 0.1.17`.
- **Cluster 2 (256 threads):** Verify `rattlen64-builder` and worker pods are healthy and idle, respecting co-tenant headroom.
- **Local baseline:** Confirm `make source-check && make evidence-check && make regression-images` pass on `8bc63c5`.
- **Checkpoint 0 (T+10 min):** Both clusters online (`~512` combined threads); 4-emulator sweep benchmark confirmed at `≥ 600 runs/s`.

---

### Phase 1 (`10–45 min`, 35 min): Full-Throttle Parallel Execution (512 Threads)

Run **Track A (Cluster 1, 256 threads)** and **Track B (Cluster 2, ~200–240 threads)** simultaneously with strict disjoint file ownership:

#### Track A — Cluster 1 (`256` threads): Wave 2 Differential Fuzzing & External ROM Triage
*Owns: scratch fuzz generators/ROMs outside Git + draft probe packs.*

1. **A1 · Triage the 9 failing external test images (`10–20 min`):**
   - Run all 9 historically failing external images (`240/249`) across `rattlen64` (default & `--pipeline`), `ares`, `gopher64`, and `cen64`.
   - Classify each failure into: (a) confirmed functional gap in `rattlen64` (queue for `next_tiebreak2`), (b) timing-only discrepancy (keep UNPINNED), or (c) harness/unsupported peripheral artifact.
2. **A2 · Wave 2 Targeted Fuzz Swarm (`15–45 min`, 4 parallel hunters × 64 threads = 256 threads):**
   Generate and sweep **500+ handwritten-MIPS fuzz ROMs (`~50,000+` records)** across the 4 un-fuzzed functional subsystems:
   - **Hunter 1 — COP0/TLB & Cache Edges (64 threads):** 64-bit `KX=1`/`SX`/`UX` XTLB refill boundaries, wired/random `TLBP`/`TLBWR`/`TLBWI` collisions, `CACHE` Hit/Index ops on dirty/alias lines, and simultaneous exception priority ties (IRQ vs TLB vs AdEL in delay slots).
   - **Hunter 2 — RSP VU/SU Wrap & SP DMA (64 threads):** 4 KiB DMEM/IMEM wrap boundaries on `LTV`/`STV`/`LQV`/`SQV`, strided `SP_RD_LEN`/`SP_WR_LEN` wraparound, `BREAK` + `INT_ON_BREAK` + `SINGLE_STEP`, and remaining VU flag/accumulator edges (`VCL`/`VCH`/`VCR`/`VMACQ`).
   - **Hunter 3 — RCP DMA & MMIO Corners (64 threads):** `DPC_STATUS` simultaneous set/clear masks, partial DP command boundaries, `PI_WR_LEN` unaligned & 2 KiB row-crossing transfers, and `SI`/`VI`/`AI` functional register readbacks.
   - **Hunter 4 — VR4300i 64-bit Load/Store & Traps (64 threads):** `LL`/`SC`/`LLD`/`SCD` exception-invalidation corners, `LWL`/`LWR`/`LDL`/`LDR`/`SWL`/`SWR`/`SDL`/`SDR` across page/cache boundaries, `MULT`/`DMULT`/`DDIV`/`DDIVU` edge operands, and `TGE`/`TLT`/`TEQ`/`TNE` in delay slots.
3. **A3 · Cluster & Package (`35–45 min`):**
   - Pack all `rattlen64`-outlier and disputed 3-way leads into one hardware-safe paired tie-breaker ROM (`next_tiebreak2`).
   - Pack 4-way unanimous functional checks into 4 clean expansion packs (`next_cop0ext`, `next_rspdma`, `next_mmioext`, `next_mem64`, target `~400–500` checks total).

#### Track B — Cluster 2 (`~200–240` threads): `M1` Strict Contract Sprint (`71.2% → 85.9%`) & `imm6` Promotion
*Owns: `crates/{vr4300,cop0_tlb,cache,pif,rcp_dma,n64}/` contracts & proofs.*

Run 6 parallel crate proof streams across worker pods (each crate proves in `10–30 s`):

| Worker | Target Crate | Current Strict Dep Coverage | Target | Specific Scope |
|---|---|---:|---:|---|
| B1 | `vr4300` | 16 / 24 (66.7%) | **24 / 24 (100%)** | Close remaining **8** public dep names (ALU/branch/FPU/muldiv invariants) |
| B2 | `cop0_tlb` | 28 / 38 (73.7%) | **38 / 38 (100%)** | Close remaining **10** public dep names (TLB probe/read/write & COP0 masks) |
| B3 | `cache` | 42 / 54 (77.8%) | **54 / 54 (100%)** | Close remaining **12** public dep names (I-cache/D-cache line & `CACHE` ops) |
| B4 | `pif` | 24 / 37 (64.9%) | **37 / 37 (100%)** | Close remaining **13** public dep names (Joybus parser, pak, EEPROM bounds) |
| B5 | `rcp_dma` | 18 / 32 (56.2%) | **32 / 32 (100%)** | Close remaining **14** public dep names (PI/SP/MI/VI DMA helpers) |
| B6 | `n64` (`imm6` + step) | 30 LW/SW + Repeat | **+6 `imm6` opcodes + ≥1 new step case** | Rebase & promote `tools/lw_sw_witness/imm6.patch` onto `crates/n64/` + add 1 new untimed `N64::step` case (cached Repeat `SW` or R-type shift/ALU) |

- **Quality gate per contract:** Every newly added `ensures` clause must specify a concrete functional postcondition (not vacuous `true`) and pass a quick targeted fault-injection mutation check (`cargo-rattle prove` rejects the broken body with `rc=101`).
- **Checkpoint 1 (T+45 min):** All 5 crates (`vr4300`, `cop0_tlb`, `cache`, `pif`, `rcp_dma`) + `imm6` pass `cargo-rattle prove`; Wave 2 fuzz leads + `next_tiebreak2` + expansion packs built and pre-screened across all 4 emulators.

---

### Phase 2 (`45–75 min`, 30 min): Physical N64 Silicon Tie-Break & Wave 2 Integration
*Requires exclusive physical lab lock; keep warm & cold resets separate.*

1. **Physical N64 qualification & captures (`45–63 min`):**
   - Run qualification controls (`self-1` rc=0, `bad-1` rc=1, `self-cp-1` rc=0) at `720×480`.
   - Capture 6 warm runs (3 normal + 3 silent, unique echoed nonces) for `next_tiebreak2` and each Wave 2 expansion pack (`next_cop0ext`, `next_rspdma`, `next_mmioext`, `next_mem64`).
   - Run `tests/hw_probes/audit_pair.py` and decode the 5-way silicon comparison (`N64` vs 4 emulators).
2. **Apply ONLY silicon-confirmed Wave 2 fixes (`63–72 min`):**
   - Merge Track B (`M1` contract sprint + `imm6`) with any hardware-confirmed Wave 2 semantic fixes in `crates/` (zero speculative changes for emulator-only disagreements or ISA-undefined quirks!).
   - Integrate all silicon-verified expansion packs + deterministic `next_silicon2` regression checks into `tests/hw_probes/` and archive sanitized evidence in `docs/validation/`.
3. **Fast pre-proof gate (`72–75 min`):**
   - Build `nemu64_runner` & `boundaries`; run `make smoke`, `tools/boundaries/check.py`, all `5,500+` platform checks in default & `--pipeline` modes, and re-sweep all Wave 2 fuzz ROMs (must show `0` regressions).
- **Checkpoint 2 (T+75 min):** Code freeze on `crates/`; `100%` pass on all `5,500+` checks in both modes and `100%` match on all fixed physical N64 tie-breaker records.

---

### Phase 3 (`75–105 min`, 30 min): Dual-Cluster 512-Thread Dual-Kernel `antt-core` Certification
1. **Wire version chain (`75–78 min`):**
   - Generate reversible patch (`git diff 8bc63c5 -- crates/`) in `tools/lw_sw_witness/`, append to `prove_repeat_lw.py` (`VERSIONS`/`DIFFS`), update `test_repeat_paths.py`, `test_repeat_archives.py`, and `rdp_contracts.py`, and verify all timing patches (`tandem.patch`, `repeat-format.patch`, `drain.patch`, `lane.patch`) apply cleanly.
2. **Parallel 5-tree dual-kernel certification across 512 threads (`78–103 min`):**
   - **Cluster 1 (`256` threads):**
     - `main` (`audit_proofs.py` 12 crates + 25 std mutations + `replay_core.py` dual-kernel `new`+`proved` at `-j 32` + `coverage_inventory.py` Maraca 0.1.17 + `check_dashboard.py`)
     - `overlap` + `overlap-lane` (`audit_proofs.py` + `replay_core.py` `-j 24` + `frame_panel` 13 directed mutants at `--workers 8`)
   - **Cluster 2 (`~200–240` threads):**
     - `wait` + `wait-lane` (`audit_proofs.py` + `replay_core.py` `-j 24` + `frame_panel` 13 directed mutants at `--workers 8`)
     - Directed mutation panel on the newly added `vr4300`/`cop0_tlb`/`cache`/`pif`/`rcp_dma` contracts (verifying `100%` rejection of deliberate edits in the newly covered functions) + `transition_mutations.py`.
3. **Collect certified artifacts (`103–105 min`):**
   - Pull `console-audit.json`, `console-functions.csv`, `dependency-coverage.json`, and `{overlap,overlap-lane,wait,wait-lane}-proof.json`.
- **Checkpoint 3 (T+105 min):** All 5 trees certified by BOTH `new` and `proved` `antt-core` kernels (`0` hygiene violations, `25/25` standard mutations, `13/13` directed timing mutations, `>= 85%` strict dependency coverage).

---

### Phase 4 (`105–120 min`, 15 min): Release Gates, Coverage Banner, Push & Report
1. **Run all release gates on the final tree:**
   - `make source-check` (`0` rejected)
   - `make evidence-check` (all offline tests + `12/12` timing-candidate certificates)
   - `make regression-images` (all paired probes + negative controls + `tests/hw_probes` unittests)
   - Full platform regression (`5,500+` checks in both default & `--pipeline` modes on the newly certified runner)
2. **Update public dashboards & docs:**
   - Regenerate `assets/contract-coverage-<sha8>.svg` with exact new `%` bars (`~62%` functions, `~85.9%` strict deps, `100%` called deps).
   - Update `README.md` (`%` tables, per-crate breakdown, module totals, platform check counts, Wave 2 silicon summary) and `goals.md`.
3. **Commit, push & publish:**
   - Commit cleanly and push `origin/main` (`wharlewts/rattlen64`).
   - Publish the readable sprint report to `data.ai.abe.cx/pages/` (verified inside the site pod) and return the plain URL.

---

## What Remains After This 2-Hour Sprint

- **Final `M1` push (`85.9% → 100%` strict deps):** Only `rsp` (20 names) and `bits` (35 names) remain to achieve `maraca audit --level strict` across the entire 12-crate workspace.
- **Physical timing session (`M3`):** Run the ready-made `dpgrid`/`dpclear`/`dpredirect`, `aipair`/`aiinter`, and `sp_skip`/`position-cross` timing discriminators on physical N64 to pin DP retirement, AI `LEN`, and SP/VI timing.
- **Whole-console composition (`M4`/`M5`):** Extend untimed `N64::step` proofs to branches, shifts, and exceptions, then lift bounded DMA-vs-D-cache coherence witnesses outside `crates/`.
