# AI offset plan before scoring

Use only the synthetic clean-room boot and the warm pipeline runners
from the two existing experimental lane builds. This is offline testing.
No console invocation, no controller, no new proof assumptions. Warm
I_boot, NTSC, 8 MiB, same-image primer. Set a 50 million step limit per
leg and 120 host seconds per invocation. Timing remains UNPINNED.
Do not modify the guest or the AI model to fit the observed threshold.

Use the same eight-byte descriptor in both arms. One arm writes LEN
while enabled. The other enables DMA with LEN already written. Keep
the addresses of both the trigger and first load fixed. Enter the
last 0 through 23 resident NOPs via JR with the trigger in its delay
slot. Independently vary the wait before the trigger (64 or 8192
iterations). Swap the first two reads between STATUS then LEN and
LEN then STATUS. Always read MI_INTR third. This gives eight images
in each observer form. Run three model challenges per lane and image
with the same challenges across paired controls. Suppress variable
primer observations during cold startup. Compare instrumented and
plain stdout including step counts.

1. Require completion, idle at entry, no IRQ after ACK, the empty
   pretrial and final states and recovery on every trial. Require
   the disabled buffer to report BUSY, LEN 8 and MI.AI pending both
   before and after the hold. The empty enabled arm should remain
   idle. A failed control blocks interpretation of that comparison.
2. The [prior model windows](../../tools/timing_candidate/ai-window.md)
   predict a 37-clock remainder just after the trigger in both arms.
   Expect one clock per NOP. With a 22 or 23 clock uncached read,
   the first sample should be before completion for offsets 0–13,
   potentially mixed at 14 and after completion or coincident at
   15–23. The second sample should always be after completion. Only
   the first read can observe the busy descriptor. MI.AI belongs
   to submission and should have been acknowledged before enable.
   Check both the guest words and independent device advancement.
3. Count matched observer, order and hold effects at each offset.
   Equal offsets need not give equal elapsed clocks. Test whether
   the difference in the two registers can be explained by their
   separate sample times. For each first-read clock report all
   observed register values, including any boundary disagreement.
   No fit of a new service constant is permitted.
4. Keep physical evidence separate. Reconcile every exact-image warm
   repeat for the original zero and paused profiles. Preserve all
   disagreements, lengths, IRQ and status fields. Report the
   historical anchor pair by acquisition order and avoid claiming
   contemporaneous measurements. No archived capture runs the new
   guests and no physical timing inference follows from the model.
