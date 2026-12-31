# SP launches before graphics

This offline study asks where graphics work first disappears. It compares
the guest task descriptors and the register writes that would submit DP
work. All runs are disposable software diagnostics. They provide no proof,
hardware verdict or commercial score. Leave the [C1 classifier](../rom_runner/C1.md)
and release sources unchanged.

## Reproduction

Use the private inputs from [the inventory check](../commercial_inputs/README.md).
PLAN is the reviewed 317-case C1 plan and PANEL is the earlier 42-case
panel directory, including subset.json. Their exact SHA-256 pins are in
[run.py](run.py). Both stages revalidate all 317 input identities. The
two reference builds have different executable hashes. Only the earlier
panel supplies ordinary comparison windows. WORK must be a private
directory outside Git. Keep logs, task words and local paths there.

Run from the repository root. Each generator requires a fresh destination.
Use the ordinary Rattle release build for each disposable copy. Preserve
the compiler logs separately. A receipt alone cannot prove how a binary
was built.

```sh
umask 077
python3 -B -m unittest discover -s tools/sp_progress -v
python3 -B tools/sp_progress/stage.py "$WORK/build"
(cd "$WORK/build/tools/rom_runner" && cargo-rattle build --release)
SP1="$WORK/build/tools/rom_runner/target/release/rom_runner"
python3 -B -m tools.sp_progress.run "$FLEET" "$ROMS" "$IDENTITIES" "$PLAN" "$PANEL" "$WORK/build" "$SP1" "$WORK/result"
python3 -B -m tools.sp_progress.summary "$WORK/result" "$PANEL" > "$WORK/summary.json"
python3 -B tools/sp_progress/defer.py "$WORK/delay"
(cd "$WORK/delay/tools/rom_runner" && cargo-rattle build --release)
SP2="$WORK/delay/tools/rom_runner/target/release/rom_runner"
python3 -B -m tools.sp_progress.sensitivity "$FLEET" "$ROMS" "$IDENTITIES" "$PLAN" "$PANEL" "$WORK/delay" "$SP2" "$WORK/result" "$WORK/primary" --primary
python3 -B -m tools.sp_progress.sensitivity "$FLEET" "$ROMS" "$IDENTITIES" "$PLAN" "$PANEL" "$WORK/delay" "$SP2" "$WORK/result" "$WORK/pairs"
```

The reviewed first stage uses two workers. Paired runs use two workers for the
primary group and one for the remaining three controls. Each invocation
writes a separate freeze.json before
launch. The source closure hashes the sorted, indented JSON map from
relative file names to SHA-256 with a final newline. It covers the
selected Rattle, proof and package files in crates and tools/rom_runner.
The freeze includes the protocol and validator source hashes, ordered cases, command
shape and binary identity. Compare hashes separately against trusted
values before using local results.

Stage one runs `--c1 ROM PAD CYCLES TV EEPROM` at 20M and then 1B
default steps with the original 10,000 VI cap. All settings come from
C1, including synthetic ROM-specific IPL3, 8 MiB RDRAM and controller 1.
An empty pad is neutral. The full telemetry projection must equal the
ordinary log byte for byte, including the last window and interrupt rows.
The monitor counts successful channel-zero button replies independently
of attempts, supplied samples and framebuffer changes.

Stage two adds `now` or `defer` after EEPROM. Compare both schedules
at 20M first and then 250M. The immediate schedule must reproduce the
first observer's shared events through the limit and its entire ordinary
projection at 20M. The deferred schedule must agree through the step
before the first SI request. Require identical first requests, or
identical ordinary projections when no SI request occurred.

The deferred copy changes only SI scheduling in default stepping. It
uses the existing pipeline issue, busy, latching and completion paths in
[ports.rt](../../crates/n64/src/ports.rt), ticking on the existing
`rcp_edge`. This shifts DMA visibility, interrupt timing, polling, guest
dispatch and subsequent VI-indexed input opportunities together. The
Joybus estimates are unpinned. No latency was tuned here. This is a
sensitivity test, neither a pipeline run nor a proposed timing fix.

## Reading the private trace

Each SP row has post-step cycle, pre-step CPU PC low word, tag, auxiliary
field, register, value and SP memory and DRAM address registers. For
DMA, the last two fields are captured before transfer. Every descriptor
is the live DMEM view immediately after CPU unhalt and bus synchronization,
before the first RSP instruction. All tags use unsigned decimal fields.

| Tag | Meaning | Auxiliary | Register | Value |
|---:|---|---|---|---|
| 1, 2 | CPU DP read, write | 0 | byte offset | sample, request |
| 3 | CPU AI write | 0 | address or length offset | request |
| 4 | CPU SP DMA | 0 | length offset | request |
| 5, 6 | RSP DP read, write | RSP PC | COP0 index | sample, request |
| 7 | RSP DMA | RSP PC | 2 in, 3 out | length register |
| 8 | RSP instruction halted | RSP PC | SP status | BREAK bit |
| 9 | Launch descriptor | RSP PC | word index 0–15 | DMEM word at 0xFC0 + 4i |
| 10 | ERET before 1024 polls | destination | stack pointer | return address |
| 11 | SW request | return address | translated physical address | word |
| 12 | SI issue before 256 completions | to RAM | SI DRAM address | PIF address |

Tags 10–12 occur only in stage two. Tag 11 covers the million-step
intervals starting with SI issues at completion counts 0, 64 and 256.
Stores are CPU requests. Cache visibility requires independent evidence.
READS gives CPU and RSP totals with the first 64 samples per actor retained.
POLL records cycle, count, VI, SI address after DMA, pad and button-reply
flag for polls 1–64, 128–160 and 1024–1056. Each has sixteen PIF words.
USE captures the 20,000 steps following polls 2, 32, 128 and 1024.
It records cycle, PC, dispatched instruction, physical data address
(all ones if absent), pre-step rs and rt, post-step rt and rd and next
executed-state PC, with registers truncated to their low words.
Interrupt-only steps lack a dispatch and record zero instruction and
source operands.

The summary counts descriptor types 1 and 2 separately and groups
everything else as other. A type field alone can be stale. Check the
64-byte descriptor DMA and boot transfer, then RSP DMA source addresses
for microcode, data and task input. AI starts with address zero and retains the most recent aligned address
across repeated length writes. The legacy ai_pairs name counts length
writes even when several use one address. Each nonzero requested range
must have the same latest type-2 SP DMA writer at every eight-byte block
to count as linked. Grouped ranges use multiple type-2 tasks and still
require full coverage. CPU-initiated SP output DMA invalidates the
matching blocks, including each row and excluding skipped gaps. Both
paths wrap addresses between rows and drop out-of-range bytes.
This comparison does not establish FIFO acceptance,
the absence of other writers or audible output. Distinguish a DP status
read from a START or END write, an executed command and a sync.

## Two bounded CPU witnesses

Run `python3 -B -m tools.sp_progress.witness "$WORK/result"` after
checking the ordinary projections. The four CPU windows begin just after
successful neutral P1 replies 2, 32, 128 and 1024. No supplied samples
were consumed by either case. The sites below apply only to these two
private identities. They never enter the execution model.

* Nightmare Creatures receives the first button reply at step 30,006,959.
  At 30,007,498–499 it reads the neutral reply from physical 0x12EA04.
  The controller routine stores the halfword at 0x12D260 at 30,007,510.
  Two later loads at PCs 0x80071D90 and 0x8007BE14 return zero from
  0x9FF40 and 0xA26E8. Both branches bypass work and return. At
  30,007,594 PC 0x8007F53C jumps unconditionally to 0x8007F524,
  which calls the input routine again. The corresponding sampled
  counts are 7, 25, 25 and 25.
* GT64 receives the first button reply at 23,465,132. The CPU reads
  that reply at 23,465,643–644 from physical 0x1A10B4. After releasing
  its earlier queue the caller passes 0x800F1330 with a zero wait flag
  to the receive path. At 23,465,851 PC 0x80048738 loads the queue
  count at offset eight and gets zero. The nonblocking path returns
  minus one. At 23,465,873 PC 0x80008498 compares it to minus one and
  branches to 0x80008458 for another poll. The same empty count,
  return and branch occur 17 times in each window.

These are successful replies followed by continued CPU work. Neither
loop alone establishes a missing producer, permanent lockup or a
requirement to inject a button.

## Original schedule at one billion steps

The five targets and Rat Attack issued no CPU or RSP DP writes. All
their unhalts had type 2 descriptors, with matching descriptor DMA,
boot load, code, data and input pointers. Each launch corresponded to
one RSP DP read in aggregate. There were no CPU DP reads. Every
nonempty AI request matched full type-2 coverage. These observations
locate the missing submission upstream of DP execution in this model.
They cannot establish why every guest omitted graphics work.

| Case | Type 2 launches | BREAK | AI ranges | P1 replies | CRC changes |
|---|---:|---:|---:|---:|---:|
| Nightmare Creatures | 3178 | 3178 | 3178 | 1162965 | 0 |
| GT64 | 3176 | 3176 | 3175 | 782567 | 0 |
| Donald Duck US | 6013 | 6012 | 2616 grouped | 34845 | 3 |
| Donald Duck Europe | 7200 | 7200 | 2023 grouped | 33957 | 3 |
| Rayman 2 | 6229 | 6228 | 2710 grouped | 40010 | 1 |
| Rat Attack | 3140 | 3140 | 3140 | 5 | 0 |

All six were active, had empty pads and zero supplied samples, and
failed clean and strict criteria. Each grouped case had three initial
empty AI requests. Their first launches occurred at 182,200,825,
181,907,531 and 152,827,705 respectively. The different launch totals
and initial changes in sampled frames do not establish sustained graphics.

Body Harvest had 471,915 successful P1 replies, two type-1 launches,
3,171 type-2 launches and 52 commands. Its first type-1 launch at
9,065,415 preceded a DPC_END write at 9,065,501 and first command at
9,065,985. It still failed clean. Poll volume alone does not separate
these cases. Super Mario 64 passed clean. Its 20M control had only
type-2 tasks. At 114,314,641 the first type-1 task launched, followed by
DPC_END at 114,314,716 and a command at 114,315,303. The full run had
2,858 type-1 and 3,147 type-2 launches, 969 supplied samples, 47 CRC
changes and 1,110,845 commands. An END write alone need not execute a
command in that step.

## What changed when SI completion was deferred

Both high-poll cases first issue the same SI transfer with identical
observed prefixes. The transfer schedule changes which guest context
resumes. Run `python3 -B -m tools.sp_progress.scheduler "$WORK/primary"`
to verify the following stores and dispatches. Queue and thread roles
are inferred from context saves, list updates, loads and later dispatches.

In GT64 the controller worker issues the write from PC 0x80055EBC.
Immediate completion at 23,464,528 lets the handler select thread
0x800F1458 again at 23,464,754. ERET returns to 0x80055EC0 at
23,464,826. In the deferred run the corresponding write at 23,605,615
is followed by reciprocal links between thread 0x800F1458 and queue
0x800F1368. The guest selects 0x800C6ED0 and ERET returns to
0x80048534 at 23,605,825.

At 23,800,842 the guest stores message pointer 0x800EEDE8 to 0x800DB314
and nine steps later sets the message count at 0x800DB304 to one.
At 23,800,904 the guest posts 0x800F1160 to the run queue head
0x800A9BF8, selects it at 23,801,227 and returns to the queue receive
path at 23,801,299. At 23,801,313 the receiver
stores the same pointer to 0x800F0DEC and 16 steps later sets the count
to zero. At 23,801,402
the guest stores type 1 to 0x801A1070. CPU DMA reads 64 bytes there at
23,801,749. DMEM shows type 1 on launch at 23,801,863, DPC_END follows
at 23,801,949 and the first command executes at 23,802,476. The sampled
increment of the earlier poll loop's count at 0x800F1338 comes **later**,
at 24,399,956. It cannot explain the first graphics launch.

In Nightmare Creatures immediate completion at 30,006,517 returns to
0x800885B8 with stack 0x8012CFE0. The corresponding deferred transfer
at 30,162,125 returns instead to 0x80081F68 with stack 0x800C1F48 at
30,162,333. A store at 30,415,366 populates the previously zero gate
at 0x8009FF40. The first type-1 launch is at 57,848,802, first DPC_END
at 57,848,875 and first command at 57,852,908. The gate write marks
progress. Its necessity for launching graphics was not tested.

The table shows immediate → deferred at 250 million steps. No title
received injected input. Only Super Mario 64 and Ocarina of Time use
supplied pad data in this panel.

| Case | P1 replies | Type 1 | Commands | Syncs | CRC changes |
|---|---:|---:|---:|---:|---:|
| Nightmare Creatures | 263769 → 3684 | 0 → 382 | 0 → 263737 | 0 → 370 | 0 → 12 |
| GT64 | 181541 → 1448 | 0 → 1439 | 0 → 107422 | 0 → 1439 | 0 → 0 |
| Donald Duck US | 2705 → 401 | 0 → 0 | 0 → 0 | 0 → 0 | 3 → 3 |
| Donald Duck Europe | 2629 → 400 | 0 → 0 | 0 → 0 | 0 → 0 | 3 → 3 |
| Rayman 2 | 4380 → 608 | 0 → 0 | 0 → 0 | 0 → 0 | 1 → 1 |
| Super Mario 64 | 124 → 99 | 375 → 279 | 124404 → 81913 | 123 → 98 | 8 → 4 |
| Body Harvest | 84216 → 1620 | 2 → 459 | 52 → 313052 | 2 → 459 | 0 → 3 |
| Rat Attack | 5 → 5 | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 |
| Ocarina of Time | 727 → 726 | 530 → 701 | 301394 → 422955 | 314 → 348 | 8 → 9 |

Super Mario 64 consumed 124 → 99 supplied samples and Ocarina of Time
726 → 722. Ocarina has two unclassified descriptor values per schedule.
Its initial unhalt at 5,386 lacks a preceding descriptor DMA. The
status transition alone does not identify an operating-system task.
Neither command totals nor input consumption are invariant to this
schedule. The [one-billion-step comparison](PHASES.md) keeps the
separate timing experiment outside C1 scoring.

## Historical reproduction hashes

The first capture used three workers for the ordinary observer. It
predated the DMA and AI bookkeeping fixes, stronger SI issue checks and
separate host validator hashes. Its files remain immutable. The reviewed
replay below uses separate directories and fresh freezes.

All 18 ordinary projections were identical to the earlier logs. All
36 paired traces passed the applicable controls. Use Python 3.12.3,
cargo-rattle 0.1.0-preview.3+5e4eded2ac55 and the ordinary console
digest from the pinned panel. Stage one and stage two used independently
generated copies of the same base. No proof was run on either copy.

After creating summary.json as above, run
`python3 -B -m tools.sp_progress.check "$WORK"`. The paired digest
covers the sorted JSON map from group-relative paths to SHA-256 for
the two freeze files, paired logs, ordinary projections and per-run
summaries. Each summary retains its raw log digest. These checks are
specific to this capture. Compare the binary and generated source
hashes separately when rebuilding at different paths.

| SHA-256 scope | Digest |
|---|---|
| Ordinary source closure | `6c7f6e6fdbc5a258c0745ee9aaf61902f851b7ca91d976ddb5b2cb4c150583cf` |
| SP observer source closure | `899bfcac8d6b9ed46b9f5edaab9486fad54802d8cec4fc908d4c15cc632d041c` |
| SP observer binary | `947e1da30df6b45ed21fef8a4a0e345bcfca98c42f5c430df1b757d0fda0da8d` |
| SP protocol | `829d256070249e9445f2964741f462d96ed0d478aec984fc48ed46a27b58475f` |
| SP summary | `a1b4bb3bedd84c134408a8f6fb9ff4b920ba148860c8222563e0f34e14e0c2db` |
| Paired observer source closure | `d201c8e114109cd0b7bb94cd0275f20d67e93b0134859bd1a39684e399fda13e` |
| Paired observer binary | `a2921179f0134c12a801e9c93b883782e9daf00ba249bdbbc643d8a9d96322fd` |
| Primary protocol | `17bed4967af3dc3eac41ba9910a941accd1de74f1784e8f321f0f610d3f3acf9` |
| Contrast protocol | `cfa2c305e57ca9cf6407c7a74fbf193c781ca63d5cb0255caecf508de2386e6b` |
| Paired receipts | `191d71d968b2cde6dd17c13d771bdab08eca45954d12203ec4ada947cd075d17` |

## Reviewed replay on 2026-12-31

After the original capture we corrected CPU SP DMA invalidation and AI
address reuse, tightened SI pending checks and added live validator
source hashes. We regenerated all three disposable source closures.
Each matched the previous build, so we reused those exact binaries.
The commands above and in [PHASES.md](PHASES.md) ran in fresh
directories with new protocols. The historical freezes remain separate.

Each new freeze records hashes for the C1 parser, prefix comparison,
panel analyzer, inventory validator, sweep identity helper and supporting
sources. All 18 ordinary records including the revised audio analysis
matched. All 36 paired per-run summaries matched byte for byte. Only
the embedded protocol identities changed the two aggregate hashes. The
checker accepts the original or reviewed pair of receipts and rejects a
mix. The 30 phase runs passed the stronger checks and reproduced the
original phase receipt exactly, including independent verification.
No finding in the tables changed.

| Reviewed SHA-256 scope | Digest |
|---|---|
| SP protocol | `ec2551f984728e4d55290541ce166ee97b1d061bbe53bd606eb99f033cd15d78` |
| SP summary | `b95c7e07b06810489f486c063ffe62588956d61bae47bb0617e48118e7ada1e1` |
| Primary protocol | `406d74dc565292e01961c60dbfa587856bdcdf2ddad70e9e7bcf80d79d1f5837` |
| Contrast protocol | `b3461b7b1bd429348c681b1eebc03c081adafb75fe8aaf40199441891a1d9b55` |
| Paired receipts | `ae0fd946767ce84603fcaede3eda15772fb3bddbb9953482074869b05d64ef42` |
