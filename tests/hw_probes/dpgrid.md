# A paired test for the DP timing candidates

Use **next_dpgrid12** first. The warmed STATUS and two delayed CURRENT
reads distinguish all eleven [tied models](../../tools/timing_candidate/dp_grid.py)
on the two read orders. **next_dpgrid8** adds a useful read-order test
with a measurable observer effect. Both are offline discovery images.
Hardware timing stays UNPINNED. No physical session was started.

Each image runs 76 commands with FLUSH clear then set, and 84 with FLUSH
set then clear. A command is eight bytes. Both lists end in SyncFull.
The generator derives the kernel from [the boundary study](dpedge.md).
It inserts 8 or 12 neutral instructions after the END store and
redistributes the existing delay loop iterations to 922, 44 and 314.
There are no additional register accesses, loop iterations through 1280
or guest records. Every linked instruction, guard, final idle sample,
ACK and fresh-list recovery is checked. Keep trial one separate because
the first pass is [sensitive to instruction fills](dpprime.md).

## Decode trials two to four

* At pad 12, read STATUS before changing FLUSH. CMD_BUSY (0x40)
  predicts startup 23 when set and 24 when clear.
* Convert CURRENT to commands with `(CURRENT - 0x002e0000) / 8`.
  Compare the readings at cumulative iterations 922 and 966 with
  the [frozen table](dpgrid-plan.md). The six expected pairs in
  service order 42 to 47 are 70/74, 70/72, 68/72, 68/70, 66/70
  and 66/68. Startup 24 with service 47 lies outside this grid.
* At pad 8, check immediate post-FLUSH CURRENT. 14 commands favors
  overlap, 12 favors wait. Retain all discrepancies before evaluating
  the separate [two-of-three rule](dpgrid-majority-plan.md).

A mismatched pair, unstable CMD_BUSY or inconsistent read-order vote
requires investigation. Agreement here only distinguishes these exact
candidate predictions. A future console study would need independent
controls for phase and observer effects before choosing timing values.

## Development and reserved checks

The 308 development jobs tested seven padding choices, 11 startup and
service pairs, both read orders and both normal and silent profiles.
The first 56-job service-42 pilot used the same ordinal and reproduced
exactly in this sweep. All 924 delayed CURRENT pairs agreed. CMD_BUSY
is sensitive to a one-instruction change. The middle column counts
deviations from the target 23-clock prediction at each offset. It
does not measure actual elapsed clocks.

| Padding | CMD_BUSY deviations / 132 | Normal vs silent differences / 22 | Unresolved pairs |
|---:|---:|---:|---:|
| 7 | 72 | 0 | 5 |
| 8 | 72 | 0 | 5 |
| 9 | 72 | 0 | 5 |
| 10 | 72 | 0 | 5 |
| 11 | 30 | 5 | 5 |
| 12 | 0 | 0 | 0 |
| 13 | 26 | 3 | 5 |

The selected pad 12 passed 264/264 warmed samples in 88 jobs on the
two reserved ordinals, with zero normal vs silent differences. The
[additional pad 8 check](dpgrid-order-plan.md) passed 262/264 immediate
predictions, with all delayed pairs correct. On ordinal two the normal
overlap runner at service 44 returned 12, 14, 14 for both startups.
Both silent runs gave 14, 14, 14. A single reading therefore leaves two
order ambiguities at this service.

After retaining those failures, the [third plan](dpgrid-majority-plan.md)
froze a majority check on new ordinals 3 through 5. The vote was correct
in 132/132 matched jobs. Six individual errors remained on ordinal five.
Every normal overlap job with service 42, 43 or 45 returned 14, 12, 14
instead of 14, 14, 14. Pad 12 still gave the expected timing tuple in
396/396 warmed samples. Three pad-12 observer differences at overlap
23/42 affected only trial one's immediate CURRENT, with normal 28
and silent 26.

Across the six ordinals the two pads distinguish 22/22 model choices
using the vote and the pad-12 tuple, with zero vote collisions. A
single immediate read at pad eight left eight ambiguous pairs across
these same inputs. All 2,244 warmed delayed pairs across the 748 jobs
matched the service prediction. There were 19 observer differences
across 374 pairs including development. Their cause is unresolved.
The repeated reads share CPU phase, list history and a model. Treat
them as correlated diagnostic observations.

## Reproduction

[The receipt](dpgrid.json) records every ROM SHA-256, runner SHA-256,
plan digest and ordered job. Job keys give padding, read order, startup,
service, silent flag and challenge ordinal. The next fields give primer
and measured step counts, stdout SHA-256 and an index into deduplicated
125-word guest vectors. Runners match the [calibration grid](../../tools/timing_candidate/dp-retirement/grid.json).
Scope is warm NTSC 8 MiB I_boot with a same-image primer, no controller
input, 50 million model steps per leg, 120 seconds per invocation, no
new axioms. Burst width two, queue depth 26. Neither cold state nor
alternate list types are covered.

From this directory, run the public checks. The make target requires
the probe cross-toolchain.

```sh
python3 -B dpgrid.py
python3 -B -m unittest test_dpgrid
make dpgrid-images
```

For local model replay supply a fresh directory, a licensed reference
image with its license, and the 22 matching binaries in a directory
using names such as `overlap-23-42` and `wait-24-46`. No ROMs or
external captures are part of the receipt.

```sh
python3 -B dpgrid.py --build "$ROOT" "$REFERENCE" "$LICENSE"
python3 -B dpgrid.py --model "$ROOT" "$RUNNERS" | cmp - dpgrid.json
```
