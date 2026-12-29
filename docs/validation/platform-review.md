# What the test ROM still needs

Use the current suite for routine regressions. Keep the [five IP2 disagreements](platform-regression.md)
open. Passing the suite cannot establish full console accuracy.

Grok reviewed the probe inventory first and prioritized interrupt delivery,
exception state and RDP pixel output. Claude reviewed those proposals and
prioritized separating the IP2 timing variables and exercising negative
controls. Agy reviewed both sets and identified DMA boundaries, FIFO
pressure and repeated interrupt delivery. These are proposed tests.
The [probe inventory](../../tests/hw_probes/README.md) describes existing coverage.

## Results of this pass

See the [follow-up campaign](platform-followup.md) for the 78 physical
captures, the audio correction and the unstable IP2 samples. The priorities
below describe the original plan. The remaining work is narrower.

| Area | Tested | Still open |
|---|---|---|
| IP2 | Slot type, cache placement, repeated calls and selected invalidations | Phase isolation and timing model |
| Interrupt entry | SP, PI, DP, AI, VI, three independent gates and ERET | Reassertion during a handler and simultaneous sources |
| Exceptions | Delay slots, AdEL, SYSCALL, TLB refill and invalid entries | Nested EXL and mapped delay-slot recovery |
| RDP | Guarded fills, clipping, RDRAM and XBUS, freeze and release | Flush during active command execution |
| DMA and audio | Odd PI lengths and boundaries, queue overflow, drain IRQ and VI latching | Competing DMA and audio source address |
| Hardware | Physical controller channel 0 with reported accessory | Origin of SI bit 3, legacy probes, cold power, 4 MiB and a second revision |

## Original implementation order

1. **Isolate IP2 visibility.** Retain 1037 and 1100–1107 unchanged. At each
   existing gap, substitute independent integer instructions for NOPs,
   then vary the store's position within a 32-byte I-cache line. Pin the
   emitted words and record the store and sample PCs. Capture Cause before
   any readback that might stall the CPU. Compare source pending, mask,
   early Cause and late Cause separately. Repeat with a warmed line and a
   forced fetch miss. Reproduce the original pattern as a control before
   changing the model.
2. **Deliver a real interrupt.** Start with SP, then isolate VI, AI, PI
   and DP individually on MI's IP2 path. Count entries, save Cause, EPC,
   Status and MI state, acknowledge the source and return via ERET.
   Require one interrupt entry with ExcCode 0 and EPC in the allowed
   instruction range. Check for reentry during a bounded quiet interval.
   Disable IE, IM2 and the MI source mask independently and require zero
   entries over the same interval with the source still pending.
3. **Exercise exception recovery.** Reuse the existing alignment and
   SYSCALL controls in next_tc and next_tm. Test ordinary and branch
   delay slots. Fix BEV, EXL and address mode. Distinguish TLB refill,
   matching invalid entry and nested EXL. Record the actual vector, EPC,
   BD, ExcCode, EXL, BadVAddr where defined and destination register.
   For a recoverable miss, install the mapping and check that retry
   commits the intended result exactly once.
4. **Check RDP writes in memory.** Send an original fill command list
   through RDRAM and XBUS. Exercise 16- and 32-bit pixels, unequal fill
   halves, scissor clipping and odd edges. After bounded SyncFull,
   read uncached pixels and guard rows against an independently computed
   pattern. Check DP interrupt acknowledgement and freeze/flush recovery.
   [The model's fill path](../../crates/n64/src/rdp_ops.rt) supplies the
   implementation under test.
5. **Stress the interfaces.** Extend PI's 16-byte control with odd lengths,
   offsets, boundary crossings and competing DMA. Capture every changed
   byte, guards, busy and error bits. Submit a third buffer to full AI
   and observe drain order and interrupts. Program two VI line matches
   and record CURRENT, MI pending and acknowledgement order. Start in
   discovery mode wherever the documented outcome is ambiguous.
6. **Expand hardware coverage.** Add a separate physical SI profile with
   recorded controller and accessory state. Qualify legacy probes for
   paired physical capture, starting with T12–20. Repeat safe cases from
   cold power and deliberately varied warm state, keeping them separate.
   Validate 4 MiB layouts before running without expansion memory.
   Replicate on another console revision before generalizing.

## Acceptance criteria for each new profile

* Cite the manual section or label the hypothesis. Specify the initial
  state, input domain, instruction or poll bound and timeout outcome.
  Report unresolved observations separately from invalid captures.
* Pin the linked instructions. Deliberately corrupt an output and a
  measured instruction and require the checks to reject each. Both
  variants share code and can share the same error.
* Run both models via `make regression` on the builder. GitHub Actions
  runs source policy and `make regression-images` including host tests.
  Record model execution separately.
* Audit three normal and three silent runs per hardware configuration
  and reset class. Keep the first failure. A stable disagreement remains
  unresolved until explained. Keep timing assumptions explicit.
