# Count at the restore instruction

**A pipeline model that samples outgoing Count equality predicted all 12
held-out warm observations on the selected fields.** The current pipeline
missed six. Neither matched any of the 12 complete traces. Timing remains
UNPINNED and the default model is unchanged.

## What changed at gap nine

The guest writes Count four ticks below Compare and restores a saved
Count later. In case 2015 the same code has already run once. At the
restore instruction the pipeline can advance the old Count to Compare
and immediately replace it without setting IP7. The
[experimental sample patch](../tools/external_suites/restore-sample.patch)
tests for equality after the issue clock and before replacement when
both write waits have expired. The previous visit, case 2011, has a
different fetch history and is recorded separately.

For gaps 8 through 11, the three warm runs per image gave Count relative
to Compare of −2, −1, −1, 0 and IP7 of 0, 1, 1, 1 respectively. These
readings distinguish the unmodified pipeline at gap nine. A different
experiment that charges another clock for every Count write makes
the same prediction on these fields.

| Three runs per layout | Runs | Original matches | Sample matches | Shorter wait matches | Extra clock matches |
|---|---:|---:|---:|---:|---:|
| Calibration, 12 layouts | 36 | 21 | 36 | 21 | 36 |
| Held out, four layouts | 12 | 6 | 12 | 6 | 12 |
| Compare targets, nine layouts | 27 | 18 | 27 | 9 | 27 |
| Cause visibility, 11 layouts | 33 | 15 | 33 | 30 | 33 |

A match requires both words of 2015 record 0 and the EPCs in records 2
and 5. For visibility tests and translated targets it also requires Compare in record 1.
The first word in record 0 is a Count sample except for base and single9,
where it retains the earlier Cause. Both EPCs concern software interrupts.
This does not show delivery of a masked timer interrupt. The four held-out
layouts remove the loop branch at gaps 9 and 10 or start five ticks below
Compare at gaps 11 and 12. The translated tests repeat gaps 8–10 at
Compare 0, 0x40000000 and 0x80000000. All three silent gap9 controls
agreed on the selected fields. Full 92-record digests differ on all 108
scored trials for all four hypotheses. Those differences remain open.

## When Cause changes

Eleven new layouts place two Cause reads around the restore. In this
group both words of record 0 contain Cause. At gap nine, IP7 was clear
one instruction before restore and set on the first instruction after
it, as well as at spacings two, three and four. With a Compare write
immediately after restore, IP7 was clear on the next read and at the
later samples. Moving the Compare write to immediately before restore
left IP7 set at both reads. The gap-eight control stayed clear and
gap ten stayed set. All three repetitions agreed in each layout.
These are reads from separate images. No single execution observes
every position.

## Testing the extra clock

The second experiment times straight loops with an independent counter.
Subtracting the 30,000-iteration readings from the 60,000-iteration
readings removes most fixed setup and observation costs.

| Repeated instruction | 30,000 iterations, DPC ticks | 60,000 iterations, DPC ticks | VI half-lines at 60,000 |
|---|---:|---:|---:|
| NOP | 80,015–80,016 | 160,016–160,017 | 80–82 |
| Write Count | 100,016 | 200,016 | 102 |
| Write Compare | 100,015–100,016 | 200,016 | 99–102 |

Count and Compare have the same observed slope within one DPC tick.
An additional CPU clock on every Count write would add about 40,000
DPC ticks over 60,000 iterations at the assumed 2:3 ratio. That prediction
fails here. An occasional stall at an equality event is still possible.
Three silent Count runs at 60,000 iterations read 200,015 DPC ticks and
100 VI half-lines each. The software pipeline predicts about 200,001–2
ticks. The fixed difference and absolute VI phase are unresolved.

## Nested DPC readings

Across 33 additional warm runs, the outer interval exceeded the inner
interval by 30, 31 and 32 DPC ticks respectively for burst1 through burst3
at case 2015:0. The inner readings were 15, 16 and 16 ticks. At each of
the four code placements the excess was 30 ticks for both the single
iteration and repeated loop. The repeated inner interval measured 160,015
ticks except for one dp78 run at 160,018. This places a substantial cost
outside the inner interval. Its attribution to instruction fetch remains
unresolved. See the [prefill controls](count-restore-controls.md).

## Scope and reproduction

[Every image digest](validation/restore-inputs.csv) and the
[165 observations](validation/restore-observations.csv) are listed separately.
These are I_boot, warm IPL3, NTSC, 8 MiB with Expansion Pak, no controller
input. Hardware horizon k is completion of 92 ordered records within the
three-second observation window. CPU step counts were not measured.
Three rotated repetitions per image used pre-run manifests, fresh nonces,
verified reset type and dual 24 KiB captures. Qualification checked
positive, deliberate mismatch, checkpoint and stale-nonce controls.
The reducer checks the raw wire CRC, sequence and recorded words against
the sealed capture. Seals check consistency, not independent authenticity.
Only final records are scored. No new proof axioms apply. The clock analysis
assumes bursts shorter than one 525-half-line field and one 24-bit DPC
wrap. Raw differences retain the high byte before masking. See the
[software replay](count-restore-replay.md) for source, budgets and layouts.

From the repository root, the first command needs only published data.
The second requires independently acquired private capture directories
named by layout and repetition.

```sh
python3 tools/external_suites/restore_score.py docs/validation/restore-observations.csv
python3 tools/external_suites/masked_capture.py "$CAPTURES" docs/validation/restore-inputs.csv > checked.csv
cmp checked.csv docs/validation/restore-observations.csv
```
