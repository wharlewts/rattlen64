# Window 27 upstream controls

Pinned sources disagree on cases relevant to the [Count trace](window22.md)
and [COP2 probes](window23.md). The disagreements limit which questions
each emulator or RTL block can answer. No guest score or console behavior
changes here.

The target revision is `18f88498a91381a31e1bced7f6f6d80b0174d852`. These are
ROM-free synthetic component checks with no controller, console reset,
guest instructions or new axiom. Timing remains UNPINNED. The tests
use isolated functions or RTL blocks. Agreement cannot resolve the
open silicon questions in the linked reports.

The [review ledger](validation/window27-reviews.csv) records the question,
pinned excerpt and independent disposition for each of 100 jobs. Its
line numbers identify the material given to the reviewer. Some decisions
required checking additional lines in the same checkout. A rejection
applies to the proposed interpretation or prediction. The original
review responses are excluded. The allocation was 20 MiSTer, 15 CEN64,
15 ares CPU and COP2, 15 rendering, 10 RSP, 10 memory, 10 experiment
design and five specification reviews. All jobs returned structured
responses. Two retries brought the total to 102 attempts. The run used
up to 12 concurrent workers and took 15 minutes 23 seconds.

## COP2 memory decode depends on the backend

The [ares interpreter](https://github.com/ares-emulator/ares/blob/620acad1fa87ad7e04abc1994621e21932693064/ares/n64/cpu/interpreter.cpp#L74-L92)
dispatches LWC2, LDC2, SWC2 and SDC2 through its
[secondary decoder](https://github.com/ares-emulator/ares/blob/620acad1fa87ad7e04abc1994621e21932693064/ares/n64/cpu/interpreter.cpp#L375-L385).
That decoder uses bits 25–21, the base register in a memory instruction.
For example, with CU2 enabled, SDC2 with base register 5 selects DMTC2.
With base register 3 it reaches the invalid path.

The probe compiles those four cases, the secondary decoder and
[transfer functions](https://github.com/ares-emulator/ares/blob/620acad1fa87ad7e04abc1994621e21932693064/ares/n64/cpu/interpreter-cop2.cpp)
with minimal register storage and exception markers. It fixes rt at 9,
the immediate at zero, the latch at 1234567881234567 and the rt value at
AABBCCDDEEFF0011. The 256 cases cover every base field and both CU2 states.

| CU2 | Base field | Action | Cases |
|---|---|---|---:|
| Off | All | Unavailable marker | 128 |
| On | 0, 1, 2 | Read the latch | 12 |
| On | 4, 5, 6 | Write the latch | 12 |
| On | Remaining 26 | Invalid marker | 104 |

The [ares recompiler](https://github.com/ares-emulator/ares/blob/620acad1fa87ad7e04abc1994621e21932693064/ares/n64/cpu/recompiler-ipu.cpp#L999-L1106)
selects the invalid helper for all four memory opcodes. The
[CEN64 handler table](https://github.com/n64dev/cen64/blob/e0641c8452a3ae8edcd2bf4e46794bb4eaafc076/vr4300/opcodes_priv.h#L211-L221)
also routes these opcodes to an invalid handler. These last two checks
inspect source only. None of the three paths provides a reference for
the bytes stored by an actual SDC2.

## A conflicting I-cache tag separates the models

Seed a valid instruction tag for 80000B40 with physical page zero.
Reseed before each command and check the original line afterwards.
Under direct mapping, 80004B40 has the same index and a different
physical tag. The other neighbor, 80000B60, has the next index.

| Command | Address | CEN64 resident | MiSTer resident |
|---|---|---|---|
| Hit Invalidate I | 80000B60 | Yes | Yes |
| Hit Invalidate I | 80000B40 | No | No |
| Hit Invalidate I | 80004B40 | Yes | No |
| Index Invalidate I | 80004B40 | No | No |

[CEN64](https://github.com/n64dev/cen64/blob/e0641c8452a3ae8edcd2bf4e46794bb4eaafc076/vr4300/icache.c#L84-L112)
tests the physical page for hit invalidation. The pinned
[MiSTer block](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/cpu_instrcache.vhd#L214-L225)
clears the selected index for either command. The
[local implementation](../crates/cache/src/ops.rt) checks the tag on
hit invalidation. A timing comparison that assumes identical residency
after a conflicting invalidate would start from different states.

The CEN64 probe calls tag helpers directly. The RTL experiment drives
the cache command port for eight operations over 16 clock edges. Tag RAM
starts at zero and uses clocked writes and asynchronous reads. The data
RAM returns zero. There is no instruction execution, refill or bus timing.

## Count timing and width

- In [CEN64's cycle wrapper](https://github.com/n64dev/cen64/blob/e0641c8452a3ae8edcd2bf4e46794bb4eaafc076/vr4300/cpu.c#L27-L45),
  the internal counter advances while the pipeline stalls. A stub counts
  inner pipeline calls. With Compare 2, initial internal Count 0 or 1,
  and 0 through 8 stall ticks, the pending bit first sets at internal
  Count 5. The probe checks ten ticks per case, 180 in total.
- [CEN64's MTC0](https://github.com/n64dev/cen64/blob/e0641c8452a3ae8edcd2bf4e46794bb4eaafc076/vr4300/cp0.c#L196-L227)
  shifts the input left and stores a signed 32-bit value. This loses the
  original bit 31 and propagates bit 30. In four isolated write/read
  pairs per write opcode, with no intervening ticks, the difference is
  visible in DMFC0. The probe also checks MFC0 sign extension after DMTC0.

| Input | MTC0 then DMFC0 | DMTC0 then DMFC0 |
|---|---|---|
| 00000000 | 00000000 | 00000000 |
| 40000000 | C0000000 | 40000000 |
| 80000000 | 00000000 | 80000000 |
| C0000000 | C0000000 | C0000000 |

The [MiSTer COP0 first-write adjustment](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/cpu_cop0.vhd#L706-L712)
forces internal bits 24–21, which become exported bits 23–20. Two
86-edge runs of the existing timer probe vary only DISABLE_BOOTCOUNT.
Writing 100 on edge 5 produces 00000064 with calibration disabled and
00F00064 with calibration enabled. Only the exported Count differs on
edges 5 through 11. Both traces agree from the second Count write at
edge 12 through edge 86. IP7 and IRQ agree throughout. Keep the
calibration setting explicit in first-use experiments.

## Replay

Use Python 3, g++ with C++20, and GHDL mcode 5.0.1. Supply external
checkouts at the revisions linked above. Each probe verifies its input
file hashes. The C++ harness extracts the pinned lines in memory and
uses a temporary build directory. The CEN64 routines run as C++ with
the expected 32-bit signed conversion on this host. No external source
tree is modified.

```sh
tools=tools/external_suites
python3 "$tools/compare_upstream.py" --ares "$ARES" --cen64 "$CEN64"
python3 "$tools/rtl_timer.py" "$MISTER" --compare-boot-count
python3 "$tools/rtl_icache.py" "$MISTER"
python3 -m unittest discover -s "$tools"
```

## Other review findings

- **RDP.** For a middle Y earlier than the first iterated quarter row,
  the [paraLLEl-RDP host setup](https://github.com/Themaister/parallel-rdp/blob/1cecd042b2619bc505c12bfdc713808386f2b54d/parallel-rdp/rdp_renderer.cpp#L1402-L1409)
  moves the switch out of range before rasterization. This agrees with
  the equality check in [Angrylion](https://github.com/ata4/angrylion-rdp-plus/blob/9c8b9ed3e7d7f00dff8bc872ccdd3fba1a3673fc/src/core/n64video/rdp/rasterizer.c#L2278-L2334)
  and the [local loop](../crates/n64/src/rdp_ops.rt). Extending the
  [draw 119 calculation](window25.md) to malformed earlier middle
  values requires accounting for that setup.
- **VI.** The [shader](https://github.com/Themaister/parallel-rdp/blob/1cecd042b2619bc505c12bfdc713808386f2b54d/parallel-rdp/shaders/vi_scale.frag#L136-L145)
  and [Angrylion](https://github.com/ata4/angrylion-rdp-plus/blob/9c8b9ed3e7d7f00dff8bc872ccdd3fba1a3673fc/src/core/n64video/vi.c#L257-L272)
  interpolate vertically first. For scalar rows [0, 0] and [1, 3] at
  both fractions 16/32, rounding half upward after each stage gives
  2 vertically first and 1 horizontally first. This small control
  separates orders while leaving all 469 original discrepancies open.
- **RSP.** The [isolated RTL experiment](reference-review.md) again
  matched 210/210 immediate predictions, 174/210 historical two-slot
  predictions and 35/35 separate restart controls. The nine
  [threshold schedules](window24.md) matched the immediate model in RTL.
  The previously measured warm console threshold remains distinct.
  The commands below reproduce those software checks.
- **Memory.** Compare nonzero sentinels on both sides of the installed
  memory limit. Preserve the selected SP bank during wrapping and
  distinguish row skips from alignment. A zero read alone cannot
  identify a dropped write.
- **Specifications.** [SP row length](../crates/rcp_dma/src/sp.rt) has
  bounds of 8 through 4096. In a host arithmetic check, shifting right
  by four instead of three before masking nine bits preserves both
  bounds and eight-byte alignment, yet changes 8,176 of 8,192 low-13-bit
  inputs. An exact field postcondition would catch this mutation. No
  proof was changed or accepted from the arithmetic check.

```sh
python3 tools/external_suites/rtl_rsp.py "$MISTER"
python3 tools/external_suites/rsp_pair.py threshold --threshold --rtl "$MISTER"
```
