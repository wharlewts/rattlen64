# Untimed step and warm timing results · December 29, 2026 UTC

The [eight-hour plan](../eight-hour-plan.md) began from public
`62de27ff8e50bee08d9f5ccdebdb077136ed5c1f`. The proof release is
`d65351d`. Independent workers overlapped the planned phases. The
schedule was a budget. It does not measure elapsed CPU time.

## Evidence

| Check | Result | Limit |
|---|---|---|
| [Untimed step](../spec/toplevel.md) | 30/30 planned LW and SW cases, up from 18/30 | One instruction, no interrupts or exceptions, kernel, RSP halted, MI Repeat off |
| [Two-kernel replay](console-audit.json) | 8,912 modules per kernel including 2,705 console modules, all 791 function bodies preserved | Only the stated contracts, with choice and excluded middle |
| [Coverage](console-functions.csv) | 426/791 functions (53.9%), 1,531 postconditions. Only N64::step changed from 16 to 18. No contracts lost | 365 functions without postconditions, [114 strict names](dependency-coverage.json) uncovered, 28/28 used names covered |
| [Fixed mutations](../../tools/proof_mutation/release.md) | 53/107 (49.5%) versus 52/107. N64 8/10 versus 7/10. Only E1 changed verdict | 54 survivors, one equivalent and two invalid. N3 and N5 are UNPINNED |
| [Paired regression](../cache-pairs.md#thirty-case-replay) | 834/834 matching case outcomes and 726 matching framebuffer hashes | Historical failures and budget stops remain |
| [Clean fills](../critical-page.md) | 98/108 held conflicts in band for either predictor | Ten misses and two failed padding controls. No page size inferred |
| [Matched padding](../critical-interleave.md) | All 36 contrasts in band | Loop and access pattern changed |
| [Video](../critical-vi.md) | Bit 13 slower with active output on both visits | Bit 20 unresolved. Model predicts no effect |
| [DP source](../../tools/dp_paths/README.md) | 16/16 synthetic command-path checks | No concurrent CPU reads or hardware comparison |

The exact image hashes, bounds, initial conditions, input domains and
open questions are recorded in each linked experiment. Physical runs
used warm I_boot on one NTSC 8 MiB console with no controller input.
Every accepted trial supplied 92 ordered records within three seconds
with a unique echoed host nonce, matching dumps and a rejected stale
replay. The 156 accepted captures contain 14,352 records. Four invalid
attempts lost the capture feed and were excluded. The three separate
warm qualification controls included the expected deliberate mismatch.
No ROMs, private dumps or controller movies are in the results.

## Work accounting

Three agents used isolated copies. One owner controlled the console,
integrated the changes and pushed to public main. DGX2 CPU jobs ran
inside the dedicated builder pod with separate working directories
and bounded thread pools. Individual mutation batches peaked at four
concurrent jobs with four compiler threads each. The independent kernel
replay used 12 jobs. The 112-job fixed replay took 35m53s wall time,
about 3.12 jobs per minute. The audit took 5m35s and the separate
two-kernel replay took 15m01s. The fixed sample, audit, kernel replay
and cached proof sensitivity run together accounted for **10.23 CPU
hours** measured by user plus system time. This is a lower bound for
the whole campaign. No cluster-wide CPU peak or serial speedup was
measured. GPU time was zero. Proof checking, branch-heavy model runs
and serial capture did not require a large uniform numeric sweep.

| Swarm receipt group | Checked |
|---|---:|
| Fixed sample and deliberate mutations including baseline jobs | 112 + 27 |
| Standard mutations and D-cache jobs including baseline | 25 + 45 |
| Cached native runs and proof sensitivity including baselines | 19 + 20 |
| Profile trace comparisons | 80 |
| Page, interleaved and video layout replays in two modes | 80 + 12 + 12 |
| Paired regression identities | 834 |
| Valid physical trials | 120 + 18 + 18 |
| **Total** | **1,422** |

The coordinator reconciled all 1,422 expected IDs, with zero missing or
unexpected receipts. A verified receipt records an accounted outcome,
including expected guest failures. The four invalid attempts were
retained in the private attempt ledger and replaced before scoring.
The categories overlap in purpose and cannot be added as independent
evidence of console accuracy.

## Next decisions

1. Repeat the VI contrast with two framebuffer origins, then a second
   target bank. Predeclare the four combinations, verify pixel data and
   restore both registers. Preserve the anomalous blank bit-20 visit.
2. Isolate MI Repeat during dirty eviction and the remaining COP0 and
   device fields before composing two steps. Retain all 30 existing
   cases, aliases and the stale decoded-entry checks.
3. Compare the existing Count/Cause cases with identical video state
   and separately varied service phase. Do not fit measured timing into
   default execution until independent evidence explains the mismatches.
