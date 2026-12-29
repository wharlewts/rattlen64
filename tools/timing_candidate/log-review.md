# What changed in the matched pipeline logs?

**32 of the 59 changed logs differ only in step counts.** The other 27
change an observed word as well. All 168 default jobs pass with identical
logs. Both pipeline variants still fail the same 40 cold assertion jobs
and disagree with embedded predictions in the same 40 warm discovery jobs.
The unchanged job counts conceal a net increase of 63 warm word errors.

This compares the [optional lane builds](proofs.md) for overlap
(`framed` in the [ledger](matched-jobs.csv)) and wait-first (`drain`).
The [read-order experiment](read-order.md) comparing model output to
hardware uses a different panel. Here the reference is the original
probe expectation. Neither a default pass nor an improvement against
that expectation establishes silicon behavior.

## Scope and counting

Each build has 336 matched synthetic model jobs. The ledger gives each
ROM SHA-256 and log hash. All use `I_boot`, 8 MiB, no controller input
except neutral channel 0 without a Pak for SI profiles, and a ceiling
of 50 million runner steps per leg, including a separate limit for the
same-image warm primer. There is no physical reset or console capture
in this review. Timing remains UNPINNED. No new proof assumptions apply.

| Pipeline panel | Jobs | Identical logs | Step changes only | Observations and steps changed | Passes per build |
|---|---:|---:|---:|---:|---:|
| Cold assertions | 98 | 76 | 18 | 4 | 58 |
| Warm discovery | 70 | 33 | 14 | 23 | 30 |

All 37 changed warm jobs have different primer lengths. The measured
leg changes length in 36. Silent `next_sled` alone changes two words
while its measured step count stays fixed. The runner counts calls
to `N64::step`. It does not report elapsed device clocks.

**Cold assertions** stop on the first discrepancy. Overlap emits 5,000
of 8,864 planned records and wait-first emits 4,992. That leaves 3,864
and 3,872 unobserved respectively. Each variant has 28 IP2, eight DP
and four AI stops. Only four jobs change their first failure. Both image
forms of `next_repeat` and `next_swap` move from 2500.2 and 2540.2
to 2500.0 and 2540.0 respectively. Each loses two records. The four
new discrepancies in the common prefixes do not imply that the earlier
version's failing words were fixed.

**Warm discovery** completes all 6,840 records per variant. Compare
observations in the auxiliary field with the unchanged prediction in
the detail field, including records after the first disagreement.

| Field family | Overlap mismatches | Wait-first mismatches | Now matches | Newly wrong | Changed and still wrong |
|---|---:|---:|---:|---:|---:|
| Cause.IP2 | 949 | 1,012 | 65 | 128 | 0 |
| DP | 168 | 168 | 0 | 0 | 5 |
| AI | 44 | 44 | 0 | 0 | 0 |
| Total | 1,161 | 1,224 | 65 | 128 | 5 |

These 198 changed words include 193 IP2 changes. Every IP2 discrepancy
is confined to bit `0x400`. Of 35 warm normal/silent pairs, overlap
differs at repeat 2500.0 and terminal 2621.3. Wait-first has no paired
word differences. Neither variant shows cold pair drift in the prefixes
reached. Separate model jobs have distinct input tokens, so these
paired differences alone do not identify a telemetry effect.

## Follow-up in priority order

1. **IP2 visibility.** Repeat and swap contribute 27 and 30 of the
   net 63 additional warm misses. Phase improves by ten while offsets
   worsens by eight. Compare the store, device service, mask sampling
   and Cause read sequence on these opposing examples. Keep the
   [resident hardware history](../../tests/hw_probes/sp_history.md)
   separate from the embedded immediate predictions. The direction
   of change here cannot choose a physical read order.
2. **DP service.** All five changes move the first raw DPC_CURRENT
   read by one eight-byte command. Inspect 2561.3 and 2761.3 in both
   image forms and 2621.3 in silent only. Both builds already disagree
   before the control write at index 1. Trace command progress and
   MI.DP together before attributing the discrepancy to FLUSH. See
   [the observation schedule](../../tests/hw_probes/progress.md).
3. **AI consumption.** Changing read order leaves all 44 mismatches
   intact. They affect LEN or BUSY in [zero](../../tests/hw_probes/zero.py)
   columns 1–2 and [paused](../../tests/hw_probes/paused.py) columns 3–4.
   Start with 2259.1 and 2404.3. Compare first eight-byte consumption,
   enable and queue promotion with device-only split versus batched
   service before interpreting the readback. No waveform claim follows.

## Reproduce

From this directory run `python3 -B log_review.py` and
`python3 -B -m unittest test_log_review`. These check the
[reduced rows](log-review.json) against the pinned ledger, current
case inventory, prefix lengths, first failing keys, transitions and
published counts. The reduced file contains one row per pipeline
job. Deltas are wait-first minus overlap. Default status and log
equality come directly from the ledger. Public hashes alone cannot
reconstruct guest words.

With the original private matrix directories available locally, run

```sh
python3 -B log_review.py --matrices "$OVERLAP" "$WAIT" | cmp - log-review.json
```

The reducer checks job references, runner and image hashes, paired
inputs, result classes, counts, log hashes and the original decoder's
session, checkpoint, sequence and CRC checks. It recovers validated
fail-fast prefixes, compares only shared keys with identical expectations
and strips step fields when checking for other log changes. Inputs,
raw logs and private directory names stay outside the published data.
No probe expectations were adjusted.
