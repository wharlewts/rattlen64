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
