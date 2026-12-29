# First AI beat under a shared bus schedule

Before scoring, freeze a local intervention on the eight warm
[AI polling jobs](aipoll.md). Keep each original STATUS, LEN and MI
sample time. Delay only the first eight-byte beat if already eligible
and the hypothetical bus is busy at its due clock. Use model clocks
from one job for each corresponding physical repeat. No inference on
physical sample times. All ten physical mismatches stay open.

* Require identical original snapshots for every trial before introducing
  any delay. Sweep 0 to 105 CPU clocks inclusive. Predict a delay of
  nine clocks can account for all six affected trial numbers separately.
  Predict queue state reconvergence within 180 clocks for these cases
  without more device writes or additional stalls. Check the first
  following status sample separately when it falls inside this interval.
* Use the [experimental schedule](../../tools/timing_candidate/tandem.patch).
  A line lasts 35,750 ticks. Refresh is due at 2,958, then ten video
  slots start at 4,992 with spacing 2,958. Round each start up to a
  memory clock edge. Sweep every integer line origin modulo 35,750
  and every edge residue modulo nine. Each CPU clock is six ticks.
  Consider refresh only (54 memory clocks), video only (11 or 16),
  and both (refresh followed by a video fetch, then ten more fetches).
  Include an intentionally loose envelope allowing independent idle,
  hit or miss video choices per trial, with refresh fixed on or off.
  The origin and memory edge must be common to all 30 or 18 windows
  of one capture. Allow independent choices on a different acquisition.
* Compare predicted changes to **all** repeat observations on that lane
  and matching observer, including unaffected captures. Predict that
  either individual anomalous zero reading can be generated in isolation,
  but both anomalous zero readings together cannot. Predict at least one
  paused single difference can be isolated. Report exact counts for both
  double differences without selecting a preferred delay. Count each
  physical result only once across alternative models.

Scope is a local sensitivity calculation on synthetic model states
from warm I_boot, NTSC, 8 MiB, no controller, 50 million steps per leg.
Image and runner hashes as in [AI window](../../tools/timing_candidate/ai-window.json).
Only post-anchor intervals are simulated. No new hardware measurements
or proof axioms. Timing is UNPINNED.
