# Matched Count drift predictions

Freeze before any new measurement. This follow-up uses the previously
reported [held misses](drain_qualification.md), so it is explanatory.
Retain the frozen intervals and all four misses. No phase or nonce
selection after scoring. Keep the three wait-first silent phase-3
challenges from the first, second and held packaged batches in order.
Replay **each** private input across the four pinned images below and
on both the original and instrumented model. Never reuse these challenges
for a physical capture. Both loaders carry byte-identical linked payloads
for each reporting variant.

| Observer | Loader | SHA-256 before challenge |
|---|---|---|
| normal | stub | 60c2d340645ba7d287ae4b7a4b66d1d8820853fd4e6e5135fa503203fe03defc |
| silent | stub | dde8fc1865ea5b9ab7d3e68ed44725bbb5caaef23a2637360ce72e3e4d11ab6e |
| normal | ELF | 789613d929a7617e5cc08ffc83ed93b3e19e1c742fc95fdb0a2e625130038f71 |
| silent | ELF | 9148e31151aac1fa11c18175f649bc5adbc2f7b9f34f34655bfb2552bb447374 |

Scope is NTSC warm I_boot, retained same-image primer, 8 MiB, no
controller input and 50 million steps each for primer and measured leg.
Use pipeline timing and wait-first phase 3 only. The original runner
SHA-256 is 704d7d741a06e3aab04cbc29239856a0cf1ee4b3a032ed211626a611b2a952d0.
The original stdout must equal instrumented stdout byte for byte and the
three packaged silent outputs must reproduce their private receipts.
Require all entry, trial, nonce, checkpoint and cleanup controls. No new
axioms. Timing is UNPINNED. All 22 primary interactions per observer
remain unresolved against silicon. No hardware session.

## Predictions

1. Count changes at zero-based trials 33 and 34 will be accounted for
   by the wait for SP ACK, a possible RCP synchronization clock and
   the half-Count phase. At entry let C be the CPU cycle and H the
   Count half bit. Expect SW at C+3, read at C+12 and no prior backlog.
   The issued store is due 108 ticks after rounding its issue tick plus
   six up to a multiple of nine. Wait to the first CPU boundary at or
   beyond that deadline. Add one cycle if the resulting cycle modulo
   three is one, then 14 for MI. The closing Count read should begin
   30 + wait + synchronization cycles after entry. Expect raw Count
   floor((elapsed + H)/2). Compare all six matched inputs per loader,
   including controls at both addresses. Any unexplained cycle or
   Count discrepancy stays visible.
2. On the measured leg, all 24 MI_INTR reads per image will show MI.VI
   high only on the stub normal image. In that image expect a new VI
   interrupt after measured display setup and before the first timed
   MI_INTR read. In packaged normal expect no such intervening edge.
   Both silent images should stay low during the reads. Test the bit
   pattern and proposed event ordering independently. Keep all six
   returned bits, and retain IRQ generation even when already pending.
3. Challenge-dependent drift should first be visible between the silent
   packaged primer's final timed read and warm re-entry. Compare
   instruction and cycle totals at both boundaries. No specific CRC
   path is assumed. Earlier differences or an identical late boundary
   leave this explanation unresolved.

The 12 measured rows and corresponding instrumented repeats form a
matched diagnostic. Count misses against the old frozen intervals in
the three original silent rows separately from the nine combinations
with a different observer or boot image. No update to those ranges.
