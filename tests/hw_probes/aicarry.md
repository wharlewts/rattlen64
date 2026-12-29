# AI descriptor carryover and the ten repeat differences

**All ten differences remain unresolved.** The current model's first
eight-byte transfer falls between STATUS and LEN in every affected
original window. No descriptor promotion occurs there. Replacing the
pending descriptor does not move that transfer. Shortening the disabled
wait can block it, but does so systematically in the model. Hardware
differences on the original long wait were sporadic.

## Rechecking the original images

The [frozen predictions](aicarry-plan.md) precede the new controls.
We reduced the original [AI window jobs](../../tools/timing_candidate/ai-window.json)
again and reconstructed the six warm [repeat](../../docs/validation/architecture-repeat.json)
captures per guest in acquisition order, three normal and three silent.
Both lane models and both observers agreed on guest results. Count
each physical mismatch once. The initial visit has different image
hashes and is excluded. The table reports bytes for the LEN field.

| Guest row | Differences in six captures | Model | Hardware when different | Prefetched bytes in model at submit or enable |
| --- | ---: | ---: | ---: | ---: |
| 2259.1 | 5 | 0 | 8 | 0 |
| 2260.1 | 1 | 8 | 16 | 8 overlap, 4 wait |
| 2404.3 | 1 | 0 | 8 | 0 |
| 2411.3 | 1 | 248 | 256 | 0 |
| 2413.3 | 1 | 248 | 256 | 0 |
| 2416.3 | 1 | 248 | 256 | 0 |

STATUS and MI.AI match in all ten observations. The composite samples
span three reads, so BUSY alongside zero LEN is possible. Two forecasts
failed. At 2260 only the overlap lane retained all eight bytes.
At 2413 and 2416 the second 256-byte prime became a zero or eight-byte
pending length after submission. This follows the full-queue branch of
[AI enqueue](../../crates/vi_ai/src/ai.rt), which returns false and
updates the length. FULL alone cannot distinguish the two tails.

## Paired offline controls

Eight arms × two lane models × normal and silent × three deterministic
input ordinals gave 96 jobs. Each ran with plain and tracing binaries.
All 96 stdout pairs matched byte for byte. All guest gates and recovery
words passed. Each trace was checked against the separate AI event
calculation, including disabled DAC progress and split versus batched
service. The synthetic images use the clean-room boot stub. They do
not match the archived hardware hashes. Changes apply to the entire
guest including the primer, so these pairs do not fix prior DAC phase.

* In 12 pairs at 2260, masking the preceding eight-byte length to
  zero removed all carryover. The baseline retained four bytes twice
  and eight bytes ten times. Both arms returned eight at LEN in
  every pair. Neither occupancy blocks an eight-byte transfer.
* With 8192 disabled iterations, 2411, 2413 and 2416 all started
  enabled with zero prefetched bytes and read 248 in 108/108 windows.
  With one iteration they retained 16 and read 256 in 108/108.
  The counts include the baseline, a 16 → 8 candidate control and
  a 256 → 0 second prime control. The latter forecast failed at 2416
  because the eight-byte candidate replaced that zero. At the fourth
  STATUS sample, the head reflected the submitted tail in all three
  cases, including an empty queue after a zero tail.
* Across all 18 paused trials per short job there were 540 nonempty
  heads. All 72 with zero, four or eight bytes ready advanced one
  beat by LEN. All 468 with 12 or 16 ready stayed blocked. The 108
  empty heads are excluded from those counts. Shortening the wait
  leaves 2404 unchanged across all controls.

The next useful discriminator would hold the long wait and primer
fixed and delay just one warm LEN sample relative to STATUS in each
affected case. Separate that from a short hold sweep. The model's
internal phase and byte counts remain hypotheses about silicon.
No console runs, timing changes or new proof assumptions. Timing
remains UNPINNED.

## Reproduction

Scope is warm NTSC I_boot, 8 MiB, no controllers, pipeline mode,
50 million steps per primer and measured leg. No cold pooling.
The [receipt](aicarry-results.json) records ROM and runner SHA-256,
measured steps, stdout and trace digests, the original guest values,
and reduced vectors. Rows contain case, second prime tail if sampled,
ready bytes at submit, clocks to enable, then slots, head, tail, ready,
timer and DAC phase at the anchor. The final four fields give elapsed
STATUS, LEN and MI clocks and the packed guest word. The anchor is
submit for zero and enable for paused. No raw captures or images are
included.

From this directory, rescore the public reductions and run regression
checks with the following commands.

```sh
python3 -B aicarry.py
python3 -B -m unittest test_aicarry test_aioff test_paused test_zero
```

Full reproduction needs the private original matrix and AI window
jobs plus the existing warm binaries. PLAIN holds raw-{overlap,wait}-warm
from the [offset study](aioff.md). OBS holds ai-{overlap,wait}-warm
from [AI window](../../tools/timing_candidate/ai-window.md). Choose
two unused directories under build. A replay without reduction only
constructs the local inputs and jobs. Public scoring alone cannot
authenticate private stdout or rerun the observer.

```sh
mkdir -p build
python3 -B aicarry.py \
  --replay build/carry "$PLAIN" "$OBS" build/carry-jobs \
  --reduce "$MATRIX" "$ORIGINAL" build/carry build/carry-jobs
```
