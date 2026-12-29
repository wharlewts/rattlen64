# Paired Count samples around a dependent LW

## Prediction recorded before console capture

The [single-ended phase experiment](critical-phase.md) missed a start
phase bound on one conflict run. Keep that decision. This experiment
changes the observable. It tests for a difference between requests
at byte offsets 0 and 8 of a clean line with an immediate dependent
instruction. It cannot identify which bytes appeared first on the bus.

For a half-rate counter, if the two reads are one CPU clock apart,
`floor(t/2) + floor((t+1)/2) = t`. A fixed initial phase or common read
delay cancels when subtracting two such sums. Compute
`(E0 + E1) - (S0 + S1)` in wrapping 32-bit arithmetic. This remains
valid across Count wrap for intervals shorter than 2³² CPU clocks.
A third sample at each endpoint must see an increase of one from the
first, and the middle sample must be zero or one above the first.
These tests detect some violations of the assumption. They cannot
prove equal spacing. The interpretation in clocks is UNPINNED.

Use the [assembly](../tools/external_suites/critical_pair.S), the
[ROM and instruction hashes](validation/critical-pair.csv) and the
[locked bounds](validation/critical-pair-plan.json). All 120 words of
each replacement must match the independent encoding. Keep the same
tag addresses, data and prime as the earlier experiment. The first
triple starts at 0x80000de0, LW at 0x80000df0, and the second triple at
0x80000e00 or 0x80000e04. The opposite half is checked after the second
triple. Clear accumulators after 32 warmups and measure 2,048 iterations
per visit. Report the sum, the tally of S1 increments and the OR of
marker and value errors in two separate masks. No phase-based exclusions.

Use the [hardware protocol](count-restore-hardware.md) on one warm NTSC
8 MiB console with Expansion Pak, I_boot, no controller input, no cold
boot pooling, no new axioms. Require pre-run manifests, fresh nonce
echoes, 92 strictly ordered records in three seconds and matching dual
captures. Use normal images only. Run calibration a (tag A) and p (tag A
with one extra NOP before E0) in inventory order rotated left by 0, 3
and 6. Score those before the held-out b (tag B) rotated by 0, 1 and 2.
Include all three repeats. Apply the following inclusive limits separately
to visits 2011 and 2015.

* Require marker and data error masks zero, tally 0 through 2,048 and
  sum 4,096 through 524,288. Require all hot sums exactly 18,432
  (nine clocks per iteration) or 20,480 in p (ten). The tally can cover
  either extreme because the paired observable predicts the same sum
  at both phases.
* Form a range over repeats for each layout. Subtract using opposite
  endpoints. Require p minus a in [1,024, 3,072] for each offset and
  state. Require hot skew zero and conflict minus hot in
  [32,768, 393,216] at both offsets for each family.
* Take conflict excess at 8 minus conflict excess at 0. Predict neutral
  if the entire range is within ±1,024 (half a clock per iteration).
  Predict upper delay if the lower endpoint is at least 2,048 and
  reverse delay if the upper endpoint is at most −2,048. Anything
  between bands stays unresolved. Require all controls and agreement
  across the three families and both visits. Calibration alone cannot
  establish the joint result. A missing or duplicated run invalidates
  the input. Preserve any missed controls even on otherwise neutral runs.

## Software controls

The [warm runner](count-restore-replay.md) from the earlier phase test
(SHA-256 `6478c662263ca20b70180808b806ee7ff33676d22c3f025872d2e25a65c46353`)
retains memory and RCP state without timed NMI, with up to 50 million
steps per phase and the same input and memory domains above. Both modes
completed twelve normal and silent pairs each. The default mode increments
Count every instruction and produced marker error 3 as predicted. Timed
mode had zero errors and normal sums of 18,432 hot and 103,652 conflict,
each 2,048 higher in p. In all six conflict layouts the silent observer
lowered the first timed sum by 60. No other observer differences were
seen. This comparison supplies no physical latency calibration.

```sh
s=tools/external_suites
python3 -B "$s/critical_pair.py" build "$K4" "$IMAGES"
python3 -B "$s/critical_pair.py" replay "$WARM" "$IMAGES"
python3 -B "$s/critical_pair.py" replay "$WARM" "$IMAGES" --pipeline
python3 -B "$s/critical_pair_score.py" reduce "$RUNS" >paired.csv
python3 -B "$s/critical_pair_score.py" score paired.csv
```

Use `--calibration-only` on both scoring commands for the first 24 runs.

## Physical result

The [36 warm trials](validation/critical-pair-observations.csv) completed
under the plan in `2e87a0d` on December 29, 2026 UTC. The first capture
stream startup stopped at preflight before upload. A fresh readiness
check succeeded. Every scored trial passed the dual-capture, sequence,
nonce, data and marker checks. The 72 visits cover 147,456 measured
iterations. No trial was replaced. Each hot observation gave exactly
the predicted total. Both visits failed the conflict padding control.

| Visit | p minus a at 0, conflict | p minus a at 8, conflict | a contrast | p contrast | b contrast |
|---|---|---|---|---|---|
| 2011 | 590 to 2,575 | 1,055 to 2,125 | −36 to 478 | −1,042 to 1,499 | −546 to 61 |
| 2015 | 519 to 1,802 | 1,960 to 2,101 | −103 to 84 | 242 to 1,479 | −1,019 to 88 |

Units are summed paired differences over 2,048 iterations. Both
offset-zero padding ranges extend below 1,024. Both padded contrasts
extend outside the neutral band. The joint offset comparison remains
**unresolved**. Hot padding gave exactly 2,048 at both offsets.

A separate post-capture check compares absolute sums against the
[software service model](critical-service.md). All 36 hot visits
match its prediction. Of 36 conflict visits, **35 fall outside the
entire set predicted across 1,500 possible initial service phases**.
The exception is cq-p8-miss repeat 3, visit 2015 with 105,760. Even
that observation differs from the timed normal replay of 105,700.
Changing only the initial service phase cannot explain the discrepancies
under the listed assumptions. Exact fill timing remains UNPINNED.
The [bank experiment](critical-bank.md) changes a separate address bit.

```sh
python3 -B tools/external_suites/critical_pair_score.py score docs/validation/critical-pair-observations.csv
```
