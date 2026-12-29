# Three unresolved architecture questions

This review separates what the sources specify from what the console
measurements can distinguish. It adds no hardware runs, ROMs or proof
axioms. The three mechanisms remain open. Timing is **UNPINNED**.
Emulator and FPGA code supplies alternative predictions only.

## When can software see an interrupt?

Keep four events distinct. A CPU instruction can retire, a command can
reach an RCP register, the resulting level can become visible through
Cause.IP2, and a processor can accept an interrupt. Their order matters
even when the final mask, source and interrupt line agree.

The [SGI R4300 specification §5.7](https://ultra64.ca/files/documentation/silicon-graphics/SGI_R4300_RISC_Processor_Specification_REV2.2.pdf#page=35)
and [NEC manual](https://datasheets.chipdb.org/NEC/Vr-Series/Vr43xx/U10504EJ7V0UMJ1.pdf)
describe buffered outgoing stores. In NEC U10504EJ7V0UM00, p. 114
conditions interrupt acceptance on the previous processor cycle being a
run cycle. That restriction alone does not tell us what MFC0 reads.
Pages 120, 254 and 524 distinguish an outstanding store, a draining
uncached read and SYNC. The [ordering controls](ip2-order-predictions.md)
also allow a cache miss or arithmetic stall to consume time without a
device read. A successful readback cannot isolate which mechanism
accounted for a change.

[MIRLO64's port](https://github.com/tortugaveloz/MIRLO64/blob/01e46792caa3118543f76451ba316f92f8ba162f/rtl/soc/cpu_port.sv#L25-L35)
orders device traffic with prior writes. Its [16-word queue](https://github.com/tortugaveloz/MIRLO64/blob/01e46792caa3118543f76451ba316f92f8ba162f/rtl/soc/cpu_port.sv#L79-L92)
differs from the processor manual's four entries. Use the ordering
distinction alongside the [other implementation comparisons](github-interrupts.md).
Do not import queue depths, clock counts or RTL into the console model.

## Which part of a memory access costs time?

A requested doubleword can arrive before the rest of a fill. A dirty
CPU cache victim can require writeback. A dirty **RDRAM row** is separate
state in the memory controller. Their costs cannot be identified by one
elapsed Count delta. Keep [Count restore](../count-restore-controls.md)
separate from bank service and timer interrupt delivery.

The [RDRAM Interface notes](https://n64brew.dev/wiki/RDRAM_Interface)
describe per-bank valid and dirty state, a 2 KiB open row, and refresh
linked to horizontal sync. The reported clean and dirty refresh settings
are candidate register values. They cannot be added to every cache miss.
The [Base RDRAM references](https://n64brew.dev/wiki/RDRAM) identify
the relevant generation. Use part-specific documents for latency.
Avoid transferring timings from Concurrent or Direct RDRAM. The
[patent review](../patent-checks.md) and [R4300i review](../r4300i-review.md)
cover controller design and critical-word ordering respectively.
The [bank comparison](../../tests/hw_probes/vibank.md) holds CPU addresses
fixed while moving scanout. Even a reversal of the bank penalty leaves
row service, refresh and arbitration contributions confounded.

## What can survive a warm reset or a previous read?

The [reset documentation](github-si-dp.md) separates CPU NMI from RCP
reset. The [Serial Interface notes](https://n64brew.dev/wiki/Serial_Interface)
identify overlap and misalignment as possible ways to set bit 3 and
describe power reset as its clearing condition. The local copy dated
19 September 2025 makes a stronger lifetime claim than the SDK register
header. A warm sample already containing the bit cannot establish either
its origin or what power-on would do. Retention of SI_DRAM_ADDR is a
separate observation. Keep cold initial state independent of the warm
fixture. No cold outcome follows from these comparisons.

There is a discrepancy **within the NEC manual**. Page 493 delegates
SDCz data selection to the coprocessor. The pseudocode on p. 494 uses
the general register indexed by rt in both addressing modes. A generic
operation cannot resolve the behavior of the unused coprocessor by
itself. The [successor test](https://github.com/thelemmy/nemu64-test/blob/2084333b19399632d9f33a734b3c053392d60b65/src/tests/cop_unusable/mod.rs#L1028-L1087)
still labels the load/store behavior poorly understood. Its same-register
sequence differs from the register-selection controls. Treat its
[move tests](https://github.com/thelemmy/nemu64-test/blob/2084333b19399632d9f33a734b3c053392d60b65/src/tests/cop_unusable/mod.rs#L915-L976)
as a distinct question.

[Window 23](../window23.md) found register-source behavior in aligned
controls and rejected a general GPR-only patch. [Window 29](../window29.md)
shows why the preceding read matters even when the final instruction
is ordinary SD. Separately track the last external read, its word lane,
the selected GPR, and the source and destination indices. The checkpoint
publisher itself performs reads. Apparent nonce-dependent variation can
therefore be deterministic. The observations constrain data selection
without identifying the physical location or reset behavior of a latch.
