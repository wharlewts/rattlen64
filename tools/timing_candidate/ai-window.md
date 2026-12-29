# Why the eight-byte AI assertions stop

In these two optional pipeline builds, **STATUS still reports BUSY
when the next LEN read already reports zero**. The guest packs three
successive reads into one word. The pipeline model moved the eight
bytes into its internal FIFO between STATUS and LEN. At MI_INTR, eight
bytes were still prefetched, one buffer had completed and no new bytes
had reached the DAC. This explains both assertion stops in each observer.
It does not establish that real DMA takes 38 clocks.

## Matched model replay

The [predictions](ai-plan.md) preceded the instrumented replay. All
16 measured logs including step counts matched [the ledger](matched-jobs.csv)
byte for byte. Use its eight AI pipeline image SHA-256 values and both
stdout hashes per job. The [summary](ai-window.json) gives measured and
primer steps, tracer hashes and per-job trace digests. Scope is synthetic
I_boot, NTSC, 8 MiB, no controller inputs, 50 million steps per leg,
120 s per process. Cold assertions and warm same-image discovery stay
separate. All timing is UNPINNED. No new proof axioms or hardware runs.

Clock offsets begin just after the candidate write in 2259 and just
after enabling DMA in 2404. The post-step windows match across reset
types and normal/silent observers. Each stored event is the elapsed
CPU clocks, masked guest register value and remaining prefetch timer.
A completed transfer reloads the timer to 38.

| Case | Order | STATUS | LEN | MI_INTR | Guest word | Embedded |
|---|---|---:|---:|---:|---|---|
| 2259.1 | overlap | 23 | 45 | 61 | 0x40000004 | 0x40000044 |
| 2259.1 | wait | 22 | 44 | 60 | 0x40000004 | 0x40000044 |
| 2404.3 | both | 22 | 45 | 60 | 0x40000000 | 0x40000040 |

The disabled 2404 queue retains eight bytes and timer 38 at submission
and both disabled snapshots. The enable step ends with 37 clocks left.
Copies of the enabled target state complete the first prefetch at +37.
Across 2,112 isolated checks, one batch and individual steps agreed on
all AI fields and the OR of newly raised interrupt events. A separate
event calculation reproduced the exported queue, phase, DAC and completion
fields and IRQ return at +36, +37, +38 and +200000 clocks, including
promotion with a queued descriptor. These checks assume no intervening
writes. They cover a bounded set of sampled states.

Per read order, the four cold stops report 128 of 472 planned records,
leaving 344 unobserved. The four warm jobs report all 472 records with
44 embedded mismatches, four per zero observer and 18 per paused
observer. No word changes with read order. Guest readback reconstruction
covers the two intermediate zero snapshots and four intermediate paused
snapshots wherever emitted, including every discrepancy. The monitor
records device events before guest reporting. Later events in a cold
kernel cannot supply missing guest records.

## Archived physical observations

Each list follows acquisition order, alternating normal and silent.
Counts compare *all* 124 zero or 112 paused words with pipeline output,
including controls. The [repeat visit](../../docs/validation/architecture-repeat.json)
uses matching warm images. The [initial visit](../../docs/validation/architecture-initial.json)
uses different images and original predictions and is contextual only.
Their blocks give separate ROM hashes, sample digests and acquisition
metadata. Each visit used warm I_boot, 8 MiB and no controller input.

| Visit | Zero unresolved per run | Paused unresolved per run |
|---|---|---|
| Initial | 0, 1, 1, 1, 1, 1 | 0, 0, 0, 0, 0, 2 |
| Repeat | 0, 1, 1, 1, 2, 1 | 1, 0, 0, 1, 0, 2 |

Every repeat discrepancy has eight **more** bytes in hardware LEN,
with status and MI.AI preserved. Five of six repeat runs still had
eight bytes at 2259.1. Five of six had zero at 2404.3. These observations
leave service phase and the actual register sampling instant unresolved.
The reported CPU clock windows describe model instructions only.
Changing one global beat latency on this evidence would risk moving
both cases together. A future discriminating test could vary only the
gap before LEN at both anchors and retain paired observations and the
disabled wait control. No hardware timing claim is released here.

## Reproduction

From this directory run the public archive and event checks with

```sh
python3 -B test_ai_window.py
```

For a private replay use four scratch copies of the crates and runner
from 4fcd348. Apply the crates portion of tandem.patch, drain.patch
for wait only, lane.patch, ../external_suites/warm-entry.patch for
warm only, then [the host observer](ai-window.patch). Build the release
runner for each and name it ai-{overlap,wait}-{cold,warm}. MATRIX holds
the two matrix-final-{overlap,wait}-lane directories with historical
hashes, inputs and replayed logs. COLD contains the assertion images
and WARM contains obs-zero and obs-paused. SCRATCH must be a fresh
private directory outside the checkout. The script creates it.

```sh
python3 -B ai_window.py "$MATRIX" "$SCRATCH" --replay "$COLD" "$WARM" "$BINARIES" > "$RESULT"
python3 -B ai_window.py "$MATRIX" "$SCRATCH" | cmp - ai-window.json
```

Rebuilding may change executable hashes. The public summary stores warm
changes as case, index and pipeline value, and visit misses as case,
index and physical value. Public tests reconstruct physical scores
from the archived captures. Rechecking trace contents and stdout requires
the private inputs. Keep those inputs, binaries and raw traces private.
