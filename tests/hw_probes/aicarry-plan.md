# AI descriptor carryover controls before replay

The [offset study](aioff.md) left ten differences across the six exact
repeat captures per profile. Four are outside 2259.1 and 2404.3.
Use the original [model records](../../tools/timing_candidate/ai-window.json)
and guest matrix, controller-free warm NTSC I_boot, 8 MiB, 50 million
steps per primer and leg, 120 seconds per invocation. Recheck both
lane models and both observers. No hardware operations or proof
assumptions. All timing stays UNPINNED.

Predictions for the original windows follow.

1. At 2260.1 the queue contains the new 16-byte head, not a promoted
   descriptor. Eight audio bytes from 2259 should remain prefetched,
   still allowing the first eight-byte beat from this descriptor.
   Expect LEN eight with BUSY and IRQ set.
2. After the long disabled wait at 2411.3, 2413.3 and 2416.3 expect
   no retained audio bytes. The 256-byte head belongs to the priming
   write. At 2411 the 16-byte candidate is the tail. At 2413 and
   2416 expect the primed 256-byte tail to survive attempted writes of
   zero and eight respectively. Expect LEN 248 with FULL and BUSY,
   MI.AI clear, no new completion or promotion by the LEN sample.
3. Test all ten differences for exactly one eight-byte beat between
   STATUS and LEN. Compare the predicted state to an independent
   elapsed-clock calculation including DAC service. Check the guest
   and archived physical field values separately. Do not infer a
   physical timer or FIFO occupancy from these traces.

Fresh controls use the same measured PC layout in separate stub images.
Use three paired offline inputs per model and observer. Require
instrumented and plain stdout equality, valid transport, linked words,
empty entry and recovery. Keep every discrepancy. Hold the CPU model
fixed and vary only the following instructions.

* Zero. Mask candidate lengths to three bits before the separate
  16-byte case. Only the eight-byte candidate changes at each depth.
  At 2260 expect the retained bytes to disappear and the new head
  to have the same eight bytes remaining at LEN.
* Paused. Cross a disabled hold of 8192 or one iteration with the
  original queue, an eight-byte candidate instead of 16, or a zero
  second priming write instead of 256. In the long-hold tests expect
  all three target head readbacks unchanged. The altered 2411 tail
  should survive until promotion. With a zero second prime expect
  2413 and 2416 still full with zero tail before promotion.
* On short hold, expect at least one retained prefetch above eight
  bytes in the target rows. Such carryover can block the initial beat
  unless a DAC opportunity frees space before the sample. Use all
  18 paused cases to check that prediction independently. A change
  without sufficient occupancy or DAC service would require review.
  These are model predictions. No new images have silicon scores.
