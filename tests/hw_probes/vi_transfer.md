# Does the guest delay still move a refresh in other video windows?

**No measured load gained a refresh tie in these three windows.** The
largest change was **+19 CPU clocks** in case 2905. The cause in the model
was a video transfer at the last midpoint. The +115 clock jump in the
[earlier guest test](vi_delay.md) remains specific to one artificial
switch between refresh schedules.

We selected 2926 (the adjacent left-aligned window) and both narrower
positions 2905 and 2906 before collecting controls. All three use CPU
bank 2, VI bank 3, and the same 2,048-iteration conflict loop. We kept
only continuous schedules. Schedule 00 refreshes at slot zero, and
schedule 11 refreshes at the line anchor. The ROM layout in each pair
is fixed across delays.

These are offline warm model runs in I_boot, NTSC, 8 MiB, pipeline
timing, no controllers. Each invocation has a same-image primer and
a synthetic warm entry, up to 50 million steps per leg and 120 seconds
in total. Only the warm leg is scored. The [frozen plan](../../tools/timing_candidate/vi-transfer-plan.json)
records image and executable SHA-256 values and the challenge-set
digest. No hardware runs or new axioms. Timing stays UNPINNED.
All 576 existing physical position cells remain unresolved.

## Predicted and observed result

There were 36 zero controls, three challenges for each image and two
schedules. We froze plan SHA-256
`ad0092b9746fc24b0576593183d6d927b7ada9070ab1d2b278b6f88e412e00d5`
before running delays one through three and the masked sham (four).
[All 144 held cases](../../tools/timing_candidate/vi-transfer-result.json)
matched the predicted entry step and clocks, service seed, 8,192
normalized snapshots per run and guest sum. Earlier waits, primer
length, and guest visits matched their paired controls. All 36 shams
repeated the full trace and guest log byte for byte. Zero unresolved
model comparisons. The repeats check challenge dependence and do
not provide independent silicon observations.

| Case | Window | Schedule | Reporter | Zero sum | Δ one NOP | Δ two NOPs | Δ three NOPs |
|---|---|---|---|---:|---:|---:|---:|
| 2926 | 480 left | 00 | both | 102262 | −2 | −3 | −3 |
| 2926 | 480 left | 11 | normal | 102323 | −8 | −9 | −9 |
| 2926 | 480 left | 11 | silent | 102338 | −2 | −3 | −3 |
| 2905 | 320 right | 00 | both | 101999 | +19 | +18 | +18 |
| 2905 | 320 right | 11 | normal | 101840 | +1 | 0 | 0 |
| 2905 | 320 right | 11 | silent | 101894 | +1 | 0 | 0 |
| 2906 | 320 left | 00 | both | 101474 | +1 | 0 | 0 |
| 2906 | 320 left | 11 | both | 100485 | +1 | 0 | 0 |

### What crossed a boundary

- In 2905 under 00, measured load 11 in the normal reporter and 12
  in the silent reporter arbitrate 18 ticks before the fifth video
  midpoint. One NOP changes rounding on the way to the request. Each
  load now ties the midpoint and absorbs 99 transfer ticks plus three
  rounding ticks. Two other measured loads contribute six rounding
  ticks apiece. The total difference is 114 ticks, or 19 CPU clocks.
  Setup refresh waits fall by 126 ticks outside the measured sum.
- In 2906 under 00 the normal reporter has five exact refresh ties
  on measured loads 697, 837, 1211, 1585 and 1959. The silent reporter
  has each tie one iteration later. All delay arms preserve the same
  ties. One NOP adds six measured rounding ticks.
- In 2926 under 11, one NOP in the normal reporter saves 45 ticks of
  net video row cost and three of rounding. The net refresh cost is
  unchanged even though individual refresh waits move between loads.

### Independent checks and sensitivity

The [second recurrence](vi_transfer_model.py) derives midpoints from
the window endpoints and schedules service in nine-tick memory clocks.
It agrees with the 96 earlier service runs and 160 earlier phase
interventions. Independently, the original split binaries reproduced
all 60 guest outputs and full traces on the third challenge after
removing the new seed line. The aggregate digest was
`82d89b925c9404fe379847f1f7fc545e8760d9cc5b8a8a6151d0677d6a05934f`.
Both binaries share the same underlying model.

We then perturbed the recurrence alone on each of 48 schedule, image
and delay combinations, excluding the sham. Each shift of the line
anchor by −9, −1, +1 or +9 ticks changed the service digest and guest
sum in all 48 combinations. Shifting the VI accumulator alone by any
of the same four values changed neither in any combination. This
sensitivity is local. The panel does not identify small VI clock errors.
For a next test, choose a setup load near a video row transition and
freeze the predicted effect of shifting the VI clock across that
boundary before inspecting the implementation.

## Reproduction

```sh
python3 -B tests/hw_probes/vi_transfer_check.py
python3 -B tests/hw_probes/vi_transfer_stress.py
python3 -B -m unittest discover -s tests/hw_probes -p test_vi_transfer.py
```

For fresh controls, build 00 and 11 as in the [first delay test](vi_delay.md).
Keep those binaries and apply [the second marker patch](../../tools/timing_candidate/vi-transfer.patch)
to each seed runner source. Name the resulting executables 00 and 11.
Use new private directories and preserve the plan hash before the held
runs. New challenge-specific hashes and step counts will differ.

```bash
cd tests/hw_probes
make -f Makefile -f Makefile.vitransfer BUILD_DIR="$IMAGES" vitransfer-images
inputs=("$IMAGES" "$SEED_RUNNERS" "$SECOND_RUNNERS" "$OUT")
python3 -B vi_transfer_run.py "${inputs[@]}" --workers 4
python3 -B vi_transfer.py "$OUT" > "$OUT/plan.json"
sha256sum "$OUT/plan.json" > "$OUT/plan.sha256"
python3 -B vi_transfer_run.py "${inputs[@]}" --workers 4 --held
sha256sum -c "$OUT/plan.sha256"
python3 -B vi_transfer_check.py --build "$OUT" --fresh-plan "$OUT/plan.json" > "$OUT/results.json"
python3 -B vi_transfer_run.py "${inputs[@]}" --reference "$SPLIT_RUNNERS" --workers 4
```
