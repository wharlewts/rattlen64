# Window 30 · Reserved RSP operations and the following instruction

Pipeline mode now passes **11 of 12** reserved-vector ROMs, up from
8/12 on `18f8849`. VEXTT, VEXTQ and VEXTN improved from 4/8 to 8/8
each. Default mode stayed at 6/12. V073 remains a guest failure in
both modes. The warm console preserved the VNULL accumulator on
every measured row. Its reference table expects zero.

## First difference

The four [PeterLemon probes](https://github.com/PeterLemon/N64/tree/7085543e4a19d8c539fc9e0a4d2869e788b4ed4b/RSPTest/CP2/RESERVED)
use two SP programs per image, each run with four input pairs.
[The row generator](../tools/external_suites/rsp_rows.py) checks
their ROM hashes, each 17-word SP program, input vectors, expected
destinations and accumulator tables. A temporary observer sampled the
original pipeline ROMs immediately after SP halt. Every accumulator
lane matched the corresponding SQV output in DMEM. All 32 rows
agreed with the separate baseline emulator replay.

The first discrepancy in the instrumented row bundle was record 19,
case 3024, ACC_LO lane 0. The old pipeline used 0x0011. The console
and the guest expected 0xFFCA. The previous task left V0 = 0xFFDC
after VSAR and V1 = 0xFFEE. Their wrapping sum is 0xFFCA.

| Encoded function | Guest low lane 0, rows A–D | Warm console | Old pipeline |
| --- | --- | --- | --- |
| 38–3B, control for each family | 0011 0022 FFFF FFDC | same | same |
| 3C, 3D, 3E | FFCA FFDB FFEC FFDA | same | 0011 0022 FFFF FFDC |
| 3F, VNULL | 0000 0000 0000 0000 | FFDC in all four | FFDC in all four |

The disagreement covered all eight low lanes in the disputed rows.
Destination and upper-slice checks passed and all three flags were
zero. The 3F conflict is scoped to these SP inputs and history. This
does not certify a physical boot of the original complete CPU ROMs.

## What selected the operands?

The [Window 24 model](window24.md) retained three issue slots for
VSUM, V30 and V31. VINST, VINSQ and VINSN now use that history in
pipeline mode too, with a measured exception. For a following MFC2
or CFC2, use current operands unless the most recent load snapshot
belongs to VT and VD differs from VT. The implementation inspects
the already selected next PC. It does not execute the transfer early.
This predicts operand visibility. The physical interlock mechanism
and behavior outside the measured domain remain **UNPINNED**.

* In the VINST spacing sweep, old V0 and V1 were 1 and 8. Fresh
  values were 4+i and 32+i. Zero or one NOP gave 9. Two NOPs gave
  12+i. Three gave 36+2i.
* With V2 as destination, VT=V4 loaded first and VS=V5 loaded
  second, an adjacent CFC2 gave 36+2i. Replacing only that first
  flag read with a NOP gave 9. Swapping source fields or load order
  separately also gave 9. Swapping both restored 36+2i.
* In that reversed source layout, setting VD equal to VT restored
  the fresh result. Loading one shared source into V5 and writing V2
  gave 16, twice its old value. The 1C control kept 9 even with
  adjacent flag reads.
* A scratch model extending history unconditionally and clearing
  VNULL passed all 12 ROMs but failed four quick tests and contradicted
  the VNULL measurements. Preserving VNULL still left three quick
  failures. A blanket CFC2 exception passed quick but missed physical
  controls. Those candidates were rejected.

The first eight groups were used for development. After fixing the
candidate, a separate nine-task holdout changed the old values to 5
and 17 and the loaded values to 16+i and 144+i. The predicted first
lanes in case order were 160, 160, 22, 22, 22, 33, 160, 160 and 22.
Every lane agreed across all three repetitions.

## Trust and scope

One N64, warm I_boot via direct IPL3, 8 MiB, no controller input.
Nine private diagnostic images, three warm resets each. The operator
recorded a fresh manifest and nonce for each run. The lab verified
the echoed nonce, increasing sequence numbers, completion, CRC and
twin captures. The host waited three seconds. The loader checks
IMEM and DMEM readback, DMA idle and HALT plus BROKE, with at most
196,608 polls per wait. Each SP task ends within 40 instructions.
The row bundle includes a flag and accumulator primer. It reproduces
the SP instruction streams in row order with a separate CPU loader.
The other probes use synthetic operands and controlled history.
No physical cold samples or new proof axioms are included.

Warm emulator re-entry used [the existing primer](window20-warm.md)
and a 50 million step bound for each boot. Repetitions were compared
separately. Per repetition the original default matched 46/104 tasks,
the original pipeline matched 50/104 and the revised pipeline matched
104/104. All 3,192 telemetry records across 27 comparisons agreed
with the revised pipeline. The [sanitized fixture](../tools/external_suites/rsp30_warm.json)
pins input hashes and big-endian vector data. The 32-row group stores
the eight low lanes. Other groups retain six vectors each, with high,
middle and low last. The captured register identities are specified
by the six SQVs in each generator.

| Bundle | First ID | Tasks | Private ROM SHA-256 |
| --- | --- | --- | --- |
| tailops | 3000 | 9 | f87221298306b47a0dc7ae31f7b36246552ac04721043f3ae70f511c69c28307 |
| reservedrows | 3020 | 32 | ba151bd260e03e9c77d8589af0688527febe0691aced2ba36d1e076285a042f6 |
| insorder | 3060 | 9 | 04f6662162fae62df6ecf4afdb9accc16eff8ef1b53cc760db5a759af339fa3c |
| insflags | 3070 | 9 | b4c6be132f0e395cd5e6d7ad75d3954588e75f4e86bd490f6d72d034c9bfeece |
| insafter | 3090 | 9 | df6845aef5dee2b2e588d9d380d570aa77dbe8e8f11b756201b1aaeab924e75f |
| insread | 3100 | 9 | e9c7c715b4b448520cef9d78280ec970d1e50865f659b5cf7ff9329e36ba498b |
| insalias | 3110 | 9 | f87dcb0f631826f1938126e8b2099118891d18e8ea1ea4446b7880f7dcd2bcd9 |
| insports | 3120 | 9 | 568765e38c0e8cc5d7298a49a847a09578d49f3308d7c61884b504c8d3d1cea9 |
| inshold | 3130 | 9 | 258382d4082df43a1dbc8b931f635229515c79df6832541d25a6c6a7c3012847 |

## Reproduce

Use fresh output directories and the [pinned RTL and GHDL setup](window24.md).
Set RESERVED to the local RSPTest/CP2/RESERVED directory, or omit
--verify to generate the synthetic programs without checking the ROMs.

```sh
python3 -m unittest discover -s tools/external_suites
make smoke SMOKE_TOOLS=tools/rsp_smoke
python3 tools/external_suites/rsp_rows.py rows --verify "$RESERVED" --rtl "$MISTER"
python3 tools/external_suites/rsp_tail.py tail --rtl "$MISTER"
python3 tools/external_suites/rsp_interlock.py interlocks
```

The core RTL is a separate I_synthetic oracle with no CPU, ROM, DMA
or controller. It uses a six-nanosecond clock, behavioral RAM,
eight inactive edges between tasks and an 80-edge bound per task.
The 33-task row replay checked 224 stores and 33 completions. RTL
agreed with immediate operands on the 32 rows and nine separate
task controls. This conflicts with physical 3C–3E timing. The
original 210 continuous and 35 restart results were byte-identical
after extending the bench.

The updated T09 and T10 failed against the old model, then passed
with all 10 RSP smoke groups. The pinned pipeline quick ROM
`b2e4c04c46bf1ea230e91c17345893a1a588bdf6f0047d76bb8e132f812d8899`
passed 6,395/6,395 at 1,188,371,343 of two billion steps. Quick and
the [12 reserved ROMs](window24.md#reserved-vector-regression) use
I_boot, NTSC 8 MiB with no controller. The reserved cases retain
their original 20 million step budgets and guest verdicts. No new
claims are made for unaligned loads, DMA during issue or arbitrary
vector interleavings.
