# What can the guest learn about the model's SP timing?

**The RAM and clock readings identify the simulator's hidden starting
tick on 96 of 96 matched comparisons.** Count alone identifies 12.
This is a test of the model's separate timing origins. The 38 common
historical misses and the three differences on identical recorded
trajectories remain unresolved. The old physical images never recorded
this reference. Keep this observer offline.

## Why add an uncached read?

In the [earlier test](spref.md), model phase was given to both
classifiers. DPC_CLOCK deltas added no correct predictions. Here both
classifiers must infer phase. Ordinary DP reads in the overlap build
align to CPU cycle residue. An uncached RDRAM read also depends on
the starting value of a separate 562.5 MHz tick. The guest can
observe their *relative* alignment without knowing either absolute
counter origin. This property of the model need not hold on silicon.

The [protocol](spram-plan.md) froze seven reference words and the
method before scoring. An offline enumeration of 4,096 layouts found
a sequence with 15 joint signatures over 18 entry states. Every
predicted joint signature identifies one model origin. Five Count-only
signatures allow more than one origin. Three Count keys split in the
observed panel. This search covers the stated layouts and timing
assumptions only.

The [handwritten sequence](probes/spram.inc) pre-reads an aligned
word in bank 7, then interleaves three more reads into the prior
observer. The two arms differ only at the low byte of the DPC load
immediates at 0x80000d28, 0x80000d3c and 0x80000d44. Each treatment
uses all four original resident schedules, normal and silent, at
0x80001788 for the timed SW and 0x8000188c for the early Cause
read. CPU interrupt delivery stays disabled. There is no handler
entry measurement.

## First transfer test

Use [the old per-phase templates](spref-followup.json) unchanged.
Count and clock classifications use only deltas in the seven guest
words, never the status-arm result or the starting tick label.
Use the label afterwards to check the inference. Give an answer
only if every compatible template agrees at this absolute trial.

| Clock-arm SP targets | Count correct / wrong / abstain | Joint correct / wrong / abstain |
|---|---:|---:|
| Repeat | 1,637 / 0 / 667 | 2,296 / 8 / 0 |
| Swap, separate transfer | 1,695 / 0 / 609 | 2,304 / 0 / 0 |
| Margin | 2,304 / 0 / 0 | 2,304 / 0 / 0 |
| Tail | 2,304 / 0 / 0 | 2,304 / 0 / 0 |
| Total | 7,940 / 0 / 1,276 | 9,208 / 8 / 0 |

**Reject the initial decision rule.** Every extra answer was at
gap 18. Of 836 additional ACK predictions, eight were wrong. All
440 additional assertions were correct. The errors were the first
repeat ACK in all eight phase-zero clock runs. Its store issue residue
moved from 3 to 0, changing the model response from new to old. The
first margin and tail stores changed the same way, without changing
their responses. No later residue changed in this comparison. The
controller and clock arms agreed on all 96 pairs, including Count,
resident words and full snapshot digests. The comparison with old
templates is a different test from that paired check.

## Fresh carryover test

The [second protocol](spram-carry-plan.md) froze three treatments
after the first result. Add 0, 1 or 2 NOPs after the last Count
sample, covering a three-CPU-cycle alignment period. The alternative
rule uses only Count for trial zero and the joint signature for all
later trials. It may abstain even when the clock key is unique. Use
four new ordinal inputs, unchanged templates and the same denominators
in each treatment. No favorable pad was selected.

| NOPs | Count correct / wrong / abstain | Joint correct / wrong / abstain | Alternative correct / wrong / abstain |
|---:|---:|---:|---:|
| 0 | 8,056 / 0 / 1,160 | 9,208 / 8 / 0 | 9,176 / 0 / 40 |
| 1 | 8,056 / 0 / 1,160 | 9,216 / 0 / 0 | 9,176 / 0 / 40 |
| 2 | 7,998 / 0 / 1,218 | 9,208 / 8 / 0 | 9,174 / 0 / 42 |

The 288 matched pairs passed all observer checks. The joint key
identified the hidden model origin in all 288. Count alone identified
44. The alternative rule met the numerical criterion at each padding
and separately on swap. For swap it gave 2,282 correct, zero wrong
and 22 abstentions on 2,304 targets per treatment. Count alone gave
1,666 correct and 638 abstentions. The all-trial joint rule failed
again. The eight repeat errors returned with no padding. Two NOPs
moved the eight errors to the first swap ACK.

**The first-trial-only residue hypothesis failed.** The earliest
counterexample is repeat, normal input 15, phase 6 with one NOP.
The second timed store moved from residue 0 to 6. Residues differed
through zero-based trial 3 across padding treatments. In this panel
those later differences preserve the old bit at gap 18 and do not
change any later observation. The model calculation in
[sp_window](sp_window.md) uses residue 3 for a new bit at gap 18.

The joint signature now gives a useful model-side diagnostic when
the simulator phase label is hidden. The success of the conservative
rule still leaves 122 abstentions, all ACKs at gap 18. No score
establishes physical phase, a classifier for within-phase variation,
or an explanation of the late SP misses. Keep the
[visit gates](../../docs/validation/next-visit.md) in place.

## Scope and reproduction

Both panels use synthetic warm I_boot with NTSC 8 MiB, no controller,
same-image primer, 50 million step ceiling per leg and 120 s per process.
The three overlap runners are those of the [SP queue experiment](sp_queue.md).
Their initial tick origins are 0, 3 and 6. No new proof assumptions or
physical measurements apply. Timing remains UNPINNED. Repeated inputs
pair treatments offline only. See [initial receipt](spram-results.json)
and [carryover receipt](spram-carry-results.json) for complete image and
runner SHA-256s, strides of the captured store residues, step counts,
reference words, resident differences and hashes of 480 snapshots per leg.
Image digest order is schedule (repeat, swap, margin, tail), then clock
before status, then normal before silent within each arm. Label fields
are origin, schedule index, silent flag, challenge ordinal, status flag.
In the second receipt variant order is 0, 1 and 2 NOPs. The programs
retain the original seven-word profile format and cold metadata
suppression. No new default platform image is registered.

Run these commands in this directory. The first four require only Python.
The last uses the cross toolchain and checks all 48 linked images.

```sh
python3 -B spram.py design
python3 -B spram.py score
python3 -B spram_carry.py score
python3 -B -m unittest test_spref test_spram
make -s -j4 spram-images
```

For full regeneration supply the private licensed packaging inputs
and existing queue runners. Use new output directories. Keep generated
images, packaging inputs and any raw logs private.

```sh
python3 -B spram.py build "$FIRST" "$REFERENCE" "$LICENSE"
python3 -B spram.py model "$FIRST" "$P0" "$P3" "$P6" | cmp - spram-results.json
python3 -B spram_carry.py build "$SECOND" "$REFERENCE" "$LICENSE"
python3 -B spram_carry.py model "$SECOND" "$P0" "$P3" "$P6" | cmp - spram-carry-results.json
```
