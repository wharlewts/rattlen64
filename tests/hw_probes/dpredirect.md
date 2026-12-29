# Frozen DP redirects in guest execution

Two startup observations distinguish three implementations. They test
whether a paused submission keeps its progress when it resumes, and
whether a new START discards progress belonging to the old submission.
A second pair checks for a queued SyncFull interrupt when another
SyncFull is submitted. All timings remain UNPINNED. This panel uses
only the guest models.

## Procedure

Each image runs four guarded lists of 23 PipeSync commands followed by
one SyncFull. The first pair pauses startup after one loop iteration.
The second pauses drain after 64. In each pair the control writes END
twice under FREEZE. The redirect writes START at the final SyncFull and
then writes the same END. The guest samples CURRENT, STATUS and MI.DP,
releases unconditionally and reads CURRENT first. A bounded IRQ poll,
acknowledgement and immediate MI read occupy one 32-byte I-cache line at
0x800008c0. A long hold follows, then idle, final ACK and a separate
guarded SyncFull recovery.

The [plan](dpredirect-plan.md) fixed the predictions before model runs.
The [original](../../tools/timing_candidate/dp-retirement.patch),
[first overlay](../../tools/timing_candidate/dp_device.md) and
[second overlay](../../tools/timing_candidate/dp_device_boundaries.md)
are cumulative. All use 23/42 startup and service clocks, two-command
fetches and queue capacity 26.

## Results

The first CURRENT read after release, in commands from the original
base, agreed on trial one and all later trials. Each cell covers 48
trials, including both read orders, normal and silent observers, and
three matched challenge ordinals.

| Group | Pause | Frozen writes | Original | First | Both | Second IRQ |
|---|---|---|---:|---:|---:|---:|
| next_dpredirect0 | Startup | END twice | 0 | 4 | 4 | 0/144 |
| next_dpredirect1 | Startup | START, END | 23 | 24 | 23 | 0/144 |
| next_dpredirect2 | Drain | END twice | 24 | 24 | 24 | 0/144 |
| next_dpredirect3 | Drain | START, END | 24 | 24 | 24 | 144/144 |

The original restarted both startup cases. The first overlay carried
credit into both. The second kept credit for the unchanged list and
discarded it for a fresh START. During drain, CURRENT at END and MI.DP
low preceded a second submission of the final SyncFull. The preserved
interrupt, low after ACK and later high distinguish this case from a
single interrupt left pending.

All 576 trials met the predictions and recovery checks. There were
zero unresolved model deviations and zero normal vs silent differences.
The STATUS read **after** the first CURRENT is a separate observation.
With the first overlay during startup, its masked values on trial one
were 0x60 and 0 for the control and redirect. Later trials gave 0x160
and 0x60. Keep that difference separate from the prediction, which
addresses CURRENT immediately after release. No timing inference about
the console follows from these model comparisons.

## Reproduction

[The receipt](dpredirect.json) pins each ROM, executable and frozen plan
by SHA-256. Each row gives the model version, read order, group, silent
flag and challenge ordinal, followed by primer and measured step counts,
stdout SHA-256 and an index into the 125-word vectors. The discovery
scorer reads observed values independently of the transport reference.
Scope is warm NTSC 8 MiB I_boot, same-image primer, no controller,
50 million model steps per leg, timeout 120 seconds per invocation and
no new proof axioms. No hardware sessions or cold results.

Run from this directory. For local replay use the cross-toolchain,
licensed reference, and three runner directories. The original uses
`overlap-23-42` and `wait-23-42`. Each subsequent directory uses
`overlap` and `wait`. The standalone build checks all 329 linked
instructions in each of eight profiles.

```sh
python3 -B dpredirect.py
python3 -B -m unittest test_dpredirect
make dpredirect-images
python3 -B dpredirect.py --build "$ROOT" "$REFERENCE" "$LICENSE"
python3 -B dpredirect.py --model "$ROOT" "$INITIAL" "$FIRST" "$CORRECTED" | cmp - dpredirect.json
```
