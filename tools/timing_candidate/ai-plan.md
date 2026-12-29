# AI pipeline diagnosis before instrumented replay

Use the eight AI pipeline jobs in [matched-jobs.csv](matched-jobs.csv)
per variant and their original private challenges. Bind each to its
complete image SHA-256 and historical stdout. Domain I_boot, NTSC 8 MiB,
no controller input, cold assertions separate from warm same-image
discovery, 50 million steps per leg and 120 seconds per process.
No new hardware assumptions or proof axioms. All timing UNPINNED.
The [prior misses](log-review.md) remain four cold stops and 44
warm discrepancies per candidate until the evidence is classified.

Predictions before inspecting the new traces or scoring against
the earlier hardware archives follow.

1. Both read orders will show BUSY on the first status read and
   zero on the following length read for the eight-byte submissions
   at 2259.1 and 2404.3. A single eight-byte prefetch completes
   the head between register samples. No DAC consumption is needed
   for this result. In 2404 the queue should stay unchanged through
   both disabled snapshots. Enabling restarts the prefetch timer.
2. Starting from each sampled post-submit and post-enable state,
   36, 37, 38 and 200,000 CPU clocks of individual device service
   should match one batched call in all AI fields and IRQ result,
   with no more guest writes. The isolated eight-byte target should
   first move at 37 additional clocks when enabled. With a waiting
   descriptor a promotion should raise IRQ. A final drain should not.
3. Require original stdout including step counts, no controls dropped
   or implicit zero filling after a cold stop. Compare warm words
   against both prior physical visits separately if raw samples exist.
   Preserve differences with either source. Hardware tests sample
   registers at separate instants and cannot prove a waveform, an
   exact 38-clock interval or the cause of a timing difference.
