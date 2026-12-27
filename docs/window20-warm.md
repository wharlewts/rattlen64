# Warm-reset timer observations on an N64

**The Count read changed from 22 to 1 when the following instruction
cache line was filled in advance.** Both default and pipeline timing
still have reproducible differences from the console. This adds measured
constraints to the [cold emulator comparison](window20.md). It leaves
all CPU timing constants UNPINNED.

## Scope and trust

One physical console, 8 MiB, no controller inputs, warm I_boot through
SC64 2.20.2 direct ROM boot and libdragon CIC-6102 IPL3. Each attempt
used a separate manifest and an echoed host nonce. The reader checked
two independent 24 KiB cart SDRAM captures, sequence, completion, CRC
and rejection under a different nonce. The bounded self-test, intended
1 versus 33 failure and recovery with three checkpoints passed first.
One earlier bootloader trial reported reset type zero after the reset
pulse. It was excluded from both groups. The [SC64 ROM boot path](https://github.com/Polprzewodnikowy/SummerCart64/blob/v2.20.2/sw/bootloader/src/main.c#L19-L35)
initializes the reset flag to cold. No physical cold samples are included.

The base matrix runs five prefix lengths in two builds three times
each, 30 warm resets and 92 observations per boot. Three extra controls
each ran three times. The [reader](../tools/external_suites/timer_prefix.py)
pins each base ROM by SHA-256. Polls stop after 4,096 iterations.
The host waits six seconds before reading the cart with a 100 second
outer attempt limit. The console snapshot follows the measurement.
No extra axioms or proof claims are involved.

The experimental emulator runner starts with a cold boot of the same
ROM, then re-enters IPL3 with the warm flag. It keeps RDRAM and RCP
state, clears the primer output and restores CPU entry registers.
This approximates the IPL2 handoff. The preceding physical workload,
NMI timing, caches and outstanding CPU operations can differ. Each
phase is bounded at 50 million steps, with 120 seconds total per
process. The binary used here has SHA-256
`611449be1c9877e5e50fbb5783298e6d76f144c0f2fb33aa733f002d7f731800`.
No emulator result is counted as an additional console sample.

## Four open timing questions

1. **Instruction fetch near a Count read.** Count is set to 0xffffffff at
   0x80000b20. The first Cause read follows k NOPs. Count is read one
   instruction later. Only IP7 is tabulated from Cause. All raw fields
   remain part of the comparison.

   | k | Console IP7 | Console Count | Default Count | Pipeline Count |
   |---:|---:|---:|---:|---:|
   | 0 | 0 | 0xffffffff | 1 | 0xffffffff |
   | 1 | 0 | 0xffffffff | 2 | 0xffffffff |
   | 2 | 0 | 0 | 3 | 0 |
   | 3 | 0 | 0 | 4 | 0 |
   | 4 | 1 | 22 | 5 | 1 |

   At k=4 the Count read is at 0x80000b38. The result store begins at
   0x80000b40. Replacing two NOPs at 0x80000b04 with a base load and
   Fill I for 0x80000b40 gave 1, 1, 1 on hardware. Changing only the
   fill target to 0x80000b60 gave 22, 22, 59. IP7 remained set.
   Isolate fetch overlap before assigning any fixed refill latency.

2. **Immediate consumption of Count.** Case 2023 writes Compare at
   offset 3 in layout zero. The original code reads Count into t2,
   adds a1 to t2, then adds t7. The control computes a1 plus t7
   first, then adds t2. Both keep the Compare write at 0x80000740.
   The stored target minus the stored initial Count moved from 2 to 3
   on hardware. The poll went from exhaustion to immediate completion.
   The pipeline runner also changed its poll outcome but reported a
   target delta of 3 for both. Measure register forwarding separately
   from the interrupt timing. Across all original runs, offsets 2 and 3
   exhausted the poll in all three layouts. Offset 4 saw IP7 immediately.

3. **Earlier Cause snapshot.** Case 2015 runs both SW1 checks before
   Count hazards and acknowledges unchanged Compare after only the first
   restore. The Cause read following the minus-four restore returned
   0x8000 in all 30 base trials. Pipeline returned zero. This observation
   precedes the final restore. All 480 SW1 captures themselves reported
   EPC 0x8000131c, matching pipeline. Default reported 0x80001318.
   Cause was 0x8100 in the two hazards-first orders with no acknowledgement
   or only the early acknowledgement, and 0x0100 otherwise.

4. **Repeatability.** Twelve of 15 same-index checkpoint/silent pairs
   matched all records. The remaining pairs differed in early Cause bit
   31 or elapsed poll ticks. Both fields also varied across repetitions
   within a build. This does not establish an observer effect. All 60
   full comparisons of the 30 captures against two emulator modes had
   at least one difference. Preserve all differences, including timings
   when the poll outcomes match.

## COP2 store and register controls

Six separately bootable diagnostics used the same warm setup, bounds,
input domain and transport. Each executed a syscall control and a
checkpoint before its discovery case. Each profile had three repetitions.
The first four are the SDC2 matrix. The last two test whether a single
latch model accounts for the observed data.

| Case | Console observation | Pipeline observation |
|---|---|---|
| 311, CU2 disabled | Cause 0x2000002c, sentinel unchanged | Same |
| 312, CU2 enabled, misaligned | Cause 0x14, BadVAddr 0xa03fd004 | Same |
| 310, enabled and aligned | No exception, 64-bit memory value 4 | No exception, preload pattern |
| 313, branch delay slot | No exception, 64-bit memory value 4 | No exception, preload pattern |
| 317, register transfer only | 0xffffffff80000f28 | 0xfedcba9876543210 |
| 310, alternate preload | No exception, 64-bit memory value 4 | 0x123456789abcdef0 |

The default model raised reserved instruction on all enabled SDC2
cases. The primary input was 0xfedcba9876543210. The alternate case
changed only the four immediates used to build that input. The store
was SDC2 $9, 0($a0) at 0x80000998 in both aligned images. The separate
register test issued DMTC2, one NOP, DMFC2, one NOP, then split the
result. Pre-existing masks exclude stale BadVAddr on unrelated
exceptions. Raw differences remain in the private evidence.

Two questions remain open here. Determine what drives the store data
by varying the preceding access independently of the register transfer.
Also vary the transfer spacing and register number before assigning a
general value to DMFC2. Hard-coding either measured value would exceed
the scope of these observations.

| Case | Base ROM SHA-256 |
|---|---|
| 311 | `d5300b1f3fa235f2ccac6e4f04aa033b4059d8b622fdea3b6e689c262f596b34` |
| 312 | `813b34062387d1dbcbfdb2bcfd51ccdd91a638e1f6341dfb9df9835f68da849a` |
| 310 | `873d889bc8516abeec5c33f0b11082709ca9bad588a75645c2a3ebf58ecccf5a` |
| 313 | `a66c0889c73d8ed986e6bd12a10cfb4978c78d9a414b72c310c1e6649e6c2b00` |
| 317 | `fe245c41e3ccab8dea961f2fc8884e81f04c83ffe2c69ab1c1d6a9fb2c8452c2` |
| 310 alternate | `7df55b055efa738fadb4d90d5b623aaba3dc32a7a08251da290c9deb6b3dd70c` |

## Reproduce the emulator side

Use a disposable checkout with the runner sources from 78de63d and the
[experimental patch](../tools/external_suites/warm-entry.patch). Keep it
separate from the standard runner. Supply local diagnostic images. IMAGES
contains k0 through k4 with both builds. CONTROLS contains fill, neighbor
and delay, each with next_order.z64. Omit the controls flag for just the
base matrix. No ROMs or private telemetry are distributed here.

```sh
git apply tools/external_suites/warm-entry.patch
(cd tools/nemu64_runner && cargo-rattle build --release)
python3 tools/external_suites/timer_prefix.py \
  tools/nemu64_runner/target/release/nemu64_runner "$IMAGES" \
  --warm --controls "$CONTROLS"
```
