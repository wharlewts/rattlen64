# DP acknowledgement before the terminal interrupt

Does a write of MI_CLR_DP_INTR while the pipe is busy suppress the
later SyncFull interrupt? [next_terminal](terminal.md) identified an
opportunity to test this after 1,280 cumulative loop iterations.
Both list lengths had CURRENT at END with masked STATUS 0x60 and MI.DP
low. The physical comparison below requires these observations again.

## Matched intervention and predictions

All trials keep FLUSH clear. One CPU store to MI_MODE at 0xA4300000
issues either zero or 0x800. The [MI model](../../crates/bus/src/regs.rt)
treats zero as inert and bit 11 as clear DP interrupt. See also the
[SDK register references](flush.md) and [MIPS Interface](https://n64brew.dev/wiki/MIPS_Interface).
The zero write controls for the MMIO access itself.

| Case | Commands | MI_MODE value | Role |
|---|---:|---:|---|
| 2761 | 70 | 0 | Control |
| 2762 | 70 | 0x800 | Early acknowledgement |
| 2763 | 78 | 0x800 | Reserved early acknowledgement |
| 2764 | 78 | 0 | Reserved control |

The [linked-word test](test_earlyack.py) checks that all 45 words from
the START store at 0x80000824 through the MI read at 0x800008d4 match
the prior kernel at the same addresses. The next instruction at
0x800008d8 stores a value selected before submission. The next two
instructions read STATUS and MI_INTR. No branch, dwell or recording
intervenes. The write is unconditional. Eligibility is checked offline.

Score the 70-command pair first. Apply the same rules to 78 commands
without tuning. The physical prediction is a later IRQ in both trials
of each pair, first seen at the 2,048-iteration observation. A later
IRQ first seen in different windows suggests a timing difference.
If only the control has a later IRQ, record apparent suppression through
the last idle observation. No claim extends past that read.

The [synchronous model](../../crates/rdp/src/lib.rt) predicts MI.DP high
before the store, then low only for the two acknowledgement cases.
It has already executed SyncFull. This is an ineligible interval for the
physical experiment. The control also checks that the instrumented
model retains a latched IRQ when written zero.

## Recording and safety

Follow the [physical discovery procedure](README.md#physical-builds-and-offline-comparison).
Plan three warm instrumented/silent pairs with fresh manifests and nonces.
Keep image hashes, reset and controller domains, hardware configuration,
horizon and unresolved counts per capture. Inspect recovery before
each repeat. Preserve the first failure. Keep cold and warm runs separate.

The probe uses the same guarded PipeSync list, terminal SyncFull and
separate recovery SyncFull as [next_terminal](terminal.md). It issues no
drawing commands. Polls stop at 16,384 reads. Case 2760.0 must equal
`0x45414b31`. Codes 1–13 use the [DP recovery stages](flush.md).
Code 14 reports a failed pre-submission SyncFull or guard check. Stop
DP submissions on any recovery failure until idle and the cause are
verified. Retain the untouched `0xdeadbeef` suffix.

The 125-record block has a checkpoint after 63 records. Each trial has
31 words using the [terminal layout](terminal.md#reading-the-125-records),
with an additional observation packed into word 11.

| Index | Observation |
|---|---|
| 0, 1 | MI.DP after initial ACK, STATUS before clearing FLUSH |
| 2–10 | STATUS, CURRENT and MI.DP triplets immediately and after 64 and 1,024 loops |
| 11, 12 | Packed pre/post values around the MI_MODE store and raw pre-write CURRENT |
| 13–20 | Packed STATUS/IRQ and CURRENT pairs after 2,048, 3,072 and 131,072 loops, then at idle |
| 21 | MI.DP after final ACK of the measurement |
| 22–25 | Independent SyncFull IRQ, idle STATUS, recovery CURRENT and acknowledged IRQ |
| 26–30 | Surrounding guards and both SyncFull high words |

In word 11, bits 8–18 are pre-write STATUS, bit 5 is pre-write MI.DP,
bits 19–29 are post-write STATUS and bit 30 is post-write MI.DP.
Subsequent pairs use only bits 8–18 and 5. STATUS has mask 0x777 and
MI.DP has mask 0x20. Delay counts are cumulative. Timing is UNPINNED.

## Interpretation

Call `earlyack.diagnose(words)` on the 125 observed u32 values keyed by
`(case, index)` from one validated discovery block. Inspect `windows`
and compare `short` and `reserved` separately.

- `recovered` requires every trial to pass idle, END, acknowledgement,
  fresh SyncFull and guard checks. Any failure invalidates both comparisons.
- `low_window` requires initial activity, valid flag and address samples,
  CURRENT at END before the store, both STATUS reads at 0x60, and low
  MI.DP on both sides. An unexpected fall in IRQ away from the intervention
  invalidates the window. The last two observations must be settled at
  idle and END for comparison.
- `eligible` requires both matched windows and a later IRQ in the control.
  Otherwise the comparative findings are null. Inspect `first_later` for
  each raw trial even when the pair is ineligible.
- `later_irq` and `same_window` track return of the IRQ in the ACK case
  and agreement with the control's first later sample.
  `suppressed_through_idle` records absence across all later samples.

The reads are sequential. They cannot exclude an interrupt arriving
between the last pre-write read and the acknowledgement itself.
The busy brackets reduce ambiguity but cannot identify an internal
pipeline phase or prove cancellation of a future event.
