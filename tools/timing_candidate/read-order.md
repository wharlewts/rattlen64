# Isolating the extra 104 phase-zero errors

Each diagnostic used the same 78 warm I_boot captures, ROM hashes,
host inputs, observer order and 50 million step bound as
[the original review](README.md#measured-predictions). All runs have
8 MiB and no controller input. The data include two hourly visits, two
resident repeat panels, the first margin block and both tail blocks.
No third visit observations entered these comparisons.

## Which change mattered?

Waiting for posted writes to reach their deadline changes the cost of
a following MMIO read. The result depends on when the read starts.
The fully repaired implementation starts the read while writes are
retiring. The [alternative](drain.patch) first waits for the queue to
empty and then starts the read.

| Panel | Incoming | Wait first | Overlap read with retirement |
|---|---:|---:|---:|
| Phase | 61 | 61 | 95 |
| Cross | 133 | 135 | 119 |
| Post | 14 | 14 | 10 |
| Sled | 14 | 16 | 8 |
| Resident repeat | 255 | 195 | 349 |
| Margin | 11 | 11 | 11 |
| Tail | 10 | 10 | 10 |
| Total full-word mismatches | 498 | 442 | 602 |

The extra 104 errors in the last column relative to the first consist
of 94 more resident errors and 34 more phase errors, offset by 24
fewer cross, post and sled errors. Changing the wait alone reduced
the total by 56. Moving the read earlier in that version added 160.
Both variants preserve the tested VI interrupt ordering. Neither
choice explains the late SP exceptions. The three phase totals for
[wait first](drain-first.json) are 442, 640 and 236. Even an oracle
choosing a different phase for every word leaves 67 misses. The
comparison is exploratory because these captures were already known.

## Reproducibility

The [receipts](read-order.json) cover 16 separately built variants.
Each digest binds the ordered block, image hash, hardware digest,
predicted change digest, step count and error count for every reset.
Each matched one of the three full prediction archives exactly at
phase zero. In the table, 1 means the change was present.

| Start MMIO service before drain (M) | Overlap RDRAM miss (B) | Wait for deadlines (W) | Phase-zero misses |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 498 |
| 0 | 1 | 0 | 498 |
| 1 | 0 | 0 | 498 |
| 1 | 1 | 0 | 498 |
| 0 | 0 | 1 | 442 |
| 0 | 1 | 1 | 442 |
| 1 | 0 | 1 | 602 |
| 1 | 1 | 1 | 602 |

X is the incoming executable. R applies M, B and W. F changes FIFO
acceptance, S suppresses failed conditional stores, L uses raw load
data, A changes AI batching and D preserves partial DP commands.
F, S, L, A, D and SLAD each matched X on all 78 resets. FR and FRSLAD
matched R. The unchanged IP2 scores do not imply these edits are
equivalent outside this panel.

To rebuild one of these historical diagnostics, use a full checkout
containing b572e16 and an unused path outside the checkout. The script
extracts that revision's candidate and reverses the unselected hunks
of [the repair set](edits.patch). These ablations intentionally contain
known defects and lack the later proof annotations.

```sh
work=$(mktemp -d)
python3 -B tools/timing_candidate/variant.py W "$work/W"
(cd "$work/W/tools/nemu64_runner" && cargo-rattle build --release)
```

The [matched job ledger](matched-jobs.csv) is a different panel with
336 model inputs. It compares the prior repaired version, that same
version after framing the load helper, and the wait-first alternative.
All 336 runner logs were byte-identical before and after annotation.
Wait-first changed 59 pipeline logs. Default mode kept 168 passes.
Both pipeline versions passed 58/98 asserted jobs and 30/70 discovery
jobs against existing model expectations. The 40 assertion failures
and 40 discovery disagreements remain visible. Log differences can
include changed step counts. They are not hardware residuals.
