# N64 validation work plan

## Multi-emulator differential fuzzing → physical-N64 tie-break → dual-kernel certification

### Standing methodology goal

Use fast multi-emulator differential sweeps (`rattlen64`, Ares, Gopher64, CEN64) as a high-throughput **functional lead generator** before spending physical N64 lab time or clean-room `antt-core` proof time:

1. **Generate & sweep at scale (seconds, parallel CPUs):** Build handwritten big-endian MIPS probe packs and targeted fuzz ROMs covering under-exercised architectural corners (CPU/COP0/TLB, COP1 FPU, RSP SU/VU, RCP PI/SI/SP/DP DMA). Run 4-way differential sweeps and cluster every disagreement into: (a) 4-way unanimous functional probes ready for physical batch confirmation, (b) `rattlen64`-outlier bug leads, (c) third-party emulator bugs (`rattlen64 == majority != outlier`), and (d) 3-way/4-way microarchitectural quirks.
2. **Backtrack through physical N64 silicon (never trust emulators alone):** Pack all candidate bug leads and disputed tie-breakers into hardware-safe paired ROMs (normal + silent, bounded polls, full teardown, pre-run manifest, echoed host nonce, warm/cold separation). Execute `3 normal + 3 silent` captures per pack after passing `self`/`bad`/`self-cp` controls and audit via `tests/hw_probes/audit_pair.py`.
3. **Fix ONLY hardware-confirmed bugs, prove with dual-kernel `antt-core`, and lock with regression probes:** Apply minimal `#![total]` fixes + explicit contracts in `crates/`, wire a reversible version-chain patch in `tools/lw_sw_witness/prove_repeat_lw.py`, pass the fast functional regression gate (both timing modes + `tools/boundaries/check.py`), promote deterministic silicon-verified checks into `tests/hw_probes/`, and re-certify the live console tree plus all four live timing-candidate trees with fresh clean-room dual-kernel `antt-core` (`new` + `proved`) + `25/25` standard mutations + directed panels.

### Wave 4 software qualification

The contract-hardening follow-up raised the targeted mutation score in RSP, N64, and VR4300 from 9/25 to 21/25. The frozen 108-mutant holdout killed 85/106 valid mutants (80.2%). [Mutation hardening results](docs/validation/wave4-mutation-hardening.md)

The integrated candidate includes the staged CIC boot, cartridge and controller storage, WatchLo, functional postcondition, and RDP write-bound changes. Its static inventory contains 819 functions with postconditions and 2,593 postconditions. Clean-room replay passed on all five trees with both independent kernels. Main checked 9,188 modules per kernel, and each timing variant checked 9,230. [Timing replay records](docs/validation/wave4-timing-replay.json) All 40 commercial reruns produced verified receipts. Five CIC-6105 titles ran cleanly and seven reached active SP and VI. [Commercial rerun](docs/validation/wave4-commercial.md) Historical hardware captures for seven further discovery probes are archived with emitted-word checks and per-capture provenance. [Wave 4 discovery probes](docs/validation/wave4-silicon-discovery.md)

### Latest cycle results (December 30, 2026 — Wave 3 Silicon Fixes + Tier-1 Mutation Hardening)

| Stage | Scope & Result | Verdict |
|---|---|---|
| Wave 3 physical N64 silicon fixes (`+122` fixes) | Merged PIF/SI/Bus (`+48`: `next_tiebreak4` `98/99`, `4808` `SI_DRAM_ADDR` `16/16`, `IS64` `0x13FF_0000`, `osMemSize` `0x0000_0318`, `next_tiebreak7` `5101` exact 64DD open-bus `0x05080508`) and RSP/RDP/CPU (`+74`: `next_tiebreak3` `24/24`, `next_tiebreak5` `70/76` Angrylion parity, XBUS `sync_rsp_dmem_to_bus`; preserved `next_tiebreak7` `5104` Cart ROM `SB`/`SH` upper-byte bleed) | **`12/12` `nemu64-test`** (100% COP1 stress), **`4,742/4,742` `nemu64-base`**, **`52/52` `dillonb`**, `overlap`+`tandem` silicon timing confirmed; **`55` packs / `5,088` checks** (`100%` default & `--pipeline`), `13/13` smoke, `8,591` boundaries |
| Tier-1 mutation hardening & 100.0% contract coverage | Added `21/21` Tier-1 zero-exec-change `ensures` across `crates/` | Blinded mutation kill rate **`72.6% → 90.6%`**; **`797 / 797 (100.0%)`** workspace functions (**`2,535`** postconditions, **`46`** preconditions, **`0`** hygiene violations); **`389 / 389 (100.0%)`** strict Maraca `0.1.17` dependency coverage (`0` gaps) |
| Clean-room 5-tree dual-kernel `antt-core` certification | Fresh `new` + `proved` kernel replay + `25/25` standard mutations + directed timing mutations across `main` and all 4 live timing trees (`overlap`, `overlap-lane`, `wait`, `wait-lane`); reversible version patch `wave3-silicon-tier1-mut.patch` wired into `prove_repeat_lw.py` | **`9,125`** modules/kernel on `main`, **`9,171`** modules/kernel across all 4 live timing builds (`12/12` timing proofs, `24/24` recorded, `33/33` mutation, `84/84` witness, `82/82` timing_candidate, `7/7` slot_trace, `600/600` regression images, `0` source-check rejected) |

### Previous cycle results (December 30, 2026 — 100.0% Workspace Contract Coverage Certification)

| Stage | Scope & Result | Verdict |
|---|---|---|
| Full workspace contract coverage (`792 / 792`) | Closed all 184 remaining unannotated functions across `crates/n64` (`106`), `crates/history` (`37`), `vr4300` (`15`), `pif` (`8`), `bus` (`7`), `rsp` (`6`), `rcp_dma` (`3`), `cop0_tlb` (`1`), and `vi_ai` (`1`) with zero executable code changes and zero hygiene violations | **`792 / 792 (100.0%)`** workspace functions covered (**`2,495`** postconditions, **`46`** preconditions); **`389 / 389 (100.0%)`** strict Maraca `0.1.17` public dependency coverage (`strict: true, used_functional: true`, `0` gaps) |
| Clean-room 5-tree dual-kernel `antt-core` certification | Fresh `new` + `proved` kernel replay + `25/25` standard mutations + `13/13` directed timing mutations across `main` and all four live timing-candidate trees (`overlap`, `overlap-lane`, `wait`, `wait-lane`); reversible version patch `full-100pct-contracts.patch` wired into `prove_repeat_lw.py` | **`9,120`** modules/kernel on `main` (`2,913` console modules), **`9,168`** modules/kernel across all 4 live timing builds (`12/12` timing proofs, `24/24` recorded, `33/33` mutation, `84/84` witness, `82/82` timing_candidate, `7/7` slot_trace); `55` packs / `5,088` checks (`100%` default & `--pipeline`), `13/13` smoke, `8,591` boundaries |
| Wave 3 physical N64 tie-breaks (`next_tiebreak3` / `next_tiebreak4` / `next_tiebreak5`) | Paired physical N64 silicon captures completed for RSP `SINGLE_STEP` / `LL->MFC0`, PIF/Joybus/SI, and RDP rasterizer/triangle tie-breakers | Silicon-confirmed findings queued for the next functional bug-fix and `next_silicon3..5` probe integration wave |

### Previous cycle results (December 29, 2026 — Wave 2 & M1 Strict Sprint)

| Stage | Scope & Result | Verdict |
|---|---|---|
| Milestone `M1` strict sprint + `imm6` promotion | Closed all 112 remaining uncovered public dependency names across `vr4300`, `cop0_tlb`, `cache`, `pif`, `rcp_dma`, `bits`, and `rsp`, and promoted `imm6.patch` onto `main` | **`389 / 389 (100.0%)` strict public dependency coverage** (`maraca 0.1.17` `strict: true, used_functional: true`, `0` gaps); workspace function coverage **`608 / 792 (76.8%)`** (`2,063` postconditions) |
| Wave 2 4-emulator fuzz sweep | `535` fuzz ROMs (`32,944` records across COP0/TLB/Cache, RSP SU/VU/DMA, RCP MMIO, and VR4300i 64-bit/traps) | `4,341/4,341` RSP 4 KiB wrap, `2,998/2,998` RSP VU, `4,901/4,901` `PI_WR_LEN` parity; clustered 14 discriminating leads into `next_tiebreak2` (`87` records) |
| Wave 2 physical N64 tie-breaker (`next_tiebreak2`) | 6 paired warm captures (`720x480`, 6 unique nonces, `self`/`bad`/`self-cp` controls passed), 5-way comparison (`N64` vs 4 emulators) | Confirmed `rattlen64` beat Ares/Gopher64/CEN64 on 7 disputed classes; **confirmed 8 real `rattlen64` bugs** (RSP `BREAK` IRQ when `BROKE=1`, RSP `SINGLE_STEP` delay-slot preservation, TLB OOB `TLBWI`/`TLBWR` no-op, SP DMEM unaligned 32-bit word stores, Cart ROM `SC`/`SCD` `rt` update, `AI_STATUS` hardwired `0x0110_0000`, `MI_MODE` `EBUS`/`UPPER` conflict no-op where all 4 emulators disagreed with silicon, and 32-bit `DMFC0`/`DMTC0` `RI`); documented open discoveries (`4502` RSP SSTEP `BROKE`, `4503` `LL->MFC0` hazard, `4504.1` OOB `TLBR` bitlines, `4510` AI `WC` bit 19, `4511` RDP backward/partial warm wedge) |
| Wave 2 certification & regression | Clean-room dual-kernel `antt-core` (`new` + `proved`) across `main` + all 4 live timing trees + `25/25` std + `13/13` directed mutations; 72-check `next_silicon2` pack added | **`9,060`** modules/kernel on `main`, **`9,091`** modules/kernel across all 4 timing builds; `next_silicon2` **72/72 (100%)**; platform suite expanded to **`55` packs / `5,088` checks** (`100%` default & `--pipeline`) |

### Wave 1 cycle results (December 29, 2026)

| Stage | Scope & Result | Verdict |
|---|---|---|
| 4-emulator fuzz sweep | 135 new fuzz ROMs (`14,916` records across CPU/COP0/Cache, COP1 FPU, RSP VU & RCP DMA) + 4 new handwritten expansion packs (`483` checks) | 0 COP1 FPU bugs, 3,994/3,994 RSP VU bit-exact, 8 candidate `rattlen64` leads + 6 Ares tie-breakers queued for silicon |
| Physical N64 expansion packs | 24 paired warm captures (`6` each of `next_alu64`, `next_fpext`, `next_tlbext`, `next_rspvu`), `720x480`, `audit_pair.py` verified | **483 / 483 (100.0%)** exact match vs physical N64 (`0` diffs), integrated into `tests/hw_probes/` |
| Physical N64 tie-breaker (`next_tiebreak`) | 6 paired warm captures (`115` records across 14 disputed cases), 5-way comparison (`N64` vs 4 emulators) | **Saved us from 2 false emulator "bugs"** (`3400` `SC`/`SCD` `LLBit=0` & `3401` CPU BDS `EPC` — Ares/Gopher64/CEN64 wrong, `rattlen64` matched N64!); **confirmed 5 real `rattlen64` bugs** (`3403` RSP BDS squash+link, `3404` RSP `MTC0` RO regs, `3405` RSP undef `SPECIAL` `SRLV`, `3406` SI DMA locked-out PIF ROM zeros, `3407` `PI_RD_LEN` 8B `DRAM_ADDR` align); documented 1 ISA-undefined hardware quirk (`3402` non-canonical `DIV`) |
| Post-fix verification & regression | All 5 silicon-confirmed bugs fixed in `crates/{rsp,rcp_dma,n64}` with 3 new explicit contracts (`take_branch`, `si_dma_pif_to_rdram`, `si_dma_rdram_to_pif`); deterministic 101-check `next_silicon` pack added | `next_tiebreak` rose `84/115 -> 104/115` (`100%` on all fixed cases, beating Ares, Gopher64, and CEN64 on physical silicon); platform suite expanded `4,432 -> 5,016` checks across `54` paired probes (`100%` both modes) |

### Next multi-emulator fuzz → silicon targets

1. **COP0/TLB & Cache edge fuzzing:** 64-bit `KX=1`/`SX`/`UX` XTLB refill boundaries, wired/random TLB probe collisions, `CACHE` Hit/Index ops on dirty/alias lines, and exception priority ties (interrupt vs TLB vs AdEL in delay slots).
2. **RSP VU/SU dual-issue & DMA wrap fuzzing:** 4 KiB DMEM/IMEM wrap boundaries on `LTV`/`STV`/`LQV`/`SQV`, `SP_RD_LEN`/`SP_WR_LEN` skip wraparound, and `BREAK` + `INT_ON_BREAK` + `SINGLE_STEP` edge transitions.
3. **RDP & VI/AI functional register corners:** Non-timing MMIO masks, `DPC_STATUS` simultaneous set/clear bit combinations, and `VI_V_INTR` / `AI_STATUS` edge readbacks.
4. **Keep timing UNPINNED:** Never use emulator consensus to tune timing constants; timing work remains exclusively physical-N64-driven under the lab boundary rules below.

---

## Three-hour follow-up

### Current decisions

| Area | What changed | Next decision |
|---|---|---|
| DP guest | [Clearing counters during FREEZE](tests/hw_probes/dpclear.md) exposed 72 changed busy flags that the full matrix missed. | [Redirects](tests/hw_probes/dpredirect.md) distinguished both corrections. The [source change](tools/timing_candidate/dp_mixed.md) can move an interrupt one edge. All four queue-contract overlays ([bits](tools/timing_candidate/dp_queue_bits.md), [opcode](tools/timing_candidate/dp_queue_opcode.md), [terminal](tools/timing_candidate/dp_queue_terminal.md), [backpressure](tools/timing_candidate/dp_queue_backpressure.md)) are proved and audited in the [combined panel](tools/timing_candidate/dp_queue_combined.md). Keep timing UNPINNED until physical verification. |
| DP proofs | Both [original retirement builds](docs/validation/dp-retirement.md) and all three follow-up DP queue stages (`queue`, `bits`, `combined`) passed independent dual-kernel replay (`9,000–9,003` modules/kernel), `25/25` standard mutations and `13/13` directed frame mutations on both read orders. | All 6 device, 5 queue, 3 MMIO and 4 combined queue edits failed at their intended targets. Next: verify progress across multiple ticks and hardware-facing DP status visibility. |
| MI Repeat & Imm6 | Promoted the dual-kernel-certified `MASKED` MI Repeat contract tree (`249596f4...`, 0 executable diffs) and all four `MASKED` timing proofs (`9,001` modules/kernel). Isolated follow-ups newly refused `5/5` hit-counter faults ([count projection](tools/lw_sw_witness/mask_projection.md#isolated-follow-up-results)) and `3/3` specialized SW mask faults (`check_mask_fault.py`). The 6-opcode [immediate overlay](tools/lw_sw_witness/imm6.md) passed dual-kernel replay (`8,967` modules/kernel, `25/25` standard + `6/6` opcode faults refused). | Extend untimed `N64::step` proofs to additional ALU/branch/load-store opcodes or promote `imm6.patch` onto the release tree after re-certifying the timing proofs. |
| AI | [Bus contention](tests/hw_probes/aiservice.md), [phase drift](tests/hw_probes/aidrift.md), [dual-LEN](tests/hw_probes/aipair.md) and [swapped STATUS/LEN](tests/hw_probes/aiinter.md) separated an early `LEN` read from a late first beat (≥8 clocks) on 8-byte descriptors, even when promotion keeps both `LEN` reads equal (`2416`). | Keep all ten historical physical LEN differences open. Test whether a physical capture matches the swapped-load or promotion discriminator. |
| VI | [Three more windows](tests/hw_probes/vi_transfer.md) reproduced 144 predictions. Small VI accumulator shifts produced no differences. | [Row boundary tests](tests/hw_probes/vi_boundary.md) confirmed all 48 synthetic predictions. Preserve the deliberate phase jump as a model-only control. |
| SP | [Row-read and dispatch controls](tests/hw_probes/spram.md) identify all 288 model origins. The conservative rule has 122 unknowns and no wrong predictions. | [Dispatch](tests/hw_probes/sp_dispatch.md) localized changes to the first ACK. The [matched-primer test](tests/hw_probes/sp_flip.md) isolated the first bit. A [branch](tests/hw_probes/sp_skip.md) separates both policies at phase six. [Brief blanking](tests/hw_probes/sp_blank.md) removed all five delays, but a guest flag caught only one of three changes on a fresh input. Test two guest reference positions without host intervention. Keep all 38 physical differences open. |
| Triage | Headless [Mupen64Plus 2.6 comparison](tests/hw_probes/m64_compare.md) benchmarked all 98 platform images (median `20.69 s` vs our runner's `6.28 s`), confirming D-cache (`next_rg`), FCSR (`next_fp`) and AdEL (`next_exc`) gaps in Mupen against warm console captures while showing emulator agreement cannot settle open timing probes (`next_gap`, `next_fine`, `next_ip`, `next_phase`). | Keep our runner primary; use Mupen64Plus only as a parallel functional triage oracle. |

### Partial-command regression gate

The original 64-edge tests failed five checks on the retirement build.
The [full sweep](tools/timing_candidate/dp_partial.md) put the first
passing edge at 69 without a prefix and 113 with a prefixed reference.
Keep the original checks on the earlier build. For the retirement
experiment, verify both sides of each transition and preserve the
extra post-ACK hold to detect duplicate delivery.

### Completed comparisons

The [frozen DP candidate](docs/validation/dp-retirement.md) reduced
historical errors from 481 to 50 per order and reproduced all 72 delayed
interrupt observations. Eleven schedules fit the development data.
[Selective prefill](tests/hw_probes/dpprime.md) isolated first-trial
I-cache effects. [Pad 12](tests/hw_probes/dpgrid.md) distinguished
the eleven schedules. Keep pad 8 separate and retain every individual
read, including those that disagree with the majority.

The [26 initial cases](tools/timing_candidate/dp_device.md) and
[45 boundary cases](tools/timing_candidate/dp_device_boundaries.md)
account for 41,843 synthetic ticks. The second correction matched them
all and preserved every parent log across both 336-job panels, including
80 failing embedded expectations per order.

[AI observation timing](tests/hw_probes/aioff.md) matched 12,672 model
windows. [Carryover controls](tests/hw_probes/aicarry.md) separated the
pending descriptor from the prefetched samples. [One added instruction](tests/hw_probes/vi_delay.md)
shifted a diagnostic VI sum by 115 clocks, an effect confined to an
artificial split between refresh schedules. No hardware was run.
Timing remains UNPINNED. Continue offline with warm and cold evidence
separate.

## Previous eight-hour plan results

**Keep the release timing unchanged.** The group of parallel experiments
identified gaps in the model, including a DP state that the experimental
runner cannot represent. No new console captures were taken. The
[future visit plan](docs/validation/next-visit.md) keeps SP and SI offline.

| Decision | Evidence | Remaining scope |
|---|---|---|
| Reject early refresh | [2,160 replays](docs/validation/refresh-placement.md) lost all nine interval overlaps across two historical visits. The position prediction score fell from 479/480 (99.8%) to 355/480 (74.0%). | The 576 position cells lack physical validation. Do not tune the deadline on these results. |
| Isolate boot history | [96 timing switches and controls](docs/validation/refresh-placement.md#follow-up-with-identical-history-through-the-phase-wait) reproduced the silent +158 contribution with a late switch. | Four totals can differ while the combined effect agrees. Compare individual reads before proposing a timing change. |
| Keep the SP reference offline | [Four profiles](tests/hw_probes/sp_window.md) account for 141 warm word changes. The [pre-loop reference](tests/hw_probes/spref.md) added no correct held predictions. | All 38 historical misses and three physical collisions remain. |
| Preserve the Count holdout | [Matched windows](tests/hw_probes/count_drift.md) took 41 CPU clocks at both trial indices. Entry phase explains the 20/21 split. | 260/264 interactions still match (98.5%). All four misses retained. |
| Keep release expectations | [All 80 discrepant jobs per build](tools/timing_candidate/triage.md) classified. At least 16 overlap and 17 wait-first warm jobs differ from every archived vector for that image. | All 40 cold stops and 40 warm differences remain open per build. |
| Extend the proof separately | [MI Repeat](tools/lw_sw_witness/repeat-lw.md) caught a routing edit the previous proof accepted. Nine of nine directed defects rejected, including eight cache-layer controls. | Untimed, uncached fetch and dirty LW only. Nine hardware comparisons remain open. |

The [overlay certificate](tools/lw_sw_witness/repeat-lw.md#independent-replay-and-regression)
records 8,966 modules per kernel, all 25 standard mutations rejected,
336/336 unchanged logs and both 4,432-check modes passing. Function
coverage stays at 428/791 (54.1%). Public dependency coverage of the
release stays at 275/389 (70.7%). No combined completion percentage
or physical improvement can be inferred from these checks.

### Recommended order for the next run

1. **DP command fetch and pipeline retirement.** Specify the state
   CURRENT = END with the pipe still busy and MI.DP low. Preserve the
   [70-command observation](tools/timing_candidate/dp-window.md) as
   development evidence. Check both FLUSH settings, 78-command lists
   and early acknowledgement without fitting an interrupt delay per
   case. Keep historical comparisons distinct from a new held visit.
2. **MI Repeat proof integration.** Extend the one-case overlay to SW
   and cached instruction fetch. Prove which bytes a partial store
   changes after the fill. Include a victim overlapping the instruction
   and preserve the original fetched word. Recheck all affected proof
   variants before changing the release tree.
3. **AI prefetch timing.** Bound the [eight-byte LEN difference](tools/timing_candidate/ai-window.md)
   with independent enable and submit offsets. Use the paired controls
   before considering a global latency change.
4. **VI and SP readiness.** Require per-image prediction improvements
   and a new SP observable that separates the colliding trajectories.
   Keep the physical approval and stop criteria below.

## Original eight-hour plan

**The proofs caught more defects. Hardware accuracy is still open.**
The original question was whether moving memory refresh relative to video
requests explains the bank conflict without making other tests worse.
Keep the release behavior at the [reviewed checkpoint](https://github.com/wharlewts/rattlen64/tree/4f7b1bc)
while testing that hypothesis.

Use the [run prompt](goal-prompt.md) on public main. The verified
console stays separate from [experimental timing](tools/timing_candidate/README.md).
All timing remains UNPINNED. No hardware session is scheduled here.

## Percentage review

These comparisons use the same denominator before and after the last
contract changes. A mutation is an intentional code edit. Rejection
means a proof detected the change.

| Measure | Before | After | Change in percentage points |
|---|---:|---:|---:|
| [Previously seen RDP/VI edits](tools/proof_mutation/rdp_transfer.md) | 49/68 (72.1%) | 68/68 (100%) | +27.9 |
| [New directed RDP edits](tools/proof_mutation/rdp_transfer.md), before feedback | 10/21 (47.6%) | 15/21 (71.4%) | +23.8 |
| Same directed panel after targeted fixes | 15/21 (71.4%) | 21/21 (100%) | +28.6 |
| [Functions with postconditions](README.md#contract-coverage) | 428/791 (54.1%) | 428/791 (54.1%) | 0 |
| [Public dependency names covered](docs/validation/dependency-coverage.json) | 275/389 (70.7%) | 275/389 (70.7%) | 0 |
| [Release model jobs](tools/timing_candidate/proofs.md#replay-after-strengthening-the-rdp-contracts) | 336/336 (100%) | 336/336 (100%) | 0 |

The extra contracts strengthened already covered functions. The 68/68
and 21/21 scores are retests after seeing failures. Keep 15/21 as the
blinded result. No fresh silicon measurements establish an accuracy gain.
The 30/30 [untimed LW/SW cases](docs/spec/toplevel.md) exclude MI Repeat
during eviction. These percentages cannot be averaged into project completion.

## Evidence behind the priorities

| Area | Evidence | Still open |
|---|---|---|
| VI traffic | [72 configurations](tests/hw_probes/slot_replay.md), 1,728 warm model legs, 234 matching verdicts, 898 disagreements and 20 undecided. | Only 21/1,152 intervals touched or overlapped. The request-time line change left the main discrepancy intact. |
| VI probe | [Boot and observer crossover](docs/validation/position-cross.md) on 18 binaries. The packaged miss recurred on fresh inputs. | All 144 position cells lack silicon scores. The 120 predictions test model separation. |
| SP interrupt | [90 instrumented replays](tests/hw_probes/sp_queue.md) matched the original outputs and step counts. The queue was empty at every shared miss. | 38 SP reads missed across phases. Three differing hardware bits share complete recorded model trajectories. |
| Count and SI | The [packaged Count study](tests/hw_probes/drain_qualification.md) passed its controls. The [SI test](tests/hw_probes/advance_qualification.md) returned base throughout. | Four of 264 held-out Count contrasts missed. Earlier physical SI base + 56 remains unexplained. |
| RDP | [45 distinct added postconditions](tools/proof_mutation/rdp_transfer.md). The prior executable panel improved from 49/68 to 68/68. The new panel went from 10/21 to 15/21 blinded and 21/21 after review. | Three invalid prior edits stay visible. Exact readiness by opcode remains open. |
| Integration | [Both kernels](docs/validation/console-audit.json) checked 8,965 modules. All 25 standard edits rejected. [Release logs](tools/timing_candidate/proofs.md#replay-after-strengthening-the-rdp-contracts) unchanged on 336 jobs. | Each experimental timing variant still has 80 differences against the release expectations. No timing changes promoted. |

## Planned checkpoints

Time ranges are coordinator checkpoints. Start independent proof and
device work in parallel after the baseline check. Use the authorized
builder within its resource limits and keep one integration owner.

| Elapsed | Priority | Deliverable and decision |
|---|---|---|
| 0–30 min | Confirm the baseline | Run `make source-check evidence-check regression-images` in a fresh checkout. Reconstruct the VI comparison and [SP trace collisions](tests/hw_probes/sp_queue.md). Freeze the proposed change, scoring rules and controls before running it. |
| 30–150 min | Separate refresh from the first VI burst | Keep refresh enabled and total bytes fixed. Start with [case 2925](docs/validation/position-cross.md#load-accounting), which accounts for +518 of the +823 shift. Trace the first divergent service decision back to phase wait and boot. Test one scheduling rule on both spans, both CPU banks, normal and silent observers and all four boot/payload combinations. |
| 150–245 min | Explain SP interrupt visibility | Compare repeat and swap against phase and offsets. Trace store issue, device service, MI mask and Cause sampling. Design a phase reference outside the resident loop with a matched control. Separate gap 18 from 19–22, assertion from ACK and Cause visibility from handler entry. |
| 245–315 min | Triage the 80 model differences | Use the [paired log review](tools/timing_candidate/log-review.md) to classify all 40 cold assertion and 40 warm discovery jobs per variant. Trace DP progress with MI.DP and AI consumption at 2259.1 and 2404.3. Separate stale expectations from implementation defects using independent evidence. Leave unexplained cases open. |
| 315–370 min | Extend an end-to-end proof | Start with a reachable dirty eviction with MI Repeat enabled. Specify expected writeback and final MI mode independently, add a negative control, then attempt one untimed step through `N64::step`. If semantics are uncertain, publish the distinguishing test and retain the exclusion. Preserve all 30 existing cases. |
| 370–415 min | Check Count drift and future lab readiness | Replay matched challenges on wait-first silent phase 3 trials 33 and 34. Preserve the four held misses. Prepare a separate physical test plan for VI and SP. Keep the serialized SI test queued until the +56 observation can be discriminated safely. |
| 415–480 min | Verify and publish | Recheck changed console trees with fresh independent kernels, 25 standard edits and relevant directed panels. Run 336 matched jobs and both 4,432-check modes. Preserve historical scores. Publish reviewed changes, open discrepancies and CI results on main. |

## What qualifies as progress

* **VI** — Compare against the same parent on each historical visit.
  Require smaller total absolute interval gaps on both visits, no fewer
  interval overlaps and no increase in wrong or undecided verdicts.
  [Removing refresh](docs/validation/position-cross.md#does-the-refresh-result-generalize)
  reduced the gap for 21/36 pairs but raised wrong verdicts from 396
  to 502. Keep any historical improvement experimental until an independent
  physical visit tests a frozen prediction.
* **SP** — The 38 common misses had empty queues. Two resets shared the
  same recorded trajectory but differed at three reads. A proposed
  explanation must identify a new observable that can distinguish them.
  Do not select an initial phase using the measured answer.
* **Proofs** — Report new case coverage only after the reference,
  reachability witness, deliberate defect and both kernels agree.
  Keep exact RDP command readiness and duplicate-clause cleanup next
  in the queue. Count newly covered functions separately from stronger
  guarantees on functions already covered.
* **Release** — Keep 336/336 baseline jobs passing and compare words
  separately from step counts. The 80 experimental discrepancies are
  model expectation differences, not a physical accuracy estimate.

## Lab boundary

Any new physical session needs separate authorization, exclusive lab
ownership, qualified images, a pre-run manifest, explicit reset type,
echoed fresh nonce and increasing sequence. Keep warm and cold separate.
Keep private logs and all images outside git. Stop on a control failure.
Never retry the [spent SI overlap](docs/validation/hourly.md#guarded-si-control-stopped-before-reissue)
under the previous authorization. Neither model agreement nor a proof
of a model contract establishes physical timing.
