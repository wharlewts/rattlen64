# Volatile MX29L1100 experiment protocol

This is a prospective offline sensitivity experiment. No release device,
save files, library classification, silicon measurement or proof credit.
The generator applies a disposable overlay after the guarded
[save trace](../save_trace/README.md). The ordinary traced `--c1` entry
point retains 32 KiB FF SRAM and explicit EEPROM selection. Only the
`--mx29l1100` entry point connects a fresh volatile array before execution.
No ROM header, PC, input, cycle count or title selects a device behavior.
Dropping the generated tree removes the overlay. No archival source or
witness transition changes.

## Model and limits

The common software reference is Ares
`2c53377c1e103343ce8b3ee75d61353622aa00d9` in
`ares/n64/cartridge/flash.cpp` and Gopher64
`b8f9a70ad2183b376195e77ada582f18cca1844c` in
`src/device/cart/sram.rs`. The implementation is independently written
from the command and transaction descriptions. The observed guest uses
aligned CPU word commands at physical 08010000 and PI DMA. The low ten
command bits select a 128-byte page. The high byte selects the operation.

| Operation | Expected behavior in this experiment |
|---|---|
| Cold / F0 | Read the FF-initialized 128 KiB array. Multiply only the initial bus offset by two, then index bytes linearly through a burst. |
| E1 | Return 11118001 00C2001E in big-endian order for the aligned eight-byte DMA. |
| D2 | Select status. A ready halfword is 008C. |
| B4 | Stage bytes from physical RDRAM in a 128-byte buffer, wrapping at 128. Keep array bytes until program. |
| A5 | Program the selected page, refill the buffer with FF, then select status. |
| 4B / 3C | Arm one 16 KiB sector from page bits 9–7 or the entire chip. |
| 78 | Erase only if armed. Set all targeted bytes to FF, clear the setup and select status. |

Disputed choices are explicit hypotheses. Readiness is immediate, including
after the first D2. There is no stale halfword, busy duration or rejection
of commands while busy. ID repeats over one linear DMA, including across
small PI pages. Out-of-range array and load-mode reads give zero. The
bytewise AND rule for programming existing data forbids zero-to-one changes
without erase. Software engines disagree about these behaviors. Keep the
single D2, load-mode, repeat-program and boundary controls separate from
claims about the reference agreement. The device ignores unknown commands.
Subword CPU access, command delivery by DMA, mixed domains, malformed
program sequences, reset retention and timing are outside the validated
protocol. Existing PI scheduling, row boundaries, cache bypass, MI/PI
delivery and SRAM handling remain in their original functions. Restrict
diagnostics to synchronous default mode. Do not infer pipeline behavior.

## Predeclared controls

Before executing a runner, pin the generated source tree, control driver
and `controls.py` output digest. The expected 85-file aggregate is
`b7666062ef396f62ef5edf2c1d5f72bfad650fffa9b5c77e7e5fbfed924a98d1`.
Each record contributes its ASCII filename, NUL and binary SHA-256 in
filename order. Require exact bytes and exact membership. The 14 states
in the table each capture every byte of synthetic RDRAM (8192), hidden
RAM (4096), ROM (128), SRAM (32768), Flash array and page buffer.
The remaining file is exact stdout with CPU reads, directions, final PI
addresses, MI/PI assertions and acknowledgements, RDRAM footprints and
log counts. Check the separate PIF selector at 512 and 2048 bytes. This
does not exercise Joybus writes or EEPROM latency.

| State | Expected discriminator |
|---|---|
| legacy | CPU word 12345678 persists despite E1. SRAM DMA clips at 32 KiB. ROM offset four returns eight known bytes. |
| cold | Wrong command address, unknown command, unarmed erase and out-of-mode DMA leave FF storage. |
| single / double | One and two D2 writes yield 008C008C. DMA returns four ready halfwords. |
| id | Two complete ID repetitions. Crossing ROM end still yields eight ROM bytes then eight zeros. |
| buffer / first | Staging 00 through 7F changes only the buffer. A5 page zero installs the pattern and clears the buffer. |
| last | Four bytes starting at buffer offset 126 wrap to 02 03 at the beginning and 00 01 at the end of the final page. |
| array | CPU nonzero offsets, last word, RDRAM row split, 256-byte transfer, final page and out-of-array address exercise scaling and bounds. |
| again | Reprogram page zero with A5 bytes. Expect the original pattern AND A5 at every byte. |
| setup / sector | Page 127 selects sector zero. Setup changes no data. Confirmation clears page zero and retains page 1023. |
| chip / fresh | Chip erase restores FF. A new connection begins in array mode with no pending erase. SRAM and ROM retain their prior bytes. |

After exact controls, revalidate the complete offline C1 inventory.
Run only Command & Conquer USA as a previously diagnosed example. Compare
the ordinary mode against the pinned save trace at 20 million cycles and
43,748,391 cycles (baseline VI 120). Run the opt-in mode at the same two
budgets. Require each 20M ordinary C1 projection to match the original.
Compare the first two D2 reads, E1 ID words, actual guest branch after
the second word, array stride, first erase and later polls. Report observed
VI, SP, commands, syncs, CRC, P1 reads and samples regardless of improvement.
Treat absence of an event as an observation. Do not fit parameters to
the guest, extrapolate or substitute the run into any scorecard. Treat
multiple PI completions per step, incomplete output, changed baseline or
identity mismatch as invalid. Keep all raw traces and generated files private.
