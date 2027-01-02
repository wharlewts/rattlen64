# RattleN64 | Whole-console proof and comparative completeness

Local execution brief prepared 2027-01-01. Repository root is the checkout of rattlen64. Start there. This file is the goal and acceptance contract for a future execution session. It grants no hardware or publication permissions.

## Mission and decision rule

Deliver two independently reviewable results.

1. Prove that the deterministic total Rattle console refines a separately written N64 specification in AnTT for every supported reset, reachable state, input stream and finite execution horizon. Validate the specification against independent observations of physical hardware.
2. Establish whether that same candidate has the broadest verified architectural coverage among a frozen, named set of implementations. Make it easy for another engineer to disprove the ranking. Retain a losing or inconclusive result.

A possible final claim, conditional on the evidence below, is “RattleN64 has machine-checked whole-system refinement, hardware-validated observable behavior and the broadest demonstrated architectural coverage among the evaluated implementations.” Supply date, versions, scope, exclusions, evidence levels and comparison data alongside the claim. Never infer universal superiority over unspecified, unavailable or future systems. A mathematical theorem about the specification cannot establish silicon identity on its own.

## Start and resume

Read AGENTS.md, AGENT_HANDOFF.md, README.md, docs/architecture.md, docs/n64-hardware-reference.md, docs/spec/toplevel.md, docs/spec/reference-review.md, docs/completion.md, and _bmad-output/initiative-rattlen64-full-completion/{release-ledger.md,planning-inputs.md}. Read the full ledger and linked story requirements before scoring. Follow the repository's component-specific guidance. Resolve stale summaries against source and receipts. Keep every inherited gate and stricter requirement. This brief supplements them.

Run git status --short --branch, git rev-parse HEAD, git log -5 --oneline and make doctor. Inventory live work, storage, available manuals and receipts. Preserve local changes, historical witnesses and candidate branches. Use an isolated snapshot including intended unstaged and untracked inputs, a separate index when needed and fresh scratch directories. Do not reset, merge or replace the user's work. Keep BMad planning and resumable progress under _bmad-output/. Record each objective's status, precise evidence paths, next command and blockers before handoff. Resume verified work by digest. Rerun affected checks after changes.

Work autonomously on authorized software, tests, specifications, proofs, comparisons and documentation. Continue independent objectives around blockers. No physical console access, cartridge flashing, power switching or probes without explicit authorization. Use authorized offline records only. Do not publish, deploy, push or send artifacts externally without permission. Keep commercial inputs, BIOSes, saves and private evidence out of Git. Exclude credentials, private infrastructure and machine-specific paths from tracked reports. Keep the hardware model game-independent, deterministic, total, free of host floats, unsafe code and unproved assumptions. Keep host instrumentation in tools. Follow the Rattle toolchain guide and proof conventions. Preserve default versus pipeline results separately. Never weaken criteria, invent evidence or certify your own independent human review.

## Baseline to revalidate

Assessed main 5f835a7db56b6d35076c32ccbe0bf5aca5af11f5. Console SHA-256 087b685adb17c5cc12fbbc5ed39a659b7a401dff0fa8793e7aa54306870bdf0e. Prior local assessment is in _bmad-output/proof-review-5f835a7/ if present. Preserve it. The separate p1/sp-status-contracts branch at 775ffa5 added 11 clauses and needs four refreshed overlay receipts before integration. Check current revisions first.

- M1 previously passed 12 crates, 901/901 functions annotated, make check, make prove, source-check and evidence-check. Fresh dual-kernel replay checked 9,261 modules including libraries and logic. The recorded audit killed 25/25 standard mutations. Four recorded timing variants each rejected 13 directed edits with two clean controls. These counts measure different properties.
- M2 remains partial. The independent Reference, Rel, Next and Supported definitions and human manual review are outstanding. M3 needs independent disjoint warm and cold records. M4 has partial transitions. M5 lacks whole-console timed step_sound, run_sound and reachable closure. The top-level page understates existing contracts.
- N64::step has 22 relevant bindings spanning 30 base LW/SW cases, six MI Repeat and six immediate cases. Inspect crates/n64/src/lib.rt and crates/n64/specs/Lib.antt. Untimed, halted RSP, kernel, interrupt, direct address, cache and aperture restrictions matter. Other COP0 and device effects are incomplete. Repeat writeback guarantees have a victim-base guard. Treat witnesses separately from proofs.
- The old review packet failed its lib.rt pin. In an isolated copy the only change since fd02e6c in the pinned pair was two IPL3 loader postconditions. A proposed remap passed nine tests. Inspect the actual diff again before applying anything. Never bypass drift detection. Preserve original failures.
- Recorded 445/445 sampled RDP differential cases do not establish VI output or exhaustive rendering. The release checker previously lacked RELEASE_BUNDLE and independently frozen PLAN_SHA256. No comparative winner has been established. No overall completion percentage without a justified denominator.

## First execution cycle

Begin ARCH-01 through ARCH-03 together where dependencies allow. Deliver a versioned requirement manifest, schema and negative tests, the independently defined two-instruction reference slice and an actual proof attempt with replayable results. Begin ARCH-06 and ARCH-09 by freezing the video inventory and preparing common inputs. Each cycle should produce tested artifacts or a minimized reproducible blocker. Continue beyond planning. Do not spend the final mutation holdout during development.

For the first falsification test, from the root set RUN_DIR to a new private scratch directory with enough space. Preserve exit codes, stdout and stderr separately. Run the following in an isolated working copy.

    python3 -B tools/reference_review/packet.py > "$RUN_DIR/review.json"
    python3 -B tools/reference_review/packet.py --check "$RUN_DIR/review.json"
    python3 -B -m unittest discover -s tools/reference_review
    (cd tools/reference_review && cargo-rattle build --release)
    tools/reference_review/target/release/reference_review > "$RUN_DIR/twins.txt"
    python3 -B tools/reference_review/packet.py --twins "$RUN_DIR/twins.txt"

Only check a successfully generated packet. Investigate drift before updating exact pins. The twin checker historically exits 1 on detected cycle erasure failure and 2 on malformed or unexpected data. Inspect semantics before interpreting any changed result. Synthetic NTSC 4 MiB, zero 4096-byte ROM, 4 Kbit EEPROM, no input, cycles 20 and 21. For both LW then MFC0 and SW then MFC0, LLAddr hazard disabled gives GPR10 values 34 and 34. Enabled gives 17 and 34. Reproduce controls before changing the relation. Preserve the old counterexample even after a better relation distinguishes those states. Reachability from reset and silicon agreement remain separate questions.

## Objective register

The ARCH IDs below follow the comparative research roadmap. P0 prevents completion. P1 advances the primary mission and remains mandatory for the corresponding comparative or release claim.

### ARCH-01 | P0 | Freeze the architecture inventory

Derive a versioned denominator from independent manuals, errata, platform documentation, authorized observations and reviewed hardware questions. Map current tests and code only after drafting requirements. Solicit independent review through an authorized process. Freeze granularity and rules before scoring. Define base console and optional profiles including revisions, TV regions, memory sizes, reset paths, cartridges and peripherals. Preserve excluded and disputed features visibly. Do not silently narrow the target to available tests.

Cover at least these domains and their interactions.

| Domain | Required distinctions |
|---|---|
| VR4300 | Encodings, integer widths, overflow, branches, delay slots, exceptions |
| COP0 | Register masks, hazards, timers, exception state and interrupts |
| COP1 | Integer soft-float, precision, rounding, exceptional values and traps |
| COP2 | Transfers, readback and implementation-specific behavior |
| MMU | Segments, privilege, TLB permissions, translation and faults |
| Caches | Aliases, stale lines, invalid metadata, replacement, writeback, CACHE instructions |
| RDRAM | Apertures, hidden bits, banks, refresh, arbitration and contention |
| RSP | Scalar and vector operations, accumulators, flags, DMA, status and synchronization |
| RDP | Rasterization, texture, TMEM, blending, coverage, depth and hidden memory |
| VI | Native pixels, filtering, gamma, divot, scaling, interlace, scanout and regions |
| AI | Sample stream, FIFO, DMA, clocking, status and interrupts |
| MI | Masking, aggregation, mode, Repeat and concurrent updates |
| PI | Cartridge transfers, bus latency, alignment and ordering |
| SI/PIF | Joybus, controllers, accessories and command execution |
| Reset | Cold and warm boot, boot variants, initial memory and configuration |
| Cartridges | SRAM, EEPROM, FlashRAM and cartridge-specific hardware protocols |
| Expansion | Expansion Pak, 64DD and declared peripheral profiles |
| Timing | Concurrent CPU, RSP, RDP, DMA, VI and AI events, permitted intervals and races |

Example stable IDs N64-CACHE-001 cached load hit, 002 dirty replacement, 003 fetch overlapping writeback, 004 DMA beneath a stale CPU cache line, 005 invalid line with stale dirty metadata. Use full IDs in records.

For each requirement capture ID, domain, scope and revision, source pinpoint and interpretation, entry conditions, allowed outputs and unchanged fields, timing bounds, related requirements, witness, negative control, proof lemma and assumptions, software and hardware receipts, comparator results, reviewer, status and disputes. Track specified, implemented, exercised, differential, silicon, formal refinement and composition evidence independently. Report per-domain numerators, denominators, unknowns and exclusions for each dimension. Test the checker against missing, duplicate, relabeled, stale, vacuous and inflated rows. Reject a freeze with unaccounted domains or unresolved scope decisions.

### ARCH-02 | P0 | Independent executable specification

Using ARCH-01 and human-reviewed sources, define Reference, Rel, Next, Supported, reset, inputs, events and trace observation in AnTT. Separate the model adapter. Compute expected memory from entry bytes and victim before refill. Specify caches, devices, hidden state, timing phases and future-visible state. Enumerate named undefined results, asynchronous inputs and arbitration freedoms with explicit bounds. Constrain correlated events across time. Prove nonempty legal outcomes and deterministic results wherever required. Reject model helper reuse, expected values derived from observed outputs, permissive catchalls and unsupported manual interpretations. Record reviewer identity, manual edition, sections and findings. Replay definitions and examples independently.

### ARCH-03 | P0 | First complete two-step theorem

Use ARCH-02 and the twin controls. Retain relative LLAddr hazard phase or prove a reachable invariant excluding the problematic states. Prove LW and SW followed by MFC0 preserve Rel across both steps, including observable timers and device effects. Check valid and invalid hazards, boundary cycles and an independent held-out case. Require informative witnesses and a negative control that fails if phase is erased. Reject unexplained divergence, unjustified reachability exclusions or a proof that only constrains GPR10.

### ARCH-04 | P0 | Complete CPU and memory refinement

Extend the reviewed slice to all 42 existing cases and every remaining reachable instruction and exception class. Include zero destinations, stale hits, overlapping fills, dirty and invalid victims, Repeat boundaries, TLB paths, delays, interrupts, COP1 and COP2. Preserve untouched bytes and every relevant field. Require a requirement-to-lemma map, witnesses, 44 separate cache controls, negative tests and fresh kernel verification. Stop credit for any missing field, vacuous hypothesis or uncovered reachable class.

### ARCH-05 | P0 | Complete device refinement

Use ARCH-01/02 to specify and prove MMIO, DMA, state transitions, controller input, saves, output and synchronization. Preserve CPU cache visibility versus DMA physical access, silicon-confirmed VNULL retention, complete IMEM views and independent texture storage. Resolve remaining SP command conflicts and side effects including MI bits, full status, HALT and skid behavior. Verify independent controls and cross-device order. Reject silent stubs, unmodeled visible state and game-specific fixes.

### ARCH-06 | P0 | Rendering and native scanout

Follow R1 and R2 in the ledger. Verify seeded transport before interpreting pixels. Preserve the four invalid lengths, one-bit fault and fb4 no-op controls, eight draws, 84 transfers and flipped rectangles, and 72 expanded inputs. Verify RDRAM, hidden RDRAM, TMEM, register and command identity, opcode plus cycle type, full final memory and untouched bytes. Keep historical upstream fixtures beside silicon-adjudicated overrides.

Start at tools/renderer_diff/vi_oracle.py, crates/vi_ai/src/coverage.rt, docs/validation/parallel-rdp-conformance.md and docs/validation/hidden-rdp-replay.md. Pin ParaLLEl-RDP 1cecd042b2619bc505c12bfdc713808386f2b54d and its Angrylion fork 31bdb1f0a79dd726017a38432540c6b5db0fa117 for historical reproduction. Inventory previously had 235 RDP and 24 VI suite names. Twenty ordinary VI suites allow prefixes of 1–33 fields and four per-scanline suites allow one field each. 664 is the maximum configured prefix total, not a measured pass count or exhaustive hardware coverage. Recheck ordinary 1 and 33 accepted, 34 rejected, per-scanline 1 accepted and 33 rejected, invented IDs rejected. Preserve all suites and score emulator upscaling and crop features separately from native behavior. Verify independent native output, dimensions, field ordering and timing. Require suitable lossless evidence for pixel-exact hardware claims. Reject assumptions that RDP framebuffer agreement establishes VI scanout or that related renderers are independent silicon oracles.

### ARCH-07 | P0 | Timing and silicon validation

Use T1 and M3 with independently frozen predictions, geometry, phase, training IDs, disjoint warm and cold holdouts, repeated observations and provenance. Include timer, COP2, active scanout versus empty controls, PI DMA, EEPROM latency, rendering and concurrent device races. Keep variable warm-reset interrupt visibility unpinned. Require all exact and bounded targets, meaningful rejection controls and retained residuals. Reject overbroad intervals, fitting on holdouts and per-fixture constants. Missing authorized evidence blocks the affected claims. Prepare offline manifests and proposed experiments without accessing hardware.

### ARCH-08 | P0 | Whole-system composition

After reviewed semantics and component lemmas, prove reset establishes Rel, every reachable state remains Supported, step_sound preserves Rel and emits a permitted timed event, and run_sound follows by induction for every finite horizon. Model progress and timing so missing outputs cannot pass by silence. Prove bookkeeping noninterference for every discarded field. The intended theorem is that for every supported boot, valid input stream and n, Observe(RattleN64.run(boot, inputs, n)) belongs to Reference.allowed_traces(boot, inputs, n). This is refinement. Separately assess whether all required hardware behaviors are represented. Reject unsupported reachable states, new axioms, unbounded timing freedom or unverified composition. Document trusted compiler, library contracts, kernels and allowed Prim.Axiom.ac and Prim.Axiom.lem. Require fresh dual-kernel replay.

### ARCH-09 | P1 | Reproducible comparative benchmark

Use ARCH-01 to preregister population, selection rule, date, commits, binaries, configurations, common stimuli, horizons, clocks, adapters, evidence thresholds and dispute policy. Include ares, MiSTer N64, gopher64 and CEN64 as whole-system candidates. Include ParaLLEl-RDP and Angrylion as subsystem comparisons. Use PeterLemon N64 and n64-systemtest as test sources. Document shared code ancestry, forks, plugins and external oracles. Run native hardware settings and identical applicable tests. Preserve raw traces, minimize mismatches and adjudicate disputed behavior against independent silicon. Missing harness access, missing evidence, unsupported behavior and demonstrated failure are separate outcomes.

For each frozen profile and evidence dimension compare sets of requirement IDs at an identical threshold. Require every competitor's verified set to be contained in RattleN64's and at least one additional verified requirement beyond each competitor for strict dominance. Require comparable evidence for claimed advantages. Unknown rows that could overturn containment or strictness block a winner. Publishable results must show per-domain differences, ties, counterexamples and sensitivity to missing coverage. Never give formal proof credit as a substitute for behavioral tests or award losses for unavailable implementations. If dominance fails, report only supported narrower claims. Preserve all original benchmark outcomes after improvements. No actual publication is authorized.

### ARCH-10 | P1 | Independent certification and release decision

Join all ten inherited gates R1, R2, C1, T1, P1, P2, G1, G2, D1 and G3 on the same frozen candidate. Follow all ledger commands, budgets, diagnostics and controls. Record UTC, revision, source and diff digests, tools and binary SHA-256, exact commands, modes, inputs, oracle identities, budgets, raw logs and adjudications. Preserve failures and old receipts. A private bundle and independent plan hash are required for final completion. Reject skipped mandatory checks, stale receipts or unresolved disputes.

- C1 requires the complete 317-title manifest. Use PowerOn::ipl3_8mb_for_rom(&rom), record TV type, EEPROM, inputs and horizon. Report active SP+VI, clean execution, changing frames and actual controller polls separately. Keep commercial inputs private.
- P1 requires reviewed candidate hardening before independent freeze and seed custody. Follow docs/completion.md and tools/completion/holdout_records.py. Exclude all spent seeds. Freeze source, binary, generator, protocol, exclusions, budgets and scoring before one unseen 108-draw panel. Bind and independently pin the execution plan before jobs. Both controls pass. Require raw and reviewed kills/(kills + survivors) at least 85%, at least 6/9 per crate and 7/9 for n64, rsp and vr4300, no timeouts. Report equivalents, invalids and timeouts independently. Preserve every draw and failure. No rerolls or unauthorized seed draws.
- G1 requires clean proof verification, strict hygiene, all 25 standard mutation kills, both kernels and all five trees. Rebuild overlap, overlap-lane, wait and wait-lane receipts on final source with 13 directed kills and two positive controls each. Preserve reversible witness transitions.
- G2 requires all software regressions, smoke, image, boundary, platform and diagnostic controls in the ledger. Keep separate default and pipeline scores. D1 requires disposable downstream sync through approved tools, exact pins, verified input consumption, two cold runs and restored continuations with matching cursors, frames, cycles and state. G3 requires independent reproduction and no unresolved mandatory observations.

## Verification and reporting

Run targeted checks after each meaningful change. For final certification follow the full ledger including these commands from the root with sufficient isolated storage. Set MARACA_RATTLE_DIR from the actual installed toolchain if required. Preserve each exit status. Use a new replay output path on every attempt.

    make doctor
    make source-check
    make check
    make proof-preflight
    make prove
    make recheck
    make audit
    python3 -B tools/verify_cleanroom/replay_core.py --out "$RUN_DIR/cert-replay"
    make smoke
    make runner-tests
    make regression-images
    make regression
    python3 -B tools/boundaries/check.py
    make evidence-check
    make completion-tests
    make completion-check

Build required runners with cargo-rattle before use. Run renderer-specific, overlay, witness, reference-review and downstream checks separately. Validate checker negative controls. Report passed, failed, blocked, skipped and unrun checks separately. Distinguish PROVEN, VERIFIED, SUPPORTED, UNVERIFIED, DISPROVEN, BLOCKED and UNKNOWN per claim. Deliver the manifest, reviewed spec, proofs, runnable adapters, evidence matrix, comparison, minimized counterexamples, reproduction instructions and independent decision. If blocked, state precisely what remains, what input or authorization is needed and the next executable action. Never report release success solely from CI or a passed checker.

## Research anchors

Use reviewed original documentation and errata, not a competitor as a specification. Verify revisions, licensing and provenance before reuse. These are starting points, not claims that comparisons have run.

- Cambridge CHERI formal architecture methods https://www.cl.cam.ac.uk/research/security/ctsrd/cheri/cheri-formal-b.html
- Sail methodology https://github.com/rems-project/sail
- Nintendo Programming Manual chapter 30 https://jrra.zone/n64/doc/pro-man/pro30/30-01.htm
- ares VI https://github.com/ares-emulator/ares/blob/6925524f48444ff7bb637d6c4ce92a09e349de05/ares/n64/vi/vi.cpp
- MiSTer https://github.com/MiSTer-devel/N64_MiSTer
- ParaLLEl-RDP https://github.com/Themaister/parallel-rdp/blob/1cecd042b2619bc505c12bfdc713808386f2b54d/vi_conformance.cpp
- Angrylion https://github.com/ata4/angrylion-rdp-plus and https://github.com/Themaister/angrylion-rdp-plus/tree/31bdb1f0a79dd726017a38432540c6b5db0fa117
- gopher64 https://github.com/gopher64/gopher64
- CEN64 https://github.com/n64dev/cen64
- Test sources https://github.com/PeterLemon/N64 and https://github.com/lemmy-64/n64-systemtest
