# SP DMA row timing experiments

These three optional runners change only the service calculation in a
scratch copy of the [frozen FIFO experiment](../sp_dma_timing/README.md).
They leave the original tool, its evidence, the production crates and
the default build alone. All timing choices remain **UNPINNED**. None of
the variants is suitable as a release default.

## Independent timing reference

The [SP DMA reference table](https://github.com/hacktarux/n64-systembench/blob/e4ea4d1129c421b8fa2410b4aca995ec4a0f4931/src/main.c#L1600-L1616)
in `hacktarux/n64-systembench` provides expected times in RCP clocks.
The [test](https://github.com/hacktarux/n64-systembench/blob/e4ea4d1129c421b8fa2410b4aca995ec4a0f4931/src/main.c#L1370-L1392)
sets the addresses, submits a DMA and checks SP status. Its
[timing macro](https://github.com/hacktarux/n64-systembench/blob/e4ea4d1129c421b8fa2410b4aca995ec4a0f4931/src/main.c#L100-L128)
samples Count before each status check. The reference values include
observer effects. They provide estimates for a model with a different
observer. These external entries were not measured again on
our console. The original [rasky table](https://github.com/rasky/n64-systembench/blob/845635c68c759c92595edaf5369e76332ebb321d/src/main.c#L571-L616)
has a general RCP read measurement but lacks these SP DMA cases.

| SP operation | 8 bytes | 2,048 bytes | 4,096 bytes | Eight 8-byte rows with an 8-byte skip |
| --- | ---: | ---: | ---: | ---: |
| Read from RDRAM | 35 | 339 | 653 | 136 |
| Write to RDRAM | 34 | 327 | 623 | 102 |

Use the following arithmetic for a segment of `n` doublewords.

* The first segment takes `A + (n - 1) B`. The 8-byte time gives
  `A = 35` for reads and `A = 34` for writes. Subtracting the two large
  measurements yields `B = (653 - 339) / 256` or `(623 - 327) / 256`.
* Each later segment takes `max(n B, H)`. The seven additional small
  rows suggest `H = (136 - 35) / 7` or `(102 - 34) / 7`. The reference
  includes skip. We assume the same minimum for other strides.
* 1,792 is a common denominator for 256 and 7. Thus one read beat costs
  2,198 units and one write beat costs 2,072. Read/write restart minima
  are 25,856 and 17,408 units. Round the total once, half upward.
  This preserves fractional service across rows. The single 4 KiB
  predictions are 662 and 625 clocks, respectively, illustrating the
  residuals from combining a short anchor with a long-transfer slope.

[MiSTer](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/RSP.vhd#L593-L643)
restarts work at row transitions and separates the
[write FIFO path](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/RSP.vhd#L492-L576)
from read requests. [ares](https://github.com/ares-emulator/ares/blob/620acad1fa87ad7e04abc1994621e21932693064/ares/n64/rsp/dma.cpp#L14-L69)
schedules row work by length. [gopher64](https://github.com/gopher64/gopher64/blob/91740afa79e3a57ae57dcd95fb7f236eadeba695/src/device/rsp_interface.rs#L235-L246)
also uses direction-specific repeat floors. We used the reference
observations above to derive our rational estimates in RCP units.
Emulator and FPGA comparisons provide design hypotheses only.

## Frozen variants

1. **rows** uses the programmed row count, row size and skip, charging
   one segment per row.
2. **pages** additionally splits inside each row at 2 KiB RDRAM boundaries
   in both directions. The size comes from the [PI model](../../crates/rcp_dma/src/pi.rt).
   Whether SP pays an equivalent cost is open. We charge a coincident
   descriptor-row boundary only once.
3. **directional** uses pages for reads. It retains the frozen outbound
   FIFO startup of 24 clocks plus one beat, then adds the reference
   increments for length and programmed rows. Writes have no internal
   page splits. This sensitivity test was selected after examining the
   first two variants on Windows 49 and 54. Both sets are development
   data. The separate rotation experiment was withheld until all three
   runner hashes were frozen.

All variants retain the prior CPU SP register costs, warm entry, 2:3
RCP-to-PClock phase, latched request queue, halted-RSP restriction and
atomic transfer completion. Intermediate payload visibility, mid-transfer
readback and RDRAM contention are unresolved. No adjustment was made for
a particular ROM, instruction address, packet ordinal or number of polls.

## Outcomes

The table counts each of three hardware repetitions individually. The
first two columns of scores compare exact poll counts and exact pairs
of poll counts and Count deltas. MAE is measured in COP0 Count increments.

| Window | Runner | Poll hits | Pair hits | Count MAE |
| --- | --- | ---: | ---: | ---: |
| 49 | FIFO | 288/324 | 146/324 | 5.330 |
| 49 | rows | 221/324 | 114/324 | 8.102 |
| 49 | pages | 237/324 | 106/324 | 6.725 |
| 49 | directional | 297/324 | 121/324 | 5.284 |
| 54 | FIFO | 108/144 | 2/144 | 7.493 |
| 54 | rows | 106/144 | 8/144 | 8.062 |
| 54 | pages | 99/144 | 13/144 | 7.639 |
| 54 | directional | 125/144 | 12/144 | 5.812 |

Of 468 comparisons, 335 timing pairs remain unresolved for directional.
Each variant matched all 72 idle control poll observations. All 39 fresh
emulator runs preserved the non-timing records including guard, cache and
memory checks. The absolute Count error fell for directional on both sets,
but Window 49 lost 25 exact pairs. Splitting both directions helped Window
54 reads and regressed its writes. No dependent silicon claims follow.

We also replayed each archived FIFO emulator boot image with its original
nonce, checking the boot SHA-256 before execution and decoding the output
against its manifest. The paired columns are sensitivity checks only.
They reuse the same hardware observations. Directional still matched 297
and 125 polls, with 124 and 13 exact pairs. Fourteen of 156 directional
Count predictions moved by one tick. One rows prediction changed polls.
This makes phase and instruction-fetch effects important to future probes.

## Reproduction

[replay.json](replay.json) pins source revisions, runners, probe images,
input table digests, synthetic matrices and [data-only results](results.csv).
The runs used warm `I_boot:ipl3_warm_8mb`, Expansion Pak, no controller
input and 50 million CPU steps per primer and measured phase, with a
120-second process timeout. The emulator retains RCP and memory across
its same-image primer. Physical NMI timing is unmodeled. No cold results,
new console runs, game search or additional project axioms are involved.

Run from the repository root.

```sh
trial=tools/sp_dma_rows
python3 "$trial/summarize.py"
python3 -m unittest discover -s "$trial"
scratch=$(mktemp -d)
python3 "$trial/verify.py" "$scratch/builds"
```

The last command needs a Rattle builder. It runs the inherited smoke tests,
checks the service matrix with a separate rational oracle and builds the
three runners under `builds/MODE/tools/MODE/target/release/nemu64_runner`.
The runner takes a nonce-injected image, the step limit and `--pipeline`.
Without pipeline timing the model remains disabled. Use
`stage_rows.py FRESH_DIRECTORY --mode MODE` to stage one arm. Absolute
build paths can affect ELF hashes. On an independent rebuild the executable
`.text` sections and matrix outputs matched for all three arms.

The direct matrix uses `I_synthetic`, no ROM or inputs and zero CPU
steps. Per variant, 36,864 descriptors cover 512 lengths, six row counts,
three skips, four addresses and both directions. All 221,184 comparisons
matched. The synthetic CPU checks have the same 66-step ceiling as the
frozen tool and include a 53-PClock edge check. Each scratch model also
passed an isolated fresh `cargo-rattle prove --no-cache` library check
from `tools/experiment_n64`, including bounds on service and accumulation.
These are intermediate checks. No independent kernel or full timing
equivalence result is claimed.

The optional `summarize.py --collect` path is for the original private
artifacts. It takes a directory with `MODE-pipeline/PROFILE` sealed trials
and `exact/PROFILE/MODE.json` paired decodes, the original capture root,
the frozen Window 49 FIFO directory, the Window 54 CSV and a fresh output
CSV. The published rescore requires only the data in this tool directory.
