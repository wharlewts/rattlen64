# Remaining release work · blind study · 2026-12-31

**Start with seeded renderer replay.** The first milestone is a no-draw replay that preserves every byte of initial memory. Run a separate trace of DK64's first RSP instruction fetch. Neither result alone closes a release gate.

## Independent review

Codex coordinated and checked the evidence at `ff4a16e`. Fresh Claude, AGY and Grok sessions received the same factual brief outside the repository, without prior plans or other answers. The brief requested no tools or edits. AGY warned that disabling slash expansion made plan mode ineffective in round one. Its response was brief-only. Claude hit its five-hour quota and provided no review. Models are self-reported.

| Reviewer | Blind round | Informed rebuttal |
|---|---|---|
| AGY / Gemini | Prioritize texture memory, then SP memory visibility. Check address mirroring, DMA and boot state. Group mutation survivors by subsystem. | Seed first and trace DK64 independently. Rectangle and load work cannot close copy. |
| Grok 4.7 | Same first two. Check for sampling artifacts and separate unseen panels. Investigate Namco before BattleTanx. | Require initial memory equality before interpreting draws. Shared input does not establish a common rendering defect. |

Grok initially counted nine failures and described the timing gap in cycles. The receipts show eight failures and about 394 **loop iterations**. Gemini's first response conflated the SP-start and game-entry snapshots. The two views differed at entry. Neither reviewer inspected source. Confidence is high in the fixture breakdown and limited for the proposed causes.

The older Lock In assessment prioritized DK64 for a possible commercial win. Wave 7's certification and sync priorities predated the current pin. After both blind answers arrived, both reviewers received anonymized arguments for DK64 first, seeded replay first, or loads and rectangles first, plus the command counts below. Neither established that DK64 would unlock other titles. Keep lockstep first if the immediate goal becomes one more active title. For the full matrix, seeded replay gives eight interpretable comparisons without assuming a fix.

## Independent checks and decision rules

1. **Rendering.** Decoded the [eight captures](wave9-rdp-copy-textured.md) at command boundaries. Copy has three 0x0f triangles and one 0x24 rectangle. One-cycle has two of each. No 0x25 flip, LoadTile, LoadBlock or LoadTLUT occurs. All share TMEM digest prefix `0c6ec6b5`. The exporter writes TMEM raw and swaps RDRAM lanes. Check byte order with an asymmetric second seed. For fb4, initial versus final RDRAM differs in 14,538 bytes. The 4,163,380 differences against zero mix initialization with drawing. These counts measure changed bytes, not total writes.
2. Add exact-size optional seeds and separate 4096-byte storage from DPC_TMEM. Reject truncated input. Verify sync-only identity and a deliberate one-bit fault. In `crates/n64/src/rdp_ops.rt` the dispatcher lacks textured rectangle writes and the triangle path restricts non-fill draws. Trace coverage, sampled texels and writes for `tex-rect-0`, then copy triangles, then one-cycle and combiner cases. Require 4/4 copy, 4/4 one-cycle and 20/20 existing hashes. Add independent load, flip and combiner fixtures before claiming breadth.
3. **Commercial.** [Wave 8](wave8-discriminators.md) sampled only 32 IMEM bytes. Trace full bus and RSP views at writes, DMA, unhalt and first fetch in DK64 and Banjo-Tooie. If instructions agree, move to retirement and cookie DMA. If they differ, bisect synchronization in `mem.rt` and `rsp_ops.rt`. Watch the first write to each BattleTanx list head. For Namco, identify the first repeated PC and awaited event after PI. Score active SP+VI and clean runs separately against 313 and 286 of 317.
4. **Proof.** Classify the 23 survivors on the now-seen panel. Freeze contracts and the scoring rule before drawing a fresh panel. Require ≥85% and report numerator and denominator. Preserve dual-kernel coverage, zero hygiene violations, 25/25 standard mutations and 5,088 paired checks.
5. **Timing.** Compare active and empty scanout against existing [geometry controls](wave8-vi-cadence.md). Reject candidates that lose no-VI 114/114, pipeline PI 24,512/24,512 or paired controls. Keep the failed bank model offline. Physical adjudication remains open.

## Verification of this change

| Claim | Evidence | Scope |
|---|---|---|
| Verified faster failure diagnostics | Same runner, eight captures, one warmup and five measured runs each. Median 2.523 s (2.450–2.588) to 0.204 s (0.195–0.234), 12.35×. Complete report equality on every run. | Includes subprocess, I/O, hashing and gzip. No emulator speed claim. |
| Verified byte comparisons | Three differential tests cover equal, sparse, random, last-byte and unequal-length inputs. 20/20 fill hashes pass on the pinned Wave 9 runner. | 64 KiB blocks. Dense 4 MiB comparison peaked at 406,607 additional traced Python bytes with inputs allocated beforehand. Capture throughput unmeasured. |
| Verified source policy | Renamed the text EEPROM make fragment to avoid a forbidden save suffix. Forced make dry run resolves both outputs. Source audit and five tests pass. | Index audit. No hardware run or new proof certification. |

Local reproduction from the repository root requires the Wave 9 assets and saved pre-change comparator. The study folder also holds the original handoff, both briefs and reviewer transcripts.

```sh
python3 -B -m unittest discover -s tools/renderer_diff
python3 -B tools/renderer_diff/upstream_fill.py replay /var/tmp/rn64-rdp-repair/rdp_reference_replay
python3 -B ../.work/study10/check.py
TMPDIR="$PWD/../.work" python3 -B ../.work/study10/bench.py
make source-check
```
