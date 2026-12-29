# What the R4300i data sheet tells us

[SGI R4300i Microprocessor, rev. 0.3, April 1997](https://datasheets.chipdb.org/MIPS/R4300i_datasheet.pdf)
describes the CPU. It gives us independent checks on the model and a way
to choose experiments. N64 memory arbitration and the RCP still need
console evidence. References below use printed page numbers.

## Where the model needs stronger tests

| CPU behavior | Current model | Discriminating check |
|---|---|---|
| [p. 5](https://datasheets.chipdb.org/MIPS/R4300i_datasheet.pdf#page=5) gives a DC stall priority over a competing RF stall. | [Step](../crates/n64/src/lib.rt) calls fetch and execute in program order. [Pipeline service](../crates/n64/src/pipeline.rt) charges delays at each call. | Cross a cold instruction line with a prior load miss. Compare both cold, each cold alone and both hot. A sum of isolated penalties cannot establish arbitration. |
| [p. 8](https://datasheets.chipdb.org/MIPS/R4300i_datasheet.pdf#page=8) describes paired instruction fetches and the effect of a jump or branch in EX. | [I-cache fetch](../crates/cache/src/icache.rt) returns one word per call. A hit proves the value and frame. It says nothing about which cycle requested the next pair. | Move the Count observation between the two instruction pairs immediately before a line boundary. Hold the write and restore PCs fixed. Also control for the measurement instructions themselves. |
| [p. 8](https://datasheets.chipdb.org/MIPS/R4300i_datasheet.pdf#page=8) places the requested eight bytes first on a D-cache refill. A store miss merges the store into the incoming data. | [D-cache](../crates/cache/src/dcache.rt) constructs a whole 16-byte line in address order. The final byte layout does not establish the time at which the CPU could consume the first half. | Compare a dependent LW at offsets 0 and 8, with the same set, distinct tags, matching hot controls and a later read of the other half. Test SW separately. |
| [p. 8](https://datasheets.chipdb.org/MIPS/R4300i_datasheet.pdf#page=8) routes a dirty victim through a flush buffer on both load and store misses. | The model writes back to its memory representation before loading the replacement bytes. It has no separate bus-visible completion event for that buffer. | Keep clean, dirty and invalid victims separate. Check both the replacement and evicted data. Establish visibility to another bus master before assuming an order for overlapping transactions. |
| [p. 12](https://datasheets.chipdb.org/MIPS/R4300i_datasheet.pdf#page=12) describes half-rate Count, equality setting IP7 and Compare writes clearing the interrupt. | [COP0](../crates/cop0_tlb/src/cop0.rt) distinguishes ordinary increments from timed ticks with write delays. The [restore comparison](count-restore-controls.md) has full-record discrepancies. | Keep the outgoing equality, write inhibition and interrupt sampling hypotheses separate. A selected-field match cannot decide the exact clock of a simultaneous write. |

The data sheet also describes the two phases of a D-cache write on page 8.
An internal access spanning two cycles does not imply one extra stall for
every SW. Test throughput and dependent access latency separately. Keep
cycle costs UNPINNED until the observations discriminate the alternatives.

## Evidence boundary

This review adds no proof assumptions and makes no run or equivalence
claim. The proposed checks still need frozen assembly, image hashes,
initial-state and controller domains, an observation horizon, explicit
timing assumptions and separate warm and cold results. See the
[existing warm protocol](count-restore-hardware.md). Do not extrapolate
the D-cache refill order to the I-cache or infer external memory latency
from the CPU's internal pipeline diagrams.

## Hardware documents to seek next

1. **RCP memory controller and CPU interface timing.** Highest priority.
   Look for arbitration priorities, refill and writeback queues, VI slots
   and DMA burst interruption rules. A public timing specification has
   not been verified. Pages of register definitions alone leave contention
   unresolved.
2. **NEC CPU revisions.** The [VR4300 manual, chapter 19](https://hack64.net/docs/VR43XX.pdf#page=619)
   documents COP0 hazards. Check revision errata for Count and Compare,
   pending interrupt sampling and writes around a stalled instruction.
   Distinguish undefined instruction sequences from testable timing.
3. **Rambus parts.** Identify the onboard and Expansion Pak device markings
   independently, then find the matching data sheets. Look for bank
   selection, open-row behavior, refresh timing and device configuration.
   [Nintendo's overview](https://ultra64.ca/files/documentation/nintendo/Nintendo_64_Intro_to_the_N64.pdf#page=35)
   gives system context. A memory-device minimum is only one component
   of the CPU-visible service time.
4. **Register and board references.** Cross-check VI and graphics register
   interpretation against [RCP Documentation Rev. 6](https://shygoo.net/o64-backup/attachments/Reality%20Coprocessor.pdf#page=1)
   as a secondary source. Match the actual PCB silkscreen, CPU and RCP
   revisions before choosing a schematic. This [early NUS-CPU board map](https://boardmaps.silvestron.com/nintendo-64/NUS-CPU-01)
   is a starting point for identification. The lab board revision remains
   unconfirmed.

## A design reference for the memory interface

[Nintendo coprocessor patent US6342892B1](https://patents.google.com/patent/US6342892B1/en)
gives a useful starting point. Figure 36 separates receive and transmit
buffers from the Rambus controller. Figures 37E and 37F describe DMA
overlap and refresh controls in the example design. The bibliography
also names *Rambus Architectural Overview*, DL0001-02. Look for that
generation of the bus and the device-specific timing supplement.

The [RI model](../crates/bus/src/regs.rt) stores refresh and latency
fields. A register round trip alone cannot explain a stalled CPU.
The patent describes the current-load register as write-only while
the model allows readback. Check the retail revision before using
either interpretation as an oracle. Leave controller configuration
unchanged during timing trials. A useful contrast would vary the phase
of a single CPU miss with respect to VI activity, first with no DMA
and then with a controlled burst. Record the VI and DMA state and
retain first-visit and steady-state distributions separately. This
design reference gives no measured arbitration order for our board.
