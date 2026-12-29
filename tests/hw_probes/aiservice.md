# Can bus contention delay one AI beat?

**The next STATUS rules out an apparent match on the overlap model.**
In zero repeat 5, two successive transfers need an extra eight
bytes visible at LEN. A refresh plus a 16-memory-clock video fetch
can generate both changes in 972 of 321,750 tested phase pairs.
Every one keeps the first descriptor busy at the next STATUS, where
the original measurement was idle. The timing hypothesis fails that
control. All ten physical differences in [carryover](aicarry.md)
remain open.

## Fixed observations, delayed service

The [prediction](aiservice-plan.md) was to delay a transfer rather
than change a [polling time](aipoll.md). The original traces reproduce
all 192 warm windows, including the physical repeat image hashes.
We use at most one additional wait per window, exclusively on the
first DMA beat due at CPU clock 37 after submit or enable. The primary
score samples one clock before load completion, following the
[offset experiment](aioff.md). The sensitivity score instead uses
the completion clock. Both reproduce all original observations without
a delay. The second convention follows the polling study's endpoint
calculation. It adds one clock to each LEN threshold.

At the primary sample, delaying service seven or eight clocks suffices
locally. Nine clocks works for all six affected trial numbers separately.
Among 192 windows, 68 have eligible beats. For each we simulated every
delay from 0 through 105 CPU clocks, then compared the next ready STATUS
and LEN when they fall within 180 clocks. We require all tracked queue,
timer, consumption and phase fields to reconverge at clock 180 under no
further device writes. The first-beat cases cannot promote a second
descriptor by then. No new AI interrupt arises from these delays.
For silent wait-first trial 2259, delaying by 54 clocks pushes the
beat to the DAC edge at clock 91. The DAC samples before the beat and
the ready-byte count now differs. This failed the broad convergence
forecast even though the short delays passed.

## One phase pair per capture

We reuse the experimental [RDRAM schedule](../../tools/timing_candidate/tandem.patch)
as a hypothetical source of AI contention. The pipeline model does
not itself arbitrate AI this way. For each capture use one integer
line origin out of 35,750 and one memory edge out of nine. Each CPU
clock spans six ticks. A busy interval includes its start and excludes
its end. A beat due inside it waits until the first CPU edge at or
after release. Check every selected change against all unaffected
trials and the later controls. Count compatible phase pairs once each.
These counts are sensitivity measurements, not probabilities.

| Zero repeat 5 on overlap | First reads only | With controls |
|---|---:|---:|
| Refresh alone | 0 | 0 |
| Video alone, 11 memory clocks | 0 | 0 |
| Video alone, 16 | 324 | 324 |
| Refresh plus 11 | 567 | 0 |
| Refresh plus 16 | 972 | 0 |
| Refresh plus independent 0, 11 or 16 per trial | 972 | 270 |

The two trigger clocks on overlap are 1,968 ticks apart, close to
the 2,034 ticks between the first two slots. The fixed video-only
16 case disproved the prediction that both zero differences could
never coincide in this search. With refresh enabled, independent
video choices can also fit the pair. Those are deliberately loose
bounds. No such match appeared on wait-first, whose triggers are
2,328 ticks apart. At the alternate endpoint, the refresh plus 16
count fell from 972 to 918 before the later checks and stayed zero
after them.

In paused repeat 6, **no tested schedule** produced changes at both
2404 and 2411 on either lane. The same result holds at completion.
Refresh alone supports each actual single difference and each clean
repeat on both lanes. It can also produce an isolated 2260 change
in a synthetic check. The two lane models are alternatives for the
same ten physical differences. There is no measured phase pair or
independent evidence that an AI transfer waited for video or refresh.

## Reproduction and limits

The [rows](aiservice-results.json) give trial ID, trigger step end,
then the relative completion clocks of the following ready STATUS
and LEN. Each scorer output includes the first delay that changes
LEN and the first delay rejected by a later check (106 if none).
The count keys give refresh off/on followed by video duration, with
`either` allowing a different duration per window. The two values
are counts before and after the controls. Run from this directory.

```sh
python3 -B aiservice.py
python3 -B -m unittest test_aiservice test_aipoll test_aicarry test_aioff test_paused test_zero
python3 -B aiservice.py --reduce "$MATRIX" "$ORIGINAL"
```

The last command requires the private matrix and original AI trace
jobs from the [window study](../../tools/timing_candidate/ai-window.md).
Use its [hashes and steps](../../tools/timing_candidate/ai-window.json)
and [image ledger](../../tools/timing_candidate/matched-jobs.csv).
Scope is NTSC warm I_boot, 8 MiB, no controller, 50 million steps per
leg. Fixed guest clocks, no changed CPU service, no cross-window drift
and no serial dependencies on other bus traffic. This is a local
counterfactual, with no new hardware runs or proof axioms. Timing
remains UNPINNED.
