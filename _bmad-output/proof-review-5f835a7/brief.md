# RattleN64 architecture proof execution brief

Assess main 5f835a7db56b6d35076c32ccbe0bf5aca5af11f5. Keep hardware offline, preserve historical receipts and leave the separate 775ffa5 SP candidate isolated. Use docs/spec/reference-review.md for current coverage, docs/spec/toplevel.md for the intended theorem and the release ledger for acceptance.

## Evidence and limits

* M1 covers written contracts. The recorded console audit lists 901 functions and 25 standard kills. The offline completion checker confirms current annotations and archived overlay results. These counts give no denominator for architecture coverage.
* M2 is incomplete. The packet pin failed on main. From fd02e6c the only diff in the two pinned files adds two load_ipl3_image postconditions before step. Lib.antt and step are unchanged. The enclosed patch updates the exact pin in an isolated copy. Nine packet tests and byte comparison passed. The packet maps 30 base, six Repeat and six immediate cases across 22 bindings. It makes no runtime or manual-review claim.
* Unconditional cycle erasure is disproven on synthetic states. In the enclosed observations the two hazard-valid pairs diverge on GPR10 after MFC0. The two invalid controls agree. Reachability and silicon behavior remain unknown.
* M3 is blocked pending independent disjoint warm and cold records. M4 is partial. Other COP0 state and device effects lack complete guarantees. Repeat writeback has an aperture guard. M5 is unverified. No step_sound or run_sound theorem was found in crates.

## Ordered objectives

1. ARCH-01 (P0, M2). Review the packet patch, rerun packet.py and its tests, then record human manual review against exact source and packet hashes. Define independent Reference, Rel, Next and Supported in AnTT. Start with relative LLAddr hazard phase. Include reset, inputs, undefined cases and timing freedoms. Require a two-step LW/SW then MFC0 lemma covering the controls. Stop if related states still diverge or the oracle uses model helpers or final memory. Any exclusion needs a reachability proof.
2. ARCH-02 (P0, M3). Given frozen predictions and authorized offline observations, compare disjoint cold and warm records including timer, COP2 and rendering. Keep missing or disputed observations open. Do not fit bounds on holdouts.
3. ARCH-03 (P0, M4). Given reviewed rules, prove full field preservation or transition for the first slice including timer and device updates. Extend to all 42 cases, remaining ISA, exceptions, DMA and concurrent devices. Require witnesses, negative controls and fresh dual-kernel replay. Stop on an unstated observable, vacuous case or failed control.
4. ARCH-04 (P0, M5). After ARCH-01 through 03, prove reset establishes Rel, reachable Supported closure, timed step_sound and run_sound by induction. Require both kernels on one frozen candidate. Reject additional axioms or unsupported reachable states.
5. STRENGTH-01 (P1, separate release gate). Finish SP effects and refresh all four G1 receipts on final sources. Follow docs/completion.md to freeze independently before one unseen 108-draw panel. Require both controls, raw and reviewed scores at least 85%, floors 6/9 everywhere and 7/9 for n64, rsp and vr4300. Report equivalents, invalids and timeouts separately. Stop on timeout or failed threshold without replacement.

## Reproduction

Run make doctor, make source-check, make evidence-check, make check, make prove and make completion-check on main. Run python3 -B tools/verify_cleanroom/replay_core.py --out NEW_DIRECTORY. The completion checker needs RELEASE_BUNDLE and PLAN_SHA256. No fresh mutation campaign, full regression or physical probes were requested for this assessment.

Build with (cd tools/reference_review && cargo-rattle build --release). Run tools/reference_review/target/release/reference_review > twins.txt then python3 -B tools/reference_review/packet.py --twins twins.txt. Expected detection exits 1. Inputs are the probe's zero 4096-byte ROM, NTSC 4 MiB, 4 Kbit EEPROM, no input, two steps per state.

In a disposable checkout apply git apply remap.patch then run python3 -B tools/reference_review/packet.py --check remap.json and python3 -B -m unittest discover -s tools/reference_review. Keep the original packet failure distinct from the patched result.

## Fresh results

make doctor, source-check, evidence-check, check and prove passed. Fresh isolated replay passed 9,261 modules per kernel including logic and libraries. See replay/replay.json for the source digest, module breakdown and allowed axioms. Both kernels share the compiler output and reference assumptions. make completion-check exited 2 after the underlying checker exited 1 for missing private inputs. See direct for the gate summary. The review patch remains unapplied.
