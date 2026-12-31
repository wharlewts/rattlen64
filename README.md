<p align="center">
  <img src="assets/rattlen64-logo.png" alt="RattleN64" width="680">
</p>

# RattleN64

RattleN64 is a headless Nintendo 64 model written in Rattle. The goal is to prove that it behaves like a physical N64.

**The [console audit](docs/validation/console-audit.json) proved 848/848 functions (100.0%) across all 12 console crates.** The source contains 2,670 postconditions and 49 preconditions. The independent `new` and `proved` kernels each checked 9,245 modules. The prover rejected 25/25 standard mutations. [Maraca 0.1.12](docs/validation/dependency-coverage.json) reported 100.0% coverage for both public (402/402) and called (29/29) dependency functions.

<p align="center">
  <a href="#console-update">
    <img src="assets/contract-coverage-wave4.svg" width="800" alt="Workspace postconditions cover 848 of 848 functions. Maraca covers 402 of 402 public dependency functions and 29 of 29 called dependency functions.">
  </a>
</p>

## Current checkpoint

[Seeded renderer replay](_bmad-output/initiative-rattlen64-full-completion/tickets/epic-renderer/tickets/story-reproduce-seeded-replay-on-a-compliant-build-result.md) passed all four software comparisons on one build. The [receipt](docs/validation/seeded-replay.json) records the runner and input hashes. The eight textured draws previously [matched 0/8](docs/validation/wave9-rdp-copy-textured.md) without initial memory. With the original RDRAM and TMEM seeds, they matched **8/8 (100.0%)**. Broader renderer coverage and release certification remain open.

The [Full Completion initiative](_bmad-output/initiative-rattlen64-full-completion/initiative-rattlen64-full-completion.md) has **1/27 stories built (3.7%)**. This measures backlog progress. Each release gate has its own acceptance criteria.

### Earlier hardware results

- **PI DMA pipeline timing:** **`24,512 / 24,512 (100%)`** hardware-golden cases passing ([PI DMA buffer timing](docs/validation/pi-dma-buffer-timing.md)).
- **ParaLLEl-RDP / Angrylion fill + rect conformance:** **`20 / 20 (100%)`** full 4 MiB RDRAM hash match, confirmed on physical N64 ([ParaLLEl-RDP conformance](docs/validation/parallel-rdp-conformance.md)).
- **VNULL accumulator verification:** **`96 / 96 (100.0%)`** measured words verified in `make regression` (`vnull-regression` across default and `--pipeline` modes, [VNULL silicon replay](docs/validation/vnull-silicon-replay.json)).
- **COP1 + VI controlled observations:** **`191 / 228 (83.8%)`** matched, including **`114 / 114 (100.0%)`** no-VI controls ([COP1 + VI console observations](docs/validation/cop1-vi-console.json)).

### Adjudicated Release Matrix & Mode Scope

Release scoring separates execution modes and oracle classes explicitly so hardware-verified behavior is never penalized by stale fixtures or unpinnable warm-reset jitter:

- **Execution mode scope:**
  - `default` mode is the **functional reference** (synchronous PI DMA, single-instruction RSP/CPU step).
  - `--pipeline` mode owns the **hardware-timing conformance** gate (including **`24,512 / 24,512`** hardware-golden PI DMA timing).
- **Silicon-verified oracle overrides:**
  - **`RSPCP2V073` (`VNULL`):** Physical N64 silicon verified **`96 / 96`** words showing `VNULL` **retains** the RSP vector accumulator, contradicting the historical `V073` PNG reference that expects a cleared accumulator ([VNULL silicon replay](docs/validation/vnull-silicon-replay.json)). `rattlen64` follows physical silicon.
- **Documented non-stationary brackets:**
  - **`Cause.IP2` warm-reset interior gaps 18–22:** Physical N64 captures exhibit non-stationary `Cause.IP2` visibility within a single warm reset across gaps 18–22 (all 288 reads at gap 17 show the old level; exceptions persist through gap 22). This interior range is tracked as a documented non-stationary visibility bracket rather than a fixed-cycle gate.

Wave 6 proof-only contract hardening in `rsp` and `vr4300` lifted unseen seed `20261234` from **81/107 (75.7%)** to **91/107 (85.0%)** (**RSP 9/9**, **VR4300 9/9**), and killed **78/107 (72.9%)** on fresh unseen seed `20261235` (**VR4300 7/9**). Commercial active SP+VI remains **313/317 (98.7%)**, with root-cause diagnosis of the final four non-booting titles documented in [Wave 6 last-4 diagnosis](docs/validation/wave6-last4-diagnosis.md).

Wave 5 killed **101/106 valid mutants (95.3%)** on the frozen panel and **81/107 (75.7%)** on unseen seed `20261234`. On that seed, RSP killed 3/9 and VR4300 killed 5/9. [Mutation panel](docs/validation/wave5-mutation-hardening.md)

Explicit PAL handoff and EEPROM options recovered five commercial titles in Wave 5. **313/317 ROMs (98.7%)** reached active SP and VI, and **286/317 (90.2%)** met the clean-run criteria. The VI bank-conflict overlay remains experimental. [Commercial rerun](docs/validation/wave5-commercial.md) · [VI timing projection](docs/validation/wave5-vi-bank-conflict.md)

Wave 4 raised the targeted mutation score in RSP, N64, and VR4300 from 9/25 to 21/25. It killed 85/106 valid mutants (80.2%) on the frozen holdout. [Mutation hardening results](docs/validation/wave4-mutation-hardening.md)

The pre-Wave 4 commercial sweep covered 317 ROMs. It combined 62 recorded input streams with 255 attract-mode runs, each bounded at one billion emulator cycles. In that sweep, 301 reached active SP and VI and 277 met the clean-run criteria. All eight CIC-6105 titles were among the 40 non-clean cases. Wave 4 replayed those 40 cases and verified every receipt. Five met the clean-run criteria, all CIC-6105. Seven of the eight CIC-6105 titles reached active SP and VI. [Wave 4 commercial rerun](docs/validation/wave4-commercial.md)

**Wave 3 physical N64 silicon fixes (`+122` fixes across `tiebreak3`/`4`/`5`/`7`) & Tier-1 mutation hardening (`90.6%` blinded kill rate) certified across all 5 dual-kernel trees.** Merged all three pre-proved waves into `main` with silicon-confirmed refinements: (1) PIF/SI/Bus (`+48` fixes: `next_tiebreak4` `98/99`, `4808` `SI_DRAM_ADDR` `16/16`, `IS64` `0x13FF_0000`, `osMemSize` `0x0000_0318`, and `next_tiebreak7` `5101` exact 64DD open-bus `((base & 0xFFFF) << 16) | (base & 0xFFFF)` returning `0x05080508` at `0xA500_0508`), (2) RSP/RDP/CPU (`+74` fixes: `next_tiebreak3` `24/24`, `next_tiebreak5` `70/76` Angrylion parity, Avenue 2 XBUS `sync_rsp_dmem_to_bus`, preserving `next_tiebreak7` `5104` Cart ROM `SB`/`SH` upper-byte bleed confirmed on real silicon), and (3) `21/21` Tier-1 zero-exec-change `ensures` lifting blinded mutation kill rate from **`72.6%` → `90.6%`**. External benchmark parity remains **`12/12` `nemu64-test`** (100% COP1 stress), **`4,742/4,742` `nemu64-base`**, and **`52/52` `dillonb`**, with `overlap`+`tandem` timing confirmed on silicon. All 12 crates maintain **`797 / 797 (100.0%)`** workspace contract coverage (**`2,535`** postconditions, **`46`** preconditions, **`0`** hygiene violations) and **`389 / 389 (100.0%)`** strict [Maraca 0.1.17](docs/validation/dependency-coverage.json) public dependency coverage (`strict: true, used_functional: true`, `0` gaps). Fresh clean-room dual-kernel `antt-core` (`new` + `proved`) certification passed across `main` (**`9,125`** modules/kernel, `25/25` standard mutations killed) and all four live timing-candidate builds (`overlap`, `overlap-lane`, `wait`, `wait-lane`: **`9,171`** modules/kernel each, `25/25` standard + directed timing mutations), while passing all 55 paired platform probes (**`5,088 / 5,088 = 100%`** in both default and `--pipeline` modes), `13/13` smoke tools, `600/600` regression images, and `8,591` boundary records.

**Milestone M1 (100% strict dependency coverage), `imm6` promotion, and Wave 2 physical N64 silicon fixes.** All 112 remaining uncovered public dependency names across `vr4300`, `cop0_tlb`, `cache`, `pif`, `rcp_dma`, `bits`, and `rsp` were closed with non-vacuous contracts (`389 / 389 = 100.0%` under `strict: true`, `0` gaps), `imm6.patch` was promoted onto `main`, and workspace function coverage rose from **54.4%** (`431/792`) to **76.8%** (`608/792`, `2,063` postconditions). In parallel, a Wave 2 4-emulator differential campaign (`535` fuzz ROMs, `32,944` records across COP0/TLB/Cache, RSP SU/VU/DMA, RCP MMIO, and VR4300i 64-bit/traps) produced the 87-record `next_tiebreak2` probe pack, executed across 6 paired warm physical N64 captures (`self`/`bad`/`self-cp` qualified, `720×480`; see the [Wave 2 silicon tie-breaker report](docs/validation/wave2-silicon-tiebreak.md)). Physical silicon confirmed `rattlen64` already beat Ares, Gopher64, and CEN64 on seven disputed classes (including large-page TLB PFN masking, `CU0=0` vs `RI` precedence, `DPC_STATUS` simultaneous `CLR+SET` no-op, `PI_RD_LEN` unaligned/2 KiB row crossing, `VI_CTRL` bit-16 dedither, `Status.ERL=1` KUSEG direct, and `Config.K0=2` KSEG0 uncached) and confirmed **eight real `rattlen64` bugs**: RSP `BREAK` still raising `MI_INTR_SP` when `BROKE=1`, RSP `SINGLE_STEP` preserving taken branch delay-slot targets across `CLEAR_HALT`, TLB out-of-range `Index >= 32` `TLBWI` and `Wired >= 32` `TLBWR` no-op behavior, uncached `SWL`/`SWR`/`SDL`/`SDR` 32-bit SysAD word writes to SP DMEM (including upper-word byte shifts on `SWL`), Cart ROM `SC`/`SCD` updating `GPR[rt]`, `AI_STATUS` hardwired constant bits `24`/`20` (`0x0110_0000`), `MI_MODE` simultaneous `CLR+SET` no-op on `EBUS` (`0x0600`) and `UPPER` (`0x3000`, where all four emulators disagreed with silicon), and 32-bit User/Supervisor `DMFC0`/`DMTC0` raising `RI`. All eight fixes plus `M1` strict contracts proved across all 12 crates with clean-room dual-kernel `antt-core` replay (**`9,060`** modules/kernel on `main`, **`9,091`** modules/kernel across all four live timing-candidate builds, `25/25` standard + `13/13` directed mutations), lifting `next_silicon2` to **72/72 (100.0%)** and expanding the paired platform suite to **55 packs / 5,088 checks** (`100%` in both default and `--pipeline` modes). Open hardware discoveries from `next_tiebreak2` (RSP `SINGLE_STEP` setting `BROKE=1` & `MTC0 c4` phase, `LL → MFC0 LLAddr` 1-cycle CP0 hazard, OOB `TLBR` floating SRAM bitlines, `AI_STATUS` bit-19 `WC` clock, and `DPC_END < DPC_START` warm-reset pipe wedge) are documented honestly without guessing.

**Wave 1 multi-emulator fuzzing and physical N64 silicon fixes.** A 4-emulator
differential campaign (`rattlen64`, Ares, Gopher64, CEN64) across 135
fuzz ROMs (`14,916` records) and four new handwritten probe packs
(`483` checks) was backtracked across 30 paired warm physical N64
captures (`6` each of `next_alu64`, `next_fpext`, `next_tlbext`,
`next_rspvu`, and `next_tiebreak`; see the
[silicon tie-breaker report](docs/validation/multi-emu-silicon-tiebreak.md)).
All **483/483 (100.0%)** checks in the four expansion packs matched
physical N64 silicon with zero differences. On `next_tiebreak`, physical
hardware confirmed `rattlen64` was already right on eight disputed
cases where Ares, Gopher64, or CEN64 disagreed (including `SC`/`SCD`
faults with `LLBit=0` and CPU branch-in-delay-slot `EPC`) and confirmed
**five real `rattlen64` bugs** (RSP branch-in-delay-slot squash/link,
RSP `MTC0` clobbering read-only SP/DP COP0 registers, RSP unallocated
`SPECIAL` functs executing `SRLV rd, rs, rs`, SI DMA returning zeros on
locked-out PIF ROM addresses, and `PI_RD_LEN` 8-byte alignment of
post-DMA `PI_DRAM_ADDR`). All five fixes plus three new formal contracts
(`take_branch`, `si_dma_pif_to_rdram`, `si_dma_rdram_to_pif`) proved
across all 12 crates with dual-kernel `antt-core` replay (`8,978`
modules/kernel on main; `9,013` modules/kernel across all four live
timing-candidate builds), lifting `next_tiebreak` exact physical match
from **84/115 (73.0%)** to **104/115 (90.4%)** (`101/101` deterministic
checks locked in `next_silicon`). Non-canonical 32-bit `DIV` (`3402`,
ISA-undefined input where all four emulators differ from silicon)
remains documented as an open hardware quirk.

**Experimental DP retirement** now reproduces all 72 delayed interrupt
observations in the [historical comparison](docs/validation/dp-retirement.md).
The frozen choice reduced mismatches from 481 to 50 of 2,664 words
per read order. Eleven timing choices fit the development cases.
The comparison does not establish physical timing. The new
[AI](tests/hw_probes/aioff.md), [SP](tests/hw_probes/spram.md) and
[VI](tests/hw_probes/vi_service.md) probes are model-only. The [paired guest test](tests/hw_probes/dpgrid.md)
distinguishes all eleven schedules on these models. [Counter clears](tests/hw_probes/dpclear.md)
expose a busy-flag difference missed by the 336-job suite. A [VI delay check](tests/hw_probes/vi_delay.md)
shows why a one-instruction shift can move a refresh into a measured load.

**The timing experiments remain offline.** Moving refresh earlier
[reduced the total gap](docs/validation/refresh-placement.md) but lost
all nine interval overlaps across two historical visits. The earlier
[SP clock reference](tests/hw_probes/spref.md) added no correct held
predictions. The [Count trace](tests/hw_probes/count_drift.md)
explains why two 41-clock windows can report 20 or 21 Count ticks.
All four held discrepancies remain in the score.

The [review of 80 differences per experimental build](tools/timing_candidate/triage.md)
identified a specific DP limitation. The [model](tools/timing_candidate/dp-window.md)
raises MI.DP on the step that CURRENT reaches END. Six historical warm
runs recorded CURRENT at END before MI.DP appeared. In the
[AI comparison](tools/timing_candidate/ai-window.md), the ten remaining
differences on matching images all reported eight more bytes in
hardware LEN. These observations guide the [next tests](goals.md).

### Release proofs

We added **45 distinct RDP postconditions** without changing executable
code. The source contains 46 added clauses because one repeats a
partial-command condition already on `step_one_cmd`.
The [first revision](tools/proof_mutation/rdp_transfer.md) caught all
19 surviving executable edits from the earlier panel. On a new directed
test it caught **15/21** before review. The follow-up caught all 21
after targeting the six gaps. Three earlier edits remain invalid.
The extra guarantees strengthen functions that already had contracts.
Coverage therefore stays at 428/791 functions (54.1%). The release
[replayed all 336 jobs](tools/timing_candidate/proofs.md#replay-after-strengthening-the-rdp-contracts)
with byte-identical logs.

The [experimental timing patch](tools/timing_candidate/README.md)
now passes the aligned-load proof. Both timing variants passed all
12 crates and 9,000 modules per independent kernel. A
[load-data guarantee](tools/timing_candidate/proofs.md) caught a
one-bit COP2 error and raised directed rejections from 10/11 to
11/11. Both variants remain
separate from the release console. The [third-visit check](tests/hw_probes/phase_holdout.md#results-after-the-freeze)
matched 2,414 of 2,544 words with one frozen phase, including all
144 reserved sled words.

The [read-order comparison](tools/timing_candidate/read-order.md)
traced 104 extra misses to overlapping MMIO service and posted-write
retirement. All 16 variants missed the same 38 SP observations
at gaps 19 through 22 across three clock phases. In two warm resets,
[the same recorded model trace](tests/hw_probes/sp_queue.md) across
120 trials corresponded to different physical IP2 values at three reads.
The model queue was empty at all 38 shared misses. A physical phase
reference is still missing.

At a known model phase of six, [skipping one or two instructions](tests/hw_probes/sp_skip.md)
separated the read orders in all 36 paired response vectors for each
skip length. With phase hidden, the reference rule identified 283 of
288 cases correctly and left five unclassified. A [video transfer](tests/hw_probes/sp_reference.md)
coincided with a 17-clock delay in each of those five model runs.

The [packaged Count probe](tests/hw_probes/drain_qualification.md)
missed 4 of 264 held-out primary contrasts in the model. The
[serialized SI test](tests/hw_probes/advance_qualification.md)
kept the base address in all eight model runs. The earlier physical
readback of base + 56 is unexplained. Both probes are offline.


[VI window tests](tests/hw_probes/geometry_replay.md#horizontal-window-diagnostics)
show why the direction of a timing change is insufficient. Limiting
requests by visible width matched all eight directions in each warm
visit. Every predicted interaction still fell outside its measured
range, too high at 160 pixels and too low at 240. In a separate
[window position test](docs/validation/position-cross.md), one
prediction failed twice with the packaged loader and observer together.
Changing either alone preserved 120/120 model predictions. In the
[matched follow-up](docs/validation/position-cross.md#refresh-and-fetch-controls),
removing refresh restored the selected threshold. That build still
missed 13/16 historical equal-span intervals. All 144 original
position cells await silicon measurements. Timing remains UNPINNED. See the
[handoff review](docs/validation/tandem-review.md) and [work plan](goals.md).

## Latest hardware results

[Three hourly visits](docs/validation/hourly.md#stopping-point) produced
72 valid warm captures. All 432 reserved sled predictions matched. The
[single guarded SI attempt](docs/validation/hourly.md#guarded-si-control-stopped-before-reissue)
stopped before overlap when the control address advanced by 56 bytes.
Cleanup showed idle SI and bit 3 clear. The trigger remains unresolved.

The [warm margin test](tests/hw_probes/margin_ip2.md#first-warm-capture-results)
found **11 of 288** Cause.IP2 reads still showing the old SP interrupt
level after 20 intervening instructions. All 288 reads at gap 17 showed
the old level. This rules out the proposed gap-20 guarantee for this
program. [Two further blocks](tests/hw_probes/tail_ip2.md#warm-results)
found eight exceptions at gap 21 and two at gap 22 in 576 reads per
gap. Interrupt visibility timing remains UNPINNED.

The [post-cycle SI checks](docs/validation/hourly.md#si-status-differs-between-warm-series)
found status bit 3 clear in all 30 warm captures. The prior series
found it set. No instrumented cold boot or transition establishes
what changed it. The controller still reported an accessory.

Two hardware results constrain the next model changes. The display
processor [reached the end address before its interrupt](docs/validation/hourly.md#terminal-synchronization)
in all 24 short-list trials. With video active, [two configurations
with the same nominal source span](docs/validation/hourly.md#equal-nominal-span-within-one-reset)
produced different cache conflict costs at both 160 and 240 pixels.
The processor and video timings remain UNPINNED.

The [four-hour follow-up](docs/validation/hourly.md) found changing
Cause.IP2 reads **within a single warm reset** in five of six runs.
When gap and caller position predicted different results, 187 of 190
observations followed the gap. All three exceptions remained after the
original assignments were restored. Interrupt timing remains UNPINNED.

The [December 29 study](docs/validation/architecture.md) found three
behaviors that changed the model. Conflicting mask commands preserve the
previous bit. SI address readback clears the low two bits. A new audio
address can redirect the pending buffer while the queue is full.

**Interrupt and memory timing remain open.** A prediction matched all
24 new interrupt observations per run in the first six trials, yet the
same program missed one or two shared controls at gap 18. A later
reversed-order run also missed a held-out case at gap 19. With active
video, sharing a presumed memory bank added 3,191–3,268 Count ticks over
2,048 iterations. Pipeline mode predicted differences of at most 60
ticks in either direction. These are warm 8 MiB measurements.

The study recorded **294 valid warm captures**. Two hourly blocks
completed before a boot failure stopped the console queue. Five blocks
remain unmeasured. After a power cycle, a [separate warm retest](docs/validation/architecture.md#after-the-power-cycle)
recorded 24 captures. In those 24 runs gap 19 matched, while gap 18 still
varied. The [release replay](docs/validation/architecture.md#release-replay)
matched all 296 model jobs and reproduced the step counts when the
same model inputs were used.

[Replay the evidence](docs/validation/architecture.md#scope-and-replay)
or read the [architecture references](docs/validation/architecture-sources.md).

## Run the platform regression

Use `make regression` to run **5,088 checks across 55 paired probes** in
both default and pipeline timing modes. The probes cover CPU and floating
point operations, caches, DMA, interrupts, RSP, DP, video, audio and
controllers, including the 483 silicon-verified expansion checks
(`next_alu64`, `next_fpext`, `next_tlbext`, `next_rspvu`), 101
deterministic Wave 1 tie-breaker checks (`next_silicon`), and 72
deterministic Wave 2 tie-breaker checks (`next_silicon2`). They build from
source without external cartridge data.

On x86-64 Linux, install GNU big-endian MIPS cross tools, Python 3.10+
and Make. The full model run also requires the Rattle preview kit.

| Command | What it checks |
|---|---|
| `make source-check` | Screens files in the Git index for disallowed artifacts and tests the source policy. |
| `make evidence-check` | Checks archived proof and mutation records against source, including all four timing builds. It does not run the proof kernels. |
| `make regression-images` | Builds 88 regression images and four VI diagnostics, checks linked instructions and tests rejection of altered instructions and results. |
| `make regression` | Includes the image checks, builds the runner and executes both model modes. |

[GitHub Actions](.github/workflows/regression.yml) runs the first three
commands. We run the full regression on the builder. **Never flash the
emulator images.** The console requires a [separate physical build](tests/hw_probes/README.md#physical-builds-and-offline-comparison).

## How we test the console

1. **Define the expected result.** We use the [hardware manuals](tests/hw_probes/README.md#manual-sources)
   to specify register bits, memory contents and side effects. For uncertain
   behavior, discovery mode records the prediction and the measured word
   separately. A timeout stays visible as a failed or incomplete observation.
2. **Run the same instructions twice.** Each pair shares a handwritten
   MIPS kernel. The normal build emits intermediate checkpoints. The silent
   build emits only the final records. We check the linked machine words,
   verify each checkpoint against the final output and compare both builds
   in each timing mode. This can expose interference from reporting.
3. **Repeat on hardware.** One operator controls the console. Before each
   run we record the image hash, source revision and local changes, memory,
   controller state and reset type. The host writes a fresh random nonce
   that the probe must echo. We check record order, CRC and two identical
   cartridge reads. Warm resets can retain RCP state, so cold boots and
   warm resets have separate results.
4. **Investigate disagreements.** The [pair audit](tests/hw_probes/audit_pair.py)
   compares three normal and three silent captures per configuration.
   Missing evidence invalidates a run. A repeatable difference is a model
   investigation. If repeats vary, `--diagnose-drift` identifies the varying
   words and the audit still fails. We preserve the first failure and hold
   affected claims open until we can explain it.
5. **Verify a fix.** We add a control that distinguishes competing
   explanations, rerun the full suite and repeat the affected hardware
   probes. Formal checks separately verify that the code satisfies its
   written contracts. A passing proof alone cannot establish hardware fidelity.

For example, swapping the lengths of the second and third audio buffers
showed that the last write changed the pending length. All 131 audio
observations matched after the fix. The same tests could not identify
the buffer address. The [hardware report](docs/validation/platform-followup.md)
records that limit and the remaining interrupt and controller discrepancies.
The [next hardware study](docs/validation/architecture.md) used blinded
audio recordings to identify the pending buffer, tested simultaneous mask
commands and measured a video-memory penalty missing from pipeline mode.
It also found that a previously stable interrupt boundary can move.

### What other implementations tell us

We compare pinned source revisions to choose tests that distinguish
competing explanations. The [architecture notes](docs/validation/architecture-sources.md) connect
processor manuals to interrupt sampling, memory arbitration and retained
state. The implementation reviews cover [interrupt delivery and store
ordering](docs/validation/github-interrupts.md), [SI reset state and DP
flush](docs/validation/github-si-dp.md), [audio buffer selection and
nested exceptions](docs/validation/github-ai-exl.md) and [video traffic
and memory timing](docs/validation/github-timing.md). Each identifies
a concrete observation that could distinguish implementations on our
console. We also benchmarked a headless [Mupen64Plus 2.6 pure-interpreter
comparison](tests/hw_probes/m64_compare.md) across all 98 platform images
as an optional parallel triage check. Agreement across emulators alone
cannot settle a hardware claim.

Earlier reports retain their original commit IDs as run metadata. The
published history was rewritten to remove application-specific inputs.
See the [current proof tree](tools/verify_cleanroom/README.md#current-proof-tree-and-host-comparison) for the source check and open host arithmetic discrepancy.

## Console update

**December 29, 2026 UTC** · The [one-step proofs](docs/spec/toplevel.md)
cover all **30 planned untimed LW/SW cases**. Both instructions now handle
clean, invalid and dirty D-cache replacements with cached instruction fetch.
A dirty eviction can overwrite the fetched instruction in memory. The proof
uses the instruction from before writeback and refills data from memory
after writeback. [Synthetic checks](tools/lw_sw_witness/cached.md) exercise
both overlaps, loads to register zero and 18 deliberate faults.

These cases assume kernel mode, aligned accesses, a halted RSP and no
interrupt. The 30 release cases exclude MI Repeat during cached
replacement. A separate [MI Repeat proof](tools/lw_sw_witness/repeat-lw.md)
covers one dirty LW miss with uncached instruction fetch. Its directed
checks rejected a routing fault that the previous proof accepted and
eight lower-level cache faults. The nine synthetic setups have no
physical comparisons yet. Timed execution, exceptions
and sequences of steps remain open. The earlier contract update extended
`N64::step` from 16 to 18 postconditions and raised the console total from
1,529 to 1,531. The subsequent audio update changed two function bodies.

The [December 29 mutation study](tools/proof_mutation/architecture.md)
replayed 206 edits on both console revisions. Stronger contracts caught
four additional changes affecting MI mode, audio IRQ, SI completion and
PI write gating. Each changed a concrete model observation. On [64 other edits](tools/proof_mutation/architecture.md#held-out-operators-in-the-changed-functions)
in the targeted functions, rejections rose from 29 to 51. The latest replay leaves 107
survivors for investigation. Two edits did not
compile.

The earlier [fixed mutation sample](tools/proof_mutation/release.md) rose from
52/107 (48.6%) to 53/107 (49.5%) rejections. The N64 crate rose from
7/10 to 8/10. The new check catches a stale decoded instruction.
Two cycle-related mutations still survive. All [834 paired regressions](docs/cache-pairs.md#thirty-case-replay)
matched the earlier outputs, including their existing failures.

The [campaign report](docs/validation/step-and-timing.md) accounts for
156 valid warm captures and four excluded attempts. The [video-mode
experiment](docs/critical-vi.md) measured slower same-bank loads with
active output. The model predicts no difference. Split-bank timing
remains unresolved.

### Progress by test

| Measure | Recorded result | Rate |
|---|---:|---:|
| [Workspace function postconditions](docs/validation/console-functions.csv) | 848 / 848 | 100.0% |
| [Strict public dependency coverage](docs/validation/dependency-coverage.json) (`Maraca 0.1.12`) | 402 / 402 | 100.0% |
| [Dual-kernel standard mutations killed](docs/validation/console-audit.json) (`9,245` modules/kernel) | 25 / 25 | 100.0% |
| [Experimental timing functions with postconditions](docs/validation/wave4-timing-replay.json) (each of four variants) | 874 / 882 | 99.1% |
| [Unseeded fill](docs/validation/seeded-replay.json) | 20 / 20 | 100.0% |
| [Seeded copy](docs/validation/seeded-replay.json) | 4 / 4 | 100.0% |
| [Seeded one-cycle textured draws](docs/validation/seeded-replay.json) | 4 / 4 | 100.0% |
| [Texture transfers](docs/validation/seeded-replay.json) | 84 / 84 | 100.0% |
| [Directed RDP mutations rejected](_bmad-output/initiative-rattlen64-full-completion/tickets/epic-renderer/tickets/story-reproduce-seeded-replay-on-a-compliant-build-result.md) | 21 / 21 | 100.0% |
| [Experimental VIBUS groups matched](_bmad-output/initiative-rattlen64-full-completion/tickets/epic-renderer/tickets/story-reproduce-seeded-replay-on-a-compliant-build-result.md) (overlap-lane) | 0 / 24 | 0.0% |
| [Wave 9 unseen mutation panel](docs/validation/wave9-mutation-hardening.md) (valid mutants, seed `20261236`) | 80 / 103 | 77.7% |
| [Wave 5 frozen 108-mutant panel](docs/validation/wave5-mutation-hardening.md) (`valid mutants`) | 101 / 106 | 95.3% |
| [Wave 5 fresh 108-mutant panel](docs/validation/wave5-mutation-hardening.md) (`valid mutants`) | 81 / 107 | 75.7% |
| [Wave 4 targeted RSP/N64/VR4300 mutation panel](docs/validation/wave4-mutation-hardening.md) | 21 / 25 | 84.0% |
| [Commercial N64 library active SP + VI](docs/validation/wave5-commercial.md) (`317` ROMs, post-Wave 5) | 313 / 317 | 98.7% |
| [Commercial N64 library clean runs](docs/validation/wave5-commercial.md) (`317` ROMs, post-Wave 5) | 286 / 317 | 90.2% |
| [Platform paired regression suite](tests/hw_probes/README.md) (`55` packs, default & `--pipeline`) | 5,088 / 5,088 | 100.0% |
| [Wave 1 & 2 physical N64 deterministic tie-breakers](docs/validation/wave2-silicon-tiebreak.md) (`alu64`/`fpext`/`tlbext`/`rspvu`/`silicon`/`silicon2`) | 656 / 656 | 100.0% |
| [Untimed LW/SW cases](docs/spec/toplevel.md) in the [planned matrix](docs/eight-hour-plan.md#proof-matrix) | 30 / 30 | 100.0% |
| [Targeted D-cache rejections](docs/validation/cache-release-controls.json) | 44 / 44 | 100.0% |
| [Active video & paired RDRAM conflict timing](docs/critical-pair.md) | Open (UNPINNED) | — |

Each percentage answers a separate question. The absolute timing tests remain unresolved. These rates cannot be combined into a percentage of console accuracy.

The [single-bit sweep](docs/critical-page.md) found no advantage to adding
a page threshold. Both predictors missed the same ten same-bank conflict
observations. The [interleaved test](docs/critical-interleave.md) passed
36/36 padding and placebo contrasts. The original cross-reset control
still fails, so the measured latency remains experimental.

[![Prediction errors by address bit](assets/clean-lw-held.svg)](docs/critical-page.md)


### A measured gap in clean cache fills

Moving the priming load to a different RDRAM bank shortened the measured interval in all eight [lower-memory comparisons](docs/critical-bank.md). The [upper-memory trials](docs/critical-expansion.md) reproduced the direction with two different address bits. The model charges the same base cost for every fill. The rounded absolute prediction matched 33/36 upper-memory conflict visits (91.7%). Three visits fell outside the predicted band, so the clock constants remain experimental.

<p align="center">
  <a href="docs/critical-expansion.md">
    <img src="assets/clean-lw-bank-ranges.svg" width="800" alt="Warm console measurements show about 41 extra clocks with the same bank and 33 to 34 with a different bank. The normal model predicts 41.61 for both.">
  </a>
</p>

These estimates apply to a dependent LW on one warm console and assume consecutive Count reads. The [paired-read test](docs/critical-pair.md) still fails a padding control. The [software refresh analysis](docs/critical-service.md) explains the 60-clock difference between two software observers. The [Count restore](docs/count-phase.md) and refill order remain unresolved.

The [CPU data sheet review](docs/r4300i-review.md) and [Nintendo and SGI patent checks](docs/patent-checks.md) connect the hardware references to concrete tests for the memory interface, VI filtering, depth comparisons and Joybus routing.

### Check the published results

Run the following from the repository root with Python 3.11 or newer.
It checks the recorded 30-case audit against the console sources, rechecks
witness outputs and mutation job coverage, scores the published timing
observations and regenerates the chart in memory. This offline check
uses no console or private files. Full proof replay is separate.

```sh
python3 -B tools/verify_cleanroom/check_recorded.py
python3 -B -m unittest discover -s tests/hw_probes -p test_campaign.py
```

### Contract coverage

| What the audit counts | Earlier | Current (seeded replay) | Still uncovered |
|---|---:|---:|---:|
| [Functions with explicit postconditions](docs/validation/console-functions.csv) | 312 / 787 (39.6%) | **848 / 848 (100.0%)** | **0** |
| Public dependency names under `strict` | 241 / 389 (62.0%) | **402 / 402 (100.0%)** | **0** |
| Called dependency names under `used_functional` | 17 / 28 (60.7%) | **29 / 29 (100.0%)** | **0** |

The first row compares all 12 console crates with Window 63. [Maraca 0.1.12](docs/validation/dependency-coverage.json) checked the current tree with both `strict` and `used_functional` enabled. The 29 called names are a subset of the 402 public names. A postcondition can cover just one aspect of a function.

<details>
<summary>Coverage by crate (all 12 crates at 100.0%)</summary>

| Crate | Functions with postconditions | Missing | Strict dependency names covered | Missing |
|---|---:|---:|---:|---:|
| `n64` | 174 / 174 (100.0%) | 0 | — | — |
| `bits` | 128 / 128 (100.0%) | 0 | 103 / 103 (100.0%) | 0 |
| `rsp` | 75 / 75 (100.0%) | 0 | 34 / 34 (100.0%) | 0 |
| `vr4300` | 72 / 72 (100.0%) | 0 | 24 / 24 (100.0%) | 0 |
| `history` | 64 / 64 (100.0%) | 0 | — | — |
| `cache` | 59 / 59 (100.0%) | 0 | 54 / 54 (100.0%) | 0 |
| `bus` | 54 / 54 (100.0%) | 0 | 19 / 19 (100.0%) | 0 |
| `pif` | 52 / 52 (100.0%) | 0 | 41 / 41 (100.0%) | 0 |
| `cop0_tlb` | 48 / 48 (100.0%) | 0 | 41 / 41 (100.0%) | 0 |
| `rcp_dma` | 41 / 41 (100.0%) | 0 | 32 / 32 (100.0%) | 0 |
| `rdp` | 47 / 47 (100.0%) | 0 | 29 / 29 (100.0%) | 0 |
| `vi_ai` | 34 / 34 (100.0%) | 0 | 25 / 25 (100.0%) | 0 |

A dash means the crate is outside this dependency report. The counts use the [function inventory](docs/validation/console-functions.csv) and [dependency inventory](docs/validation/dependency-coverage.json) for the same console tree.

</details>

Each kernel checked 9,245 modules for the [console](docs/validation/console-audit.json) and 9,288 for each [experimental timing variant](docs/validation/wave4-timing-replay.json). Eight functions per variant still lack explicit postconditions. The experimental VI bus check failed all 24 groups on both the candidate and the baseline control.

The [64-mask comparison](docs/mask-streams.md) retained all 192 model output streams. The software oracle still disagrees on eight distinct COP1 inputs. [Warm console probes](docs/cop1-boundary.md) matched the model on all eight. The differential gate remains red.

### Commercial compatibility

The baseline matrix audited all **317 / 317** commercial titles. **301 / 317 (95.0%)** reached both SP and VI activity and **277 / 317 (87.4%)** ran cleanly under the matrix criteria. Wave 4 separately tracks boot activity and clean execution for the eight CIC-6105 titles.

### Runner performance

The optimized host runner reduced total elapsed time from 451.299 s to
358.041 s (**1.26×**) across [242 paired non-game runs](docs/validation/runner-pairs.csv).
Both versions used the same console model, synthetic NTSC 8 MiB post-IPL3
state and neutral input. The step budgets matched the [external test inventory](docs/validation/external.csv)
except for RDRAMTest, which ran for 20 million steps instead of 900 million.
Output and framebuffer bytes agreed in every pair.
The contract update reproduced those output hashes across 4,660,144,300
steps. Short runs can regress. This measures host iteration time only.

[Masked Count and Cause timing](docs/count-restore-hardware.md) remains unresolved. The experimental timer
change stays separate. Keep timing-dependent conclusions on hold.

<details>
<summary>Earlier validation results by revision</summary>

The following checks describe the linked revisions. They are historical
baselines for comparing future changes.

| Check | Result | Rate |
|---|---:|---:|
| [Audited console crates](docs/window63-arithmetic.md#release-checks) | 12 / 12 | 100% |
| [Mutation checks](docs/window63-arithmetic.md#release-checks) | 25 / 25 | 100% |
| [Functions with explicit postconditions](docs/window63-arithmetic.md#release-checks) | 312 / 787 | 39.6% |
| [Supplemental formal mutation diagnostics](docs/validation/window63-mutations.json) | 12 / 12 | 100% |
| [Quick suite](docs/pipeline-validation.md), pipeline | 6,395 / 6,395 | 100% |
| [External images](docs/validation/external.csv), pipeline | 240 / 249 | 96.4% |
| External images, default | 240 / 249 | 96.4% |
| [Differential software vectors](tools/diff_fuzz/README.md), 64 masks | 36,833,856 / 36,833,856 | 100% |
| [Warm RSP schedules](docs/window30.md), pipeline | 104 / 104 | 100% |
| [Window 23 warm COP2 attempts](docs/window23.md), pipeline, complete records | 12 / 66 | 18.2% |
| [Window 22 warm timer attempts](docs/window22.md), pipeline, complete records | 0 / 42 | 0% |
| [Warm triangle records](docs/window31.md), both modes | 315 / 315 | 100% |
| [Warm SP polling and Count pairs](docs/window49.md), either mode | 0 / 324 | 0% |
| [Warm DMA timing records](docs/window32.md), either mode | 0 / 36 | 0% |
| [Window 28 warm timer traces](docs/window28.md), pipeline | 0 / 45 | 0% |
| [Warm signed division, both modes](docs/window57.md) | 216 / 216 | 100% |
| [Warm underflow and cancellation, both modes](docs/window62.md) | 732 / 864 | 84.7% |

[Window 63](docs/window63-arithmetic.md) covers all 32 arithmetic helpers called directly by COP1.
[Window 58](docs/window58.md) corrected RSP operand history in the default
mode and fixed the divide-by-zero flag for infinity divided by signed zero.
[Earlier work](docs/windows53-54.md) fixed two SP state transitions.
Nine external images still fail in each mode. [DMA measurements](docs/window59.md)
and [arithmetic probes](docs/window62.md) expose further hardware differences.

The warm probes target known discrepancies. One differing field counts as a failed complete trace. [See the validation report](docs/window34.md).

</details>

## Overview

The 12 core crates use `#![total]`, integer soft-float and explicit contracts. The proofs cover program obligations and stated contracts. Hardware fidelity is a separate testing question.

The goal is a clean, self-contained N64 machine you can both prove properties about and actually run test ROMs on. Everything in `crates/` is pure plain data with no host I/O: VR4300i CPU, integer soft-float COP1, COP0 and 32-entry TLB, 16 KiB I-cache and 8 KiB writeback D-cache, RCP DMA engines, RSP scalar + 128-bit vector unit, RDP command/bounds tracking, PIF/Joybus/EEPROM, VI/AI timing, and a page-diff snapshot/rewind tape.

Keep cartridge images, firmware, recordings and save data outside Git. The platform tests build their own inputs from source.

The [console loader](docs/console-loader-design.md) completed 1,000 consecutive empty jobs on one N64. See the [build and simulation guide](tests/console_loader/README.md) for the recovery fixtures and offline cleanup tests.

## Crates

- `crates/bits` - bitfields, sign extension, big-endian helpers, and integer IEEE-754 f32/f64 soft-float (with VR4300i flush-to-zero and exception rules)
- `crates/bus` - 4 MiB / 8 MiB RDRAM (out-of-bounds reads return 0), cartridge ROM, SP DMEM/IMEM, PIF RAM, IS-Viewer, and MMIO registers
- `crates/vr4300` - NEC VR4300i MIPS III 64-bit CPU, branch delay slots, and COP1 execution
- `crates/cop0_tlb` - COP0 control registers, 32-entry TLB, KSEG0/KSEG1/KSEG2/USEG translation, and exceptions
- `crates/cache` - 16 KiB direct-mapped I-cache (32 B lines), 8 KiB direct-mapped writeback D-cache (16 B lines), and `CACHE` ops
- `crates/rcp_dma` - MI interrupts and PI, SI, SP, and DP DMA engines with address footprint tracking
- `crates/rsp` - Reality Signal Processor scalar core and 128-bit vector unit
- `crates/rdp` - Reality Display Processor command decoder, DP status, and framebuffer/Z-buffer write bounds
- `crates/pif` - PIF RAM state machine, Joybus channel parser, standard N64 controller (`OSContPad`), per-port Controller Pak RAM, 4k/16k EEPROM, and CIC-6102 boot state
- `crates/vi_ai` - Video Interface scanline counter and Audio Interface 2-entry DMA FIFO accounting
- `crates/n64` - top-level `N64::power_on` and `N64::step` machine loop tying the subsystems together
- `crates/history` - 4 KiB page-diff snapshots, CRC-32/FNV-1a checks, exponential-thinning rewind `Tape`, and `.m64` v3 input parser

## How close are we to a 1:1 proof?

The [model audit](docs/validation/console-audit.json) checks whether the code satisfies the contracts we wrote. A hardware proof also needs an independent description of the console, evidence that the description matches silicon, and a proof that the model follows it.

| Milestone | Status | What remains |
|---|---|---|
| M1 · Verify the model against its contracts | **Passed (`strict: true`, 402/402; workspace 848/848 = 100.0%)** | All 12 console crates at `100.0%` function coverage (`2,670` postconditions, `0` unannotated) and all 10 dependency crates at `100.0%` strict public coverage (`0` gaps); deepen blinded mutation-kill strength across newly annotated functions. |
| M2 · Specify hardware behavior independently | In progress | Specify inputs, reset states, undefined values and timing rules for each subsystem. |
| M3 · Check the specification on physical consoles | In progress | Resolve timer, COP2 and rendering differences. Check held-out predictions separately on warm resets and cold boots. |
| M4 · Prove each subsystem matches its specification | Open | Show that each transition preserves the relationship between model and reference states. |
| M5 · Prove the whole console behaves correctly | Open | Compose the subsystem proofs across CPU, RSP, RDP, DMA, interrupts and peripherals. |

**Why these measures stay separate.** A proof can pass while a hardware comparison fails. For example, the pipeline missed the IP7 observation after a Count restore in [Window 22](docs/window22.md). Adding contracts improves M1, while resolving that discrepancy requires work on M2 and M3.

### Interpreting the results

[Windows 35–46](docs/windows35-46.md) raised the number of functions
with explicit postconditions from 134 to 218. Those checks cover
24 CPU arithmetic and shift cases, memory round trips and selected
device transitions.

The [RSP update](docs/window30.md) improved the expanded warm set
from 50/104 to 104/104 tasks per repetition. All 3,192 records matched.
Three additional external images now pass. The [triangle correction](docs/window31.md)
matched the physical AA controls and exposed two guest expectations
that disagree with the console.

See [Windows 27–34](docs/window34.md) for revisions, image hashes,
bounds and remaining failures. The [100 source reviews](docs/window27-reviews.md)
and [CPU comparison](tools/cpu_diff/README.md) show where upstream
implementations disagree. The [COP2 investigation](docs/window29.md)
links earlier variable results to the preceding checkpoint.

- The [pinned upstream base suite](tools/nemu64_runner/README.md) passed 4,742 cases. The combined build passed 4,746 Base cases.
- The historical pipeline comparison cleared 1,483 of 1,485 failure occurrences (99.9%). Two standalone COP0 failures remain.
- All six systembench images completed. Pipeline timing was within 10% for all 34 measurements in the full benchmark. Some latencies were calibrated from this benchmark. The separate RSP slice lacks a hardware timing reference.
- [20 paired probes](tests/hw_probes/README.md) cover CP0, COP2, cache, timing, MI Repeat and COP1. The two reporting modes matched across 193 records.

### Open problems

The earlier external suite recorded nine failures in each mode, including
two NTSC timing images and V073. The experimental triangle tests also expose
a color-layout disagreement. Hardware timing and the COP2 latch model
remain unpinned. The engine is headless, with partial RDP rasterization
and no desktop audio or video output.

## Quick start

You need an `x86_64` Linux machine with the Rattle / ANTT toolchain (`rattle`, `antt`, `cargo-rattle`) on your `PATH`.

Check and prove all 12 crates:

```sh
make check
make prove
```

Run the per-subsystem smoke tests and host checks with Python 3.10 or newer.

```sh
make smoke
make runner-tests
```

Run a fresh-cache clean-room prove across everything (or run the full proof + mutation-kill audit):

```sh
make recheck
make audit
```

The dashboard check verifies the recorded source digest, inventory and audit policy. Running the proof commands requires the Rattle toolchain.

Run the native boundary regression and replay the console proofs in a fresh directory.

```sh
(cd tools/boundaries && cargo-rattle build --release)
python3 -B tools/boundaries/check.py
python3 -B tools/verify_cleanroom/check_dashboard.py docs/validation/console-audit.json docs/validation/console-functions.csv
python3 -B tools/verify_cleanroom/replay_core.py --out "$(mktemp -d)/proof"
```

The boundary regression checks FPR lanes, fetch alignment, PI DMA and cache
behavior with synthetic inputs. Of 120 fetches, 22 aligned cases are checked
only against prior output. The test uses no controller or ROM file.

Build the faster framebuffer runner and run a local test image.

```sh
(cd tools/rom_runner && cargo-rattle build --release)
./tools/rom_runner/target/release/rom_runner /path/to/test.z64 8000000
```

For the IS-Viewer runner, use the following commands.

```sh
(cd tools/nemu64_runner && cargo-rattle build --release)
./tools/nemu64_runner/target/release/nemu64_runner /path/to/nemu64-test.z64 2000000000 --pipeline
```

Omit `--pipeline` for the default timing model. The
[pinned matrix](tools/external_suites/README.md#pinned-cpu-and-rdp-matrix)
checks the image hashes, step limits and complete guest summaries.
With the pinned images built locally, run the 6,395-case suite with
`make pipeline-test SYSTEMTEST_ROMS=/path/to/roms`. Add `GROUP=everything`
to include historical failures and experimental diagnostics.

To build the freestanding C01-C10 VR4300i litmus ROM (requires `mips-linux-gnu-gcc`):

```sh
make -C tests/litmus_roms
```

More notes are in `docs/architecture.md`, `docs/n64-hardware-reference.md`, and `docs/rattle-toolchain-guide.md`.

## Credits

- Rattle and ANTT for the total-Rust compiler and proof checker
- `ratnes` and `glassbox` for the `#![total]` console crate and snapshot tape patterns
- N64brew wiki and the NEC VR4300 User's Manual for hardware documentation
- `thelemmy/nemu64-test`, `PeterLemon/N64`, `Dillonb/n64-tests`, `rasky/n64-systembench`, and `parallel-rsp` for the test suites and oracles

## License

MIT — see [LICENSE](LICENSE).
