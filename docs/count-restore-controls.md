# Count restore controls

These software experiments extend [the Count investigation](count-restore-replay.md).
The ROM domain is I_boot, NTSC 8 MiB, no controllers, k ≤ 50,000,000
steps per phase. The same-image primer retains RAM and RCP state and
omits a timed NMI. Compare with warm resets only, keeping the two visits
2011 and 2015 separate. The runner checks the 92 records and checkpoints.
All timing hypotheses remain UNPINNED. There are no proof axioms or
silicon conclusions in these experiments. A different observation
freezes the corresponding timing claim.

## Targeted instruction fills

The [22 pairs](validation/restore-fill.csv) keep all instruction positions
fixed. Before the measurement, [two Fill I operations](../tools/external_suites/restore_fill.S)
select addresses in KSEG0. The grid varies each of the targets
`80000e80` and `80000ea0` independently, substituting `80003000`
and `80003020` as controls. Six further layouts reverse the order of
the two real or two dummy targets. The two fills are present even
when both targets are dummies. The experiment assumes the target
lines stay resident, the dummies do not evict a tested line and the
DP clock counter runs normally.

The CSV pins both ROM SHA-256 values. The `predicted` columns are
hypotheses for silicon, distinct from the original runner observations.
Count is signed relative to Compare zero. The prediction for IP7 applies
to both visits. For DPC, mask each outer and inner interval to 24 bits,
reject inner greater than outer and subtract visit 2015 from 2011.
Assume each interval is shorter than one wrap. An absolute delta up
to 3 DP clocks counts as unchanged. A delta of at least 15 counts
as delayed. The allowed patterns are both delayed, outer alone delayed,
or neither delayed. Preserve all other outcomes as disagreements.
Moving the four reads while holding their spacing fixed helps isolate
which interval contains the line cost. The experiment leaves the
absolute MMIO read latency unresolved.

The three warm runner modes (default, pipeline and sample) produced
36 Count pairs matching the pinned digests. In 30 DPC pairs the only
permitted observer differences were the two measured intervals in
records 2011:0 and 2015:0. There were zero other observer differences.

## Consecutive writes and branch delay slots

[These projections](validation/restore-transfer.csv) and
[mirror hashes](validation/restore-transfer-silent.csv) use a
[23-word replacement](../tools/external_suites/restore_transfer.S)
at `80000e54..80000eac`. Slot 0 writes Count at `80000e74`.
The subsequent MTC0 source is `1234567800002000`. Both the straight
and taken-branch paths read Count two slots before this write.
In the branch layouts a BEQ to PC+12 executes MTC0 in its delay slot
and skips a marker that would replace the sample with `55`. The
last slot reads Cause. The table gives predictions for 2015:0.

| Layout | Aux observation | Original IP7 | Outgoing sample IP7 |
|---|---|---|---|
| mt8, mt9, mt10 | Count −2, −2, −1 | 0, 0, 1 | 0, 1, 1 |
| bd8, bd9, bd10 | Count −2, −2, −1 | 0, 0, 1 | 0, 1, 1 |
| adjacent | Cause after Count zero and immediate restore | 0 | 1 |
| ackminus1 | Cause after starting at −1, Compare in slot 3, restore in slot 4 | 0 | 0 |
| ackminus2 | Same sequence starting at −2 | 0 | 1 |
| ackafter | Cause after restore in slot 9 and Compare in slot 10 | 0 | 0 |

In the last four rows the predicted early and late IP7 agree.
The [NEC manual, page 420](https://hack64.net/docs/VR43XX.pdf#page=420)
permits DMTC0 in 32-bit kernel mode but leaves the result on a 32-bit
CP0 register undefined. Count is 32 bits. Keep dmt8, dmt9, dmt10
strictly software-only. The build command omits them. The replay
command simulates them in temporary storage to detect unintended
changes in DMTC0.

The [gated experiment](../tools/external_suites/restore-gated.patch)
restricts outgoing equality to MTC0 (`rs == 4`) in pipeline mode.
For the ten MTC0 pairs its warm pipeline projections use the sample
column. For the three DMTC0 pairs they use the original column. The
four original hypotheses and the gated variant reproduced all 65
warm pipeline pairs with zero unresolved observer or digest mismatches.
These checks leave the hardware semantics of DMTC0 unresolved.

## Dispatch tests

[The native harness](../tools/external_suites/restore_transition.rs)
uses I_synthetic with no ROM, controller or guest OS. One machine
per opcode executes 432 single steps with the relevant inputs reset
each time. Additional sequences take at most three steps each. The
matrix crosses four Compare values, offsets −1 through +1, two phases,
two independent wait counters in 0..2 and sticky IP7 clear or set.
Two clocks remaining at dispatch exercise a synthetic guard. No
reachability from an ordinary guest instruction is assumed.

Each trace line contains the opcode, target, input index, cycle delta,
PC, Cause, Count, phase, Compare, both waits, COP0 latch and source GPR.
[The driver](../tools/external_suites/restore_transition.py) checks
both SHA-256 digests for original and gated. With the gate, 28 MTC0
rows changed only Cause from `0200` to `8200`. Newly set IP7 rose
from 8 to 36. All 432 DMTC0 rows were identical, including 216 sticky
and 8 newly set IP7 values. A nonzero mismatch count in the printed
summary means a difference from the unrestricted sample hypothesis.
The gated DMTC0 count of 28 and false DMTC0 delay-slot flag are expected.

All ten software variants met their specified outcomes. Removing
either wait guard caused 16 mismatches per transfer. Testing the
incoming value or wrong register caused 28 each. A shorter wait
or extra stall changed the checked state or cycles on all 432.
The legacy-mode mutation failed the isolation control. Separate
sequences exercise acknowledgement before and after, IRQ delivery,
delay slots, CU0 faults, invalid Wired state and direct register
writes. These are bounded tests with zero unexpected outcomes.

## Reproduce

Use the local K4 inputs, MIPS binutils and runner build procedure
from the [replay guide](count-restore-replay.md). Use clean outputs.
The original and isolated-patch experiments use console sources at
`eddb5f65ad4388acdd1f2ada20dd9c8717bdd460` and these tool files.
Build each experimental runner with the primer patch and only its
named timing patch. For an already gated checkout run the current
source test directly.

```sh
s=tools/external_suites
python3 -m unittest discover -s "$s" -p 'test_restore*.py'
python3 "$s/restore_fill.py" build "$K4" "$FILLS"
python3 "$s/restore_fill.py" replay "$WARM" "$FILLS" pipeline
python3 "$s/restore_transfer.py" build "$K4" "$TRANSFERS"
python3 "$s/restore_transfer.py" replay "$K4" "$GATED_WARM" gated
python3 "$s/restore_transition.py" --current gated
```

Run `restore_transition.py --jobs 4` on the original sources to
compare all ten models. The build uses temporary copies. For reduced
normal hardware captures, `restore_fill.py score captures.csv`
requires three repetitions per layout with layout, repeat (1 through
3), rom_sha256, before2011, cause2011, before and cause. The last four
are raw lowercase eight-digit hex aux/detail pairs from the two visits.
Use `--grid-only` for the 16 calibration layouts. Score only validated
captures with complete run manifests, nonce and sequence checks.

## Controlling nonce effects in clock replays

The emulator puts an eight-byte host nonce in the boot image. Running
each model with an independent nonce can shift the observed DP or VI
clock phase. [The paired comparison](../tools/external_suites/restore_pairs.py)
checks the pinned image, samples one fresh nonce per image and runs
the reference and candidate with that same input. It parses both
protocols independently, then checks stdout byte for byte. This is
an emulator comparison only. Physical runs still need separate
nonces, manifests and strictly increasing sequence numbers.

```sh
p=tools/external_suites/restore_pairs.py
python3 "$p" "$COLD" "$GATED_COLD" "$IMAGES"
python3 "$p" "$WARM" "$GATED_WARM" "$IMAGES" --warm
python3 "$p" "$SAMPLE_WARM" "$GATED_WARM" "$IMAGES" --warm --pipeline --fills "$FILLS"
```

The gated candidate at COP0 source SHA-256
`b8f22c06abcbfeb6c08ceefb51e50a6118d61271f274c2ef6b4f23f6b213441a`
matched the corresponding reference outputs in 122 of 122 comparisons.
The default path covered 34 cold and 34 warm images against original.
Warm pipeline covered 34 clock images and 20 Fill I DPC images against
sample. Each total includes both observer profiles. There were zero
unresolved output differences in this bounded software check.

| Runner | SHA-256 |
|---|---|
| Original cold | `72b8fdc3207dc5895182123c7ab65bac1f4810bf22d2c82a948c5937a9663f64` |
| Original warm | `6f7425296aaef5dd1e301375ae70b030bd6308f305fa3381ad67318f2273d8ed` |
| Sample warm | `9826feff979e7f97f5df5aa7deb682aa855d8aa0e84570817975e8a1a32edd55` |
| Gated cold | `cca4af71f0859bc693950196fd93dd1e19f0c3c811ffe9f99577113c3f2840f9` |
| Gated warm | `e1273f560ec0ea9bc8b3e848ea6ea62b75b5458de9243247ae408180b290d512` |

## Review of the warm runs

The [66 prefill observations](validation/restore-filled-observations.csv)
and [30 transfer observations](validation/restore-transfer-observations.csv)
include per-image SHA-256 and repeat numbers. These are I_boot warm IPL3
runs on one NTSC console with 8 MiB, no controller input and a horizon of
92 ordered records within three seconds. The comparison assumes the
observer and reset protocol described in [the capture report](count-restore-hardware.md).
No cold observations enter these totals. All rows were reduced again
from the recorded captures and compared byte for byte before publication.

The [frozen prefill predictions](validation/restore-fill.csv) matched
45/48 calibration and 18/18 held-out observations. All three unresolved
rows are the first visit of `g10-first`. Count was 26, 27 and 25 against
21. IP7 matched. This blocks a general line-fill timing claim.

```sh
python3 -B tools/external_suites/restore_fill.py score docs/validation/restore-filled-observations.csv
```

The prefill command exits with status 1 for the three misses. To report
calibration and held-out results separately and score all transfer models,
run the [combined scorer](../tools/external_suites/restore_transfer_score.py).

```sh
python3 -B tools/external_suites/restore_transfer_score.py
```

The scorer checks the frozen prediction table hashes, including the
[transfer mirror inventory](validation/restore-transfer-silent.csv).
It requires exactly one normal observation per layout and repeat 1–3
with the published ROM SHA-256. DMTC0 and silent images are excluded.
Use `--transfer` and `--prefill` to supply other complete, validated
reductions with the same columns. Invalid input fails the command.
Successful scoring reports mismatches in JSON. Only the prefill
experiment has a calibration and held-out split.

For each [transfer model](validation/restore-transfer.csv), `field_matches`
counts exact 32-bit matches. The predicted `aux` corresponds to `before`
from 2015:0, even when it contains Cause. All five fields must agree in
the same run for `selected_matches`. Each `misses` entry identifies the
layout, repeat and differing fields. The separate `full_matches` count
and `full_hits` list compare the supplied 92-record `digest` with
`records_sha256`. The reduced CSV alone cannot reconstruct that digest.

| Model | Aux | Cause | EPC 1 | EPC 2 | Compare | All five | Full digest |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original | 24 | 18 | 30 | 30 | 30 | 18/30 | 0/30 |
| Short | 21 | 27 | 30 | 30 | 30 | 21/30 | 0/30 |
| Sample | 30 | 30 | 30 | 30 | 30 | 30/30 | 0/30 |
| Stall | 30 | 30 | 30 | 30 | 30 | 30/30 | 0/30 |

All 30 complete transfer traces remain unresolved for each model. The
selected fields cannot distinguish sample from stall. Production timing
is unchanged.

## Isolating the first visit to g10-first

The table subtracts visit 2015 from visit 2011 within each run. The
Count columns use signed 32-bit observations. The DP columns use
24-bit intervals from separate images. Entries follow repeat order.

| Prefill | g10 Count difference | d80 outer difference | d80 inner difference |
|---|---|---|---|
| Neither | 22, 22, 22 | 28, 26, 36 | −1, −3, −1 |
| Only `80000e80` | 27, 28, 26 | 34, 34, 42 | 0, 0, −1 |
| Only `80000ea0` | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| Both | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |

All g10 second visits read −1. Filling `80000ea0` removed both
differences even though the Count read at `80000e98` precedes that
line. Filling only `80000e80` increased the first Count reading by
4–6 relative to neither. The outer DP ranges overlap. Repeats from
different images do not measure the same event, so these data leave
the division between fetch latency and Count visibility unresolved.

### Next test to freeze

Keep the first line filled. Cross the second target (`80000ea0` or
the existing dummy) with a Count sample at `80000e98` or `80000e94`.
Swap the sample and a NOP to hold the restore at `80000e9c`. Keep
the earlier sample as a held-out check. For each layout retain a
Count-only control and add a paired observation in the same execution.
Read DPC_CLOCK at `80000e70` and `80000ea0` around the two Count writes,
returning elapsed DP ticks instead of the final Cause. Check the
Count-only controls first for changes introduced by the reads.

Proposed UNPINNED predictions use the same visit differences as above.
With both lines filled expect zero Count difference and at most 3 DP
ticks in absolute value. With only the first line filled expect at
least 15 extra DP ticks at either placement. The visibility hypothesis
predicts zero Count difference at the earlier sample and a positive
difference at the later sample. If the extra interval is wholly visible
to the later Count read, compare four times its Count difference with
three times its DP difference, assuming one Count tick per two CPU
clocks and two DP ticks per three CPU clocks. A changed control or
unexplained residual keeps that interpretation open.

Before collection, freeze the residual tolerance, emitted instruction
words, ROM hashes, control criteria and held-out predictions. Retain
the warm scope above and score all three repetitions individually.
