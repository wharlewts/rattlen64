# Spaced IP2 predictions

Recorded on 29 December 2026 after the 08:30 UTC block and before the
09:30 UTC block. The hourly schedule already alternates acquisition
order. No new hardware sequence or adjustment to the timing model is
required. Use the existing warm 8 MiB I_boot configuration and six
captures per group. The [measurement report](architecture.md) defines
scope and contains the record hashes. Warm observations cannot determine
the cold outcome. Timing remains UNPINNED.

The discovery runs of next_post agreed at 1817.2 and 1817.3. In the
first hourly block both fields differed from the frozen prediction in
all three normal captures and neither differed in the silent captures.
The two fields measure opposite SP transitions at gap 18. The original
discovery already rules out a universal logging-only effect.

Score the following extrapolations on visits 2 through 7 without
refitting. Use the original conditional predictor on all other fields.
For each of the two selected fields independently predict whether the
frozen word has its IP2 bit inverted.

| Candidate | Invert when |
|---|---|
| Frozen | Never |
| Logging | The build is normal |
| Position | The capture is first in its adjacent pair |
| Both | Always |

Even visits start silent and traverse groups in reverse order. Odd
visits start normal. Include every error per visit, separately count
unexpected changes outside IP2 and report any divergence between the two
directions. One failed word refutes exact prediction for that candidate.
A smaller error count is descriptive only. Reset history, image layout,
group order and elapsed time remain confounded. Keep the fixed-address
sled and the earlier phase and cross panels as independent controls.
