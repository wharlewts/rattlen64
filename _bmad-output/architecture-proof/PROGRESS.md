# Architecture proof progress and handoff

2027-01-01 · baseline 5f835a7db56b6d35076c32ccbe0bf5aca5af11f5 · research candidate · release open

Read [the goal](goals.md), [how to reproduce](../../tools/architecture/README.md) and the [release ledger](../initiative-rattlen64-full-completion/release-ledger.md). Run `make architecture-check` first. This target uses software only. Preserve the earlier review directory, SP branch and unmodified verified console sources. None of these results qualify an independent reviewer or an unseen draw.

## Decisions and evidence

| Objective | Status | Result and next acceptance check |
|---|---|---|
| ARCH-01 | Partial | [Draft](../../tools/architecture/draft.json) has 50 requirements in 18 domains and 14 NEC source leads. The [schema](../../tools/architecture/draft.schema.json), content pin and mutation tests reject drift. Obtain independent source mappings for the remaining domains, split compound rows, review profiles and freeze before scoring. |
| ARCH-02 | Partial | [AnTT](../../tools/architecture/phase/Lib.antt) defines the local projected state, relation and untimed transitions. Require independent human review, complete reset and input rules, and an event relation. |
| ARCH-03 | Partial | Both kernels accepted [the projection and 12 concrete equalities](evidence/phase.txt). The guard is equivalent to bounded age one. Phase is preserved by induction under a fixed issue stamp and one tick per step. [Age erasure fails](evidence/erasure.txt). Connect the local read proof to complete N64::step transitions, including timer interrupts and other device effects. |
| ARCH-04 | Partial | Remapped review packet after confirming only two IPL3 postconditions changed in the pinned files since fd02e6c. Packet identity and nine tests passed. Require all existing cases plus remaining ISA and exception classes to preserve the complete relation. |
| ARCH-05 | Open | Regression includes VNULL retention. The guest also checks cached visibility after uncached SW. No general device theorem. Keep the separate SP branch isolated pending review and overlay regeneration. |
| ARCH-06 | Partial | [Panel](evidence/panel.jsonl) and [point results](evidence/point.jsonl) cover upstream software and a two-suite Rattle host diagnostic. Complete native console output, hidden state, seeded transport and R1/R2 requirements remain open. |
| ARCH-07 | Blocked for silicon | No hardware access. Freeze independently reviewed predictions for cold and warm cached LL/LLD, intervening instructions and timing, including interrupt controls. Keep behavior disputed until adjudication. Preserve the T1 ledger bounds and separate empty, hot and active scanout cases. |
| ARCH-08 | Partial lemma | phase_trace covers only fixed-stamp unit ticks. Prove replacement, stall, reset and event transitions, then reachable Supported closure and the full timed trace theorem. |
| ARCH-09 | Inconclusive | Frozen video input identities and strict-set comparison tests are available. No complete matched population. Unknown results cannot count as competitor failures. Obtain independent pinned whole-console adapters and human-approved scoring. |
| ARCH-10 | Open | [Offline release check](evidence/completion) exited 1 for missing private evidence bundle and independent plan hash. All inherited gates remain mandatory on one candidate. |

## First falsification and candidate

The original [synthetic twins](evidence/twins.txt) produced 17 versus 34 when valid and 34 versus 34 in the controls. The checker returned 1 as expected. The original packet failed closed with exit 2 before remapping. It passed byte comparison after remapping. The first SW pilot used a source with zero low byte and the LW pilot initially read zero into a zero register. Both were weak observations. Preserve [the initial pilot](evidence/guest-initial.txt) and [the later uncached trace](evidence/uncached.txt) as diagnostics only. The manual leaves uncached LL/LLD and reset LLAddr undefined. Neither establishes a hardware rule.

The [corrected guest](evidence/guest.txt) uses two cached linked loads. K0 is 3 and both data lines fill. The first load establishes 513, the second establishes 512. MFC0 immediately sees 513 and a separated read sees 512. The separating load changes r20 from one to zero. The store changes backing memory to one while cached data stays zero. The model produced these observations in ordinary post-IPL3 execution and the injected wrap control. This does not establish reachability of the arbitrary synthetic twin pair from boot. The same observations reproduced in a second isolated build. The two guest binaries differ by digest.

[Three proposed postconditions](lladdr.patch) constrain the actual COP0 read helper for register 17. Apply only in an isolated baseline snapshot, then run `(cd crates/n64 && cargo-rattle prove -j 6)`. Candidate console SHA-256 e25f97757cfe91bf4f26ce29fb65369a52f9945025712c8a1b2535cc140f614d passed. Inserting a false conjunct in its stale branch in a separate test failed [clause five](evidence/contract-failure.txt) with exit 101. The equivalent executable edit on baseline produced [512 in place of 513](evidence/mut-cached.txt) and was rejected. These are directed development controls. The candidate has no fresh G1 certification or dual-kernel console replay. The main console is unchanged at 087b685adb17c5cc12fbbc5ed39a659b7a401dff0fa8793e7aa54306870bdf0e. Keep the patch separate until the reversible witness and timing evidence can move with it.

## Software checks

Passed on isolated snapshots of the baseline console and applicable tool changes. make smoke ran 13 suites. make runner-tests passed. make regression ran 613 image tests, 55 packs and 5,088 matching records per mode plus the VNULL checks. make evidence-check passed, including 86 witness tests. The 51 renderer tests passed. See [binary identities](evidence/binaries.sha256). These runs predate any integration of the isolated contract patch. No fresh full-console audit, full proof rebuild with both kernels, final mutation holdout, commercial sweep or downstream certification was performed in this cycle.

## Next proof experiment

In a disposable copy apply lladdr.patch, preserve the unmodified control and rerun the proof. Add source-level obligations to propagate valid, issue stamp and stale value through ordinary LW/SW and MFC0. Show the unit-tick premise or explicitly account for nonunit ticks. Check the first nonzero high-bit destination separately. Require a negative control that changes the issue stamp, an independently reserved guest, complete field frames, and review of whether a one-tick architectural hazard is warranted. Keep all other release work open pending its own evidence.

## Video results

The independent [raw recount](evidence/panel-summary.json) checks all 24 receipt hashes and original input identities. Of 660 dual-renderer fields, 94 were empty, 25 were nonempty black, and 541 contained nonblack pixels. RGB agreed. All 25 exact nonempty raw matches were black. **Zero of 541 nonblack fields matched raw RGBA.** Preserve 79,040,180 differing alpha bytes. Four additional nonblack per-scanline fields used analytic references and differed in alpha. Three of these are crop or upscale extensions. The separately written Rattle host prototype matched RGB on the two point suites across 66 fields, including a replay from the preserved archive. No full console scanout claim follows. Do not substitute RGB for the raw agreement requirement. Resolve the upstream alpha conventions independently before attempting any raw comparison changes.

The upstream listing matched 235 RDP suite names. No fresh 445-case RDP campaign was run. The first CMake path collided with a log file and the first upstream build lacked a C++ fixed-width integer declaration. The working release build forced standard headers, preserving upstream sources. Mesa 26.2.4 and libdisplay-info3 were extracted privately with an origin-relative library search path. The VI captures used llvmpipe. The isolated reference module required ordinary antt print output for antt-core because standalone output redeclared built-in naturals. No kernel acceptance settings were relaxed.
