# Release ledger

[Full Completion](initiative-rattlen64-full-completion.md) · Planning snapshot 2026-12-31 · Release open

## What changed since the studies

| Evidence | What can be reused | What still needs proof |
|---|---|---|
| [Study at 7ca736c](planning-inputs.md) and [mode decision](../../README.md#adjudicated-release-matrix--mode-scope) | Mode ownership, VNULL and IP2 decisions already exist. The EEPROM fragment rename is staged. | Preserve both modes, original fixtures and the staged work. No matrix rewrite. |
| [Wave 9 intake](../../docs/validation/wave9-rdp-copy-textured.md) and [Wave 10 review](planning-inputs.md) | The old unseeded runner failed 8/8. The working tree already has separate texture RAM, replay flags, load, copy, texture and flip paths. Three comparator tests passed during planning. | Rebuild with untracked manifests and runner changes. A sync or advancing command pointer alone proves no pixel output. |
| Local loads2-fill, loads2-tex and loads2-transfer JSON | Recorded 20/20, 8/8 and 84/84 on runner SHA-256 `8939e9c3c6293b63f5078bb882e1a698b85b3ee6a4e32239c8e09799e73d9bf2`. Saved crates patch and working diff both hash to `14ce13eae57260f203d6d68b6feb72d7c582d3c035374eca3d6f8a3226c0a9d2`. | Provisional only. Patch identity does not bind the runner build. Earlier flip-extra JSON was 47/72 on a different build. Recover all 72 inputs before comparing. |
| [Commercial follow-up](../../docs/validation/wave5-commercial.md) and [discriminators](../../docs/validation/wave8-discriminators.md) | PAL and EEPROM recovered five titles. Both CIC images lacked the cookie, both BattleTanx faults used address 16 and Namco never polled. | A 32-byte IMEM sample cannot prove an empty program. The combined 313/286 totals include carried rows. |
| [Timing experiment](../../docs/validation/wave8-vi-cadence.md) | H_SYNC alone worsened CP1 MAE 593.67 → 650.42 and CPU 322.24 → 377.88. The failed bank overlay lost the only paired hit. | Active contention is a hypothesis. The roughly 394 difference counts iterations. |
| [Recorded audit](../../docs/validation/console-audit.json) and [Wave 9 report](../../docs/validation/wave9-mutation-hardening.md) | Recorded digest begins 2ef9d603, 821 annotated of 822 and 9216 total modules per kernel. Wave 9 reports 822 annotated and 1564 logic modules. | Keep kernel totals separate from subsets. At HEAD ff4a16e plus edits, crates digest `04c702891ad4cf25fffcba67353d2ad32d62bf5cb82b6e357d85752b701d76b1` had 847/847 annotated, 2662 ensures, 49 requires and one hygiene failure, step_one_cmd at 62 lines. No new proof claim. |
| [Theorem scope](../../docs/spec/toplevel.md) and [step implementation](../../crates/n64/src/lib.rt) | Repeat SW, cached fetch and imm6 clauses already exist alongside the 30-case foundation. Verify their scope before extending it. | Neither annotations nor those clauses establish M2–M5. |
| [Downstream plan](planning-inputs.md) | Local five-case smoke receipt and 101-entry history exist. trueN64 observed at 144697b still pinned to 7ca736c. | Recheck pins, inputs, frames and restore parity. No live sync. |

## Execution contract

Work from an isolated snapshot of the intended staged, unstaged and untracked files. Preserve other work. Use a unique adequately sized scratch root and separate build/cache directories. Record UTC, revision, full source and diff digests, toolchain, binary SHA-256, command and flags, input hashes, oracle versions, modes, budgets, raw logs and result hashes. Keep proprietary inputs, saves, credentials, private addresses and host paths outside Git. No hardware, device probes, powering, flashing, device writes, publication, pushes or deployment. Only local software replay of existing records is allowed.

Preserve total Rattle, ≤60 lines per function, ≤40 match arms, explicit functional postconditions, checked bounds, wrapping integers, integer soft-float, cache visibility and physical DMA. No unsafe or partial code, host I/O in core, unproved assumptions, fixture tuning, title branches, copied emulator implementations or broadened prerequisites. Run proof preflight after loop changes. Append a reversible witness transition for each changed release core. Keep speculative behavior isolated. Any disputed behavior requires independent silicon adjudication.

Apply the [release matrix](../../README.md#adjudicated-release-matrix--mode-scope) before scoring. Default owns functional behavior with synchronous PI. Pipeline owns timing. Score exact values, predeclared silicon ranges, silicon overrides and variable brackets separately. Preserve the raw V073 PNG and require accumulator retention 96/96 in both modes. Keep gap 17 old in 288/288 and gaps 18–22 explicitly variable. Never substitute emulator agreement for silicon. Never average gates.

Each story delivers a reproducible receipt, minimal failure witness, disposition and next command in its result file. Mark passed, failed, blocked, skipped, pending and unrun separately. Stop the affected path on missing inputs, conflicting evidence or regression. Continue independent paths. Recheck affected gates after every repair. Run read-only diagnostics in parallel. Serialize edits to shared files and refreeze after integration. An early run on a provisional snapshot supplies feedback only.

### Receipt review for every story

1. Check the command log for local software only and compare the original index and sibling pins before and after (INV-1).
2. Review the diff against totality, contract and memory rules. For changed core code require proof preflight, proof, a targeted negative control and the reversible witness transition. Record the unchanged digest for evidence-only runs (INV-2).
3. Join expected and observed IDs within each mode and oracle class. Reject missing, repeated or relabeled cases (INV-3).
4. Independently recompute source, tool, input and output hashes. Reject a mismatched digest (INV-4).
5. Remove a required receipt from a disposable report copy. The verdict must stay open. Restore the original without editing raw logs (INV-5).

## R1 · Renderer reproduction

First match the [local runner and manifest inventory](planning-inputs.md) to the intended snapshot. A clean checkout alone omits the in-progress renderer work. Block reproduction if the inputs are unavailable. Use the [pinned exporter](../../docs/validation/parallel-rdp-conformance.md) and the eight original captures. Set CASES to their local folder.

```sh
python3 -B -m unittest discover -s tools/renderer_diff
(cd tools/renderer_diff/replay && cargo-rattle build --release)
runner=tools/renderer_diff/replay/target/release/rdp_reference_replay
python3 -B tools/renderer_diff/upstream_fill.py replay "$runner"
python3 -B tools/renderer_diff/seeded.py "$runner" "$CASES"
python3 -B tools/renderer_diff/loads.py "$runner"
```

Check hashes before drawing. RDRAM is already lane-swapped. Verify raw TMEM conversion by index XOR 3 with a second asymmetric seed. Preserve DPC_TMEM independently. Compare initial, expected and actual in full, including untouched bytes. Separate input, submission and pixel failures. Require 20/20, 4/4 copy, 4/4 one-cycle and 84/84 transfers.

## R2 · Breadth

Freeze the full inventory from the pinned generator before scoring. Track suite names separately from case counts, including the study's 235 RDP suite estimate and 24 VI suites. Reconcile any count change by identity. Earlier 72-case results were 32/32 copy, 7/8 I8, 6/8 interpolation, 2/8 conversion, 0/8 each combiner. Export commands, seeds, hidden memory and independent final buffers family by family. Check raw dual-renderer agreement before intake. Dispatch by opcode and cycle together. Require zero unexplained or omitted rows and exact bytes for every frozen output. A local subset never closes breadth.

## C1 · Commercial scoring

Require the full 317-identity manifest (observed results_317.json SHA-256 `9559f8270830163f9c3d959243a912a0384d58cab621ef4b2f63e1d1f7669fe2`) before classifying or sweeping. Wave 5 CSV has 40 rows covering only 35 titles. Build in tools/rom_runner with cargo-rattle build --release. Use PowerOn::ipl3_8mb_for_rom(&rom), synthetic 8 MiB IPL3, recorded TV type, CIC, EEPROM including 16 kbit where established, controller, input and ROM hashes. Start with 20M default steps for first divergence. Compare fixed-budget controls before broad reruns. Full horizon is one billion cycles or 10000 VIs, whichever comes first. Reuse the [original thresholds](../../docs/validation/wave4-commercial.md) and [case identities](../../docs/validation/wave5-commercial.csv). Active requires >100 VIs and ≥1 SP task. Freeze the original classify_game rules (local run_fleet.py SHA-256 `421740032f5ac2a12a2e56125f536a4b9c1b4536c07c4aa6c04d163429f4cb6f`). Use only the classification logic offline. Clean requires active SP+VI, positive RDP commands, no detected stall and exception-0 count ≤1000000. Static frames can still score clean. Strict gameplay additionally tracks active SP+VI with RDP activity and ≥2 unique frame CRCs independently of the clean classifier. If the classifier or manifest is unavailable, block scoring. Record polls, consumed samples, SP tasks, VI, changed framebuffer hashes and clean status separately. No extrapolation.

The partial local sweep-modes snapshot covered 125 titles. Its Command & Conquer receipt reported 3180 VI, 2199 SP, zero RDP and no stall flag versus the earlier 3180, 5078 and 2874. The old classifier treats zero RDP as late stall. Runner SHA-256 `e5cc445cf16a62cf99d56a5f57144e51db160ad0a7bd0de6557744c62ca2024a`, log SHA-256 `fe18306b89f42a137d6273a870faa9b9c95e050693f809a825cde22f6bf287e7`. Compare matched inputs and the first lost RDP event. Treat this as a regression lead outside the historical 31. Do not infer a library score.

## T1 · Timing

Freeze geometry, phase, training and disjoint holdout IDs before scoring. Use [archived geometry](../../docs/validation/wave8-vi-cadence.md) at 180M pipeline cycles for NTSC images. Require Count 762658–762678 at 3093 and 764629–764646 at 3101. Check empty 56486–56487 and active 56091–56095 loop controls against their own rows. Preserve DIV.S and all operation-specific observations. Report 228 controlled rows (191 matched historically), require all applicable exact or predeclared range checks, no-VI 114/114, CP1 40/40 and CPU 42/42. No latency retuning or universal offset.

Run `python3 -B tools/timing_candidate/vi_bank_conflict_score.py` as a negative control. Keep the [failed patch](../../docs/validation/wave5-vi-bank-conflict.md) offline. Demand 36/36 paired, 36/36 hot, 6/6 bit-13 with correct sign and 6/6 bit-20 in band. Identify the archive's 12 contrasts versus the older 16 claim. Keep missing rows explicit. Preserve pipeline PI 24512/24512 and both paired suites. Hold promotion pending independent evidence. No physical execution step belongs to this backlog.

Retain the [historical comparison rules](../../goals.md#what-qualifies-as-progress). Against the same parent on both VI visits require smaller absolute interval gaps, no fewer overlaps and no increase in wrong or undecided verdicts. Preserve 38 SP misses and three collisions until a new observable distinguishes them, ten AI LEN differences, SI base +56, and all four Count misses in 260/264. Keep the spent SI overlap closed. Account for 40 cold stops and 40 warm differences per variant. Compare words and steps separately. Keep all 72 DP delayed observations, 50 residual errors per order, individual reads and all eleven candidate schedules visible. Retain the earlier 64-edge checks. For the retirement experiment test edges 68/69 and 112/113 with the post-ACK duplicate guard.

## P1 · Contract strength

Keep 20261232 frozen. README reports 78/107 on 20261235 versus Wave 9's 77/108. Recover both plans or record the discrepancy. Seed 20261236 is spent, including N64 3/7, RSP 4/9 and VR4300 4/7. Keep equivalence reasons reviewable. Freeze source, generator, count, strata, timeout, scoring and exclusions before drawing one new seed. Use a fresh RUN_DIR and set SEED only after freeze.

```sh
set -eu
m=tools/proof_mutation/mutate.py
python3 -B "$m" gen --crates crates --seed "$SEED" --count 9 --out "$RUN_DIR/native.json"
python3 -B tools/completion/bind_holdout.py --crates crates --plan "$RUN_DIR/native.json" --out "$RUN_DIR/plan.json"
```

Keep the original draw. Follow the [P1 receipt protocol](../../docs/completion.md#p1-holdout). Independently review the execution copy and pin its SHA-256 as every P1 holdout case’s `input_sha256` before starting workers. Supply that independently recorded value as `HOLDOUT_PLAN_SHA256`. Stop on a mismatch.

```sh
set -eu
m=tools/proof_mutation/mutate.py
printf '%s  %s\n' "$HOLDOUT_PLAN_SHA256" "$RUN_DIR/plan.json" | sha256sum --check -
mkdir "$RUN_DIR/jobs"
python3 -B "$m" run --crates crates --mutants "$RUN_DIR/plan.json" --scratch "$RUN_DIR/jobs" --out "$RUN_DIR/results.jsonl"
python3 -B "$m" score --mutants "$RUN_DIR/plan.json" --results "$RUN_DIR/results.jsonl"
```

Retain raw results and a separate reviewed --equivalent score. Require passing baselines and ≥85% killed/(killed + survived). Report killed, survived, equivalent, invalid and timeout by crate, with and without contracts. Retain the study's ≥6/9 per crate and the earlier ≥7/9 N64, RSP and VR4300 targets as separate checks against nine planned draws. Never count invalids as kills, replace a seed or relax a denominator.

## P2 · Independent specification

Follow [M1–M5](../../README.md#how-close-are-we-to-a-11-proof) and the [top-level theorem](../../docs/spec/toplevel.md). Require a human comparison of reference functions to the MIPS III manual, with reviewer, revision and findings recorded. M2 requires a written independent reference for reset, inputs, undefined behavior, device transitions and timing freedom. M3 needs disjoint warm and cold silicon comparisons per prediction, including timer, COP2 and rendering. Keep unresolved observations blocked. M4 requires a preservation lemma for each transition. M5 requires timed step_sound, run_sound by induction and Supported for all reachable power-on states. Check every proof in G1. Existing accepted axioms only, Prim.Axiom.ac and Prim.Axiom.lem. No model-derived oracle.

## G1 · Proof and source certification

Check the intended isolated Git index. Run make doctor, make source-check (zero rejected), make check, make proof-preflight, make prove, make recheck, make audit and make evidence-check. Verify temporary storage before recheck. Run `python3 -B tools/verify_cleanroom/replay_core.py --out "$RUN_DIR/cert-replay"` with a nonexistent output directory per tree. Use clean caches on main, overlap, overlap-lane, wait and wait-lane. Require 12/12 crates, all functions proved with meaningful postconditions, zero hygiene violations, 100% strict public and used functional Maraca coverage (historical 402/402 and 29/29), complete new and proved kernels, 25/25 standard mutations and all applicable directed panels including 13/13 timing. Verify the actual directed manifest. Eleven edits plus two positive bases cannot establish thirteen kills. Preserve historical non-lane survivor records and require missing proof evidence explicitly.

Run the reversible chain in tools/lw_sw_witness/prove_repeat_lw.py through every historical BASE and all eight DP-retirement records. Verify 30/30 LW/SW, 44/44 D-cache negative controls, 834 cache controls, 336 timing jobs and all recorded architecture, arithmetic, transition and timing panels. Preserve log hashes or document and independently verify intentional transitions. Regenerate legitimate receipts for changed digests before the final evidence check.

## G2 · Software regressions

Build the boundary runner with cargo-rattle build --release in tools/boundaries. Run make smoke (13/13), make runner-tests, make regression-images, make regression and `python3 -B tools/boundaries/check.py` in software only. Preserve all 600 historical images, 8591 boundary records with eight corrupted records rejected, 55 packs and 5088/5088 per mode, 656 deterministic tie-breakers and VNULL in both. Run make pipeline-test with SYSTEMTEST_ROMS set to pinned inputs (6395/6395). Preserve [PI timing](../../docs/validation/pi-dma-buffer-timing.md), nemu64-test 12/12, nemu64-base 4742/4742 and dillonb 52/52.

Replay [diagnostics](../../docs/validation/diagnostic-waves.md) offline only, including libdragon, troubleshooting and emulator issue receipts. Track [249 external images](../../docs/validation/external.csv) in both modes (historical 240/249) separately from [190 Peter Lemon images](../../docs/validation/diagnostic-wave-peter-lemon.json) (181/190). Resolve CP1TIMINGNTSC, CPUTIMINGNTSC, InterruptVI, both VIScrollingBGDMA widths, CoverageTest, RDRAMTest, RSPCP2V073 and RSPXBUSRDP under existing oracle rules. Preserve original raw results, the 64-mask differential corpus and separate COP1 disputes. Require every applicable row to pass. Keep historical warm, timing and diagnostic residuals visible by ID under the README progress tables.

### Diagnostic inventory for the platform replay

- DIAG-01 requires one explicit verdict per case and mode. Preserve the original failure, accepted stimulus, independent oracle, first passing revision and red-before/green-after check. Preserve the 330 source-intake assertions per mode and all thirteen [investigation leads](../../docs/validation/hardware-source-intake.md).
- RDP-01 compares reduced streams through guest and direct replay, including a held-out family. CPU-01 requires the VI-controlled timing and branch-window controls in T1.
- IO-01 runs [107 Libdragon cases](../../docs/validation/libdragon-diagnostics.md) in each mode, 214 jobs. Preserve raw skips and separate corrected cache fixtures. Check SaveTest at both capacities in both modes with ephemeral backing, competing EEPROM writes, pending/ready status, readback, alias controls and controller/Pak transitions before and after INFO. The observed immediate readiness cannot establish native latency. Keep this gate blocked without independent native timing evidence.
- MEM-01 preserves [144 Memtest cases per mode](../../docs/validation/troubleshooting-roms.md) with zero pattern or restoration errors. For each Systemcrash case require an isolated bounded process, observed guest boundary, persistence check and successful recovery control. Menu boot or host timeout alone is insufficient.
- Retain the earlier expansion targets of ≥5500 checks and ≥61 packs separately from the current 5088/55 regression floor. Inventory missing cases, including eligible sanitized silicon packs, without padding counts. Require zero regressions on the Wave 2 fuzz corpus. Track missing evidence as open.

## D1 · Consumers

Use disposable adjacent repositories. Validate gameReplays with `python3 scripts/validate.py`. Verify sync_core.py resolves the intended local Git object, since a dirty working tree is invisible to a pinned Git read. In the disposable trueN64 copy run `python3 scripts/verify_replays.py --sync` and verify generated hashes and all workspace tests. Compare five replay receipts against the same core and input. Use existing FrameZero checkpoint tooling locally. Never update the user's sibling checkout or deploy. Record unavailable tools and inputs as blocked. Retain the historical generated rattlen64-rs parity and IPS comparisons for Super Mario 64 and Ocarina of Time and the frontend build check separately. Use authorized local copies and their synchronization tools. Never infer parity from a benchmark.

## G3 · Final decision

Join every ledger section and all inherited [project gates](planning-inputs.md) by source digest, binary, suite, case, oracle class and mode. Preserve raw and adjudicated counts, missing evidence and rejected candidates. Require all mandatory rows green and no unresolved disputes before full completion. Include the first executable next action for every open gate. CI, annotations, a historical pass or a completed ticket cannot sign off this matrix.
