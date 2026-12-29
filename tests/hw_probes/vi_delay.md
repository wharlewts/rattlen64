# One extra guest instruction can move a refresh into the measurement

In the silent 10 diagnostic model, **one added guest NOP raises the
case 2925 sum by 115 CPU clocks**. The same change in the normal reporter
adds one clock. The large jump is specific to this split between refresh
schedules and this image layout. In the continuous schedules (00 and 11),
the largest absolute change across both reporters was two clocks.

This is the [service study](vi_service.md)'s guest-delay follow-up.
Scope is NTSC, 8 MiB, I_boot, no controller input, timed pipeline, 50
million steps per primer and warm leg, 120 seconds per invocation.
A same-image primer reaches EMUX exit before synthetic warm reentry.
Only the warm leg is scored. The [plan](../../tools/timing_candidate/vi-delay-plan.json)
records the SHA-256 of each offline stub image and model executable.
The intervention uses one word in a sparse private cartridge extension.
No hardware runs or new axioms. Timing stays UNPINNED. All 576 existing
physical position cells remain unresolved. This experiment changes the
guest layout and supplies no silicon evidence for any schedule.

## Paired controls and predictions

The guest keeps the span-240 kernel, measured loop PC, warm-up and 2,048
iterations. One branch after the warm-up redirects to a new gate in
[handwritten MIPS](probes/vi_delay.inc). Other visits bypass the delay.
Only the warm 2925 gate reads a parameter at cartridge offset 0x03f00fc8
after the challenge. Its low two bits select zero through three NOPs.
The indirect branch and all destinations share one I-cache line. Both
scratch registers clear before the loop. All arms for a given reporter
share one linked image. The zero control includes the entire gate cost.
The [word checker](check_vi_delay.py) checks the original kernel with
the single branch substitution and every gate word. An independent
small interpreter exercises all 16 return addresses, cold, warm and two
invalid reset bytes, parameters 0–4 and all bits set.

The first schedule bit selects the history through the phase wait, the
second selects refresh placement thereafter. Zero means the original
slot, one means the line anchor. We ran 24 zero controls across four
schedules, two reporters and three fresh challenges per reporter. Initial
instruction counts varied with challenge, so each treatment reuses its
own control's challenge. The control clocks and service histories agreed
within each schedule and reporter.

Before running the other arms, we froze the plan at SHA-256
`d2e86c22ac32eb49f5dad1fb1bcc463183e684cedeb37941028762da1bfd184a`.
Each NOP advances one guest step and CPU clock, adding six ticks to both
the model clock and VI accumulator. Absolute service deadlines stay
fixed. We rebase to the preceding multiple of 18 ticks, advance Count
according to CPU parity, and predict the hash of all 8,192 normalized
before/after snapshots plus the guest sum. No per-arm fitting.

| Schedule | Reporter | Zero sum | Δ one NOP | Δ two NOPs | Δ three NOPs |
|---|---|---:|---:|---:|---:|
| 00 | both | 100952 | +1 | 0 | 0 |
| 01 | both | 100528 | −2 | −3 | −3 |
| 10 | normal | 100952 | +1 | 0 | 0 |
| 10 | silent | 100940 | +115 | +114 | +114 |
| 11 | normal | 100450 | +1 | 0 | 0 |
| 11 | silent | 100450 | −1 | −2 | −2 |

All [96 held model runs](../../tools/timing_candidate/vi-delay-result.json)
matched the entry clocks, step, seed, normalized trace digest and guest
sum. The prefix through the previous waits, primer step count and first
four guest visits matched the corresponding controls. Parameter four
masks to zero. All 24 such shams reproduced the complete trace and log
byte for byte. Zero unresolved comparisons. These are paired deterministic
checks. They do not estimate a population frequency.

A separate run with the original split binaries on the third challenge
per reporter reproduced the entire guest output and trace after removing
the new VISEED line in 40/40 comparisons. The aggregate comparison digest
was `59f47c2905c1061ff2866d1094882980278ad7d368ceb4b9254a26f980fb22e5`.
The two binaries share the same timing implementation. The independent
timing calculation is the Python service recurrence.

## Why load 66 matters

In the silent 10 control, measured load 66 arbitrates at tick 49734,
18 ticks before the slot-zero deadline at 49752. The bus remains occupied
until 49833. Setup load 67 then sees 135 ticks of refresh and 99 ticks of
video transfer. One NOP changes earlier clock rounding. Measured load
66 now arbitrates at 49752, where the model services the due refresh
first. This load absorbs 486 refresh, 99 transfer and three rounding
ticks, or 98 extra CPU clocks. Setup 67 then waits for neither event.

Across the full loop 57 setup and 47 measured costs change. Only measured
costs enter the guest sum. Their differences total +657 refresh ticks,
zero net transfer or video row cost and +33 rounding ticks. Dividing by
six yields +115 CPU clocks. A useful next test would move the intervention
to a second visit selected before timing inspection to see whether this
same tie mechanism is reachable under a continuous schedule. Avoid using
the artificial 10 split as a physical target.

## Reproduction

From the repository root, the public check uses the reduced plan and
observations. It does not require cartridge images or private challenges.

```sh
python3 -B tests/hw_probes/vi_delay_check.py
python3 -B -m unittest discover -s tests/hw_probes -p test_vi_delay.py
```

For a fresh private model panel, follow the [runner build](vi_service.md#reproduction)
through the first observer patch. Name its executables viphase00 through
viphase11, and the originals splita00 through splita11. Use new absolute
private paths. Preserve the plan hash before running the held arms.
Challenge-specific instructions and digests will differ on a fresh run.

```sh
cd tests/hw_probes
make -f Makefile -f Makefile.videlay BUILD_DIR="$IMAGES" videlay-images
python3 -B vi_delay_run.py "$IMAGES" "$SEED_RUNNERS" "$OUT" --workers 4
python3 -B vi_delay.py "$OUT" > "$OUT/plan.json"
sha256sum "$OUT/plan.json" > "$OUT/plan.sha256"
python3 -B vi_delay_run.py "$IMAGES" "$SEED_RUNNERS" "$OUT" --workers 4 --held
sha256sum -c "$OUT/plan.sha256"
python3 -B vi_delay_check.py --build "$OUT" --fresh-plan "$OUT/plan.json" > "$OUT/results.json"
python3 -B vi_delay_compare.py "$IMAGES" "$SPLIT_RUNNERS" "$OUT" --workers 4
```
