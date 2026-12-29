# The DP read changes before the FLUSH control can explain them

The [five changed discovery words](log-review.md) are all first reads
of CURRENT. All five submit a list with FLUSH clear. The earlier STATUS
read returns 0x120 after masking in both builds. This already differs
from the embedded idle prediction of zero **before** the control store.

| Warm sample | Overlap CURRENT offset | Wait-first offset | Observer |
|---|---:|---:|---|
| 2561.3 | 96 | 104 | Both |
| 2621.3 | 104 | 96 | Silent |
| 2761.3 | 104 | 96 | Both |

At offset 96, the first STATUS read takes 22 CPU clocks, the control
store one, the next STATUS read 22 and CURRENT itself 22. At offset
104 the two STATUS reads each cost 23. By the end of the second STATUS
read the model has already advanced 40 versus 48 bytes. CURRENT then
advances 56 bytes in either case. MI.DP remains clear through the next
MI read. The different command count is visible before the CURRENT
load begins. This identifies an alignment effect in these executions.
It does not determine physical bus timing.

## The terminal interrupt still needs a separate model

The [host trace](dp-window.json) covers 120 submissions in 32 jobs
across the two experimental models. In every submission the first
step that ends with CURRENT at END also ends with MI.DP raised.
The [six historical warm runs](../../docs/validation/hourly.md)
on the same two terminal image hashes captured CURRENT at END after
1,024 iterations for 70 commands and 1,280 for 78. MI.DP first
appeared at the 2,048 sample in both. These are guest observation
bounds. They provide no exact cycle delay. The model needs a way for
command fetch to finish while the pipe is still busy. Changing only
the initial read alignment cannot supply that state.

## Scope and reproduction

Use the [matched ledger](matched-jobs.csv) for exact image and log
hashes, I_boot, 8 MiB, no controller, at most 50 million steps per
leg. No new hardware, proof axioms or timing pins. Warm discovery uses
a same-image primer and remains separate from cold assertion. Cold
guest reports stop at the first STATUS disagreement. Host snapshots
of subsequent device activity cannot fill those missing reports.
All 8 cold DP stops and 168 warm word differences per build remain open.

Apply [dp-window.patch](dp-window.patch) to each cold and warm lane
runner described in [the log review](log-review.md). Replay the four
DP profiles, normal and silent, on their original private inputs.
Require identical stdout including step counts, as observed for all
32 jobs. Save private stderr as MODEL-JOB using overlap or wait and the
ledger job name. Run `python3 -B dp_window.py --build TRACES MATRICES`
against the corresponding private matrix directories. The reducer
checks each original log, manifest and reached guest readback. Run
`python3 -B dp_window.py` and `python3 -B -m unittest test_dp_window`
for the public reduction. Timing remains UNPINNED.
