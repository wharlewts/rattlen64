# DP terminal synchronization

This discovery probe asks whether CURRENT first reaches END in an earlier
sample than the first MI.DP interrupt. It uses the same guarded PipeSync
and SyncFull commands as [next_progress](progress.md). See the
[DP protocol](flush.md) for register and command references.

## Predictions fixed before capture

The prior long list reached roughly 70 commands by the 1,024-iteration
read. The primary length is 70 commands including the terminal SyncFull.
Reserve the 78-command pair for a separate check of the prediction.
The extra eight commands move END by 64 bytes while retaining the same
starting address and END alignment within a 64-byte region.

| Case | Length | FLUSH | Physical END | Predicted first CURRENT at END |
|---|---:|---|---|---|
| 2621 | 70 | CLEAR | 0x002e0230 | after1024 |
| 2622 | 70 | SET | 0x002e0230 | after1024 |
| 2623 | 78 | SET | 0x002e0270 | after1280 |
| 2624 | 78 | CLEAR | 0x002e0270 | after1280 |

From the START store through the 1,024-iteration observation, the same
38 instructions run at the same I-cache line offsets as next_progress.
The additional 256 loops give the reserved list another chance to reach
END. This is a hypothesis about a read window. Prior progress between
64 and 1,024 loops does not establish a constant processing rate.

Score the following for each length independently, without adjusting
windows or thresholds after inspecting either pair.

- `predicted_crossing` requires both first END reads in the table's window.
- The primary prediction, `delayed`, requires END with no IRQ followed by
  a later IRQ in both trials. The competing `coincident` prediction requires
  first END and first IRQ in the same sample for each trial.
- `same_windows` predicts matching first END and first IRQ windows across
  CLEAR and SET. This measures agreement only at the sampled resolution.

A mixed pair may satisfy neither timing prediction. A missing IRQ leaves
all IRQ comparisons null. Retain observations of IRQ with short CURRENT
and END without IRQ. The CPU reads STATUS, CURRENT and MI_INTR sequentially.
A single sample can straddle completion. Neither FIFO occupancy nor a
cycle latency follows from these measurements. Timing remains UNPINNED.

## Protocol and recovery

Use the [physical discovery procedure](README.md#physical-builds-and-offline-comparison)
and verify both linked kernels. Plan three warm instrumented/silent pairs
with separate manifests and nonces. Preserve each image digest, reset and
controller domain, hardware configuration, horizon and unresolved count.
Inspect recovery before every repeat. Keep cold and warm captures separate.

At idle the kernel rebuilds the list in uncached RDRAM at PA 0x002e0000.
It checks the SyncFull high and low words and the trailing guard before
submission. The held interval contains only fixed delays and reads with
local recording. FLUSH clears unconditionally before polling for idle.
A fresh recovery SyncFull at PA 0x002e4100 follows idle, an acknowledgement
and confirmation that CURRENT reached END. Every poll stops after 16,384
reads. No drawing or texture commands are issued.

Record 2620.0 must equal `0x54455231`. Stages 1–13 use the
[existing failure codes](flush.md). Stage 14 means the pre-submission check
failed. Retain the untouched `0xdeadbeef` suffix. **Stop DP submissions on
failed recovery** until the operator verifies idle and investigates.

## Reading the 125 records

The checkpoint follows record 63. Each of 2621–2624 carries 31 words.

| Index | Observation |
|---|---|
| 0, 1 | MI.DP after initial ACK, STATUS just before writing the control |
| 2–4, 5–7, 8–10 | STATUS, CURRENT, MI.DP triplets immediately, after 64 and after 1,024 loops |
| 11–12, 13–14, 15–16 | Packed pairs after 1,280, 2,048 and 3,072 loops |
| 17–18, 19–20 | Packed pairs after 131,072 loops while held, then at idle after release |
| 21 | MI.DP after ACK |
| 22–25 | Fresh SyncFull IRQ, idle STATUS, CURRENT and acknowledged IRQ |
| 26–30 | Surrounding guards and both SyncFull high words |

Loop counts are cumulative. STATUS uses mask 0x777 and MI.DP uses 0x20.
Packed pairs store `(STATUS << 8) | MI.DP` followed by raw CURRENT.
Both layouts read registers in the same order.

Use `terminal.diagnose(words)` on all 125 observed u32 values keyed by
`(case, index)` from a single validated block. The `windows` field keeps
the samples. `recovered` checks completion, final idle and END, guards,
acknowledgements and the independent SyncFull. Each comparison also
requires valid latch states, aligned nondecreasing in-range CURRENT, no
IRQ loss before ACK and DMA, command or pipe activity around the control
write in both trials. `bracketed` requires both pairs eligible. Keep
ineligible results unresolved. The synchronous model in `terminal.EXPECTED`
predicts immediate END and IRQ and therefore supplies no active bracket.
