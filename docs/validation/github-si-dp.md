# SI retention and active DP flush

**Test SI address readback independently of DMA.** The references disagree
about the low three bits. Agreement on the interrupt acknowledgement also
leaves the origin of the DMA error bit open.

## What the manuals establish

The [SDK 5.2 register header](https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/header/rcp.htm)
at lines 823–852 assigns SI_STATUS bit 3 to overlapping DMA requests.
Writing status acknowledges the interrupt. The header leaves the error
bit's lifetime unspecified. SI_DRAM_ADDR exposes a 24-bit starting
address. The two PIF transfer commands are write-only.
[Developer News 1.5, section 4](https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/developerNews/news-05.htm)
explains that reset-button NMI targets the CPU and leaves the RCP running.
Earlier boot activity can still change individual registers before sampling.

## What other implementations predict

| Question | Evidence from pinned source |
|---|---|
| What happens on overlap? | [Mupen64Plus](https://github.com/mupen64plus/mupen64plus-core/blob/eb403312affbf1e17ad3338367e9a998b2dc90a0/src/device/rcp/si/si_controller.c#L35-L50) marks an error and rejects the busy request. Its [acknowledgement](https://github.com/mupen64plus/mupen64plus-core/blob/eb403312affbf1e17ad3338367e9a998b2dc90a0/src/device/rcp/si/si_controller.c#L153-L157) clears the interrupt alone. [MiSTer SI](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/SI.vhd#L98-L164) initializes error to zero and exposes the field, but this module has no assignment that sets it high. |
| Which bits read back? | [ares](https://github.com/ares-emulator/ares/blob/e4500a5579214f1236e09016e2267b181cdbb859/ares/n64/si/io.cpp#L73-L84) and [MiSTer](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/SI.vhd#L129-L153) clear bits 0–2 on write. [Mupen64Plus](https://github.com/mupen64plus/mupen64plus-core/blob/eb403312affbf1e17ad3338367e9a998b2dc90a0/src/device/rcp/si/si_controller.c#L121-L141) keeps the masked register value and [aligns the transfer separately](https://github.com/mupen64plus/mupen64plus-core/blob/eb403312affbf1e17ad3338367e9a998b2dc90a0/src/device/rcp/si/si_controller.c#L53-L60). [Our register](../../crates/bus/src/regs.rt#L365-L408) retains all 24 bits. |
| What counts as reset? | [ares system power](https://github.com/ares-emulator/ares/blob/e4500a5579214f1236e09016e2267b181cdbb859/ares/n64/system/system.cpp#L431-L464) calls [SI power](https://github.com/ares-emulator/ares/blob/e4500a5579214f1236e09016e2267b181cdbb859/ares/n64/si/si.cpp#L21-L23) with the reset argument. SI clears its state unconditionally. Our [warm primer](../../tools/external_suites/warm-entry.patch) retains SI after running the same image. Neither entry procedure establishes a physical initial value. |
| Does INFO identify the accessory? | The [SDK query guide](https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/n64man/os/osContStartQuery.htm) separates device type and connector status. [Gopher64](https://github.com/gopher64/gopher64/blob/b8f9a70ad2183b376195e77ada582f18cca1844c/src/device/controller.rs#L20-L52) distinguishes absent and present. [libdragon](https://github.com/DragonMinded/libdragon/blob/e356bf3f56f7afbf7e5246329562f145965cfdfc/include/joybus.h#L209-L239) also defines changed and unsupported states. A present reply alone cannot identify a specific Pak. |
| What does FLUSH do? | [MiSTer](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/RDP.vhd#L575-L591) and [ares](https://github.com/ares-emulator/ares/blob/e4500a5579214f1236e09016e2267b181cdbb859/ares/n64/rdp/io.cpp#L79-L104) latch FLUSH. The [ares dispatch path](https://github.com/ares-emulator/ares/blob/e4500a5579214f1236e09016e2267b181cdbb859/ares/n64/rdp/io.cpp#L195-L209) checks freeze and crash. [libdragon shutdown](https://github.com/DragonMinded/libdragon/blob/e356bf3f56f7afbf7e5246329562f145965cfdfc/src/n64sys.c#L222-L244) pulses FLUSH and FREEZE together, so that sequence cannot isolate FLUSH. |

## Measurements and next comparisons

The [published warm SI pair](platform-followup.md#si-initial-state) had
10 differing words among 61. Only the accessory-plus-bit-3 fixture
reproduced the digest. That probe acknowledged SI before its first sample.
[The new entry probe](../../tests/hw_probes/probes/next_retained_asm.S)
samples before acknowledgement. This review adds no console captures.

1. With SI idle, write offsets 0–7 from one aligned scratch address,
   read back twice, then restore an aligned value. Issue no DMA.
   Test [crossed warm markers](../../tests/hw_probes/si_markers.md)
   separately and keep true power cycles separate. A surviving address
   establishes no corresponding guarantee for bit 3.
2. Repeat INFO before and after a neutral READ with known accessory
   state. Preserve all reply bits. [n64-systembench](https://github.com/rasky/n64-systembench/blob/845635c68c759c92595edaf5369e76332ebb321d/src/main.c#L294-L321)
   supplies a serialized busy-poll comparison, with no test of error retention.
3. [nemu64-test](https://github.com/thelemmy/nemu64-test/blob/2084333b19399632d9f33a734b3c053392d60b65/src/tests/rdp/mod.rs#L120-L170) checks frozen
   START and END. For [active FLUSH](../../tests/hw_probes/flush.md), require
   busy samples on both sides of the write. Compare held CURRENT and
   MI.DP with the clear-only controls, then verify a fresh SyncFull IRQ.
   An idle sample leaves cancellation during execution unresolved.
