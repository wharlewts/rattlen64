# Offline replay of the VI equal-span comparisons

Compare two experimental runner builds with [visit 1](../../docs/validation/hourly-iso.json)
and [visit 2](../../docs/validation/hourly-geometry.json) independently.
Use only the hardware rows of the archives. The same physical image pair
for each span must appear in both visits and both runner reports.

## Reproduce

From the repository root, provide the four full JSON outputs of
`viiso_study.py SPAN model RUNNER BUNDLE --warm --repeat 3`. The order
is bin-warm 160, bin-warm 240, drain-0 160, drain-0 240. The report can
then be checked using only that file, these scripts and the public archives.

```sh
h=tests/hw_probes
python3 -B "$h/geometry_replay.py" "$BIN160" "$BIN240" "$DRAIN160" "$DRAIN240" > "$OUT"
python3 -B "$h/geometry_replay.py" --verify "$OUT"
(cd "$h" && python3 -B -m unittest test_geometry_replay test_viiso_evidence)
```

The reducer pins both runner hashes and both archive hashes. Each model
input must identify 12 distinct nonce challenges and three samples per
observer and mode. It verifies these reported counts, scope, ROM identities,
all 128 decoded fields, step limits, digests and original contrast scores.
The output retains each distinct model vector once, keyed by the SHA-256
of its 128 big-endian words. Each pair in `evidence.series` gives that
digest and the corresponding step count in original sample order. This
allows independent decoding of control failures and repeat variability.
The verifier checks internal consistency. It cannot authenticate private
transports or prove the provenance of the inputs.

## Interpretation

Scope is warm 8 MiB `I_boot` with no controller input. Each model leg
allows 50 million instructions. Physical observations cover the same
16 measurement loops per sample as the [registered study](viiso.md).
The report lists all four ROM hashes in normal then silent order per
span. No new axioms apply. Timing remains UNPINNED and all eight
pipeline interaction cells per runner per visit remain physically
unresolved. These comparisons do not enter fixed regression totals.

* Each controls array gives the original decoder's failure count for
  each reset. Hardware arrays order the three normal samples before the
  three silent samples. Default mode checks the decoder's fixed Count
  controls. Only pipeline mode enters timing comparisons.
* Each cell fixes span, observer and CPU bank. `bounds` and `gaps` use
  the order wide, narrow, interaction. Wide and narrow each subtract
  the other-bank Count sum from the same-bank sum. Interaction subtracts
  narrow from wide. `paired` keeps the three model interactions in order.
  Conservative bounds span all 81 possible choices of the four inputs.
  Model and physical reset ordinals have no imposed pairing.
* A signed gap is the nearest model endpoint minus the nearest hardware
  endpoint for disjoint intervals. Overlap or touching gives zero.
  A failed control in the corresponding three samples suppresses the
  comparison and gives null gaps. `disjoint` counts nonzero gaps.
* Each visit counts interaction verdict disagreements under the frozen
  ±256 Count threshold. A verdict requires a wholly positive, wholly
  negative or wholly inside-band interval as defined in the study.
  `undecided` includes unresolved verdicts and invalid controls. A zero
  mismatch count alone never establishes timing accuracy.

## Horizontal window diagnostics

The [single-step check](../../tools/timing_candidate/vibus/src/main.rt)
shows that four active register pairs give the same bus-free time
within each of 24 synthetic conditions on both timing candidates.
This led to two exploratory slot limits on the overlap candidate,
phase zero with the lane guarantee. Both leave event zero alone and
accept at most ten further events per active line.

* [Width](../../tools/timing_candidate/width.patch) permits one slot per
  64 displayed pixels, rounding up. At 160 the wide and narrow counts
  are 10 and 5. At 240 they are 10 and 8.
* [Span](../../tools/timing_candidate/span.patch) permits one slot per
  32 nominal source pixels, rounding up. Each 160 window gets 5 slots
  and each 240 window gets 8. Both experiments retain the original
  spacing and address calculation. Neither models filter taps.

[Recorded vectors and results](../../tools/timing_candidate/windows.json)
cover 48 warm model legs with the same scope and bounds as above.
All controls passed. Each historical visit gives the same verdict counts.

| Rule | Matched verdicts | Wrong | Undecided | Overlapping interaction intervals |
|---|---:|---:|---:|---:|
| Fixed slots | 0 | 8 | 0 | 0/8 |
| Width | 8 | 0 | 0 | 0/8 |
| Span | 1 | 6 | 1 | 0/8 |

Width gets the direction right but overshoots every 160 interaction
and undershoots every 240 interaction. Across both visits the nearest
endpoints differ by +1,376 to +1,775 and −1,655 to −875 Count ticks
respectively. A single positive multiplier on the predicted interaction
cannot correct both. All eight cells per visit and variant remain
unresolved. The two visits were known during design. Neither patch
is proved or part of the release model. Timing stays UNPINNED.

For each diagnostic, start with a separate scratch checkout following
[the overlap build](../../tools/timing_candidate/README.md#reproduce-in-an-empty-scratch-directory).
Apply exactly one window patch and then
`git apply tools/external_suites/warm-entry.patch`. Build the release
runner in tools/nemu64_runner. Collect the four model reports as above.
The window comparison pins separate runner hashes.

```sh
h=tests/hw_probes
python3 -B "$h/geometry_replay.py" --windows "$WIDTH160" "$WIDTH240" "$SPAN160" "$SPAN240" > "$OUT"
python3 -B "$h/geometry_replay.py" --windows --verify tools/timing_candidate/windows.json
```
