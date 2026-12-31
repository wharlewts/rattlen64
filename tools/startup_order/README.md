# Startup timing and timer-list order

The two BattleTanx failures share a 500 ms guest delay with the working
Super Mario 64 control. The decisive difference in these executions is
that Mario has already initialized its timer list. Namco Museum 64
also initializes the list early. In pipeline mode Namco naturally skips
the delay. Neither BattleTanx title does.

## Experiment

Before running, the question was whether the existing pipeline would
accumulate enough elapsed time before the delay test to avoid inserting
a timer into the uninitialized list. The negative result is the same
below-threshold branch and null vector. A bypass alone would still
require evidence of later list initialization and progress. A separate
half-rate control isolates Count cadence from the rest of the pipeline.

All four images use `PowerOn::ipl3_8mb_for_rom`, synthetic 8 MiB IPL3,
CIC-6102, NTSC, 4 kbit EEPROM and controller 1. Mario uses its frozen
VI-indexed pad. The others use empty pads. Default is unchanged. Half
sets only `count_step = 0`. Pipeline copies the timing flag and VI period
from `ipl3_8mb_pipeline`. Its timer uses `tick_pclock_rtl` regardless of
`count_step`. No new timing constants, Count offsets or guest changes
are involved. Roll back by discarding the disposable build.

Each run covers 30 million calls to `N64::step`, including steps that
vector. Elapsed cycles differ across modes. These are startup observations
only. Keep the [long default witnesses](../list_trace/README.md) and
[controller reply evidence](../wait_trace/README.md) separate. The
pipeline changes many devices together. It cannot identify an individual
latency error. None of the contrasts earns C1 credit.

## Results

All images start with zero Count and Compare. IPL3 writes Count zero
at step 2, PC 0xA4000044, then Compare zero at step 3, PC 0xA4000048.
There is no later Count write through the horizon. A different initial
Count would be overwritten at step 2. This observation concerns the
register value and does not rule out earlier side effects. Pipeline IP7
appears on step 1 and clears on step 3.

The checker reconstructs the epoch from the observed pre-issue cycle
of the Count write. Default counts every cycle and half counts every
second cycle from that write. Pipeline first charges the MTC0 issue cycle
in `pipeline::issue` and inhibits Count for `TIMER_WRITE_CLOCKS` (two
cycles), then counts every second cycle. The checker verifies the resulting
values at entry, at the reads and at each checkpoint.

| Image | Mode | Count at entry | Count used for delay | Remaining ticks | First TLBL step |
|---|---|---:|---:|---:|---:|
| BattleTanx | default | 5,731,389 | 8,626,654 | 14,810,846 | 8,626,878 |
| BattleTanx | half | 2,865,694 | 4,313,327 | 19,124,173 | 8,626,878 |
| BattleTanx | pipeline | 13,700,779 | 19,410,441 | 4,027,059 | 19,943,604 |
| Global Assault | default | 5,737,175 | 9,756,958 | 13,680,542 | 9,757,182 |
| Global Assault | half | 2,868,587 | 4,878,479 | 18,559,021 | 9,757,182 |
| Global Assault | pipeline | 13,703,672 | 20,727,198 | 2,710,302 | 21,761,719 |
| Namco | default | 5,758,296 | 13,531,584 | 9,905,916 | none |
| Namco | half | 2,879,148 | 6,765,792 | 16,671,708 | none |
| Namco | pipeline | 13,714,233 | 27,957,155 | bypass | none |
| Mario | default | 5,745,289 | 9,234,860 | 14,202,640 | none |
| Mario | half | 2,872,644 | 4,617,430 | 18,820,070 | none |
| Mario | pipeline | 13,707,729 | 18,234,493 | 5,203,007 | none |

For each target, the guest subtracts a zero reference and adds a zero
time base from words at list offsets 40, 36 and 32. The guest computes
500,000 × 46,875,000 / 1,000,000 = 23,437,500. It stores the difference
between that threshold and elapsed time in a timer. Both links still
contain zero when readied for insertion. The CPU loads a zero forward
link and vectors on the load at 0x10 before writing a deadline to
Compare. A second rise of EXL 176 steps later continues sequentially.
Neither target records VI, SP or controller polls by the last checkpoint.

Both controls store self-links before their first Count read. In every
non-bypass control, the first post-boot Compare equals a second Count
sample plus the remaining ticks. Default Namco asserts IP7 at step
23,437,683 and Mario at 23,437,787. Half has yet to reach either deadline
at 30M steps. Pipeline Mario also remains below its deadline. Pipeline
Namco tests 23,437,499 < elapsed at 0x8008B8F4, takes the branch to
0x8008B968 and makes no further Compare write. It records 22 polls and
no SP tasks by 30M steps. Poll counts alone cannot establish button
delivery. Why the target programs reach this call before list setup in
the model, and the corresponding order on silicon, remain open.

## Local replay

Use Python 3.11+ with NumPy and private storage outside Git. Set
`FLEET` to the frozen full_317_swarm directory beside tas_full_library
and `ROMS` to the big-endian image directory. Use new directories.

```sh
umask 077
python3 -B tools/startup_order/stage_order.py "$WORK/build"
(cd "$WORK/build/tools/boot_trace" && cargo-rattle build --release)
RUNNER="$WORK/build/tools/boot_trace/target/release/boot_trace"
python3 -B -m unittest discover -s tools/startup_order -v
python3 -B tools/startup_order/replay_order.py "$RUNNER" "$WORK/build" "$FLEET" "$ROMS" "$WORK/replay" --run
python3 -B tools/startup_order/replay_order.py "$RUNNER" "$WORK/build" "$FLEET" "$ROMS" "$WORK/replay"
```

Each job runs `"$RUNNER" "$ROM" "$RAW" "$MODE" "$PAD"`. The
[reference](reference.json) pins the generated sources and 24 output
hashes. The private result binds the current binary, crates, observer
scripts, inputs and reduced measurements. Check build provenance
separately against the compiler log. The measured release binary SHA-256
was `5c357acd3323c40cc0513ea4cc13f80f9b2874aa41408acd1309de7d22f9ebc8`
and the console crate digest was
`c4c09c72170249123b5d0fd85b1631b377deefd319a6fe8d839fff9a733a7372`.

Keep all logs and traces private. Records have five big-endian u32
fields giving tag, one-based step, pre-step PC, A and B. Tag 50 at
step zero records initial Count and Compare. Tags 11, 13, 30, 31 and
32–36 reuse the list tracer. Operand windows cover each of the first
64 timer transfers and the next 299 dispatched instructions. All
timer transfers retain instructions and operands. Stores overlapping
the four known link pairs retain address and low value across the run.
These are CPU helper requests and provide no independent DMA visibility
guarantee. The loaded value establishes what the CPU consumed.

| Tag | A | B |
|---|---|---|
| 40 | cycles before instruction issue | Count before issue |
| 41 | Count after transfer before final tick | Compare |
| 42 | selected register after transfer | Cause |
| 51 | cycles before first step at ROM entry PC | Count |
| 52 | Count on changed IP7 | Cause |
| 53 | next PC on rising EXL with ExcCode 2 | BadVAddr low word |
| 54 | cycles at 10M, 20M and 30M | Count |
| 55 | PI total | SI total |
