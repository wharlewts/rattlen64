# Moving the VI clock across a video row boundary

The closest row changes in the [three-window study](vi_transfer.md)
occur at **−5,503 and +5,990 ticks** of the model's 562.5 MHz clock.
The preceding tick in either direction leaves the observed service
history and guest sum unchanged. The largest change at the boundary
is a **346 CPU clock decrease** in the normal reporter for case 2926.

The search included all 48 non-sham combinations of three windows,
two continuous refresh schedules, two reporters and four guest delays.
These are minima for changing a video target row within that set while
keeping the entry half-line fixed. Other entry phases and geometries
remain open.

## Derivation

At the first setup load the VI is in half-line 81. For each active
video request, let `t` be the number of ticks at CPU dispatch since the
start of that half-line. The model chooses a source line using integer
division of `44 + floor(t / 17875)` by two. Each line occupies 640 bytes
and a bank row holds 2,048 bytes. The first tick targeting row `r` is

```text
T(r) = (2 × ceil(2048 × r / 640) − 44) × 17875
```

The adjacent backward and forward changes are `T(r) − 1 − t` and
`T(r+1) − t`. Until the first change, service costs and dispatch times
remain the same in the recurrence. We searched each active request
and retained every combination tied for the smallest shift in each
direction. We froze the [predictions](../../tools/timing_candidate/vi-boundary-plan.json)
at SHA-256 `ebad59373b49615311a11f5e3b67d2ee3b2f5255dbd6b0f1bdbaf3ab90804c3c`
before running the interventions.

## Results

Each row covers four guest delays. Load indices start at one.
The table shows the first change, the number of differing bank 3
observations among 4,096 fills, and the signed measured CPU clock effect.

| Schedule and case | Reporter | Entry shift | First change | Bank row | Changed samples | Guest Δ |
|---|---|---:|---|---|---:|---:|
| 11, 2926 | normal | −5503 | measured 1396 | 16 → 15 | 28 | −346 |
| 11, 2906 | normal | −5503 | measured 1405 | 16 → 15 | 18 | −16 |
| 00, 2926 | silent | +5990 | setup 446 | 9 → 10 | 34 | +8 |

Both negative cases dispatch slot zero at tick 1,078,002. A shift of
−5,502 leaves it at 1,072,500, the first tick of row 16. One tick
earlier selects row 15. The positive case dispatches slot eight at
351,510 and reaches row 10 at 357,500. One tick farther across each
boundary gave the same measured effect. In 11/2926 with zero guest
delay, the recurrence attributes −1,755 ticks to refresh, −180 to
video transfer, −90 to row cost and −51 to alignment. The net change
is −2,076 ticks. Thus most of the change follows later arbitration.

All [48 checks](../../tools/timing_candidate/vi-boundary-result.json)
matched the service and open-row digests, first divergence, changed
count and guest sum. All 12 zero shifts repeated the earlier trace and
guest log after removing the new row observations. Zero unresolved
model comparisons.

The intervention deliberately changes the VI accumulator once, before
the first setup load. The negative arms rewind its phase from 9,774–9,792
to 4,270–4,290 ticks. The positive arms reach at most 16,155. All remain
in half-line 81. The encoded operand is the signed shift plus 8,192.
Neither the addition nor the subtraction wraps or truncates in these
runs. Step, CPU cycle and master tick increased strictly across the
12,288 sampled points per run. Bank 3 rows were nondecreasing across
all 4,096 fill completions per run. This synthetic phase discontinuity
has no established physical analogue.

Scope is warm model I_boot, NTSC, 8 MiB, no controller input, pipeline
mode, same-image primer, up to 50 million steps per leg and 120 seconds
per invocation. Only the warm leg was scored. The earlier
[transfer plan](../../tools/timing_candidate/vi-transfer-plan.json)
pins the ROM SHA-256 values and challenge digest. Each case uses the
third matched challenge for its reporter. No hardware runs or new
axioms. Timing stays UNPINNED and the 576 physical position cells
remain unresolved.

## Reproduction

```sh
python3 -B tests/hw_probes/vi_boundary.py | cmp - tools/timing_candidate/vi-boundary-plan.json
python3 -B tests/hw_probes/vi_boundary_check.py
python3 -B -m unittest discover -s tests/hw_probes -p test_vi_boundary.py
```

For private replay, use the original transfer images and controls,
apply [the boundary patch](../../tools/timing_candidate/vi-boundary.patch)
to the second marker sources and build 00 and 11. Supply a fresh
private output directory.

```sh
cd tests/hw_probes
python3 -B vi_boundary_check.py --images "$IMAGES" --runners "$BOUNDARY_RUNNERS" \
  --controls "$TRANSFER_OUT" --output "$OUT" --workers 4 > "$PRIVATE_REPORT"
cmp "$PRIVATE_REPORT" ../../tools/timing_candidate/vi-boundary-result.json
```
