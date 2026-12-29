# Which pipeline differences need investigation?

**Each build has 40 cold assertion stops and 40 warm discovery jobs
with discrepancies.** At the first discrepant warm field, every
matching archived observation contradicted the embedded expectation
in 37 overlap jobs and 36 wait-first jobs. That makes a stale test
assumption plausible for those fields. It does not clear either model.
Even under optimistic matching, 16 overlap jobs and 17 wait-first jobs
must differ somewhere from every archived vector for their image.

This report covers the same 80 job IDs in both experimental builds.
The [matched log review](log-review.md) separately counts 59 logs that
changed between builds, including 32 with only step-count changes.
All 168 default jobs passed per build. Timing remains UNPINNED.
All 80 discrepant jobs per build remain open against their original
expectations. No acceptance criteria changed.

## How to read the classifications

Each row below covers two jobs per build, one cold and one warm.
N and S denote normal and silent telemetry. A slash gives overlap
then wait-first. Equal values appear once. Case keys are ID.column.

* **Cold stop** is the first failed assertion. **Unseen** counts the
  remaining records, 3,864 for overlap and 3,872 for wait-first.
  Cold images and reset paths differ from warm ones. Every cold
  classification stays open at its cutoff.
* **Warm first** is the first discrepant discovery field. **Misses**
  includes all discrepant words in that complete job. Across all warm
  discovery jobs the totals are 1,161 and 1,224 out of 6,840 each.
* **History** compares only that first field's embedded prediction
  with the archived warm samples of its exact image. **Contrary**
  means every sample gave the same alternative value. **Mixed** means
  multiple values occurred. **Supported** means every sample agreed
  with the embedded prediction, leaving a specific model discrepancy.
  **Runs** counts matched archive entries, without assuming statistical
  independence. Normal and silent observations stay separate.
* **Floor** is a lower bound on how many full-vector words would
  still differ from even the closest archived run, using only the
  information retained in the public model summary. A zero cannot
  establish agreement. A positive value could reflect a model gap,
  different inputs, timing or reset state. The counts alone cannot
  identify a physical cause.

| Schedule | Image | Cold stop | Unseen | Warm first | Misses | History | Runs | Floor |
|---|---|---|---|---|---|---|---:|---|
| cross | N | 1400.0 | 119 | 1400.0 | 72 / 74 | contrary | 21 | 1 / 3 |
| cross | S | 1400.0 | 119 | 1400.0 | 72 / 74 | contrary | 21 | 0 / 2 |
| earlyack | N | 2761.1 | 122 | 2761.1 | 16 | contrary | 3 | 34 |
| earlyack | S | 2761.1 | 122 | 2761.1 | 16 | contrary | 3 | 34 |
| edges | N | 1410.0 | 119 | 1410.0 | 28 | contrary | 3 | 0 |
| edges | S | 1410.0 | 119 | 1410.0 | 28 | contrary | 3 | 0 |
| fine | N | 1300.1 | 76 | 1300.1 | 32 | contrary | 3 | 1 |
| fine | S | 1300.1 | 76 | 1300.1 | 32 | contrary | 3 | 1 |
| flush | N | 1751.1 | 70 | 1751.1 | 12 | contrary | 3 | 0 |
| flush | S | 1751.1 | 70 | 1751.1 | 12 | contrary | 3 | 0 |
| gap | N | 1180.0 | 63 | 1180.0 | 42 | contrary | 3 | 0 |
| gap | S | 1180.0 | 63 | 1180.0 | 42 | contrary | 3 | 0 |
| ip | N | 1100.5 | 98 | 1100.5 | 4 | contrary | 3 | 0 |
| ip | S | 1100.5 | 98 | 1100.5 | 4 | contrary | 3 | 0 |
| offsets | N | 1430.0 | 99 | 1430.0 | 55 / 59 | contrary | 3 | 2 / 1 |
| offsets | S | 1430.0 | 99 | 1430.0 | 55 / 59 | contrary | 3 | 2 / 0 |
| order | N | 2150.0 | 119 | 2150.0 | 20 | contrary | 3 | 0 |
| order | S | 2150.0 | 119 | 2150.0 | 20 | contrary | 3 | 0 |
| paused | N | 2404.3 | 86 | 2404.3 | 18 | contrary | 3 | 0 |
| paused | S | 2404.3 | 86 | 2404.3 | 18 | mixed | 3 | 0 |
| phase | N | 1340.0 | 59 | 1340.0 | 43 / 38 | contrary | 24 | 3 / 0 |
| phase | S | 1340.0 | 59 | 1340.0 | 43 / 38 | contrary | 24 | 3 / 1 |
| post | N | 1800.0 | 119 | 1800.0 | 56 / 58 | contrary | 21 | 0 |
| post | S | 1800.0 | 119 | 1800.0 | 56 / 58 | contrary | 21 | 0 |
| predict | N | 1420.0 | 95 | 1420.0 | 37 / 35 | contrary | 3 | 0 / 1 |
| predict | S | 1420.0 | 95 | 1420.0 | 37 / 35 | contrary | 3 | 0 / 1 |
| progress | N | 2561.1 | 118 | 2561.1 | 40 | contrary | 3 | 0 |
| progress | S | 2561.1 | 118 | 2561.1 | 40 | contrary | 3 | 0 |
| repeat | N | 2500.2 / 2500.0 | 117 / 119 | 2500.2 / 2500.1 | 25 / 39 | contrary | 6 | 26 / 12 |
| repeat | S | 2500.2 / 2500.0 | 117 / 119 | 2500.0 / 2500.1 | 26 / 39 | contrary | 6 | 25 / 12 |
| sled | N | 1840.0 | 119 | 1840.0 | 34 / 36 | contrary | 21 | 0 |
| sled | S | 1840.0 | 119 | 1840.0 | 34 / 36 | contrary | 21 | 0 |
| sp | N | 1037.2 | 9 | 1037.2 | 1 | contrary | 3 | 0 |
| sp | S | 1037.2 | 9 | 1037.2 | 1 | contrary | 3 | 0 |
| swap | N | 2540.2 / 2540.0 | 117 / 119 | 2540.2 / 2540.0 | 25 / 40 | contrary / mixed | 3 | 29 / 14 |
| swap | S | 2540.2 / 2540.0 | 117 / 119 | 2540.2 / 2540.0 | 25 / 40 | contrary | 3 | 27 / 12 |
| terminal | N | 2621.1 | 122 | 2621.1 | 16 | contrary | 3 | 26 |
| terminal | S | 2621.1 | 122 | 2621.1 | 16 | contrary | 3 | 26 |
| zero | N | 2259.1 | 86 | 2259.1 | 4 | mixed | 3 | 0 |
| zero | S | 2259.1 | 86 | 2259.1 | 4 | supported | 3 | 1 |

## What to check next

1. **AI.** Silent zero at 2259.1 is the only supported first field
   per build. Three archived samples retained `0x40000044`. Normal
   zero retained it twice and returned `0x40000004` once. At 2404.3,
   paused's normal image gave `0x40000000` three times and its silent
   image gave that twice and the prediction `0x40000040` once. Keep
   the LEN and BUSY transitions under review in the
   [AI service trace](ai-window.md). These are register observations.
2. **DP.** All eight first fields show a stale zero hypothesis
   against archived `0x120`. The earlyack and terminal jobs still
   require at least 34 and 26 word differences per image respectively.
   Check the initial sample separately from the later command and
   interrupt sequence in the [DP trace](dp-window.md).
3. **IP2.** The normal swap image at 2540.0 gave the embedded
   `0x01010202` once and `0x01010602` twice. Wait-first fails there.
   Overlap first fails at 2540.2, where all three archived samples
   disagreed with the embedded value. For IP2 the original reducer
   checked that only bit 10 changed. A unanimous historical flip
   therefore agrees with the candidate at that one field. Later
   samples can differ. See the [four paired timing profiles](../../tests/hw_probes/sp_window.md)
   and the separate [historical read-order analysis](read-order.md).
   No read order is selected here.

## Bound and provenance

For each archived vector, count the words that differ from the
embedded expectation before the model's first miss. Those are
unavoidable differences because the model passed that prefix. Add
one if the archive agrees with the expectation at the first miss.
In the remaining suffix, add the absolute difference between the
archive's miss count and the model's remaining miss count. This
optimistically allows every overlapping miss to share a value.
Take the smallest result across the same image's archived runs.
The sums of these per-job minima are 241 and 182 respectively.
Each minimum can use a different reset and a different hypothetical
suffix. Comparing these sums cannot rank the builds.

The [job ledger](matched-jobs.csv) supplies ROM and log SHA-256s.
The [reduced model rows](log-review.json) supply prefix lengths,
first keys and counts. The experimental pipeline runs used synthetic
I_boot, 8 MiB, no controller requests on these 80 jobs, and at most
50 million steps per leg, with a same-image primer for warm jobs.
There are no new axioms or physical measurements.

The history join uses only the ten public, lossless warm I_boot
campaigns below, 8 MiB and no controller requests. It checks the ROM
hash, observer variant, schedule and every restored observation digest.
The 276 selected archived entries per build span the recorded sequence
of each profile. Their host challenges and starting device states are
unmatched to the model jobs. This is an exploratory comparison.
Matching image hashes do not supply a paired reset or a held-out test.

* [Architecture initial](../../docs/validation/architecture-initial.json),
  [repeat](../../docs/validation/architecture-repeat.json) and
  [restart](../../docs/validation/architecture-restart.json)
* [Hourly visits](../../docs/validation/hourly-visits.json),
  [repeat](../../docs/validation/hourly-repeat.json),
  [repeat 2](../../docs/validation/hourly-repeat2.json) and
  [swap](../../docs/validation/hourly-swap.json)
* [Progress](../../docs/validation/hourly-progress.json),
  [terminal](../../docs/validation/hourly-terminal.json) and
  [early ACK](../../docs/validation/hourly-earlyack.json)

From this directory run `python3 -B triage.py` for totals,
`python3 -B triage.py --format table` for the table and
`python3 -B triage.py --format rows` for all job IDs, image hashes,
archive block labels, one-based run ordinals and first-field values.
Run `python3 -B -m unittest test_triage test_log_review` for the
inventory, archive rejection, bound and published-table checks.
