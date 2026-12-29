# DP progress with FLUSH held

Use `next_progress` to distinguish ordinary asynchronous DP command progress
from a change associated with FLUSH. The [original observation](../../docs/validation/architecture.md)
left a gap between the earliest read and the end of a long delay.
The [original protocol](flush.md) gives the SDK sources, memory layout
and recovery stages for this follow-up.

## Before capture

Follow the [physical discovery procedure](README.md#physical-builds-and-offline-comparison).
Run the linked-word checker on both builds. Use fresh manifests and nonces
for each capture. Plan three warm instrumented/silent pairs. Inspect the
first block and its recovery before each repeat. Keep cold boots separate.
Record image hashes, reset domain, controller and Pak state, hardware
configuration, instruction horizon and unresolved differences per capture.

The 121 records include a checkpoint after 61. Record 2560.0 must be
`0x50524731`. A stage code 1–13 identifies the corresponding
[recovery failure](flush.md). Preserve that capture and the untouched
`0xdeadbeef` suffix. **Stop DP submissions after a failed recovery** until
the operator has verified DP idle and investigated the failure.

## Trial schedule

Cases 2561–2564 use CLEAR, SET, SET, CLEAR at one instruction site.
Each submits 2,047 PipeSync commands and a terminal SyncFull in guarded
RDRAM at `0x002e0000` through `0x002e3fff`. There are no drawing commands.
The CPU samples pre-write status, writes the selected control, then
captures sequential DPC_STATUS, DPC_CURRENT and MI_INTR reads.
Status uses mask `0x777`, CURRENT is raw and MI.DP uses mask `0x20`.

| Index | Observation |
|---|---|
| 0 | MI.DP after acknowledgement |
| 1 | Status before control write |
| 2–4 | Immediate triplet |
| 5–7 | After 64 loop iterations |
| 8–10 | After 1,024 cumulative iterations |
| 11–13 | After 131,072 cumulative iterations, before release |
| 14–16 | Immediately after unconditional CLEAR |
| 17–19 | After bounded idle poll |
| 20 | MI.DP after acknowledgement |
| 21–24 | Recovery SyncFull IRQ, idle status, CURRENT, acknowledged IRQ |
| 25–29 | Guards and SyncFull sentinels |

The three delay loops execute 64, 960 and 130,048 iterations respectively,
with three instructions per iteration. Snapshot and setup instructions add
overhead. No polls or conditional exits occur while the probe holds FLUSH.
Polls outside this window stop after 16,384 reads. The kernel requires
idle and CURRENT at END before starting a fresh recovery SyncFull.
Timing is UNPINNED.

## Interpreting one block

The [model](../../crates/rdp/src/lib.rt) drains at unfrozen DPC_END.
`progress.EXPECTED` predicts immediate END and IRQ in every case.
Use `progress.diagnose(words)` separately for hardware, supplying all
121 observed u32 values keyed by `(case, index)` from one validated
discovery block. Inspect the six triplets in each `windows[case]["samples"]`.

- `recovered` requires completion, acknowledgements, final idle at END,
  recovery results and guards. `controls` also requires valid CLEAR traces
  with idle, END and IRQ by the last held sample through idle.
- `valid` requires expected latch states, masked fields, aligned in-range
  nondecreasing CURRENT and no IRQ loss before ACK. Inspect invalid
  observations separately. A rejection is unresolved evidence.
- `bracketed` requires controls and two valid SET trials with DMA, command
  or pipe activity immediately before and after each SET.
- `asynchronous_controls` requires both CLEAR trials to start below END
  with IRQ absent and to advance by the last held read.
- `set_only_plateau` additionally requires busy brackets on all trials.
  Both CLEAR addresses must advance from 64 to 131,072. Both SET addresses
  must stay fixed below END across those three samples, with IRQ absent
  through the hold and progress by the idle read after release.
- `end_without_irq` lists samples at END with no observed terminal IRQ.
  Compare the released and idle readings before interpreting a delay.

A sampled plateau cannot establish an exact stall interval. Sequential
reads may straddle completion. None of these signatures establishes
FIFO depth, discarded commands or a clock conversion. Keep per-run
differences visible even when recovery succeeds.
