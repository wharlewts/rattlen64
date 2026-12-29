# Does moving the priming line to another RDRAM bank change LW timing?

## Before capture

[Nintendo's programming manual, page 58](https://ultra64.ca/files/documentation/nintendo/Nintendo_64_Programming_Manual_NU6-06-0030-001G_HQ.pdf#page=58)
describes an active page per megabyte and recommends separating graphics
buffers. That suggests a test for CPU reads. It leaves the CPU-visible
delay open. The [pipeline](../crates/n64/src/pipeline.rt) charges the
same base cost for every clean D-cache fill. Its bank comparison affects
only uncached reads under VI activity. This gives two competing predictions.

* The present model predicts no systematic difference for these fills.
* If alternating lines within a bank repeatedly changes its active page,
  keeping one line in each of two banks may shorten the second access.

Measure only the request interval, after the prime has been consumed.
Use the [paired Count method](critical-pair.md) with S0 at 0x80000de0
and E0 at 0x80000e00. The [program](../tools/external_suites/critical_bank.S)
uses LUI at 0x80000dc0 and the prime LW at 0x80000dc4. Its words from
0x80000dd4 through the end match the unpadded control. Each setup
invalidates both scratch lines before writing distinct words uncached.
Verify all 120 words, decoded effective addresses, and both ROM hashes
per [inventory entry](validation/critical-bank.csv).

| Request line | Hot prime | Same-bank conflict prime | Split-bank conflict prime |
|---|---|---|---|
| a, calibration 0x00200c40 | 0x00200c40 | 0x00202c40 | 0x00302c40 |
| b, held out 0x00300c40 | 0x00300c40 | 0x00302c40 | 0x00202c40 |

Use offsets 0 and 8 for the request. All four lines select D-cache index
196. Both conflicts replace the tag. Moving just the prime between the
conflict layouts toggles physical address bit 20. Reversing the banks
tests whether the direction depends on a particular target address.
A measured effect could also reflect address decoding, interference or
scheduling. It would not establish RDRAM geometry or a refresh schedule.

## Decision rule

Use the [locked limits](validation/critical-bank-plan.json) and the
[warm protocol](count-restore-hardware.md). I_boot, one NTSC 8 MiB
console with Expansion Pak, no controller input, 92 ordered records
within three seconds per image, no cold boots, fresh nonce echoes,
pre-run manifests, matching dual captures and no new proof axioms.
Only normal images enter the hardware comparison. Timing is UNPINNED.
Run the six a images in inventory order rotated left by 0, 1 and 2
on successive repetitions. Score calibration before the six b images
with the same rotation. Keep all trials. Do not pool 2011 and 2015.

1. After 32 warmups, sum 2,048 paired intervals. Require both masks
   zero, tally in [0, 2048], total in [4096, 524288] and hot total
   exactly 18,432. Keep the half-rate and equal-spacing assumptions
   from the paired test.
2. Take each range over all three repeats. Subtract opposite endpoints.
   Require both conflict ranges minus the matching hot reference to
   stay within [32768, 393216].
3. Subtract same from split for each request bank, offset and visit.
   Cancel the common hot reference. Predict neutral for a range inside
   ±2,048, split faster for an upper endpoint ≤ −4,096, or same faster
   for a lower endpoint ≥ 4,096. These bands separate at most one clock
   per iteration from at least two under the sampling assumptions.
4. Require all controls and one prediction across all eight contrasts.
   Leave any disagreement or intermediate range unresolved. Reject
   an incomplete or duplicate set. Keep calibration separate until
   the held-out data are complete.

## Replay

Use the [same warm runner and scope](critical-pair.md#software-controls).
The timed model returned 18,432 on hot and 103,652 on both conflict
types for all normal images. Silent conflict sums were 60 lower on
the first visit only. Default mode produced marker error 3 as expected.
All twelve pairs in each mode completed. This is a software prediction.

```sh
s=tools/external_suites
python3 -B "$s/critical_bank.py" build "$K4" "$IMAGES"
python3 -B "$s/critical_bank.py" replay "$WARM" "$IMAGES"
python3 -B "$s/critical_bank.py" replay "$WARM" "$IMAGES" --pipeline
python3 -B "$s/critical_bank_score.py" reduce "$RUNS" >bank.csv
python3 -B "$s/critical_bank_score.py" score bank.csv
```

For calibration add `--calibration-only` to both scorer commands.

## Warm hardware result

All [36 warm trials](validation/critical-bank-observations.csv) on
December 29, 2026 UTC passed the controls frozen in `066a670`. Both
visits returned 18,432 on every hot trial. All 72 visit observations
had zero marker and data errors. Both the calibration and the reversed
held-out placements gave **split faster**. No unresolved contrast
among these eight tests.

| Request and offset | 2011 split minus same | 2015 split minus same |
|---|---:|---:|
| a + 0 | −16,021 to −15,835 | −16,021 to −15,115 |
| a + 8 | −16,001 to −14,321 | −15,990 to −14,844 |
| b + 0 | −16,342 to −14,111 | −16,047 to −15,708 |
| b + 8 | −16,428 to −15,625 | −16,471 to −16,044 |

These are conservative differences of sums, including the widest
separation between any two repeats in each comparison. The observed
reduction is about **6.89 to 8.04 clocks per iteration** under the
paired-sample assumptions. All 48 conflict observations differ from
the timed software prediction of 103,652. Same-bank sums were 101,401
to 102,826. Split-bank sums were 86,308 to 87,435.

This is a reproducible discrepancy for the two tested lines and
their priming lines. It motivates tracking the previous access to each
bank. It does not determine a universal page miss penalty, the ordering
of bus beats or the cause of each fluctuation. The hardware comparison
for absolute refill timing remains open. Keep the cycle constants
UNPINNED. The [upper-memory transfer](critical-expansion.md) uses new
addresses and separate trials.

```sh
python3 -B tools/external_suites/critical_bank_score.py score docs/validation/critical-bank-observations.csv
```
