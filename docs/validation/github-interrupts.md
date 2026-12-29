# Where an SP command can lag an MI mask write

The strongest lead is the route to the device. The VR4300 can continue
executing after an uncached store. An MI mask write reaches the interrupt
combiner directly. An SP status write must first change a source that
feeds it. That distinction suggests tests. It supplies no silicon clock
count.

## What the sources model

* The [R4300 specification, §5.7](https://ultra64.ca/files/documentation/silicon-graphics/SGI_R4300_RISC_Processor_Specification_REV2.2.pdf#page=35)
  describes a four-entry outgoing buffer. The [NEC manual](https://datasheets.chipdb.org/NEC/Vr-Series/Vr43xx/U10504EJ7V0UMJ1.pdf)
  describes execution during an outstanding write on p. 120, suggests
  an uncached read to empty the buffer on p. 254 and defines SYNC as a
  NOP on p. 524. The [RSP manual, table 4-3](https://hcs64.com/files/RSPCOP0.pdf#page=6)
  assigns the individual SP interrupt commands.
* Ares routes [CPU writes to RCP devices](https://github.com/ares-emulator/ares/blob/e4500a5579214f1236e09016e2267b181cdbb859/ares/n64/memory/bus.hpp#L44-L56).
  Its [shared I/O layer](https://github.com/ares-emulator/ares/blob/e4500a5579214f1236e09016e2267b181cdbb859/ares/n64/memory/io.hpp#L1-L8)
  assigns zero default write cycles pending a CPU write queue.
  [MI source updates](https://github.com/ares-emulator/ares/blob/e4500a5579214f1236e09016e2267b181cdbb859/ares/n64/mi/mi.cpp#L21-L54)
  and mask writes recompute the line. The [CPU updates Cause before testing delivery](https://github.com/ares-emulator/ares/blob/e4500a5579214f1236e09016e2267b181cdbb859/ares/n64/cpu/cpu.cpp#L123-L142).
  This is a useful logic comparison. It cannot calibrate posting latency.
* N64_MiSTer queues [stores and fetch requests](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/cpu.vhd#L718-L766)
  and [blocks at four entries](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/cpu.vhd#L797-L839).
  The [SP bus request](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/RSP.vhd#L326-L335)
  is registered before the SP command runs. The MI mask updates in its
  own write handler. [MI combines the lines](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/MI.vhd#L52-L54)
  and [COP0 samples IP2](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/cpu_cop0.vhd#L611-L615)
  separately from [delivery gating](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/cpu_cop0.vhd#L344-L350).
  This explains why FIFO occupancy and fetch placement deserve controls.
  The FPGA clock domains do not establish console timing.
* The [n64-systembench VI write experiment](https://github.com/rasky/n64-systembench/blob/845635c68c759c92595edaf5369e76332ebb321d/src/main.c#L153-L169)
  primes the buffer using uncached stores. Its [write benchmark is disabled](https://github.com/rasky/n64-systembench/blob/845635c68c759c92595edaf5369e76332ebb321d/src/main.c#L586-L587).
  No latency estimate here relies on its provisional value.

## A disagreement to test

Start with both possible values for each bit. Write both commands for
one bit together and read it twice after allowing the writes to settle.
The table predicts final state from the cited source paths. No external
emulator or FPGA was executed in this review.

| Source | MI_INTR_MASK = 3 | SP_STATUS = 0x18 |
|---|---|---|
| Ares | [Set](https://github.com/ares-emulator/ares/blob/e4500a5579214f1236e09016e2267b181cdbb859/ares/n64/mi/io.cpp#L69-L83) | [Preserve](https://github.com/ares-emulator/ares/blob/e4500a5579214f1236e09016e2267b181cdbb859/ares/n64/rsp/io.cpp#L121-L126) |
| N64_MiSTer | [Set](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/MI.vhd#L99-L116) | [Preserve](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/RSP.vhd#L395-L420) |
| CEN64 | [Clear](https://github.com/n64dev/cen64/blob/e0641c8452a3ae8edcd2bf4e46794bb4eaafc076/vr4300/interface.c#L143-L149) | [Clear](https://github.com/n64dev/cen64/blob/e0641c8452a3ae8edcd2bf4e46794bb4eaafc076/rsp/cp0.c#L118-L122) |
| RattleN64 at 276d82a | [Set](https://github.com/wharlewts/rattlen64/blob/276d82a/crates/bus/src/regs.rt#L124-L125) | [Preserve](../../crates/n64/src/mem.rt#L157-L162) |

The [nemu64-test SP test](https://github.com/thelemmy/nemu64-test/blob/2084333b19399632d9f33a734b3c053392d60b65/src/tests/rsp/registers.rs#L35-L83)
expects the pending SP source to survive both commands unchanged from
either starting level. It checks MI source state. It does not measure
early Cause.IP2 or establish what happens to conflicting MI mask bits.

Keep all other sources masked. With only SP pending, the two MI rules
predict opposite late IP2 levels. With MI.SP enabled, an initially
pending SP distinguishes preservation from clearing. Compare both
write orders and separately verify mask, source and late Cause.

For timing, compare a NOP with SYNC, a resident load, an uncached read
and a cache miss at matched instruction positions. Predict NOP and SYNC
agree. If the uncached read advances visibility and the resident hit does
not, compare against an equally long arithmetic stall before attributing
the effect to ordering. Use the [placement](ip2-offset-predictions.md)
and [resident](ip2-post-predictions.md) protocols to separate instruction
counts from elapsed time.

This source review adds zero captures and zero proof claims. ROM,
initial state, controller, horizon and proof axioms do not apply. This table records
the pre-test predictions. The subsequent mask tests support preserving
conflicting bits, implemented in f1aa5ed. Timing remains UNPINNED.
