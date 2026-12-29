# Separating DP fetch from SyncFull retirement

## Calibration rules before the first candidate

Keep the release and both lane builds intact. Build a separate experimental
overlay on the [lane variants](../../tools/timing_candidate/proofs.md) at
`48c856f`. Use [the eight warm discovery jobs](../../tools/timing_candidate/matched-jobs.csv)
for flush, progress, terminal and early acknowledgement on each model.
Match image hashes, host input tokens and starter state. Apply the
[original historical scope](hourly.md), NTSC 8 MiB I_boot, warm same-image
primer, no controller, 50 million model steps per leg, 120 seconds per
invocation. No new physical data or proof axioms. Timing stays UNPINNED.

Develop against both 70-command terminal lists and their controls. Use
the guest observation times in RCP clocks from the unchanged parents.
The first STATUS read must show DMA and pipe busy. The next must also
show command busy. Match the observed CURRENT progression of 10, 30
and 70 commands, the intermediate state with DMA idle, commands and
pipe busy and MI.DP low, and the first positive interrupt sample.
All four terminal runs per read order share parameters.

Test a bounded buffer of synchronization commands, separating fixed
startup, transfer, and per-command service. Fetch in groups of one,
two or four 64-bit words, with two clocks per word, admitting a short
final group. Reserve enough room for the group before transfer. Do not
count a new arrival as already retired. Vary startup from 16 through
32 RCP clocks, capacity from 16 through 32 words and service from
32 through 64 clocks. All ranges inclusive. The 20-clock parent startup
and existing transfer rate are comparison points. No schedule, list
length, address, image, observer or FLUSH specific parameter.

Count mismatched individual fields over the development observations.
Keep the complete set of lowest-error candidates. Choose smaller groups,
then smaller capacity, then startup nearest 20 and finally shorter service
as deterministic tie breaks. Check the implemented runner before drawing
conclusions from an abstract fit. A disagreement with the abstraction
is an error to investigate, not a reason to change the frozen parameters.

Report both FLUSH settings for 78 commands, long lists, early ACK and
recovery separately. These historical outcomes are already known and
cannot serve as blind validation. Retain all varying observations, cold
prefixes, failures and unmatched fields. The [parent](../../tools/timing_candidate/dp-window.md)
raises the interrupt on reaching END. An improvement must reduce the
joint window errors, preserve recovery, produce a delayed interrupt
without moving END backwards, and leave the FLUSH controls intact in
both variants. No promotion without independent evidence.

## Results

**The delayed state is reachable in both experimental models.**
All 72 historical delayed windows, all 24 observations after the
early MI_MODE write and all recovery sequences agree on this panel.
The two read orders give the same scores. The rows below are per order,
with the same six historical captures per probe and 24 total.
A repeated field contributes once per capture. These repeated comparisons
are correlated. No physical test was run here.

| Model | Wrong words of 2,664 | Wrong joint samples of 600 | Delayed windows missed of 72 |
|---|---:|---:|---:|
| [Original lane](../../tools/timing_candidate/dp-score.md) | 481 | 312 | 72 |
| First choice under the frozen rule | 50 | 49 | 0 |
| Best retrospective fit | 8 | 7 | 0 |

The frozen choice corrected 431 historical comparisons, without losing
any previously correct word. Its agreement rose from 81.9% to 98.1%
on this panel. Of 50 remaining disagreements, 49 are CURRENT offsets
and one is STATUS. Both 70-command panels and the long FLUSH probe
match. There are twelve misses each on 78-command terminal and
early acknowledgement, plus 26 on progress. The embedded synchronous
expectations disagree at 288 of 888 guest fields, up from 168. Keep
those regressions visible. No cold evidence is inferred.

### Why the fit remains ambiguous

[Clock snapshots](../../tools/timing_candidate/dp-samples.json) give
the post-step RCP clock differences for the two development lists in
each image and read order. The observer reproduced complete original
stdout in all four jobs. The search uses 16 fields per list including
separate status, command count and interrupt observations, masking
the independent FLUSH bit only in the abstraction.

Of 28,611 combinations, 11 have no development error. All use two-word
transfers and a 26-word queue. The selected startup and service are
23 and 42 RCP clocks. Ten fits gave identical error counts. One
combination (23 and 47) improved to eight errors only when scored
against the additional archives. It remains exploratory. Six of those
eight misses come from the first long progress list at the 1,024-loop
read. The other two are the varying STATUS and CURRENT sample on
progress 2563. No single fixed output vector for that image can match
both recorded answers. This bound does not apply to a model with a
distinguishing input that varies across those runs.

### Behavior under test

The [experimental overlay](../../tools/timing_candidate/dp-retirement.patch)
buffers synchronization commands. A bit distinguishes PipeSync from
SyncFull in each occupied slot. Transfer advances CURRENT. DMA busy
clears at END. Command and pipe busy stay asserted while the queue
drains. SyncFull retirement raises MI.DP even if the earlier
acknowledgement cleared a previously pending interrupt. Freezing
pauses the queue. Other commands use the existing execution path
after queued syncs. Startup also changes for those commands.
Mixed lists, concurrent list replacement, command-memory changes
during transfer and rendering still require separate tests.

### Reproduction

From `tools/timing_candidate` run the following offline checks.

```sh
python3 -B dp_fit.py
python3 -B dp_grid.py
python3 -B -m unittest test_dp_grid test_dp_score test_dp_window
```

To reproduce with private inputs, apply [the observer](../../tools/timing_candidate/dp-samples.patch)
to each original warm lane build. Replay both terminal images with their
original challenges and require exact stdout. Save stderr under
ORDER-JOB with order overlap or wait, and binaries under
rdclock-ORDER-warm. Run `python3 -B dp_fit.py --build LOGS BINARIES`.

Start each candidate with a fresh lane checkout. Use
`python3 -B dp_grid.py --materialize DIR --parameters 2 26 23 42`
with the four parameters of each returned tie. Replay the eight warm
jobs as in the [scorer](../../tools/timing_candidate/dp-score.md).
Only the warm runner is used. The companion cold hash in the sensitivity
runs identifies the frozen cold build. Save matrices as
ORDER-STARTUP-SERVICE and use `python3 -B dp_grid.py --build MATRICES`.
The [reduced grid](../../tools/timing_candidate/dp-retirement/grid.json)
covers 176 jobs, including all 160 additional jobs in the tie check.
Do not pool the two lane orders or select a service time per list.

## Full regression comparison

The [matrix](../../tools/timing_candidate/dp-retirement/matrix.json)
records a rerun of all 336 jobs per build against the existing
[ledger](../../tools/timing_candidate/log_review.py). Use
`dp_matrix.py framed PARENT RESULT` for overlap, `drain` for wait
and `release` for the MI proof-only change. The reducer checks the
parent log hashes, matched inputs, manifest fields, exact image hashes,
primer and guest sessions, including the observed failing prefix.
A different pass or failure class aborts comparison. Step counts include
the warm primer separately. No new console data or axioms.

Both retirement models still passed 256 of 336 embedded expectations.
For each, 305 logs were identical, 25 differed only in step counts,
and six warm pipeline logs changed 160 observation words across both
reporters. Early ACK changed 38 per reporter, progress 12 and terminal
30. All six retained their lengths. The separate 336-job release run
with expanded MI Repeat proofs reproduced every log. These checks use
the same I_boot input and controller domains and 50 million step cap
as the parent. Cold results and warm reentry remain separate.

[Odd and even probes](../../tests/hw_probes/dpedge.md) distinguish two
service rates at 1,024 iterations, including after swapping FLUSH order.
The [device-only controls](../../tools/timing_candidate/dp_device.md)
identify nine cases where freezing, reissuing or mixing work violates
the candidate's proposed schedule. Keep the correction separate until
the remaining redirect and counter-clear boundaries have been checked.

## Proof and device follow-up

The [overlap](../../tools/timing_candidate/dp-retirement/overlap-proof.json)
and [wait](../../tools/timing_candidate/dp-retirement/wait-proof.json)
builds passed both kernels on 9,000 modules apiece, 25 standard edits
and 11 directed edits. Two intact controls per build passed. These
records cover the original frozen retirement candidate before either
device correction. The DP-specific directed edit removes the FREEZE
guard. This checks the frame on a frozen tick. It does not specify
the queue's timing. There is no ROM, boot state, controller or step
horizon for these contract checks. The compiler, standard library
contracts, proof kernels and existing logic assumptions still apply.

The [second device correction](../../tools/timing_candidate/dp_device_boundaries.md)
preserved the earlier 26 cases while resolving 17 additional discrepancies.
All 336 [reruns per order](../../tools/timing_candidate/dp-retirement/device-matrix.json)
matched the first candidate's logs byte for byte, including all 80
embedded expectation failures. The existing matrix therefore cannot
decide between these implementations. The next guest test must exercise
a redirect or a counter clear during an active transfer.

The [paired list experiment](../../tests/hw_probes/dpgrid.md) separately
identifies the eleven timing choices and probes read ordering. It retains
the disagreements on individual reads. Do not use that experiment to
select a physical timing constant without independent observations.
