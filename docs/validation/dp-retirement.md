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
