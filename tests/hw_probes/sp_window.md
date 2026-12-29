# Why the two read orders change IP2 in opposite directions

**All 141 warm differences occurred at two gaps.** Waiting for
posted writes before starting an MI read changes the alignment of
later writes. For SP at gap 18 the new bit requires issue residue
3. For an MI mask change at gap 11 with no net fetch delay, either
0 or 3 suffices. The setup code also differs between the two
families. The sign of the change in one family therefore does not
predict its sign in the other.

These are model comparisons. The [frozen guest expectations](../../tools/timing_candidate/log-review.md)
provide a consistent reference, with no tuning. A fix means wait-first
agreed where overlap disagreed. A loss means the reverse. Neither
label establishes physical correctness. This study reads Cause.IP2,
with no claim about handler entry or interrupt acceptance.

## Warm discovery

Normal and silent runs each have a separate input. Every comparison
matches both models on the identical image, input, reset recipe and
pipeline flag. Counts below exclude the matching signatures.

| Schedule | Trials | Overlap misses | Wait-first misses | Fixes | Losses | Issue residue changed |
|---|---:|---:|---:|---:|---:|---:|
| Repeat | 240 | 51 | 78 | 13 | 40 | 141 |
| Swap | 240 | 50 | 80 | 12 | 42 | 142 |
| Phase | 120 | 86 | 76 | 18 | 8 | 102 |
| Offsets | 200 | 110 | 118 | 0 | 8 | 182 |

In repeat and swap, 82 losses had issue residue 3 → 0, while
25 fixes had 0 → 3. ACK contributed 48 losses and 7 fixes, assertion
34 losses and 18 fixes. The two schedules showed no gap-19 change.
In phase and offsets all 16 losses crossed into residue 6 and all
18 fixes left it. All affected writes disabled the MI mask.
No paired change in store-to-read instruction count, fetch stall
cost, deadline deferral or distance from the last setup read to
the timed store was required.

## Cold assertions

All eight image pairs stop reporting at the first failed assertion.
The internal routines still executed all 800 trials per model.
Only eight nonsignature observations have a corresponding guest
word on both sides. The four repeat and swap pairs changed at their
first ACK, residue 3 → 0, and first failure moved from column 2 to
column 0. Both models failed phase and offsets in column 0 with
the same word. Internal samples beyond the common prefix are excluded
from the guest counts. Each model still has eight failed cold jobs.

## Model calculation

All timing here is UNPINNED. CPU clocks span six model ticks.
The script traces the two setup reads, the timed write and the
steps through the early Cause read. It checks the queue, MI.SP,
mask and Cause.IP2 at each recorded boundary from the timed SW
through MFC0, including cases that stall inside the sampled step.

* Repeat and swap issue the first setup MI read with two writes
  pending. Its completion leaves an empty queue for the second
  read. Phase and offsets separate their MI and SP writes with a
  read, so both read instructions begin with one pending write.
* Overlap aligns the read to the next RCP edge and starts 84 ticks
  of service, then waits for any remaining writes. Wait-first drains
  the writes before alignment. Both pay six ticks for the step.
  The reduced replay recomputes both setup durations from the entry
  tick modulo 18 and the tail deadline relative to that tick.
* Every timed store posts into an empty queue. The acceptance tick
  is the first multiple of nine at or after issue + 6. Issue residues
  0, 3 and 6 have delays 9, 6 and 12. Add 108 ticks for SP or 63
  for MI. Compare this with six times (gap + 1) plus extra fetch
  ticks through the sample, subtracting any queue deferral. A tie
  returns new. This predicts the observed early bit in all 3,200
  model windows across both reset types and both models.
* As a check on attribution, hold overlap's state at the first
  setup read fixed, recompute just the two reads and intervening
  work under wait-first and keep measured fetch costs. This accounts
  for 125 of 141 warm changes but misclassifies 103 of 800 warm
  observations in total. Only 96 of 141 changes started with equal
  first-read phase and tail distance. The local ordering effect alone
  misses changes carried in from earlier execution. The full matched
  comparison uses each model's actual entry state.

All 32 instrumented jobs reproduced their full original stdout byte
for byte, including primer and measured step counts where applicable.
There are zero unexplained differences within this calculation.
The 297 overlap and 352 wait-first warm guest disagreements still
require independent evidence. The [historical 38 shared physical
misses](sp_queue.md) remain unresolved. See the separate
[matched reference experiment](spref.md) before proposing another
phase measurement.

## Scope and reproduction

These are synthetic I_boot inputs, 8 MiB, no controllers, 50 million
steps per leg and 120 host seconds per replay. Warm jobs use the
same-image cold primer assumption. No new proof axioms, physical
measurements or default timing changes. SHA-256s for ROMs and complete
original logs are keyed by job in the [ledger](../../tools/timing_candidate/matched-jobs.csv).
The [receipt](../../tools/timing_candidate/sp-window.json) lists the
two diagnostic patch hashes and the four instrumented runner hashes
in overlap cold/warm then wait-first cold/warm order.

From this directory use `python3 -B sp_window.py` and
`python3 -B -m unittest test_sp_window`. The offline audit expands
122 distinct local states in schedule order, one sequence per model
per job, and checks against the original reduced log counts. Each row
stores first setup tick modulo 18, relative tail deadline, first read
duration, second relative deadline (zero for empty), second duration,
distance to SW, issue modulo 9, extra ticks before and inside MFC0,
queue deferral and whether the old bit was observed. Time fields
use model ticks. Recovery of absolute clocks and full boundary checks
requires the private inputs.

For full regeneration start from disposable `4fcd348` trees. Apply
`tools/timing_candidate/tandem.patch`, then `drain.patch` only
for wait-first, then `lane.patch`. Apply
`tools/external_suites/warm-entry.patch` only for warm builds.
Finish with `tools/timing_candidate/sp-queue.patch` and
[`sp-window.patch`](../../tools/timing_candidate/sp-window.patch).
Build `tools/nemu64_runner` with `cargo-rattle build --release`
and save as `sp2-{overlap,wait}-{cold,warm}`. Supply the parent
of the two private matrix directories, the warm snapshot directory,
the cold image directory and the directory of these runners.

```sh
python3 -B sp_window.py --matrix "$MATRIX" --snapshot "$SNAPSHOT" \
  --build "$BUILD" --runners "$RUNNERS" | cmp - ../../tools/timing_candidate/sp-window.json
```
