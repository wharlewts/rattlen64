# Timer-list discriminator

Both BattleTanx titles take a timed wait while the timer list still has
zero links. The guest then faults loading from the null forward link.
This reproduces an ordering difference in the default software model.
It does not establish why the guest reaches the delay before initialization
or which hardware behavior would change that order.

## Reproduction

Set `WORK` to private storage outside Git with 4 GiB available.
Set `FLEET` to the archived `full_317_swarm` directory beside
`tas_full_library`, and `ROMS` to the local big-endian image folder.
Use Python 3.11+ with NumPy. The checker hashes the original classifier
without importing or executing it. Use fresh build and run directories.

```sh
umask 077
python3 -B tools/list_trace/instrument.py "$WORK/build"
(cd "$WORK/build/tools/boot_trace" && cargo-rattle build --release)
RUNNER="$WORK/build/tools/boot_trace/target/release/boot_trace"
python3 -B -m unittest discover -s tools/list_trace -v
python3 -B tools/list_trace/verify.py "$RUNNER" "$WORK/build" "$FLEET" "$ROMS" "$WORK/replay" --run
python3 -B tools/list_trace/verify.py "$RUNNER" "$WORK/build" "$FLEET" "$ROMS" "$WORK/replay"
```

The disposable observer reuses [boot_trace](../boot_trace/README.md)
and [wait_trace](../wait_trace/README.md) in a separate build. Check the
compiler log against both generated source and executable hashes.
Rerunning a receipt check cannot prove how an executable was built.

Each job runs `"$RUNNER" "$ROM" "$RAW" --full "$PAD"` with synthetic
8 MiB IPL3, CIC-6102, NTSC, 4 kbit EEPROM and controller 1. Checkpoint
at 20M steps, then run to one billion cycles or 10,000 VIs. In default
mode the model advances one cycle per step. All four reach the cycle
limit. The two targets and Namco Museum 64 use empty inputs. Super
Mario 64 uses the VI-indexed input from the frozen C1 manifest.
The summary counts polls with supplied samples. It does not certify
actual button replies. Story 2.2 separately recorded those replies.

The [reference hashes](reference.json) freeze all four logs and traces
including their telemetry. Any changed event or outcome requires
investigation. Skipping the faulting instruction, suppressing the vector
or populating a guest list from the host cannot earn credit here.
A future hardware correction requires a new independently justified
comparison. Keep this failure witness intact.

## Trace format

Do not publish the raw records. They include private guest data. Each
record has five big-endian u32s giving tag, one-based model step, CPU
PC before dispatch, A and B. Instructions and memory events cover the
first 10M steps. A step that vectors before instruction dispatch can
lack tags 30 and 31. Tags 20–24 record steps 1 and 20M and changes to
MI interrupt, mask, Status, Cause, PI or SI counters through 20M.

| Tag | A | B |
|---|---|---|
| 11 | physical LW address | returned word |
| 13 | physical SW address | requested value |
| 20 | MI interrupt | MI mask |
| 21 | COP0 Status | Cause |
| 22 | EPC low word | next PC |
| 23 | PI total | SI total |
| 24 | VI total | SP total |
| 30 | dispatched instruction | return address low word |
| 31 | low word of register selected by rs | low word selected by rt |
| 32–35 | physical store address at byte, halfword, word or doubleword helper | low word of value |
| 36 | doubleword address | upper word of value |

Store tags observe requests at the memory helpers. A split store may
also invoke narrower helpers. They do not establish immediate physical
RDRAM visibility. The checker includes overlapping stores and compares
PI requests separately. The later LW observations establish the values
the CPU actually consumed.

A FAULT line records a rising EXL with ExcCode 2, including stale Cause.
It lists step, pre-step PC, next PC, BadVAddr, EPC, Status, Cause, EntryHi,
ASID and Wired. All 32 entries follow in index order with PageMask,
EntryHi, EntryLo0, EntryLo1 and global. For both targets the first
transition vectors to 0x80000000. The transition 176 steps later writes
Status and continues at PC + 4. It retains the original EPC and Cause.

## Compare the producer order

| Event | BattleTanx | Global Assault |
|---|---|---|
| IPL3 pointer read | step 4,765,161 at 0x80146110 | step 4,067,073 at 0x80126F00 |
| List address | 0x803C7620 | 0x803B0550 |
| Zero next and previous from PC 0x8007102C | 8,354,346 and 8,354,350 | 8,393,220 and 8,393,224 |
| Read Count | 8,626,656 | 9,756,960 |
| Count value | 8,626,654 | 9,756,958 |
| Compare with 23,437,500 at PC | 0x8011107C | 0x8010348C |
| Remaining ticks stored at new timer + 20 | 14,810,846 | 13,680,542 |
| Load null next | 8,626,871 | 9,757,175 |
| First vector | 8,626,878 at 0x80121854 | 9,757,182 at 0x801111D4 |

The PI transfer into 0x71000 supplies both pointer slots from their
respective ROMs. After the startup clear, neither link receives a
recorded replacement before the fault. Neither title has a VI or SP
event by this point. The timer path tests whether next equals the list
address. Zero differs from that nonzero address, so execution reaches
the load at next + 16. The timer duration and address are independent
of the earlier stores to the list itself.

The Namco control writes its own address 0x80112320 into both links at
6,224,434 and 6,224,435. Super Mario 64 does the same at 0x803670F0,
steps 5,861,082 and 5,861,089. Only the latter reaches active SP and VI.
Correct initialization of these links alone cannot establish a passing
C1 result.
