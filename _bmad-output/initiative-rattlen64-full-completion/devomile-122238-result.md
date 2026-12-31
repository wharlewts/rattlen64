---
title: "RattleN64 offline development window"
status: in-progress
interactive: false
review: medium
baseline_revision: "0091d7af6ed1d68b3e07af519871b87e374ed70a"
---
# RattleN64 development window

Integration branch `story/seeded-replay`. Start 2026-12-31 12:22:38 UTC. Verification reserve starts 20:02:38 UTC. Deadline 20:22:38 UTC.

## Retrospective and priorities

The seeded runner reproduced 112 samples. It does not prove the wider 72-case panel, the first pixel arithmetic, or hidden bits. Prior commercial totals include carried results. Mutation strength last measured 80/103 versus the 85% target. The four experimental trees still have eight unannotated functions each and only eleven directed edits. Release open.

Decision: 2026-12-31. Keep all 27 stories, their original criteria and independent review gates. Run 1.2, 2.1 and 4.1 in isolated worktrees. Keep per-pixel diagnostics in host tools, commercial observations outside the verified core, and holdouts sealed. Integrate only reviewed changes. Next run 1.3 on verified transfer inputs, 3.1 timing controls and 6.1 input validation. Preserve unverified and blocked evidence separately.

## Verification & AC Proof

Initial wave in progress. No new completion claims.

## Review

Independent checks pending.

### Independent baseline, 12:29 UTC

- VERIFIED the archived 72 R2 identities, dual-renderer success markers and 288 command, RDRAM, TMEM and oracle digests before scoring. The manifest SHA-256 is `05d73ce2b9692db77fa3e820fad19a31c2cb799d3700e9d69733dfaba91eeddd` (sorted Python JSON by case). Runner `1aa4f00c3209db8309646cb00ec14d2b3313074c936ec8d9003a4705a20d3b91` gave 47/72, 72/72 unchanged TMEM, 1 I8, 2 interpolation, 6 conversion and 16 combiner failures. No hidden-state claim. Private report SHA-256 `86d2a670d8a528f95fde29222fdcc95b1227ecbce0674bd03f04ad707047a02a`.
- VERIFIED upstream `1cecd042b2619bc505c12bfdc713808386f2b54d` lists 235 RDP and 24 VI suites via `--list-suites`. Their list digests are `5430c430b6a8e3b1afff788396c0acd9cd309117648219cfaeb683189458aea6` and `4cde1669b156dd90d7924ff39e60dfb130a22f2cbaa8ed54de4024a22be4a214`. Counting suites does not verify outputs.
- Historical `ff4a16e` proof panel replay in progress using spent seed 20261236. Both unmodified bases passed. Keep these results separate from original records and a future unseen holdout.

### Wave 1A · Renderer transfer prerequisite

[Story 1.2](tickets/epic-renderer/tickets/story-lock-copy-and-one-cycle-results-result.md) built and integrated without a commit. VERIFIED all eight expected full RDRAM hashes and first-span boundaries, four copy and four one-cycle draws (one and two rectangles respectively), 20 fills, 84 transfers, 14 renderer tests and exact receipt replay. Independent review found and the worker fixed a missed second-byte perturbation and loss of spans on seed or simultaneous RAM and TMEM failures. Rejected a shared loader refactor because both paths already verify every digest and changing the frozen 1.1 source would invalidate its qualification. Samples are reconstructed by host tools. Hidden coverage and internal timing remain open.

### Wave 1B · Axis and transfer verification

[Story 1.3](tickets/epic-renderer/tickets/story-verify-transfers-and-flipped-rectangles-result.md) built. VERIFIED E01-REQ-07–09 with 84 raw command and transfer oracle identities and an independent rerun of both software renderers for two one-cycle rectangles. Every command byte, all 4 MiB of RDRAM and 4096 TMEM bytes matched the new asymmetric vectors. Swapping axes changed nine bytes per direction. The review prompted a simultaneous TMEM and axis fault test plus additional provenance. All 19 renderer tests and the live receipt comparison passed on integration. Final receipt SHA-256 `d46b79910ee9bf6d85dd3c0ea23d2b7ecabdc3f70294ca51f6cd047dd11eefbf`.

Retrospective at 12:45 UTC. Aggregates concealed joint failures. Keep both memory outputs until diagnostics complete. Next, isolate the nine sampling misses on the frozen 72-case inventory. Preserve previous binaries and receipts separately when candidate sources change. Copy-cycle flips, hidden state and suite breadth remain open.

### Wave 1C · First commercial handoff

[Story 2.1](tickets/epic-commercial/tickets/story-trace-the-first-dk64-instruction-result.md) built. VERIFIED E02-REQ-01–03 against the two build-4 runs. Independent comparison found identical neutral and long traces, logs and summary SHA-256 `10509d3b6b7f74862eb2abd0d30a1389040b8c7072e2763aa34bea2c2347ccd3`. The integrated checker passed 10 tests and independently validated the second receipt. The old runner printed full syncs under `rdp_cmds`, verified in its source. Banjo recorded 977 such syncs and 1,201,360 actual commands. DK64 stalled with neither. Both fetched a nonzero instruction from a 12-nonzero-byte IMEM image. No game fix.

Review found dropped terminal issues, unchecked neutral counts and impossible repeated frame timestamps. New controls cover all three and distinguish CPU halts. The local compiler remains unavailable. Host tests and fresh binary checks ran separately. Reapply the same control discipline to the first Namco wait.

Independent private preflight found 317 distinct big-endian images, all inputs present and all 62 movie lengths matching. Frozen local inventory SHA-256 `c144284865c824bc2853382ec22f88e16edf2d7ebb0fb52ae13333f96c71afcd`. No full-sweep scoring credit.

### Wave 2A · Rejecting two timing hypotheses

[Story 3.1](tickets/epic-timing/tickets/story-distinguish-active-scanout-from-empty-video-result.md) built. VERIFIED E03-REQ-01–03 against the frozen `0091d7a` experiment. Review found a conflation of historical misses with candidate regressions and a missing paired interval check. After correction, independently reran 36 warm runs, six cold runs and compared all four receipts byte for byte. Scorer output SHA-256 `e9610ea6b5d9685b25d1c7afa8f6b864b7ca43eb4881892ab439372bb93b6f62` returned 1 as required for rejection. All 92 timing tests passed.

Retrospective at 12:59 UTC. Both candidates retain 114/114 no-VI controls and miss all 82 fixture targets. Reject both. The archived geometry projections cannot settle silicon behavior. Carry the paired residuals forward to the bank experiment.

### Interim sampling verification

The third sampling candidate `fe6c0ef8d90e66d10d2b0351679f6bfe531db53637ae05c8ea5b1005a66eee84` passed n64 proof, 13 smoke programs, the 112 earlier samples plus two axis controls and 56/72 expanded cases. Host receipt hashes were `22b28913c02309dd3435b2f02f62338219827bee636c2c0aa3af2c9ab6b2feba` and `0e377789d776dad262291a6cc064a5bcb61922a2932dbf94a5fa0be56ea8f3ba`. The first two candidates failed the reciprocal-point proof. Corrected the arithmetic specification to express its wrapping operations. Review still found missing functional bounds for positive inputs, a missing I8 reduction mask and unbounded error text. Investigate all before integration.

Ran the Makefile regression and runner test steps on separate hosts for the compiler and local fixtures. 914 host and 13 capture tests passed, plus the VNULL regression. Platform 5088/5088 in 55 packs in each mode. Independently checked 220 cold-run result files against the runner, mode, reset budget, row counts and group names. The private log and input index hashed to `86ba866a0ddf8a7fc0a2101e724d63944e2cc234e968fab2d5bda3d87b4f31c8`. These checks apply only to candidate three.

### Wave 2B · Reconciling the mutation scores

[Story 4.1](tickets/epic-proof/tickets/story-recover-the-survivor-inventory-result.md) built. VERIFIED E04-REQ-01–03 on reconstructed inputs. All three plan hashes match independent generation. Baselines passed. The two 20261235 panels reproduced 78/107 and 77/108 with one invalid each. Both N64 site selection and unannotated coverage differed. Original plans remain unavailable.

Spent 20261236 reproduced 80/103 (77.7%), including 23 survivors, with five invalids and zero timeouts. RSP E7 changes the bit index by 16 modulo 2³². The setter masks by 15, so no observable bit changes. The independently reviewed score is 80/102 (78.4%). All 24 witness builds passed an independent binary hash check and repeated their source and output hashes. None repeated the executable hash. Independent review clarified the index identity before and after private staging. The integrated checker regenerated the plans using all three Git snapshots. All 41 mutation tests passed.

Retrospective at 13:05 UTC. Treat 22 observable defects as development controls, preserving historical branches and the untouched future holdout. Do not infer exact executable reproducibility from identical outputs.

The software builder restarted during overlapping validation jobs. Exit 137 interrupted the five-tree replay, audit or workspace proof jobs that were still running. Candidate three had already passed its 25 standard mutation checks. Its live proof outputs were lost. Restored the final candidate from a checksummed local source archive and compared compiler and kernel hashes before restarting with smaller batches. No certification credit for interrupted jobs.

### Wave 2C · First Namco wait

[Story 2.2](tickets/epic-commercial/tickets/story-locate-the-namco-wait-after-pi-result.md) built. VERIFIED E02-REQ-04–06 for the two stimulus streams and an active control. The game thread was waiting for a timer, and the observed loop was the idle thread. The timer manager posted at 23,438,443 and SI started at 23,439,416. No polls by 20M. At 1B, neutral and START had 4,747 and 6,210 polls. Both failed C1 with zero SP tasks.

Review prompted pre-step VI sample indices at every poll and checkpoint PC reconciliation. All 11 wait tests and the integrated recheck passed. The two independent directories of raw data and logs matched, including summary SHA-256 `9e9babf00257067ee5cbe189ebeaf09ff7fcad3e691e1c2dd66a3b55012f898b`. Retain the scheduler trace for both BattleTanx cases. A short idle loop cannot establish a permanent stall.

### Wave 2D · Sampling and revalidation

[Story 1.4](tickets/epic-renderer/tickets/story-resolve-expanded-sampling-mismatches-result.md) built. VERIFIED E01-REQ-10–12 on the original inputs. The three sampling families rose from 7, 6 and 2 matches to 8 each. All 32 other non-combiner cases matched. This leaves 56/72 (77.8%) on the expanded panel at this revision. The 16 combiner cases and independent hidden memory remain for 1.5. Verified the earlier 112 full-buffer submissions and both flips again. Integrated tests passed 39/39 including new hidden-memory intake controls. Replay of the historical sampling receipt yielded SHA-256 `9f0bb02bbe5d78dde0cfca00b5a3daadd0cb583dea20a1f68d8db9791adf7403`.

Core `306be4642b5647d337148a570e97550b321fda499a0d029d019d7ff90cb25c7c`, 850/850 annotated and 2691 postconditions. The reversible transition and four archived experiments passed. Fresh make check, prove, recheck, proof-preflight, smoke (13 programs) and audit (25/25) passed. Both kernels checked 9244 modules on default and 9288 on each of overlap, wait and their lane variants with `python3 -B tools/verify_cleanroom/replay_core.py -j 5 --out cert` in separate clean roots. Experimental annotations remain 876/884. Dependency inventory 402/402 public and 29/29 called. Regenerated the four linked dashboard files and passed make evidence-check in isolation and after integration.

Used make regression-images and the individual regression targets with fresh release builds. The platform runner `2e90ddcba6effa59f59d35ddbd7604468c63f903720a488471b97e447f1bbdae` matched 5088/5088 across 55 packs in each mode, with VNULL preserved. Matched log manifest `30e543e4afdbc14d675641b0155e4d9018eb6c32e901d1d21962409d79e427e6`. ROM runner `c19dbed190896204fc2e971a8863447b7cbfc424ff59a64d8b7587aa83e24b79`. Host checks 914 plus 13 capture checks, 8591 boundary records and eight negative controls passed. External replay reproduced 181/190 Peter Lemon and 52/52 dillonb results per mode. Seven required identities unavailable. An offline rebuild of nemu64-base did not match the pinned hash. Its 4742 diagnostic passes cannot count toward qualification. Pinned pipeline systemtest remains unavailable.

Retrospective at 13:38 UTC. The first complete 445-row comparison exposed three holes in the verifier. Bind logs and exit status to the capture receipt, check the prior result before writing and block every row on failed transport controls. All fixed and checked with negatives. During prototype export Granite automatically updated runtime cache files in a previously shared build directory. Later exports used a private cache. No shared source or binary was changed. Core review found additional boundary and overlapping-command risks outside the frozen sample. Keep 1.5 open until those have independent regression tests.

### Wave 3A · Boot controls and phase evidence

[Story 2.3](tickets/epic-commercial/tickets/story-find-both-battletanx-list-producers-result.md) built. VERIFIED E02-REQ-07–09. Both startup clears write zero via 0x8007102C. Neither link receives later initialization before the timed wait. The threshold comparison is true, BEQ falls through and each traversal reads a null link. Four repeated four-case runs reproduced both failures and both controls. The apparent repeat exception at +176 is stale Cause, with sequential execution after MTC0 Status. Review corrected branch wording and required the absolute runner before hashing and execution. The older summary failed against the updated observer as required. Rechecked the new summary `a21803d9b0ce10b9d073799723d652808547a309f07d97261f50b24391813297` and all eight diagnostic tests after integration. No generic repair established. Retain both failures.

[Story 3.2](tickets/epic-timing/tickets/story-test-bank-conflict-predictions-offline-result.md) blocked. VERIFIED E03-REQ-04–05. Both projections 36/36 hot, 0/36 conflicts, bit 13 at 0/6 and bit 20 at 3/6 in range. Four historical identities missing. Enumerating 17,875 phases per layout revealed zero exact phase matches even for the three bit-20 range hits. E03-REQ-06 requires initial ticks absent from the archive. Keep adjudication open. The revised scorer keeps valid neighbors when a single visit is missing. Rechecked eight targeted tests plus both deterministic reports in the integrated tree. Phase report SHA-256 `2a348088d4954203a063c880bbc965da19a97a4a0f86e9d26da01fd12c842649`.

Retrospective at 13:46 UTC. A classification from the old interrupt counter can differ from causal guest evidence. Keep the original classifier for comparisons and add a separate vector trace. Require independent playback validation and full input identity checks before using any corpus percentage.

### Wave 3B · Input validation

[Story 6.1](tickets/epic-consumers/tickets/story-validate-the-input-library-result.md) built. VERIFIED E06-REQ-01–03 in an isolated archive of gameReplays `de755822f672f135eb981ed6dadb98803fa4103e`. Validated 101/101 recorded inputs. A local cartridge revision matched 72/101 files (71.3%, 65 distinct cartridges). Playback remains blocked for 13 M64 and 16 BK2 inputs. Playback not attempted on the other 72. Both 4398 and 6394 sample comparisons on Dam Agent matched. Neither count establishes successful mission timing. No changes to the sibling.

The original reader aborted on a BK2 with a missing identifier. The correction preserves that row and blocks playback. Duplicate or malformed identifiers are still rejected. Six tests passed. The integrated index check correctly detected an unrelated pre-existing guide edit on disk. Rechecked in a disposable worktree populated from the intended index. Both initial and repeat validation matched receipt `d2cdf0b5c123021949d65eb3d9fbd835d7984575d68b027aa0613f0058a595bb`. Source policy accepted 2210 entries with zero rejections. The user's working file and index were preserved.

C1 is a different input set. Independently verified all 317 cartridge hashes, 62 pad streams and 255 attract records. The original classifier's branch logic matched without executing the fleet script. Five tests and the repeat CLI receipt matched `ee20c23a860a01d173e649025c9f74fa255d10142df2b5e823a7dc51bdef84cf`. The full control phase began after this validation. No playback credit for identity checks.

Retrospective at 13:58 UTC. A second builder restart interrupted unfinished independent replays and one workspace proof. Restored checksummed sources, confirmed matching compiler and kernel hashes and limited concurrent dual replays to three. The 25 standard mutation refusals for the revised renderer were already saved locally. No credit for lost jobs.

### Wave 3C · Proof strength

[Story 4.2](tickets/epic-proof/tickets/story-strengthen-general-postconditions-result.md) built. VERIFIED E04-REQ-04–06. The executable source comparison preserved all requirements. The release tree gained 33 net postconditions, from 2691 to 2724. All 22 distinguishing edits went from surviving to rejected. Each of 12 separate helper faults was also rejected. No fresh holdout. Rebuilt binaries differed by 15 bytes per runner in error-path source locations. The archived experiments are development evidence only. The effective score of the previous unrelated unseen draw is unchanged.

Checked the provenance, reversible patch chain, 18 targeted tests and original source reconstruction. The standard M07 injection initially failed to locate its context after a new RSP guarantee. Restored the context on both sides of the edit. The sole mutation remains GPR zero initialization from 0 to 1. The inventory then found each standard edit once. The original audit and host test failure earned no credit. Complete reruns passed 25/25 and 914 plus 13 host tests. Smoke, fresh workspace proofs and both independent kernels passed on core `833bf7c94fa3ada82e6b4709760e4719e851f60ab13de9f2817e95b2a63ca4dc` (9251 modules) and all four timing variants (9295 each). A client exited 143 while the builder kept running. The independently retrieved report matched its producer's hash. Main coverage 850/850, variants 876/884. Regenerated dashboard files, then passed make evidence-check on isolated and integrated trees.

Platform runner `69d0c3c0d9a2c5bcfeb37aad996af283439f46c2f93982f0ebd74187b0bb0be9` and ROM runner `382c8d5ae04f8b8190c185c676cd3a9937d2cf035a8607595822403783f782f9`. VNULL retained, 55 packs and 5088 matched per mode, matched log manifest `0f4af80d5b07c84b37db079c4172fa413e1354bc8f19dc8bcf97360389cbbda3`.

Retrospective at 14:17 UTC. Eleven historical directed edits plus two controls do not meet the requirement for thirteen killed edits. The first trial of an extended panel was deliberately excluded. Its rows were missing source and plan identity at execution. Require binding to the source, exact plan, edit and resulting tree. Check mixed-variant and resume failures separately. Keep the historical non-lane survivor.

### Two-hour strategy review · 14:22 UTC

The remaining six hours prioritize the missing production evidence. Preserve the earlier run identities and the original targets. Finish all four independent timing replays and bound mutation plans. Compare original and corrected C1 observations, replay the complete ledger using the corrected validator and classify new regressions independently. Do not treat the small panel as a library estimate. Investigate the cartridge protocol only through an isolated model and controls. Keep it outside the release score.

A synthetic LW/SW twin-state experiment exercises a later COP0 read. The proposed exclusion of cycle bookkeeping requires a noninterference argument, even in untimed mode. Prepare a source-bound matrix for human reference review. Reachability of the constructed states remains open. Human approval, unseen mutation testing and timing adjudication remain separate. Prioritize verifiers for these gaps before claiming progress. No live downstream edits or hardware work.

### Wave 4A · Commercial diagnostics

[Story 2.4](tickets/epic-commercial/tickets/story-separate-genuine-stalls-from-interrupt-counts-result.md) built. VERIFIED E02-REQ-10–12 on the complete historical failure panel with additional controls. All 42 short and long observations replayed. 38 active, 10 clean, 25 strict. The original interrupt counter registered 43,526,246 events in the 17-title IRQ group. Only 3,243,129 passed the vector test. This cannot alter historical scores. Nine of the twelve supplied streams had a valid P1 reply. All observations here use the renderer candidate `c4c09c72170249123b5d0fd85b1631b377deefd319a6fe8d839fff9a733a7372`.

Review rejected armed SI reads as proof of consumption. The updated host runner distinguishes P1 replies, identification and absent samples. Malformed telemetry, sync counts in excess of commands, repeated windows and impossible interval deltas now fail closed. A stale-source check rejected the in-flight observer update. Final reparse independently verified the unchanged raw logs, and the stricter checkpoint validator reproduced the 42 records. The panel receipt SHA-256 is `d1f29d6e7ec86c7f43a51a44b5d646c8769cfe2b973068f765291c803a8fc5ba`. Rechecked 29 runner and 10 sweep tests.

Two 317-case control batches yielded identical raw observations through 20M on distinct rebuilds with matching executable sections. Library scoring is withheld pending both 1B batches and independent revalidation with the final checkpoint checker. No result is borrowed from a previous title or image.

The first newly failing title was Command & Conquer. [Save trace](../../tools/save_trace/README.md) verifies E1 at 26,051,113 and the identifier transfer at 26,051,743. Erased SRAM returns all ones and the guest does not see any supported identifier. The observer now rejects two transfers in a single CPU step before attributing addresses, tested with a synthetic doubleword write across a domain boundary. The original transfer trace still matches all 74,258 CPU events, 513 DMA transfers and 100,001 observed steps. Any alternate device remains a separate experiment.

[FlashRAM experiment](../../tools/save_experiment/README.md) · diagnostic only. The initial build failed on multiline contract syntax. Rebuild SHA-256 `6bb2e5654bbba3b9aab06e6b20d4b97175e1807602e82e3fda18014c458b6139` passed 85 original and 19 sector checks. At 1B steps, Command & Conquer changed from 2,199 SP launches, zero syncs and commands, two P1 replies and two distinct nonzero CRCs to 5,020 launches, 2,820 syncs, 4,167,419 commands, 3,071 replies and 11 distinct nonzero CRCs. Zero supplied samples in both. Immediate readiness remains an unproved hypothesis. No persistence, silicon or release credit.

The 2.5 comparison tool passed ten tests. Independent digest replay checked `4bc8410be8980d822ac5bab87d7ebcbd5847a9c44173601a1ca3cafcca9d7fda` and reviewed `a7bf7c69b8ac144299ca5b2ccadf7fccccf081e43231d1e26025f77276c4d745`. An early 1B attempt timed out on Automobili Lamborghini under a 1,200-second wall limit. Changed timeouts are correctly rejected on resume. A new plan uses 7,200 seconds per process with identical scoring horizons. Keep attempts separate.

### Wave 4B · RDP state and proof integration

[Story 1.5](tickets/epic-renderer/tickets/story-close-combiner-coverage-and-blending-result.md) built. VERIFIED E01-REQ-13–15 for the [445-case sample](../../docs/validation/hidden-rdp-replay.md). All 235 RDP suite names represented, 72/72 expansion, 112/112 previous normalized checks and both flips matched. Two captures reproduced all rows. Eight focused controls moved from 2 to 8 matches, including the DMEM boundary, two-cycle TEXEL1 and overlapping command DMA. The sample does not close R2. VI names alone carry zero pixel evidence. An early Granite run automatically updated shared runtime cache files. Further runs used private cache locations. No shared source or executable was changed.

- Candidate `c4c09c72170249123b5d0fd85b1631b377deefd319a6fe8d839fff9a733a7372`. Renderer binary `265e7c88ba03a42e09cf294d4edd18dab9af5b2734d2a0afb6353fee879856dd`. Independent report `6f8e16a540cb3a451c77d38aaecfb8ff924506deaad918aaf544d5d6ab095170`.
- Check, preflight, prove, recheck, smoke 13/13, standard audit 25/25, host tests 914 and 13 runner checks passed on the isolated candidate. [Main](../../docs/validation/console-audit.json) 893/893 with 2,805 postconditions. Strict public dependencies 404/404 and used 29/29. [Four timing trees](../../docs/validation/wave4-timing-replay.json) 927/927 each with 2,876 or 2,877 clauses. Fresh new and proved kernels checked 9,241 main modules and 9,294 per variant. Each [directed receipt](../../tools/timing_candidate/g1) has 13 distinct rejected edits plus two successful bases. Isolated evidence-check passed after replay. Totals do not establish semantic sufficiency or satisfy the unseen mutation gate.
- Both modes passed 55 packs, 5,088/5,088 each, VNULL preserved. Matched report `a425f97741600ad33158cd3d70201bf69d1a1fde8f7ec66ee916d6c035032773`, nemu64_runner `e26d14359d58204895aadee6f15b5d6cb0b7f4a5c9316ca4d90fde4069f45f76`, rom_runner `fb42357af280b66ad8177ac10f8db81aa958c867c7832fcb254b6f8e1b4998ac`. Boundary 8,591 records, eight corruptions rejected. External 181/190 plus 52/52 per mode. Report `4c77e3582e61364c0ea772f11534b7e2f210917cbb67d64d0ec62cc756850920`. Nine raw failures per mode remain. Missing one nemu64-test and six systembench images. Unpinned nemu64-base and missing pinned systemtest inputs earn no credit.
- [Reference packet](../../docs/spec/reference-review.md) for future 4.3 review only. Synthetic LLAddr twins expose differing register 10 values, 17 and 34, after a timing difference. Reachability unresolved. No independent specification, reviewer judgment or preservation claim.
- [Startup observer](../../tools/startup_order/README.md) reproduced 12/12 observations and 24 output identities. Seven tests with a one-cycle clock control and overlapping-store rejection. Private reduced receipt `29369c9826bc48eb78620d2a5cec4a1afc599c0d3be6063249f45a98b5aeba45`. Neither BattleTanx delay was bypassed. Namco crossed the same threshold under pipeline timing. No intervention or C1 change.

Retrospective at 14:54 UTC. Coverage and proof checks have improved independently of timing admission. The audit preflight now validates both M24 headers and all producer checks. The authentic 25-row audit passed. Five contradictory copies failed. The producer alone sees the full tactic witness. Keep external, holdout, VI and HITL decisions open. Next compare the independent C1 plans and test whether delayed SI completion changes guest scheduling in a separate experiment.

### Wave 4C · Independent intake controls

At 14:58 UTC the isolated index had 2,300 entries, zero rejected and no unintended changed tracked paths. Only the unrelated existing toolchain guide differed outside it. `make completion-check` ran the evidence suite, including 22 checker tests, four timing panels, 44 archived cache controls, 61 replacement variations and all eight retirement records. Its final command exited 1 as expected for the missing independently frozen release bundle. The overall make exit was 2. Neither receipt consistency nor the 17-version reverse and forward reconstruction constitutes a fresh historical proof. `python3 -B tools/timing_candidate/rdp_replay.py` verified the public 336-job inventory. Both archived experimental outcomes retain 40 cold stops and 40 warm differences.

[VI capture controls](../../tools/renderer_diff/vi_capture.md) under private software Vulkan storage. Review required the receipt to bind transitive imported helpers. All 51 renderer tests passed. The revised adapter bound 17 files. Four captures repeated 38 field files identically. Independent raw checks rejected each control, including two RGB-only matches with unequal alpha, a blank 0×0 output and an analytic ramp. Summary SHA-256 `6df7072d000bcb3c0b927439c3d7574de3752d0f4d123d1a9ed08f62ecdcc53a`. Resolve alpha semantics and freeze field horizons before assessing any VI output. No 3.3 adjudication or 3.4 evaluation ran.

A second 1,200-second C1 attempt ended with the same Automobili timeout, 83 complete long observations and no library verdict. The replacement and repeat plans both retained all 317 byte-identical short logs before starting the long phase. No incomplete phase supplies a score.

### Wave 5A · Native platform and cartridge controls

The 5,088-per-mode platform floor could be met with invented names in a reduced test bundle. The [platform join](../../tools/completion/platform_records.py) now checks all 55 profile pairs including silent prefixes, actual host assertions, logs, images and runner identity. A replay of 552 original objects validated 10,176 records and rejected nine corruptions. Native `controllers=none` labels on non-SI profiles describe the old receipt format. The command leaves neutral channel 0 attached with no Pak. The new checker requires those effective settings separately. Other suite evidence in this private test was synthetic. Reproduction log `061f3a68fdf210df836e164358a6442e0389da6de6f16be4cbb5feb323e331a1`.

`python3 -B tools/external_suites/verify_runner_pairs.py --runner "$ROM_RUNNER" --manifest "$MANIFEST" --out "$OUT" --workers 2` matched 242/242 using the Wave 4B runner and [runner pairs](../../docs/validation/runner-pairs.csv). Private results SHA-256 `f8f64f29ff86c573f0565ac7743bd006adf3a72f8fdcf349a2f6178c530b90f3`. The runner-pairs and synthetic external default digests match their two [cache rows](../../docs/validation/cache-pairs.csv). Synthetic pipeline digest `a1eff2dae79382a9d45c6d3bb261f7bcb696e38d3de453ec842d187458dd6112` differs. Keep the prior digest as recorded.

The canonical C1 plans are unchanged. A separate capacity experiment froze 13 images identified by the intersection of three read-only software catalogs and the local 317-ROM inventory before comparing settings. Twelve use 4 kbit in C1, Mario Party 3 uses 16. The initial count assertion stopped before launch, correcting an undercount of one. No other evidence source or title was excluded from the agreed set. Separate 4/16 comparisons use 20M and 1B horizons. Plan `fc85b138678942d1e1216d4b6df80f3bb34b6261db6cb1b42921a8842bc4a8db`. These are diagnostic configurations only. The three software catalogs are not independent silicon observations.

### Wave 5B · Historical pipeline difference

Rebuilt `42a6403d60269a9494c753fcbad7acbe49c6d788` and reproduced synthetic pipeline cache row `d2f9a1c2233056c87420eaad70ec5d1c93932f96f79b00949fef88a594c431f5` on all 242 identities. All verdicts still agree with this window's core. Stdout differs on 50 Dillonb images and seven PeterLemon images. Both scrolling DMA frames changed. At 32 bpp mismatches increased from 76,766 to 76,780 of 76,800. At 16 bpp all 76,800 differ in both runs. InterruptVI still differs at 14 pixels. Retain all three failures. The two other matching Dillonb images are the two basic controls.

The differing PeterLemon cases include the four PI ROM FROM alignment fixtures and the three VI cases above. Compare these seven plus COP0Cause and RSPXBUSRDP. Moving only `crates/n64/src/mem.rt` and `ports.rt` from `7ca736c` onto its parent `36c3806` reproduced the later stdout and frames for all nine, also 52/52 Dillonb outputs. Moving those files back reproduced the earlier nine outputs. On both addiu boot styles, old and new stops were 28,053,324 and 7,156,584. Moving only mem.rt gave 7,156,580 or 28,053,356 in the reciprocal builds. Basic remained at 7,339. These are attribution controls, not a proposed rollback or certification. See [PI timing history](../../docs/validation/pi-dma-buffer-timing.md).

Reproduce with `git archive "$REV" crates tools/rom_runner` in private scratch, extracting the indicated two files from the opposite archive only for the reciprocal experiments. Run `cargo-rattle build --release` in tools/rom_runner followed by `python3 -B tools/external_suites/run_external_suites.py --pipeline --workers 2 --timeout 630 --manifest "$MANIFEST" --suite "$SUITES" --rom-runner "$ROM_RUNNER" --require-inventory "$INVENTORY" --json-out "$OUT"`. Use the exact [external CSV](../../docs/validation/external.csv) rows per group and retain original budgets, PNG identities, cold synthetic 8 MiB NTSC boot, neutral controller and no supplied input. The nine-case CSV SHA-256 was `e9bcc7f2dd067306df7ea9a106c652b908b46b1373aba107e07830d07cfc19ea`. Each nine-case process returned 1 for the same four visual failures.

| Rebuild | Console SHA-256 | Runner SHA-256 |
|---|---|---|
| 42a6403 | 086825ffd2e270205bcfebbc7ffa6632610e026b48df013fdea4c8481210a565 | e832cbff73542b718706bd7120149eb188717680d03eb09b0450ab694d7ace35 |
| 36c3806 | f7eb564076938f4214c9a1bfd99991470159936fee095f0474eb5d4a48a4b91b | 71b48ccd5e3d609d170ddba4d21e3e2bb8dbedb258b5d6af6deb4a62cf62d5b3 |
| 7ca736c | 2ef9d603de51ebac8276520699af10b0ac1de1a14f119f75a2179df963372d34 | ccd68be4d61bdd666c695f3c1a58f08211a5fe2f06583ce765020da7711163e5 |
| Both files forward | 7d19a2679bb257c79a14ed2bc79c350b96a9b05f132d941466b3a3083673efd7 | 69b14011d0309439b827b02921431bcfb348cc22310b354cf66a695de3546a15 |
| Both files reversed | 995622b9d7c9f23e7fe85cfaed290101e74b47fe44d9e27e3ab1906b63cb8da5 | 0bec85cfc77098cca9ffff827a4d198dff0b3b738f961b852a2bf0e598778196 |
| Memory only forward | 5facd02a17f74ce59f8b183d8e2ff2999a90912e02f00b3433d74591d42dac8a | 293f9283ca7d56d9ba237bdacadf1d1179a13826483a1129ccef0fb344f6cc3f |
| Memory only reversed | 7fd40c08521b414f751513716ae93b1a612c1664dc98863ffd55f661e77a43dc | 2cbc542a348bb99059ca73821ca4399c6582fe6ed3301de9bbec60d2155003d9 |

### Wave 5C · PI timing trace

Replayed the pinned Rasky image `1d2c999c42baa57b9c16a21c0bd75b984901ee615ab30482fdec6ed7fcf156cb` at `fea460b063f6f3069c67ff8c6c200455f2224db0` on the Wave 4B core and nemu64_runner. The [native and disposable observer instructions](../../docs/completion.md) apply. External collection used 1,200 s timeout and the observer used 1,500 s. Native default failed timing at eight errors by 500M. At 1B pipeline the 64 blocks passed, with no guest errors. Direct output matched each external-suite digest. Pipeline stdout `6cc734c59e331f8ec8eb6d06e8ecc1caf4ddd6386db07ec8c026f8a88168f22d` was identical on both diagnostic builds.

A log ending in SUCCESS cannot supply 24,512 independent timing values. The first observer captured 98,048 primary starts. Intervening unrelated Count reads after the timed pairs led to a second observer that recorded both read PCs. Its 358,122 lines projected exactly to the first trace. The [checker](../../tools/completion/pi_records.py) now binds each average to its four transfers and pinned sites. A review control caught impossible read spacing. All 98,048 measured pairs satisfy the revised spacing check.

- Raw ranges contain 4,619/24,512 averages (18.8%). 16,904 below, 2,989 above. With the existing guest tolerance, 24,512/24,512 pass. Keep both observations. Separate independent extraction reproduced SHA-256 `1028d002116dc5a05a9038acd2a10a09c97cb053a88b37e30c6eaf3451280195` for big-endian u16 means by RAM offset then size.
- Observer binary `86f83549701d7ba0cc3379b22dcb59fea7d250136e2a7c02f8c0409bd5fa6a7e`, second trace `ebb893a6bceee93f49aa3ff467f7ba9cf539f597aacacd2d76b67d9aa9ddb168`. The host join rejected invented IDs and altered means. 35 completion tests passed. No independent release plan, observer proof or adjudication credit.

### Wave 5D · Downstream compatibility rehearsal

An isolated sync of trueN64 `144697b830358e4594532036b0e49dca9452e10d` reproduced its original pin, then used local Git tree `c3da77ff40daea70402345b7e8dc4c5a4e5a344e` as a test input. 61 and 62 synchronized source hashes respectively. `cargo check --locked --offline -p truen64-core -p truen64-cli --tests` and `cargo test --workspace --offline --locked` passed in each archive (nine tests each, stable Rust 1.101.0). This tree has no commit or consumer adoption credit. Live sibling pin unchanged.

[Reproduction](../../tools/restore_compat/README.md) independently confirmed stale hidden bytes after calling generated restore_from directly in 8/8 combinations. Normal bincode round trips passed. A disposable change to the private generator restored exact snapshots in 8/8. No application caller for the affected helper was identified in this version. Review caught a quoted Git filename omission. All five controls including an extra non-ASCII source passed after NUL framing. No change to any live generator or generated core. Repeat with a reviewed committed source after prerequisites. 6.2 and 6.3 remain unexecuted.

The integrated runner `0ad207a4e3bbc274b1242ee5b6f5f146abd819e03c88e710efd09d89ffea974d` reproduced both earlier 242-row external digests including the nine failures. The isolated wave 5C index passed source checks on 2,309 entries and the full evidence suite. `make completion-check` still returned 2 solely at the final missing release bundle check. A passing checker test is not certification.

### Wave 5E · Historical image reconciliation

Rebuilt `make regression-images` from `git archive b4d6bb16029bfeebc2dd09d305e8a5467e3f458c` and compared with the fresh candidate. The historical command ran **600 unit tests** and retained **132 Z64 images**. All 600 IDs are present among today's 613 passing tests. Every one of the 132 image paths is byte-identical among the current 148 outputs after VNULL and discovery checks. No physical probe was run.

- Historical and current sorted test IDs, one per line with final newline, hashed `06b8aca911916532891f4463c9fa9bf4d188cd60d93f88155024dc8d7cf3692b` and `17f0d9c0ce735fb13a52179594c33b078a208b3ddc1f8984c6c2688e19f30cfe`.
- Image inventories from `tests/hw_probes/build` used Python `json.dumps(relative_paths_to_sha256, sort_keys=True)`. Historical `9fc95429d54bc0c9844bb3bd3b1f84bb0b472584dec930fb08b040bdf786cff7`, current `531642adf02e42cf5fe2fe0c9cc5c3592a4ed97c108b05cd5044da1a9a0f96af`.
- Preserve the ledger's separate demand for 600 image identities. This replay found no such 600-image manifest. The count of tests cannot close it. Require the missing inventory or a reviewed correction to the historical claim before acceptance.

### Wave 5F · Fresh cache and load/store controls

Used candidate `c4c09c72170249123b5d0fd85b1631b377deefd319a6fe8d839fff9a733a7372` with cargo-rattle `0.1.0-preview.3+5e4eded2ac55`. The original proof upload omitted `crates/bits/tests/diff_softfloat.py`. The digest guard refused it before proving. The separate native archive also lacked this script, so all its results are excluded. Both uploads were corrected, including all 121 crate files. Proof inputs SHA-256 manifest `1b28d11a9d22de7a853feb0b74a06831c9cd75ff5e4411d4c355650962ffad33`, additional cache drivers manifest `36604d04e629445a9913895205e280fba3d735b74762e59597647fd783951adc`.

`python3 -B tools/verify_cleanroom/cache_mutations.py cache44 --workers 3 --threads 4` passed on the clean baseline. All 44 original IDs rejected at their specified obligations (exit 101). Independently reapplied the native diagnostic matcher against each log and substituted the clean log 44 times. Every substitution was refused. Report `2c9c2b7c652f6eb1c9bb5b2ee3cfbe5f877164f6e19d9afefc755f7dcf1d25b8`, sorted SHA-256 manifest of the report and 45 logs `92ed1f4a0d7cc9fa70a67eb8a8ff4cff36ca6e2b53eb1faf3fd51b0e380fb9d1`. These are directed controls, excluded from P1 holdout scoring.


Native witness replay used the same candidate and public drivers on the same toolchain. Reproduce with `python3 -B tools/lw_sw_witness/run_<panel>.py` for clean_miss, clean_store, dirty_load, dirty_store, invalid, cached, repeat_lw and repeat_paths. Each temporary build ran `cargo-rattle run`. All eight baselines and 94 directed faults reproduced the archived witness hashes and every expected output including unaffected states. The only change to these eight JSON reports is the candidate tree digest.

`python3 -B tools/lw_sw_witness/run_mutants.py tools/proof_mutation/{lw-sw,fetch}-mutants.json --workers 2` showed concrete violations on 25/25 edits and none on the baseline. Joining by ID gives byte-identical rows to the archival fetch-first order. Each job requires 16 precondition-true states. This supplements the 30-case proof evidence, with no extrapolation from these finite tests.

- Public input manifest `0256250d6c3af28e83b639620301958065a78b909e674a2059ca746a87e39327`. Private `sha256sum logs/*` manifest `da4c98114966b96ff7c0bafea726f7a72e001ec813e4824725fa9090184aee59` includes the nine reports and all 128 source, harness and executable hash triples. Each source hash covers sorted `sha256sum ../../crates/...` records excluding targets. Rebuilt all 128 source hashes independently from the named edits, checked the harness hashes, and joined every build within its panel. These controls overlap in scope. They are separate from both the fresh P1 requirement and the 834 historical paired regressions.


### Wave 5G · Mutation panel evidence

A preflight that accepted twelve fabricated crate totals could not validate a P1 claim. [P1 now requires native records](../../docs/completion.md#p1-holdout), including the pre-draw protocol, bound plan, two controls, raw verdicts and reviewed equivalence reasons. Review caught a wrong-crate test diagnostic that could shrink the denominator and a ledger command that would omit worker bindings. The revised procedure preserves the original plan and pins its execution copy before any worker runs. Four mismatched diagnostic controls failed before correction. All 48 completion tests passed after integration.

Replayed the already spent 20261236 plan `471654a2263b50eda7e5cb52ea3425265a192b954a238a50aecf1f9044211071` against its archived sources, with native log `7d96b161c1b5f48802acc2ebd09e5f1e4215e20e4b82d2e29a917403fe3c5c5b` and review `9f10534f36ffb04a4ba801b196f56983b473f6348d9d7efae18ee703dd2ceacb`. The execution copy hashed `1e9b11c4336d1e38a44a8131ba8f155a278d67d64469bd03223364ab47316603`. The old unbound stream reproduces 80 kills, 23 survivors, five invalids and zero timeouts. One reviewed equivalence leaves 22 survivors. Raw 80/103 (77.7%) and reviewed 80/102 (78.4%) both miss 85%. The spent seed was refused for release. No new draw, no retroactive binding of results and no 4.7 execution. Independent freeze chronology, novelty, tool identity and equivalence review remain mandatory.


Historical proof replays ran from the corrected manifest from 15:52:07 through 16:23:08 UTC with unique temporary trees and caches. Used `python3 -B tools/lw_sw_witness/prove_repeat_lw.py --workers 2 --jobs 6 --logs repeat_lw-logs`, `prove_repeat_paths.py --workers 2 --jobs 6 repeat_paths-logs` and `prove_cached.py --workers 2 --jobs 6 --logs cached-logs` under the same directory. SHA-256 manifest of the 56 original logs `264bbaeb634d8fb625953b4dc4e8dc184de8a71852e7afdf48d6348df950226a`. Reparsed all logs with native matchers and the recorded outcome classes. No limit-only or unclassified job counted as rejection.

| Driver | Proved incl. controls | Direct rejections | Unclassified | Fresh report SHA-256 |
|---|---:|---:|---:|---|
| Historical single Repeat path | 4 | 9 | 0 | `5a3b8b4427a1e1a979146f9746d5f1d21928083a46f5322192cce4b2a5c0434c` |
| Historical six-path comparison | 5 | 12 | 6 | `9d87c1bf3bf24e4f9321e17ff8859ec5abdc44450e994ab173471116e474bed7` |
| Candidate cache and console | 2 | 18 | 0 | `bc9ba50589adf7a6c4e59d84ca4fb971f288c6fcd830dab1f192caa9baae8656` |

Both historical reports exactly matched stored JSON, including the prior bypass and three prior store survivors, plus cached-flag, cached-opcode and skip-instruction-cache unclassified on both trees. On the current candidate all 18 fault IDs produced direct failures. Preserve changed locations and counts. High-half now produces five direct failures, frame and skip-pc each produce 19 direct failures and 14 limits. Neither these changes nor successful old positive controls close the historical unclassified rows.

### Four-hour review · 16:22 UTC

The [commercial sweep](../../tools/commercial_sweep/README.md) repeat finished at 16:21:55 UTC and verified at 16:22:44 with 317 pairs. The archived 62 streams produced 57 runs with consumed input. Across all 317 cases there were 313 active, 284 clean, 283 changing and 278 meeting the separate strict predicate. Two previously clean cases regressed. Withhold final score pending the other independent binary and all raw comparisons. Preserve both original configurations even if a different device improves execution.

- Repeat plan `509bf1f9808a69049acd41366c055184f3fc26dd2b8c6eaae467f94b06de8f07`, report `dc4dbc6ec036e69fb95002d3e22305693dd68dc787e41a6b4c09b61fa4789c34`, verification stdout `452937ad695ed3707c50060292811fe1b5204bd47f8c8da746cc461ae4defd99`.
- Prioritize verification of the two FlashRAM leads, the EEPROM sensitivity cohort and delayed SI comparisons. Test the missing native pipeline parser against synthetic controls. Preserve physical review and unseen-seed requirements. Revisit the Wave 2 archive and 64 masks independently of C1.


### Wave 6A · G2 pipeline and differential controls

Completed 57/57 integrated preflight tests. The [pipeline join](../../docs/completion.md) now refuses 6,395 arbitrary generic rows. It requires a reviewed manifest and registration order tied to the pinned image and native summary, complete pipeline log and aggregate category counts. Review caught impossible and incorrect CIC seeds. Check the reviewed seed against the image's IPL3 and actual runner endpoint. Synthetic controls passed including the native writer and eight external tests. No real all-quick replay. The pinned input and independent case map are still required.

Verified the 656 deterministic tie-breakers within the existing 55 packs in each mode. Counts were 127 alu64, 119 fpext, 126 rspvu, 101 silicon, 72 silicon2 and 111 tlbext, each fully matched. Original default and pipeline stdout hashes `9ffdd9d1a26730dcef4cabb06dcc3aee59333b14b4d029ca7537259cd6d8bc52` and `adb59c1a27c8f04e198b029120d394e27082927b8e329e73c35878121560ddcc`. No additional packs credited.

Replayed the [64-mask inventory](../../docs/mask-streams.md) against current Rattle core c4c09c7. Inputs are synthetic, no controller or ROM. Kept the original and revised COP1 streams separate. The archived CSV SHA-256 is `ecc88ca68b107683ecbc4136d63ad110450c2368b7868e53716094395313b5ef`. The public generator at `0091d7a` hashes to `6cb1a04588b57aea4b4a2519e86de3ed9c9f2700b9b39d5c4175103bfed1677b`. Locate the original generator privately by SHA-256 `f354703dd86011b9510b8bdf7be3e2b163ca730379ff2ce0d1ca6d610ab0fdfa`. The functional differences are confined to the COP1 vector generator. Keep original inputs private.

- Recreate the packages from `tools/diff_fuzz/run_diff_fuzz.py` and build each with `cargo-rattle build --release -q` on the same preview compiler. Verify the input SHA-256 manifest `3c1c3dceefdba3863decada5e3b5bc99a3a563c3e4e780f439fbe72bbaf461ce`. CPU harness `b139169204ee0f3a26ffdcb2004f96a60110b9c2c3052873f442aa279d630d47`, FPU `2375a8f42d8daeed1027c166026ed2b75f3a628eafffd5927608b9edcbff6634`, RSP `3010ecafc6c796d69bf889c2a4cea9c977addf71a5d66b322bbd137377a90909`.
- GCC 15.2.0 with driver flags produced CPU `66dba1cd4a3c4cf6e4540f2708b8dbbb8b2a145d24ed63fe03d2e61351ea5b72` and FPU `c184013a7d0ef44760d4fc622cd45ad97290f53551b80ffac4abc544ebc4afe0`. Applied `execute_parallel_track` with six workers on both current streams. For each mask 0–63 independently regenerated every track via `stream_audit.TRACKS` using the recorded seed XOR mask, verified opcode inventories, then passed each LF-terminated stream to the harnesses with `stream_audit.output`. Checked exact row counts, inputs and outputs against the original inventory.
- RSP 12,326,144 vectors in 64 streams matched all archived software oracle and model digests. Fresh parallel-rsp unavailable. CPU 8,544,000/8,544,000 passed against fresh C output. All 64 original COP1 input, model and C digests matched their pins. All 64 revised COP1 inputs differed. Seed zero agreed across Python 3.11, 3.12 and 3.14. Both generations had 2,930 raw mismatches out of 15,963,712. The driver limits examples, so independently recaptured all revised COP1 outputs, rechecked both digests and compared every line. All eight differing input, model and C triples and their frequencies matched the archived table. The [warm observations](../../docs/cop1-boundary.md) remain separate. No soft-float change. The strict software oracle criterion remains failed.
- Sorted private manifests of current and earlier streams, comparisons and complete divergences hashed `20abe9c9357b4c3adf44c00cf779f2a7304317dcf79983891e147d003dbc78e4`. A fresh six-binary release run requires the missing independent RSP checkout.


### Wave 6B · Independent four-version Wave 2 replay

At 16:37 UTC rebuilt `tools/nemu64_runner` with `cargo-rattle build --release` from each listed `git archive REV crates tools/nemu64_runner`. Used the identical 535 [archived software inputs](../../tools/wave2_replay/README.md) with original software nonce injection into disposable images only, one process per profile and four workers. The native command was `nemu64_runner boot.z64 50000000` (default). Every process exited zero with empty stderr. The modern transport parser refused all three old formats. Kept original logs and independently decoded them with their exact endpoint grammar through EPC. Those runners predate VI interrupt, SP task and CIC fields. The current build retained all endpoint fields. All decodes required contiguous N64P lines, bounded EMUX exit, exact session identity and CRC. No missing fields were imputed.

| Revision and crates SHA-256 | Runner SHA-256 | Exact archived profiles | Changed rows from preceding tree | Private comparison SHA-256 |
|---|---|---:|---:|---|
| 8bc63c5 · `4acbc2cea9c1838d89b90cfd5f298c279beb252762d15db0bf40ba750c6ec55e` | `411198f33d5ea4bb6b93131b51d8332ee95978ff34ddee41aa175988852b5169` | 535 | — | `5c578f2141c39c4d5f10cf5c7907f2cda5f7e136b08e0ddbee1d5e21b33f1c7a` |
| 7ccdaf8 · `70b61b7588c04916bd22dde32b19f0355729b9d65d2458c3f9734fcd7543e497` | `39a7ef8c532a7a4df624b6fe2c0065383a2e22a5d7fe1f37714aa5801773e40c` | 511 | 204 in 24 profiles | `fcd179b79ef1e2884c00824e96a4d6543ed4fa9062a30e0f5d3bbf5ff1d3a018` |
| b4d6bb1 · `00190a2a428d7ef8128e5e219069c6c87ef3e1616f760a249385b3e87a1112d9` | `c02cd03655e10767047d48328fb1997dbe04f8ad03651edcb43ea8636fb89978` | 498 | 103 in 19 profiles | `8a5f2c796505c6c9304397bf4be95bcb761f106afbfca18ab89b3c2d6969b3c9` |
| Working candidate · `c4c09c72170249123b5d0fd85b1631b377deefd319a6fe8d839fff9a733a7372` | `e26d14359d58204895aadee6f15b5d6cb0b7f4a5c9316ca4d90fde4069f45f76` | 498 | 0 | `825637fe0e5d6ac21fade2e1d4dd65ee3c4644228fd9d044691476e97394f065` |

Compare all tuples, steps and metadata directly by group and profile. The private report encodes an ordered list of group-profile, stdout hash, native observation and changed-field list. Driver `9496a9722fafe5393063fbb59f29e396bedd40853ad7eb53b320a1fa3e2b34a4`, independent decoder `03eb190b376b82a3bb4476f0ae2531261617bddf45784abcf2fedd76c5e4ed67`. Relative to Wave 3 all 32,944 normalized records and all 535 step counts agree. Relative to the original, 292 records differ across 37 profiles. Wired=32 (5552.2) and SP DMEM SDL+0/SDR+7 (5156.48, 5157.63) changed at the Wave 2 transition. SI changes 8211.8 and 8220.0 appeared at Wave 3. Preserve all as explicit changes. Age does not resolve a disputed hardware claim.

Independent review found that partial comparisons omitted 602 equal rows. The [corrected parser](../../tools/wave2_replay/score.py) counts those rows and separates unknowns. Invalid metadata must exit 2, distinct from measured differences (exit 1). All 11 tests passed. Fresh archived and new nonce runs both yielded 32,652 equal rows, 292 changed and zero unlocalized. The fresh nonce changed 533 step counts compared with the archived nonce on this build. Preserve separate comparisons. Rerunning the verifiers reproduced both nonzero results. Archived receipt `5a1b698c72791451140bffe379fd9c566f3102ad6e3de225be333acfa7769fc7`, fresh `220e5db898d1113cc7e9d10a8db0f8e98bca5e6f62255cd75e8d28dc4b775c53`.
