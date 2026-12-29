# Separate VI boot and reporting changes

## Protocol before scoring

The [packaged position study](position-transfer.md) changed boot stages,
payload layout and reporting together. The −228 miss occurred twice on
the 240-pixel, silent, bank 2 cell of MB116. It was absent in the two
stub batches. To test the two changes separately, cross the original
and packaged payloads with each boot path. Keep complete payload bytes,
including the linked address layout, unchanged across boot paths.
Treat boot stages and their required load envelope as one factor.
Treat observer code, payload length and link layout as another.

Use the same 18 runner hashes, spans, modes, observers, CPU banks, warm
same-image primer, three fresh model challenges per leg type and
controls as in the packaged study. Scope is NTSC 8 MiB warm I_boot,
no input, k ≤ 50 million steps per primer and measured leg. No new
axioms. The two added corners require 864 offline legs. Failed controls
block interpretation. Preserve the existing 120 signed predictions and
24 unscored cells. Keep all 144 unresolved for silicon. Timing is UNPINNED.

For MB116 first inspect whether the miss follows the packaged boot,
the observer payload, both changes separately or only their combination.
Record any other misses in full. Report every cell's interval in each
corner. For each fixed payload, subtract the stub interval from the
packaged-boot interval. For each boot, subtract the plain payload
interval from the observer interval. Finally subtract the plain
payload's boot difference from the observer payload's boot difference.
For interval subtraction use [a,b] − [c,d] = [a−d,b−c]. Include both
existing batches in each available corner by taking the outer bounds.
Count differences excluding zero. These bounds describe the observed
inputs, without assuming statistical independence or extrapolating
to arbitrary inputs. No phase selection, retuning or physical transport.

## Results

**Only the combination of the packaged loader and observer payload
missed the registered threshold.** For MB116 at 240 pixels, silent
reporting, CPU bank 2, the interaction had to be strictly below −256
Count. Each observed interval at this location was a single value.

| Boot path | Plain payload | Observer payload | Observer minus plain |
|---|---:|---:|---:|
| Stub | −843 | −960 | −117 |
| Packaged ELF | −934 | −228 | +706 |
| ELF minus stub | −91 | +732 | +823 |

The loader change gave opposite signs depending on the payload. A
constant correction for the loader or observer alone cannot reproduce
these four values. The comparison leaves instruction placement, boot
history, memory traffic and clock phase coupled within each factor.
It cannot identify a physical cause.

Across all 144 cells the original stub, stub with observer and ELF with
plain payload each matched 120/120 scored predictions. ELF with observer
matched 119/120. Each corner retained 24 unscored cells. Both new panels
passed all controls. Their 864 new model legs used distinct challenges.
The independent comparisons below include both earlier batches for
each of the original corners as specified above.

| Interval difference | Above zero | Below zero | Contains zero |
|---|---:|---:|---:|
| Change boot with plain payload | 75 | 55 | 14 |
| Change boot with observer payload | 70 | 64 | 10 |
| Change payload with stub | 42 | 49 | 53 |
| Change payload with ELF | 66 | 77 | 1 |
| Difference of boot effects | 62 | 68 | 14 |

The [image guide](../../tests/hw_probes/vipos_cross.md) records the
complete hashes and rebuild procedure. The [reduced observations](../../tools/timing_candidate/position-cross.json)
contain no executable images. From `tests/hw_probes`, run
`python3 -B position_effects.py --cells` for every corner and signed
difference, or omit `--cells` for the totals. To reconstruct the archive
use `--build ROOT` with one directory per crossover kind and summaries
named `BINARY-SPAN.json`. The primary protocol was committed at
`cef3c31` before scoring. All 144 hardware cells remain unresolved.

## Fixed-input follow-up

We held the 432 challenges from the first packaged batch fixed and
replayed the other three combinations on those same model inputs
(1,296 legs). This is a sensitivity analysis of the selected case.
The [paired record](../../tools/timing_candidate/position-paired.json)
preserves all four MB116 values in the first table and the same single
miss. The interaction interval excluded zero for 128/144 cells. Keep
this analysis separate from the original independent-input study.

## Additional control specified before scoring

In a [trace](../../tools/timing_candidate/position-loads.json) of the
four bank 2 terms, silent 2925 contributed +518 of +823 Count units.
Of these 518, 450 were associated with longer target loads during
model event index changes from 0 to 1. That first opportunity includes
refresh when enabled and can include video traffic. Association alone
cannot identify the cause.

Test whether removing refresh shrinks the absolute 2925 contribution
and restores the missed threshold. Keep both observations separate.
Use just the selected MB series at tick 6 and span 240. Toggle refresh
and extra fetch independently, retaining the four image combinations
and 12 inputs per combination from the matched panel. Compare MB106,
MB016 and MB006 with MB116. This adds 144 warm offline legs under the
same controls. Report the silent bank 2 cell first, then all other
banks and observers, even if they contradict the hypothesis. These
controls change scheduling throughout boot and execution. They cannot
isolate a single event or pin timing on a console.

## Load accounting

The [instrumented runner](../../tools/timing_candidate/position-trace.patch)
reproduced the original stdout including steps in 24/24 model replays.
For MB116 at span 240 we kept all four corners, normal and silent
observers and three matched inputs. Each replay includes 2,048
iterations for each of cases 2923–2926. Across 196,608 iterations,
the two pairs of Count samples differed by the target load duration
in model CPU cycles plus eight. Every sum agreed with the guest
accumulator. This comparison uses the model's doubled Count estimator.

| Case | Position and bank | Signed contribution to silent difference |
|---|---|---:|
| 2923 | Left, same | +24 |
| 2924 | Right, same | +140 |
| 2925 | Right, other | +518 |
| 2926 | Left, other | +141 |

The four terms sum to +823 for all three silent inputs. Normal totals
were +485, +729 and +485. Retaining each challenge matters, even with
identical payloads. The trace confirms the model arithmetic without
establishing the actual cost of a console load.

For 2925, both stub combinations gave 100,952. With ELF the plain and
observer values were 101,016 and 101,534. Above a 41-cycle reference
load, seven long loads coinciding with event 0→1 added 649 cycles in
the plain image. Twelve added 1,099 in the observer image. Three
additional long loads at 1→2 added 43 cycles. The remaining 25 came
from the change from 15 to 40 loads lasting 42 cycles. The 0→1
transition marks a scheduling opportunity. It does not identify
which device owned the bus.

## Refresh and fetch controls

The [control archive](../../tools/timing_candidate/position-controls.json)
uses the matched model challenges. All 144 new legs passed their controls.
The threshold below −256 applies to the signed position metric. The
2925 column separately shows that term's contribution to the interaction
between boot path and observer payload.

| Extra fetch | Refresh | Build | Silent ELF observer, bank 2 | 2925 contribution | Threshold met across 16 cells | Historical equal-span intervals touched / 16 |
|---|---|---|---:|---:|---:|---:|
| On | On | MB116 | −228 | +518 | 15 | 0 |
| On | Off | MB106 | −353 | −32 | 16 | 3 |
| Off | On | MB016 | −108 | −52 | 0 | 0 |
| Off | Off | MB006 | −13 | −33 | 0 | 0 |

Removing refresh reduced the absolute contribution and restored the
threshold as predicted in `2087265`. Removing extra fetch also reduced
the contribution while losing the threshold entirely. The last column
uses a **different** [historical experiment](../../tests/hw_probes/slot_replay.md)
with two physical visits. MB106 still missed 13 of those 16 intervals.
The result supports isolating refresh placement from the video burst
in a future test. It gives no basis for disabling physical refresh.
All 64 position cells across these four selected builds are unresolved
on hardware. The 16 MB116 cells overlap the original position panel.

## Does the refresh result generalize?

In a retrospective check, pair all 72 historical equal-span builds
by changing only refresh. Each pair covers 16 comparisons. Turning
refresh off reduced the total absolute interval gap for 21 pairs
and increased it for 15. Across both fetch settings it also increased
the number of disagreeing verdicts from 396 to 502. Optimizing only
the total gap would hide these regressions.

| Extra fetch | Refresh | Sum of absolute gaps in Count units | Intervals touched / 288 | Disagreeing verdicts | Undecided |
|---|---|---:|---:|---:|---:|
| On | On | 712,721 | 9 | 198 | 2 |
| On | Off | 598,054 | 11 | 230 | 18 |
| Off | On | 689,921 | 1 | 198 | 0 |
| Off | Off | 638,670 | 0 | 272 | 0 |

These are repeated comparisons against the same two historical
visits. The `historical` output of `position_control_results.py`
reconstructs the table independently of the selected four builds.

## Reproduction

Run the following from `tests/hw_probes` to check the public reductions.

```sh
python3 -B position_paired.py
python3 -B position_loads.py
python3 -B position_control_results.py
python3 -B -m unittest test_position_effects test_position_paired
```

To rebuild locally from private inputs use the [scheduler](../../tools/timing_candidate/schedule.py)
and [bundle guide](../../tests/hw_probes/vipos_cross.md). Store runners as
`ROOT/bins/BUILD` and the original packaged runs under
`ROOT/tmp/qualified-BUILD-SPAN/RUN`. For each runner and span pass
`KIND SPAN RUNNER RUN ROOT/matched/KIND/BUILD-SPAN --bundle BUNDLE`
to `position_matched.py` for stub-plain, stub-observer and elf-plain.
Pass `--build ROOT` to `position_paired.py`. Challenges are paired only
within offline replays. Never reuse them for a physical visit.

Build MB116 from the original scheduler source with the trace patch
applied to the warm runner. Run `position_loads.py --build ROOT RUNNER
STUB STUB_OBSERVER ELF_PLAIN ELF_OBSERVER` with the four bundle paths.
The reduction retains the starting tick relative to the scheduled line,
initial event index and exceptions to the 41-cycle reference per run.
Each exception stores iteration, cycles and the event indices before and
after the target load. It omits raw snapshots and guest challenges.

For the three control builds run `position_controls.py ROOT KEY CORNER
--bundle BUNDLE` once per combination. Save stdout to
`ROOT/ctrlres/KEY-CORNER.json` and append the successful job name
`KEY-CORNER` once to `ROOT/ctrl-done`. Run
`position_control_results.py --build ROOT` to verify the private
manifests, logs and controls. Omit `--build` for the public scores
for both banks and observers in every corner.
