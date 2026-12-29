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
