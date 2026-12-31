---
title: "Locate the Namco wait after PI"
ticket: 2
status: built
interactive: false
review: "none"
baseline_revision: "0091d7af6ed1d68b3e07af519871b87e374ed70a"
---

# The game thread wakes after the Wave 8 cutoff

**The first wait is a timer message.** At 20M steps the game thread
is asleep and has issued no SI request. It wakes at 23.44M. Both
full runs reach controller reads, change framebuffer samples and fail
the frozen SP criterion. C1 stays open. These observations establish
no permanent hang, hardware defect or recovery.

## Verification & AC Proof

Commands refer to the [offline replay](../../../../../tools/wait_trace/README.md).
File references below are relative to `tools/wait_trace`. All three
runs use the default software model, ROM-specific synthetic 8 MiB
IPL3, CIC-6102, NTSC, 4 kbit EEPROM and controller 1.

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
|---|---|---|---|
| E02-REQ-04 | timeline.py:129,162 | replay.py --run | The manager services IP7 and posts the timer message at 23,438,443. |
| E02-REQ-05 | replay.py:114, timeline.py:72 | test_wait_trace.py:24,29 and real checkpoint | Both show zero polls and no playback credit through 20M. |
| E02-REQ-06 | trace.rt:1, timeline.py:196 | replay.py --run | First backward edge to 0x80000130, idle PC 0x80004C00, timer queue 0x800A7020. Both outcomes below. |
| OKR-2 | replay.py:42 | replay.py --run | Passing control, both Namco runs inactive. Full 317 replay NOT VERIFIED. |
| INV-1 | stage.py:10 | Isolated build and replay | Local software only. No external execution or hardware probes. |
| INV-2 | stage.py:10 | Isolated index diff and source regeneration | No release crate or contract edits. No proof credit for scratch instrumentation. |
| INV-3 | replay.py:23,42 | C1 identities, threshold tests | All three expected cases present. Independent active, clean and strict scores. |
| INV-4 | replay.py:81,105 | Regenerate staged tree, change digest | Correct tree matched. Changed source digest rejected. |
| INV-5 | replay.py:139 | Remove control and duplicate a field separately | Both CLI challenges failed closed. Original recheck passed. |

## Scheduler and producer

The [reduced witness](../../../../../tools/wait_trace/README.md#reduced-witness)
gives the exact CPU steps and register states. The first PI DMA finishes
at step 5,192, masked at MI. The first repeated PC follows at 5,269 and
walks successive words. It reaches game entry. At 13,531,830 the game
thread 0x800A2FA0 sees the queue empty. Its 9,905,916-tick timer has
already been programmed. The priority-zero idle thread polls an optional
callback while VI interrupts preempt it. At VI 25 the guest acknowledges
MI bit 3 and the manager takes its retrace message.

At step 23,437,683 Cause.IP7 rises with MI pending zero and mask 0x3F.
The CPU vectors one step later with Status 0xFF03. A Compare write
clears it. Manager 0x801110E8 receives the timer notification, reads
the timer's queue pointer and posts to the game queue at PC 0x80089F90.
The resumed game thread consumes it at 23,439,169. First SI and PIF
change occur at 23,439,416. The first counted poll at 23,439,844 is
status. The first P1 button reply arrives at 23,457,684. The second PI
transfer completes at 24,252,152.

The 20M window matches across both Namco runs after excluding injected
pad tags. Each has one PI, zero SI, 45 VIs and zero SP, DP and polls.
The pulse schedule repeats the Wave 8 zero-based 500,000 steps high
every 2,000,000 starting at 4,000,000. It continues through the C1
horizon. The first START reply occurs at 24,259,150. Of 1,560 armed
polls while START was high, 1,167 returned START in button packets.
The control supplies 14,593 samples and 1,291 polls use supplied
indices. Only 969 of those are successful channel-0 button replies.

| Run at 1,000,000,000 cycles | PI / SI | Polls / P1 reads | VI / SP | DP sync / commands | Legacy exception 0 | Distinct sampled CRCs | Active / clean / strict |
|---|---:|---:|---:|---:|---:|---:|---|
| Namco neutral | 209 / 7,125 | 4,747 / 3,554 | 3,181 / 0 | 0 / 0 | 32,076 | 2 | no / no / no |
| Namco START | 209 / 9,320 | 6,210 / 4,651 | 3,181 / 0 | 0 / 0 | 36,456 | 2 | no / no / no |
| Super Mario 64 | 5,474 / 1,614 | 1,291 / 969 | 3,182 / 6,005 | 969 / 1,110,845 | 68,873 | 4 | yes / yes / yes |

No run triggers the legacy stall flag. EXL transitions can include stale
causes. Both Namco runs sample D7978EEB at VI 60. At VI 120 neutral
samples 12C0AD3C and START samples 9981B8B7. Both end in the halfword
copy loop at PC 0x800953C0. The control reaches active SP and VI and
ends at 0x8037A318. The neutral and control rows use the archived inputs.
START is a diagnostic contrast and adds no library case.

## Independent review follow-up

Two boundary tests initially failed. The first exposed a stale VI index
when the VI advanced under unchanged MI state. The second accepted a
corrupted short checkpoint when the final TAIL PC changed with it.
Tag 27 now records the actual pre-step VI and applied pad at every poll.
The checker joins each record by step and PC, validates all sampled
indices and button replies, and checks the checkpoint PC against tag 22.
Both tests pass. The accepted 2.1 helpers remain unchanged.

## Reproduction and provenance

Use the [exact commands and record format](../../../../../tools/wait_trace/README.md#offline-replay).
The build used cargo-rattle 0.1.0-preview.3+5e4eded2ac55, Python 3.12.3
and NumPy 2.2.6. The offline skill render lacked a cached Jinja2 package.
The orchestrator supplied the matching rendered workflow.
The source freeze was 2026-12-31 13:04:43.012788479 UTC. The isolated
candidate tree `07f0fa1b5a3b85e66baabc92aa153f5106b92f74` includes the
unchanged 2.1 prerequisite and excludes this result. The candidate
digest uses each sorted Git path, NUL, then the binary SHA-256 of its
content. The story diff uses `git diff --cached --binary --full-index -- tools/wait_trace`.
The original index listing stayed unchanged. The receipt is a local
software subset. No commercial data or raw trace is included.

| Artifact | SHA-256 |
|---|---|
| Original index listing | `eb781563f0ac53a21c2809c6d0e90ab3223f94706e46fc854c9d75aadd183c06` |
| Full candidate | `e98f8d7b90e098568471adfeb4b21848b9e3a6c4511a6be12c7b45c3e6a9070f` |
| Prerequisite diff | `c488d0101f0651c521f464b7318ac37eb4bdf99ace5ab24360d73bc21c5458a9` |
| Story diff | `dacbc9ef460164b34d191365501c0b84be00a98fc29723f36af867505099443b` |
| Crates | `1c08085853e1add7e1e6c35656b979d41cf30932fa3458acdc1b1c6ea5c6e989` |
| Generated | `0a26787ce6c25b9c9922bde4e85fa5dd45694d7ab6604d8457cc4279323dadbc` |
| Runner | `ff0233c500a80aebca728b885a2206bd02407f3eec3a6eb57256748bc98a2e71` |
| Manifest | `9559f8270830163f9c3d959243a912a0384d58cab621ef4b2f63e1d1f7669fe2` |
| Classifier | `421740032f5ac2a12a2e56125f536a4b9c1b4536c07c4aa6c04d163429f4cb6f` |
| Namco rom | `f62aa0a6de87c0d1a3a862bccea0c1be377112accf421e525c0b3752ae85eca9` |
| Namco pad | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| Super Mario 64 rom | `17ce077343c6133f8c9f2d6d6d9a4ab62c8cd2aa57c40aea1f490b4c8bb21d91` |
| Super Mario 64 pad | `bf0239129145d4173874b7c1d2b8a38d7a8b66a0a98cc84c81b6b16736846c06` |
| neutral raw | `489a699848b27bfb72acb8f9d9c96db9c2728e8c68f2078633f1e6fa6101675c` |
| neutral log | `90b8bf8e7e871c87787c73121b8a2506d1ed8de7e0f8f0e59a55fb3713369c5d` |
| neutral pre-step VI indices | `2f8878cb8479518b10b869c4c5b16898789aba8f2800d9a69bf9059ed660da1b` |
| start raw | `191bd9450329cbb0e71cf7c1ea8c6bd361873b72833c288423ce65de14b238c6` |
| start log | `8988455f1869235392ce5269f967897246414d83489c9e68eb1d4551e4459773` |
| start pre-step VI indices | `b21bc3f2b224873131030adf202cd7974d0a5621e43f3ce757f0a3fcc0baadf4` |
| control raw | `196d75db625b9bcc9bb4ea03392787cb852171c71c9380b64f4545bdf275086a` |
| control log | `a031ac8efca0a596aead967ee4b5579d02ae057ad7d93fdb54234f7395db2811` |
| control pre-step VI indices | `c0d1f93d5f49951776ab7f48345781d872b1c11a6a30e81bd3428c19d5029db3` |
| 20M Namco event prefix without pad settings | `920be576395be9dca641165b723b5749c4da6e55000a81d1f512674c3da13dca` |
| Summary for both repetitions | `9e9babf00257067ee5cbe189ebeaf09ff7fcad3e691e1c2dd66a3b55012f898b` |
| namco2 log | `4ee2f57824fff2f8f6863326c161677dc02a27004fdf40900238160f202593ae` |
| run2 log | `40700aadac43c51b54b1fe11f9586d769f570f5d98e1f1ee651c148cfd5e017c` |
| repeat2 log | `40700aadac43c51b54b1fe11f9586d769f570f5d98e1f1ee651c148cfd5e017c` |
| verified2 log | `adcb3dda36602c47ee2ac50c65d930a990e639c8e19b414a3a7c69b77ad94369` |
| red2 log | `935bc9da510852bffba5e471e943c6e5d8108acbcb79f5a17c43b258c73d3240` |
| green2 log | `57df61794dde92622e7b1e3a6dd91ab9b3e16dc93c7aa54661d9b866f661c763` |
| boot-tests2 log | `5a1bb7b8afc952ef2494a2ce1aa587b8c7d71e1feeba2142f6608c6244958fc1` |
| source-check2 log | `a8847e0c42506979ad49879ea89ca3ee3cc11c5e87f834709b7e5bd41e7a9ea2` |
| missing-case2 log | `3a6581eb62ea2c600868e7bb41cf84c4b8c05f819cd2f4f914cfd72594e825de` |
| bad-source2 log | `3dd87fb4c44155379699ad411dbbee40ccd3d299f2a4264d39c9b72dd0256f09` |
| duplicate-key2 log | `7b2edeb8e3951713b0bc711382dfe28db67e787f9ea6536ab00377721b542f05` |
| bad-pc2 log | `e272b54e7ce27990078cc070778ea76b97d3f91c50b45b339669dddb4c1a9dd9` |
| confirm2 log | `40700aadac43c51b54b1fe11f9586d769f570f5d98e1f1ee651c148cfd5e017c` |

**Checks.** The three one-billion-cycle runs each repeated with identical
raw trace, stdout and summary hashes. A separate local digest calculation
confirmed the two input sets, classifier, manifest, prepared source,
release crates, scripts, executable, outputs and summary.
Removing only tag 27 reproduced every earlier raw trace hash. The
stdout hashes also match the first diagnostic build.
The CLI rejected disposable copies with the control deleted, the crates
digest set to 64 zeros or the mode key duplicated. It also rejected
a changed PC in both TAIL and STATE against the original raw tag 22. The intact receipt
passed. Eleven wait tests passed. The unchanged precursor runner passed
10 tests with `BOOT_TRACE="$PRECURSOR" python3 -B -m unittest discover -s tools/boot_trace -v`.
The isolated-index `make source-check` passed 2,132 entries with zero
rejected and 5/5 tests. The archive runner reproduced the initial 20M
symptom before instrumentation. No outstanding scoped check failed.

**Unverified.** Full regression, certification, proof and 317-case
suites were not run for this host-only diagnostic. No native test or
fresh mutation was attempted. The trace captures word accesses and
nonsequential control flow in bounded windows. It cannot prove the
absence of every other write or determine whether silicon should run
an SP task here.

**Next dependency.** For 2.3 reuse the translated LW/SW and IRQ boundaries
in the disposable observer. Follow each BattleTanx list head back from
the first fault and check the scheduling event that could populate it.
For Namco, compare the CPU copy loop and SP submissions with independent
authorized evidence before proposing any change to scoring or the core.
