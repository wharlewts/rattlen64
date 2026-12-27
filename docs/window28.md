# Window 28 · Count and the next instruction line

**The fetch experiment matched 42 of 45 warm Count readings. None of
the 45 complete 92-record traces matched.** Keep the production
timing model unchanged. The default emulator matched zero of the
selected Count readings and the production pipeline matched 12.
These counts include calibration layouts.

## Three independent comparisons

The [CPU harness](../tools/cpu_diff/README.md) ran the first 16 words
from eight [Window 22 layouts](window22.md) under the pipeline,
CEN64 and MiSTer in GHDL. The [raw result table](validation/window27.csv)
pins every instruction image. At a synthetic delay of eight double-rate
ticks, MiSTer moved from 1 at b34 to 10 at b38. Varying the delay
changed the base reading from 9 to 13. A prefill did not reproduce
the recorded right-layout change from 22 to 1. CEN64 returned 26
on the left and 2 at base, and lacks the Fill I path. Neither core
supplies an independent calibrated stall duration.

The new [console observations](validation/window28-observations.csv)
are decimal. Each layout ran three times. Suffix late moves the
result stores 16 bytes later to b50 while holding the read PCs fixed.
In the early layouts the Count read is at b34. In hold0 and hold1 it
is at b38 with zero or one NOP between the write and the Cause read.

| Layout | Console Count | Production pipeline | Experiment |
|---|---|---:|---:|
| baselate, rightlate | 22 | 1 | 22 |
| leftlate, leftfilllate | 1 | 24 | 1 |
| rightfilllate | 1 | 1 | 1 |
| hold3late | 35, 35, 22 | 0 | 22 |
| hold3filllate | 0 | 0 | 0 |
| hold2late | 21 | 0 | 21 |
| hold1 | 75, 21, 21 | 4294967295 | 21 |
| hold0 | 20 | 4294967295 | 20 |
| early2, early3 | 0 | 0 | 0 |
| dgap0, dgap1, preack | 22 | 1 | 22 |

DADDU as the first Count consumer repeated the earlier ADDU result.
Case 2023's high half of record 1 aux was 2 on immediate use and 3
after one NOP. Moving the Compare acknowledgement from d78 to d70
straddles the Count restore at d74. Case 2015 record 0 detail still
had IP7 set. The initial raw Cause variation, elapsed poll differences
and two variable Count layouts remain unresolved. The table retains
the three divergent Count observations. A matching reading does
not imply that software reproduced the interrupt state.

## Falsification and replay

Charging a speculative fill at line offset 24 and immediately reading
memory failed three self-modifying code checks at both 42 and 43
cycles. Deferring a request to the next sequential PC lost outstanding
requests on redirects and failed 493 timing checks. The final
[experimental patch](../tools/external_suites/fetch-overlap.patch)
charges a KSEG0 next-line miss at offset 24 and reads the line after
the current instruction executes. It also changes demand-miss service
from 46 to 43. Both assumptions are UNPINNED. It passed 6,395 quick
checks and retained the same 240/249 external outcomes. Separate
the two assumptions and vary refresh and interrupt phase before
promoting any part of it. No equivalence proof covers the patch.

For [these images](validation/window28.csv) and [Window 29](window29.md),
start with the locally held Window 22 base and Window 23 twide controls.
The word lists include header checksums. Both input and output hashes
must match. Use a disposable directory and build the standard and
[warm](../tools/external_suites/warm-entry.patch) runners separately.

```sh
set -e
work=$(mktemp -d)
python3 tools/external_suites/probe_words.py 28 "$BASE" "$work/28"
python3 tools/external_suites/probe_words.py 29 "$TWIDE" "$work/29"
for n in 28 29; do
  table=docs/validation/window$n.csv
  python3 tools/external_suites/differential_replay.py "$COLD" "$work/$n" "$table"
  python3 tools/external_suites/differential_replay.py "$WARM" "$work/$n" "$table" --warm
done
```

All 100 rebuilt emulator replays matched the recorded digests. Each
uses I_boot, NTSC 8 MiB, no controller, at most 50 million steps
per phase. The same-image warm primer omits timed NMI. Physical
captures use direct IPL3 warm reset and a three-second collection
wait. Timing is UNPINNED and no axiom is added. No physical cold
runs were pooled. The different_words fields compare every aux and
detail word, including fields outside comparison masks.
