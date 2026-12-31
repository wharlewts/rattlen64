# IPL3 handoff trace

This host diagnostic records the first RSP task and CPU control flow through game entry.
The release crates remain untouched. `prepare.py` inserts observation points in a
disposable copy. The extra state has no proof or certification credit.

## Local replay

Use private storage for `WORK`, outside the repository. Allow at least 1 GiB free.
`FLEET` is the local `full_317_swarm` folder beside `tas_full_library`.
`ROMS` contains the two big-endian images named by the frozen manifest.
The checker hashes the historical classifier without importing or running it.
It applies the C1 predicates independently to these two cases.

```sh
umask 077
python3 -B tools/boot_trace/prepare.py "$WORK/build"
(cd "$WORK/build/tools/boot_trace" && cargo-rattle build --release)
export BOOT_TRACE="$WORK/build/tools/boot_trace/target/release/boot_trace"
python3 -B -m unittest discover -s tools/boot_trace -v
python3 -B tools/boot_trace/receipt.py "$BOOT_TRACE" "$WORK/build" "$FLEET" "$ROMS" "$WORK/pair" --run
python3 -B tools/boot_trace/receipt.py "$BOOT_TRACE" "$WORK/build" "$FLEET" "$ROMS" "$WORK/pair"
```

Use fresh names for build and run directories. The last command recomputes the
receipt and compares it with `summary.json`. Check the build provenance separately
against the compiler log. A matching hash after the fact cannot prove which source
produced an executable. The synthetic tests use two generated programs that
differ by one instruction. They need only the built runner.

Both cases start at the ROM-specific synthetic 8 MiB IPL3 handoff in default
mode with NTSC, 4 kbit EEPROM and controller 1. First run 20 million neutral
steps, then repeat with recorded inputs to one billion cycles or 10,000 VIs.
Require byte-identical traces over the short window. This equality is specific
to the current pair. A divergence warrants inspection before any scoring.
Record polls against supplied VI-indexed samples separately from neutral polls.
Historical EXL counts can include stale causes. Frame CRCs sample up to 64 KiB
at VI origin every 60 VIs and at the end. A missing framebuffer yields
`NONE`, which never earns a CRC. The final `LAST` sample must match the
horizon and agree with any periodic sample at that same step.

`STATE` fields are cycles, CPU PC, VI count, SP task count, DP full syncs,
all RDP commands executed, controller polls and the physical cookie.
The archived runner labeled `dp_sync_count` as `rdp_cmds`. The C1 clean and
strict classifiers preserve that historical interpretation. The summary
exposes the independent `commands_executed` value alongside both labels.
The synthetic control queues SetFillColor and SyncFull and expects two
commands and one full sync.

## Inspect a witness

Raw traces contain private memory. Keep them and the generated images out of Git.
For a single neutral run use `"$BOOT_TRACE" "$ROM" "$WORK/trace"`. Append
`--full "$PAD"` for the long run. Only a completed run prints `DONE`.
The long run still records detailed events for the first 20 million steps.

`boot_records.scan(data)` returns the full snapshot index and retirement counts.
Each big-endian record starts with four 32-bit words for tag, CPU step, A and B.
Step zero is reset. Each subsequent step starts at one. Tags 1 and 12 end there.
Other tags append CPU PC before step, RSP PC, SP status, memory and DRAM addresses,
WR_LEN readback, the physical cookie word and the bus IMEM size as eight words.
Then come all 4096 bus IMEM bytes and all 4096 RSP IMEM bytes.

| Tag | Event | A and B |
|---|---|---|
| 1 | RSP step returned | Fetch PC and word |
| 2 | CPU word write to IMEM through the live SP path, including idempotent writes | Physical address and value |
| 3 | SP DMA, status, PC or PI DMA register after CPU write | Register address and original request |
| 4 | First RSP fetch before dispatch | Fetch PC and word |
| 5 | RSP MTC0 after side effects | Register and original value |
| 6 | Reset | Zeroes |
| 7 | Halt transition | Next CPU PC and zero |
| 8 | Physical cookie changed over the step | Old and new value |
| 9 | First arrival at game entry | Next CPU PC and zero |
| 10 | End of short trace | Next CPU PC and zero |
| 11 | CPU LW at physical 0x2FE1C0 | Physical address and returned value |
| 12 | Nonsequential CPU control flow through entry | Previous and next PC |

Compare tag 4 with its preceding tag 3 and the first tag 1. A stale RSP view
during a halted CPU write is expected until unhalt synchronizes the banks.
Check the requested DMA value in tags 3 and 5 because completion rewrites the
readback register. The checker assumes continuous issue during the initial
default-mode task. A CPU SP_STATUS write that asserts HALT can prevent issue
on that same step. RSP-initiated halt requires the final issue. A task still
running at trace end requires a retirement on the last step. Interrupts
that skip an issue require separate investigation.
No pipeline or native hardware inference follows from this experiment.
