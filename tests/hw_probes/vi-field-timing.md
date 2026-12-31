# CPU and COP1 timing across an NTSC VI field

The two pinned Peter Lemon NTSC timing ROMs fail all 82 exact comparisons in both execution modes. The original tests count instructions in a tight loop while VI_CURRENT advances from 0 to 512. Earlier 64-iteration tests with scanout disabled matched 114 isolated arithmetic controls exactly. A full-field measurement needs both the elapsed time and the number of completed instructions to tell VI cadence errors from CPU-side stalls. [Original fixtures](../../tools/external_suites/timing_roms_analysis.md) [Short-loop console results](cop1-vi.md)

## Reproduce the measurements

Both discovery profiles configure the fixture's 640×480, 32-bit, interlaced NTSC display. They record the iteration total and elapsed CP0 Count for ADDU, ABS.D, and DIV.S with an in-place zero dividend and divisor +1. Their measured loops retain the original instruction, VI load, SYNC, VI-dependent branch, and delay-slot increment. Count is read outside that five-instruction loop. The probe runs two observations per operation and arm before invoking the recorder.

- `next_vi_field_timing` compares the original scanout with VI_CTRL pixel type cleared. A bounded preflight requires the intact current values 0 and 512 to appear in that order. An arm skipped by the preflight is reported as JSON `null`.
- `next_vi_field_timing_geometry` compares the original scanout with an empty vertical active interval and with H_SYNC changed to 3101. The timing arm changes the two matching H_SYNC_LEAP values as well. The geometry profile uses the same measured machine code as the first profile.

Build each bundle to a fresh directory using a local libdragon boot reference and license. Replay on the warm-primer runner using the same ROM bytes as the console. For a new control, collect one warm console pilot and run `qualify` before scheduling repeats. Qualification verifies bundle identity, boot mode, capture window and frame integrity, and complete positive timing samples in every arm. Pass `--silent` if the pilot uses the silent image. Keep the JSON with the pilot capture. Exit 0 means the pilot can proceed to repeat trials, exit 1 identifies a skipped control in `skipped_arms`, and exit 2 reports invalid or incomplete evidence. The original pixel-type-cleared arm exits 1 on the measured console. Use the geometry bundle for a control with a complete timing window.

After qualification, count the pilot toward the three independent warm captures for its observer image. Collect three captures for each observer and give the audit the three normal captures first, then the three silent captures. All replay, qualification and audit commands operate on local files.

```sh
probe=tests/hw_probes/vi_field_timing.py
python3 -B "$probe" build "$LIBDRAGON_ROM" "$LIBDRAGON_LICENSE" "$BUNDLE"
python3 -B "$probe" replay "$WARM_RUNNER" "$BUNDLE" --warm
python3 -B "$probe" audit "$BUNDLE" "$N1" "$N2" "$N3" "$S1" "$S2" "$S3"

python3 -B "$probe" --geometry build "$LIBDRAGON_ROM" "$LIBDRAGON_LICENSE" "$GEOMETRY_BUNDLE"
python3 -B "$probe" --geometry replay "$WARM_RUNNER" "$GEOMETRY_BUNDLE" --warm
python3 -B "$probe" --geometry qualify "$GEOMETRY_BUNDLE" "$GN1" > "$PILOT_RECEIPT"
# After qualification exits 0, collect GN2, GN3, GS1, GS2 and GS3.
python3 -B "$probe" --geometry audit "$GEOMETRY_BUNDLE" "$GN1" "$GN2" "$GN3" "$GS1" "$GS2" "$GS3"
```

## Console and model results

All six warm console captures of the first pair completed. Each observer variant reproduced the original ADDU target (56,091) and ABS.D target (56,095) in at least one observation. The shortened DIV.S probe ran 39–46 iterations below the original target of 55,993, so the probe does not fully reproduce that row.

| Active scanout | Original ROM target | Console iterations | Console Count | Pipeline iterations |
| --- | ---: | ---: | ---: | ---: |
| ADDU | 56,091 | 56,091–56,094 | 762,658–762,669 | 56,432–56,434 |
| ABS.D | 56,095 | 56,091–56,095 | 762,662–762,666 | 56,432–56,433 |
| DIV.S, +0 ÷ +1 | 55,993 | 55,947–55,954 | 762,660–762,678 | 56,432–56,433 |

The warm pipeline reports 761,847–761,860 Count across the active scanout measurements. Legacy mode consistently reports 60,948 iterations and 304,744 Count. The console did not reach both required current values during the bounded preflight with the pixel type cleared. The model continued to advance through the measurement window. Those skipped observations establish a control difference. They provide no measurement of how pixel type affects the loop cost.

The console active window is 798–831 Count ticks longer than the pipeline interval, using the extrema across all operations and samples. Its loops still complete fewer iterations. The recorded timings give about 27.19 CPU clocks per ADDU or ABS.D iteration and 27.26 clocks per DIV.S iteration on this console, versus 27 in the pipeline. Changing the field period alone would increase the iteration count in the pipeline.

The pipeline currently advances one VI timing unit per CPU cycle with a fixed 2,976 CPU cycles per half-line at V_SYNC=525. For the 512-half-line window that predicts 761,856 Count ticks. Interpreting H_SYNC=3093 as an inclusive terminal count predicts `128 × 3094 × 93,750,000 / 48,681,812 = 762,666.764` Count ticks. This agrees with the console span within the observation jitter. Using 3093 video clocks predicts 762,420.265 ticks. The geometry pair independently tests the prediction by altering H_SYNC and measuring the change.

The exact Peter Lemon results remain open. The short arithmetic controls and the active window measurement give independent constraints for any future timing change. A candidate needs to match the cadence without changing isolated arithmetic, then account for the additional loop cost. [Console and model receipt](../../docs/validation/vi-field-timing.json)

## Geometry contrast

All six warm geometry captures passed the same audit. Emptying the vertical active interval kept Count in the original range and let ADDU and ABS.D complete about 394 additional iterations. DIV.S gained about 535 iterations and finished within three iterations of the integer and ABS.D loops. This ties most of the extra loop cost to the configured active interval. The probe does not identify the individual bus transactions responsible.

| Arm | Console Count across all operations | ADDU iterations | ABS.D iterations | DIV.S iterations |
| --- | ---: | ---: | ---: | ---: |
| Original scanout | 762,658–762,678 | 56,091–56,094 | 56,091–56,095 | 55,946–55,955 |
| Empty V_VIDEO interval | 762,657–762,672 | 56,486–56,487 | 56,486–56,487 | 56,484–56,485 |
| H_SYNC / LEAP 3101 | 764,629–764,646 | 56,222–56,225 | 56,224–56,225 | 56,105–56,106 |

The H_SYNC and matching LEAP change increased Count by 1,951–1,988 ticks across the observed extrema. The inclusive-period prediction for 3101 is 764,638.753 ticks, or 1,971.989 more than at 3093. All three arms of the pipeline geometry replay stayed within 761,847–761,862 Count and 56,432–56,434 iterations. Legacy mode remained at 304,744 Count and 60,948 iterations.

The current VI state machine stores H_SYNC and LEAP for register readback, and its scanline update takes the period from V_SYNC alone. The update's contracts pin the integer cadence and define the accumulated phase in those units. A replacement needs a fractional NTSC video-clock phase in the timed path and equivalent wrap and interrupt-crossing guarantees. The active-interval cost needs a separate service or contention measurement before adding CPU stalls. The captures are pinned in the receipt as discovery data, and the repair wave leaves the core timing implementation unchanged. [VI state machine](../../crates/vi_ai/src/vi.rt) [Pinned measurements](../../docs/validation/vi-field-timing.json)
