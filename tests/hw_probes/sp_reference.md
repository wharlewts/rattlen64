# The five missing SP reference signatures

**The first timed RAM read coincided with a video transfer in all
five cases.** It cost 50 CPU clocks in the model. The corresponding
read took 33 clocks in every matched control. The [frozen origin
classifier](sp_skip.md) still has five abstentions. This analysis
explains the observed delay without adding a new classification rule.

## Comparison

For each abstention, replay the same gap, initial command, pre-loop
padding, challenge and model origin under four conditions. Keep both
clock and status observers. The controls are matched comparisons,
with some repeated inputs across groups.

| Comparison | First timed RAM read | Exposed video wait | Unclassified |
|---|---:|---:|---:|
| Original overlap, normal | 50 clocks | 99 ticks | 5/5 |
| Same image, wait-first | 33 clocks | 0 | 0/5 |
| Same branch, overlap silent | 33 clocks | 0 | 0/5 |
| Zero-skip branch, overlap normal | 33 clocks | 0 | 0/5 |

The [passive patch](../../tools/timing_candidate/sp-reference.patch)
reads state without issuing extra device accesses. Across 40 replays,
the original reference words, guest steps, issue residues, early bits
and queue trace digests reproduced exactly. Every clock/status pair
had matching instruction timing. The [reduced observations](sp-reference-results.json)
retain entry CPU cycle modulo six, ticks since line start, next event
slot, Count half phase at the first Count sample, instruction durations
and event positions after the four RAM reads. Absolute clocks and
register dumps remain private.

## From a video burst to the missing signature

The setup sequence, including three cache fills of six CPU clocks
each and the 41-clock pre-read at 0x80000d1c, took the same time in
all runs. No pending writes or carried bus waits were present at
the RAM loads. The pre-read opened bank 7 row zero. All three timed
RAM reads hit that row. The observer reads Count four times, with
a DP read and a RAM read between each successive pair.

The five exceptional entries had the same normalized state. At the
first timed RAM read (0x80000d2c), the model clock was 10,858 ticks
past line start. Slot 3 was due at tick 10,908. Rounding its deadline
to the next memory clock placed it at exactly the CPU arbitration
tick, 57 ticks after issue. The active video request hit bank 1 row
18, holding the shared bus for 99 ticks. No refresh was due. With
CPU clock rounding that added 17 CPU clocks. The next RAM read took
one additional clock from alignment, with no second video wait.

The [reconstruction](sp_reference_check.py) reproduces all observed
durations and Count and DPC_CLOCK deltas, with zero unexplained
comparisons. Removing just the modeled video service in a post-hoc
calculation yields the previously recognized signature.

| Model calculation | Count deltas | DPC_CLOCK deltas |
|---|---|---|
| Observed video service | 37, 29, 30 | 72, 16 |
| Same entry, video service omitted | 29, 28, 30 | 60, 16 |

The counterfactual is arithmetic only. The silent build has a different
initial state, and does not implement that exact counterfactual.

## Implications for a future lab design

Retain all reference intervals and the complete SP response vector.
Record the actual VI mode, window and phase around the reference.
A future qualified guest could repeat the reference with an independently
scheduled active-video window and a blanked control, keeping the same
reporter and measured code. Include an observer-cost control and
compare only matched reset conditions. Keep out-of-domain intervals
as abstentions. Matching a model origin on physical hardware is not
established. Existing [visit gates](../../docs/validation/next-visit.md)
remain in effect.

This is a diagnostic subset selected after scoring. It does not
estimate the incidence of video interference. Scope is the phase-6
[branch panel](sp-skip-plan.json) with its pinned image SHA-256s,
ordinal 23, pipeline, synthetic warm I_boot, same-image primer, 8 MiB
NTSC, no controllers, 50 million steps per leg and 120 seconds per
invocation. Only the warm session is scored. No hardware runs or new
axioms. Timing stays UNPINNED. All 38 common historical misses and
the three colliding physical observations remain unresolved.

## Reproduction

Use the first two commands for public verification. For private
replay, apply the reference patch to each phase-6 warm runner from
the branch test. Keep the raw intermediate file private.

```sh
python3 -B sp_reference_check.py
python3 -B -m unittest test_sp_reference
python3 -B sp_reference.py "$CARRY" "$P6" "$W6" > "$PRIVATE"
python3 -B sp_reference_check.py --build "$PRIVATE" | cmp - sp-reference-results.json
```
