# Position probe transfer to packaged observers

## Frozen before the packaged replays

Reuse the [position replication thresholds](../../tests/hw_probes/slot_replay.md#position-replication-plan)
from 868782d without modification. The only intended input changes are
the packaged images and fresh host challenges. Keep the 18 first-batch
scheduler binaries identified by the [archive](../../tools/timing_candidate/slots.json),
with extra fetch and refresh enabled. Keep the service-time choice of
half-line. Use 8 MiB NTSC warm I_boot with same-image primer, no
controllers and a 50 million CPU step ceiling per leg. No new proof
axioms or physical measurements. Timing remains UNPINNED.

| Span | Observer | Complete image SHA-256 |
|---|---|---|
| 160 | normal | aa1200b33429811196430c9ac05afc0f5ad7a566f8b411c8f6337e6ccf42a200 |
| 160 | silent | 7a91dd7005953322ea194467d618a705a490f8c4a252ad77aa82bdfffdb91120 |
| 240 | normal | 20162810792f7a411ccfba4d1887bf49dacca0cbe6236806271a516072c6fe64 |
| 240 | silent | e93f9962a1b7ce5151f109d9ad9245fda6562c2a00b4490880d54af06af80725 |

Use three fresh inputs per build, span, mode and observer, or 432
model legs. Require all default and pipeline controls. Compute signed
bounds over the 81 choices within each pipeline cell. Report both
CPU banks and both observers separately. Never pick a phase using the
outcome. For 160 require L strictly above +640 and F and M strictly
below +640. For 240 require M strictly below −256 and L strictly above
−256. Count boundary contact or crossing as a miss. Keep the 24 F
cells at 240 unscored. Invalid controls block a transfer conclusion.
All 144 cells remain open against silicon even if all 120 predictions
transfer to the new observer builds.

## Packaged replay results

**119 of 120 predictions transferred.** All 432 model legs passed their
controls. The exception was the 240-pixel midpoint scheduler MB116,
silent observer, CPU bank 2. Its signed interaction shifted from −843
in the original batch to −228 in each packaged trial. The frozen
prediction required a value strictly below −256. The sign held, but
the result missed the threshold by 28 Count units.

The table gives matches per six binaries in each cell, with both
address progressions and all three phases retained. The F240 row
shows the number deliberately left unscored. F uses fixed slots,
L uses window-leading slots and M uses window midpoints.

| Span | Slots | Normal bank 2 | Normal bank 3 | Silent bank 2 | Silent bank 3 |
|---|---|---:|---:|---:|---:|
| 160 | F | 6/6 | 6/6 | 6/6 | 6/6 |
| 160 | L | 6/6 | 6/6 | 6/6 | 6/6 |
| 160 | M | 6/6 | 6/6 | 6/6 | 6/6 |
| 240 | F | 6 unscored | 6 unscored | 6 unscored | 6 unscored |
| 240 | L | 6/6 | 6/6 | 6/6 | 6/6 |
| 240 | M | 6/6 | 6/6 | 5/6 | 6/6 |

For the failed cell, left same-bank minus other-bank was
106,388 − 102,042 = 4,346. Right was 106,108 − 101,534 = 4,574.
Their difference was −228. Normal reporting at the same settings
gave −1,011. Every one of the 144 packaged intervals collapsed to a
single value across the 81 combinations. Every interval differed from
the corresponding original interval. These are repeated model outputs.
The comparison does not isolate a cause of drift or resolve any of the
144 hardware cells.

### Reproduce the first batch

The [reduced archive](../../tools/timing_candidate/position-transfer.json)
keeps ordered references to all 128-word observations, step counts,
runner and image identities and the plan digest. The [qualifier](../../tests/hw_probes/vipos_qualification.md)
describes the physical-layout builds and offline runner. From
`tests/hw_probes`, use the following commands.

```bash
python3 -B position_transfer.py
python3 -B position_transfer.py --cells
python3 -B -m unittest test_position_transfer
```

The checker rebuilds the controls and signed bounds from the archived
words. It verifies the frozen text from c9f2a22 above this section and
the original training data. It cannot authenticate a private run or
its challenges. To reduce a separate batch, place exactly 36 reports
named `BINARY-SPAN.json` in a private directory and run
`python3 -B position_transfer.py --build "$DIR" > "$OUT"` with the
output path outside that directory. Inspect the result with
`python3 -B position_transfer.py --archive "$OUT" --cells`.

## Fresh challenges after observing the miss

A [second batch](../../tools/timing_candidate/position-transfer-repeat.json)
of 432 model legs used the same four images, 18 binaries and frozen
thresholds. All 432 controls passed and the same 119/120 predictions
held. MB116 silent bank 2 again gave −228. The repetition checks
stability on these builds. It adds no independent architectures and
does not erase the miss.

Every step count differed between corresponding legs. The decoded
vectors differed for 106/216 pipeline legs and 0/216 default legs.
All 144 signed interaction intervals were identical across batches.
The controls, scope and 144 open hardware cells are unchanged. Run
`python3 -B -m unittest test_position_transfer` from `tests/hw_probes`
to check both pinned reductions and recompute the comparison.
