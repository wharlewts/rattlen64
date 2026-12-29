# Count visibility across the last two instruction pairs

## Physical predictions before capture

The [frozen table](validation/restore-phase.csv) identifies eight normal
and eight silent ROMs by SHA-256 and pins the 23 replacement words per
layout. The normal image is the physical input. The silent image is
an emulator observer control. The pre-run table SHA-256 is
`cf91450d81b4a1790b24deefe70ac14dd9ff11ce85c2126c1dc0acd3954f67ef`.

Use I_boot warm IPL3 on one NTSC console with an 8 MiB Expansion Pak
configuration and no controller input. Require all 92 ordered records
within three seconds, fresh nonces, a verified warm reset, the two
matching captures and the [existing protocol](count-restore-hardware.md).
No cold pooling. Rotate the four layouts within each group for three
repeats. Complete the ph98 calibration group before opening ph94, the
held-out group. Use fresh runs even for the two repeated g10 controls.
Never change the thresholds after observing calibration. This bounded
experiment makes no proof claims. Timing and observer effects are UNPINNED.

Use record zero of 2011 (first visit) and 2015 (hot visit). Define C as
the first signed 32-bit auxiliary Count minus the hot signed Count.
Every hot Count should be −1. Controls report Cause in detail, expected
`00008000` at both visits. DP probes report the elapsed DPC_CLOCK
interval in detail. Mask each interval to 24 bits before subtracting
hot from first to obtain D. Expect both intervals to be positive and
at most 1,024 DP ticks, a liveness and wrap sanity bound. Report all
misses, including outliers. The window is assumed shorter than a wrap.

| Count PC | Fill I targets in KSEG0 | C for both probes | D for DP probe |
|---|---|---:|---:|
| e98 | e80, 3020 | 26 to 28 | 15 to 64 |
| e98 | e80, ea0 | 0 | −3 to 3 |
| e94 | e80, 3020 | 0 | 15 to 64 |
| e94 | e80, ea0 | 0 | −3 to 3 |

Apply each bound to every repeat independently. Require each DP probe
and its control to satisfy the same C and hot Count bounds. Failures
leave observer effects unresolved. Compare only the two counters
measured in the same execution. For ph98dp-first also require
`abs(4*C - 3*D) <= 10` to support a common elapsed-time explanation.
At one Count increment per two CPU clocks and two DP ticks per three
CPU clocks this allows one Count tick and two DP ticks for relative
phase and rounding. The interval bounds and tolerance are hypotheses.
A failure of this extra check leaves the common-duration interpretation
open even when the visibility contrast matches.

The calibration C range comes from the three earlier g10-first misses
reported in [the prefill review](count-restore-controls.md). Those
misses remain unresolved against the original frozen predictions.

## Instruction layout

The [SGI R4300i data sheet, revision 0.3, page 8](https://datasheets.chipdb.org/MIPS/R4300i_datasheet.pdf#page=8)
describes two instructions per cache access. A branch or jump in EX
can trigger a fetch outside the usual alternate-cycle cadence. Under
the aligned doubleword hypothesis, `e94` is the second word alongside
`e90`, while `e98` is the first alongside `e9c`. Both samples are in
the same 32-byte line. The next line starts at `ea0`. The BNE at
`e8c` falls through after decrementing one to zero and its delay slot
at `e90` is a NOP. Its presence in EX prevents a conclusion from
alignment alone. This experiment holds the branch fixed.

All short addresses above are relative to `80000000`. Each image
uses the same [handwritten sequence](../tools/external_suites/restore_phase.S)
at `80000e54..80000eac`. The first Fill I targets `80000e80`. The
second targets `80003020` (first) or `80000ea0` (both). Count starts
at −4 via MTC0 at `e74`. Moving MFC0 between `e94` and `e98` swaps
it with a NOP. The Count restore stays at `e9c`.

The [earlier sketch](count-restore-controls.md#next-test-to-freeze)
put DPC reads at `e70` and `ea0`. [NEC manual page 474](https://hack64.net/docs/VR43XX.pdf#page=474)
leaves loads immediately adjacent to MTC0 undefined. The paired probes
therefore read `a4100010` at `e68` and `ea4`. The loop initialization
moves from `e68` to `e70`. A NOP separates the last load and the
subtraction at `eac`. The elapsed DPC interval includes observation
costs. Only differences between visits are compared.

## Reproduce the checks

Use the [local k4 inputs and warm runner procedure](count-restore-replay.md).
The builder verifies both base hashes, independently encodes each
replacement, compares all 23 emitted words and padding, rewrites the
header CRCs and checks both final hashes. The build command writes
only the paired ROMs. It does not authorize or perform a lab run.

```sh
s=tools/external_suites
v=docs/validation
python3 -B "$s/restore_phase.py" build "$K4" "$PHASE"
python3 -B "$s/restore_phase.py" replay "$WARM" "$PHASE"
python3 -B "$s/restore_phase.py" replay "$WARM" "$PHASE" --pipeline
python3 -B -m unittest discover -s "$s" -p 'test_restore_phase.py'
```

The warm runner at `496aab16084bb79507479df8fe65d342828ed747` plus
the experimental primer had SHA-256
`6478c662263ca20b70180808b806ee7ff33676d22c3f025872d2e25a65c46353`.
It ran 16 observer pairs in I_boot, NTSC 8 MiB with no controllers,
up to 50 million steps per phase. The primer preserves RAM and RCP
state without modeling a timed NMI. The only observer difference was
one DP tick on the hot visit to ph98dp-both in pipeline mode. All
Count words agreed across profiles. Pipeline Count read −1 at both
visits in all layouts. In ph98dp-first it yielded C = 0 and D = 30.
Default mode read Count 5 at `e98` and 4 at `e94` with zero DP
intervals. These software outputs leave the first-visit disagreement
open. Absolute clock readings can vary with the nonce.

For sealed physical captures, use the existing reducer to verify
scope, nonces, wire records and image identities before scoring.

```sh
python3 -B "$s/masked_capture.py" "$RUNS" "$v/restore-phase.csv" >phase.csv
python3 -B "$s/restore_phase_score.py" phase.csv
```

Use a calibration-only inventory (the header and first four rows)
and `--calibration-only` on the scorer to check the initial 12 trials.
Reduce all 24 trials together for the final report to check nonce
uniqueness across both groups. Invalid reductions fail the command.
The scorer reports each missed condition separately, including the
residual, and does not pool groups. A true `controls_match` covers
only the uninstrumented layouts. Check `count_matches` across all
layouts before interpreting the DP intervals. No prediction of a
complete trace is made here.

The physical plan above was frozen before collection at 02:56:31 UTC
on 2026-12-29. The bytes before the blank line preceding the Instruction
layout heading, including the newline after “predictions.”, have
SHA-256 `d2e8d3b9c302e2b832c004802c267c5a705c303daba74c68ca1c99a41cc5cec9`.

## Observed warm trials

[All 24 observations](validation/restore-phase-observations.csv) passed
capture validation on one console. The frozen score was **11/12 for
calibration and 12/12 for the held-out layouts**. All hot Count samples
were −1 and every uninstrumented Cause sample matched.

| Sample PC and prefill | C without DP reads | C with DP reads | D in DP ticks |
|---|---|---|---|
| e98, e80 only | 26, 26, 25 | 26, 26, 26 | 34, 34, 34 |
| e98, both | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| e94, e80 only | 0, 0, 0 | 0, 0, 0 | 34, 34, 42 |
| e94, both | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |

Moving the Count sample one instruction earlier removed the observed
Count difference while leaving an extra 34–42 DP ticks in the larger
interval. Prefilling both lines removed both differences. This localizes
the visibility change in these layouts. It leaves the cause of the delay
and the effects of the observer open. In particular, ph98-first repeat 3
gave 25 against the frozen 26–28 interval. The paired residual was 2
on all three ph98dp-first trials, but the uninstrumented control failed.
Do not use these data to set a fixed latency or infer observer independence.

Reproduce the selected-field scores with

```sh
python3 -B tools/external_suites/restore_phase_score.py docs/validation/restore-phase-observations.csv
```
