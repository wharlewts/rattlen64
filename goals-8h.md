# RattleN64 Wave 10 | Eight-hour autonomous run

Launch with [the single /goal prompt](goal-8h-prompt.md). The clock starts when execution begins. This plan covers the console core and its downstream consumers.

## Full project goal

Deliver a deterministic, fully proved N64 model that passes the [adjudicated release matrix](README.md#adjudicated-release-matrix--mode-scope), reproduces the validated rendering and timing oracles, and transfers those results to playable trueN64 and repeatable gameReplays and FrameZero runs. Keep default functional behavior and pipeline timing separately scored. Preserve the silicon VNULL override and the variable warm-reset Cause.IP2 bracket at gaps 18–22.

| Area | Last recorded evidence | Remaining work |
|---|---|---|
| Rendering | 20/20 fill and rect, 0/4 copy, 0/4 one-cycle textured | Exact full-memory results, independent seeds, texture loads, flips and combiner coverage |
| Commercial | 313/317 active SP+VI, 286/317 clean | Recover the last four active titles and classify all 31 non-clean runs. Pursue 317/317 on both measures separately. |
| Proof | 822/822 functions, 9,216 modules per kernel, zero hygiene violations, 25/25 standard mutations | Prove every changed and new function, preserve existing gates and reach ≥85% on a fresh unseen panel. Last panel was 80/103. |
| Timing | 5,088 paired checks, 24,512 pipeline PI cases, 114 no-VI COP1 controls and 96 VNULL words passed | Resolve active scanout, CPU/COP1 timing and conflict residuals against independent silicon evidence |
| Consumers | trueN64 last observed at 0fcee53 with core pin 7ca736c, five replay smokes, 101 gameReplays entries | Verify candidate parity, real input, framebuffer changes and downstream determinism. Track remaining FrameZero investigations separately. |

These are historical receipts. Recheck the exact revisions and distinguish carried evidence from this run. Full release remains open while mandatory gates lack evidence.

## Operating rules

- Record start and deadline in UTC, monitor elapsed wall time and checkpoint hourly in a unique directory under `../.work/`. Set TMPDIR there. Save the candidate diff, input and binary hashes, commands, logs, recent failures and next action. Resume from the original deadline after interruption.
- Inspect staged, unstaged and untracked work before edits. Preserve the EEPROM Makefile rename, renderer diagnostics, tests and research notes. A clean HEAD checkout alone omits them. Keep independent changes separable. No resetting or staging other people's work.
- Use available authorized local or existing builder capacity. Overlap independent tests and proofs on immutable snapshots. Never run competing builds in the same output directory. Start slow gates early using measured runtimes. If an approach produces no new evidence for 25 minutes, save a reproducer and switch tracks. Keep productive long jobs running within the deadline.
- Software only. No console access, flashing, power cycling, save writes to devices, external publication, pushing or deployment. Keep private inputs and machine details out of tracked reports. Use isolated copies for downstream tests.
- Preserve total Rattle, ≤60 lines per function, ≤40 match arms, explicit contracts, bounded accesses and integer semantics. No title-specific workarounds, oracle edits, skipped failures or copied emulator code. Keep speculative behavior isolated until the project's evidence requirements are met. Never promote emulator agreement to silicon confirmation.
- Work through the backlog while time remains. If a milestone finishes early, advance immediately. If all authorized work is exhausted, document the concrete blockers. Reserve the last 90 minutes even if a feature remains incomplete.

## Execution schedule

### 00:00–00:30 | Establish the baseline

Read [handoff](AGENT_HANDOFF.md), [blind study](docs/validation/wave10-blindstudy.md), [capture provenance](docs/validation/wave9-rdp-copy-textured.md) and the current Makefile. Inspect toolchains, available builders, disk, source revision and downstream pins. Rebuild the replay runner from current sources. Distinguish the historical binary from this build. Run renderer tests and 20 fill fixtures. Inventory all eight captures in `../.work/wave9_rdp/cases` and check command, seed and output hashes. If unavailable, use synthetic controls and record the missing oracle gate. Launch independent baseline checks.

### 00:30–02:00 | Make renderer inputs trustworthy

Extend `tools/renderer_diff/replay/src/main.rt` and the comparison harness for optional exact-size 4 MiB RDRAM and 4 KiB TMEM seeds. Preserve unseeded behavior. Add texture storage separate from the 24-bit DPC_TMEM counter in `crates/rdp`. Check the exporter's raw TMEM layout and RDRAM lane conversion with asymmetric patterns.

Require a sync-only command to preserve both buffers byte-for-byte, one sync and DPC_CURRENT equal to DPC_END. Reject short and oversized seeds. Detect a deliberate one-bit fault. Exercise a second seed because all eight original fixtures share one TMEM image. Compare initial, expected and actual independently. The fb4 initial-to-final difference is 14,538 bytes. A seeded no-op should reproduce that mismatch. It is not a passing render.

**Minimum useful deliverable** — a repeatable seeded runner, positive and negative controls, 20/20 preserved, and a per-case first-difference report for all available captures.

### 02:00–04:00 | Render actual pixels

Trace coverage, tile selection, coordinates, sampled texels, write masks and destination addresses through `crates/n64/src/rdp_ops.rt`. Start with `tex-rect-0` (0x24). Then handle the three 0x0f copy triangles for fb16, fb8 and fb4. Check clipping, packing, untouched neighbors and memory boundaries. Require 4/4 exact 4 MiB hashes plus 20/20 prior passes. Reduce any failure to the first divergent span and preserve a regression.

Next score the two one-cycle rectangles and two triangles separately. Pursue 4/4 and add distinct combiner vectors. No existing stream exercises LoadTile, LoadBlock, LoadTLUT or 0x25 flip. Add focused independent fixtures before claiming those features. Keep proof obligations current as code changes. Begin certification on stable snapshots now.

### 04:00–05:00 | Diagnose the four commercial failures

Use the [paired traces](docs/validation/wave8-discriminators.md) and locally authorized inputs. Collect initial traces earlier if compute is free.

1. Compare DK64 and booting Banjo-Tooie from IPL3 through first fetch. Hash both complete IMEM views around each CPU write, DMA, unhalt and fetch. The previous 32-byte sample cannot establish all-zero IMEM. If fetches agree, trace instruction retirement, SP_WR_LEN and the cookie at 0x2FE1C0. Require a generic cause and a passing control before claiming recovery.
2. Watch the first initialization or overwrite of the null list link in both BattleTanx titles. Trace backward from the 0x10 fault to the responsible writer or missed event.
3. For Namco Museum 64, find the first repeated PC and unmet condition after the first PI DMA. Check interrupts and scheduler state before revisiting input.
4. Rerun affected titles and known-good controls with identical budgets. Aim for at least 314/317 active, then 317/317. Launch the remaining non-clean reruns if feasible. Report a subset as a subset. Never extrapolate a fresh full-library score.

### 05:00–06:00 | Strengthen contracts and measure generalization

Use [Wave 9](docs/validation/wave9-mutation-hardening.md) to classify the 23 survivors from seed 20261236. Prioritize meaningful missing postconditions and invariants. Keep proof-only changes independently reviewable. Document equivalent mutants under the established scoring rules. Freeze the candidate, generator and denominator policy before drawing one unused holdout seed. Run once, publish the seed and counts including invalids and timeouts. Target ≥85%. A missed target stays visible. Never select a better seed. Start the panel earlier if runtime requires it.

### 06:00–06:30 | Timing and downstream integration

Use [VI cadence evidence](docs/validation/wave8-vi-cadence.md) to compare active and empty video residuals by operation. Test an isolated pipeline candidate against held-out geometry, no-VI controls and the 36 conflict trials. The approximately 394 discrepancy is in loop iterations. Avoid a universal offset, COP1 retuning or reviving the regressed bank patch. Prepare a bounded paired probe specification for a later authorized hardware session.

With a stable candidate, use a disposable trueN64 checkout, verify its sync source and resulting hashes, then run workspace tests and `scripts/verify_replays.py --sync` there against the intended snapshot. Validate gameReplays inputs and compare polls, cycles and frame evidence. If time permits, check FrameZero determinism and checkpoint parity on the same input. Record any remaining myth or route-search dependencies separately. Never overwrite the live sibling pin.

### 06:30–08:00 | Freeze, certify and hand off

Stop feature development. Verify the final candidate identity against each receipt. Rerun invalidated checks after any repair. Use the repository's documented prerequisites and clean-room workflow.

```sh
python3 -B -m unittest discover -s tools/renderer_diff
make source-check
make evidence-check
make check
make prove
python3 -B tools/verify_cleanroom/audit_proofs.py --crates-root crates
python3 -B tools/verify_cleanroom/replay_core.py --out "$RUN_DIR/cert-replay"
make smoke
make regression
```

Set RUN_DIR to the absolute run directory first. Audit the actual candidate in an isolated index because source-check reads Git's index. Verify both kernels, standard and directed mutations, boundaries, witness chain, live timing variants and both platform modes. Recheck pipeline PI, VNULL and the renderer matrix. Preserve exact counts and indicate any missing receipts. Never reuse a passing old binary as proof of current code.

By 07:40 begin [the final report](docs/validation/wave10-results.md) and refresh AGENT_HANDOFF.md. Include before/after counts, candidate identity, elapsed time, commands, evidence paths, regressions, rejected approaches and the first executable next step for each open gate. Separate passed, failed, blocked, pending and unrun checks. Identify hardware-only questions and any unfinished jobs. Save resumable outputs and stop this run's jobs by the deadline. End with a concise verdict on what is ready for review and what still prevents release.
