# Window 17 verification

The standalone COP0 failures depend on **when the guest acknowledges
the timer**. In the original test order, writing the unchanged Compare
value on either side of the final Count restore cleared both failures.
Doing so only after the first zero test left both failures intact.
The later wraparound raised IP7 again. These are temporary controls.
The original guest still fails 2/5.

## Scope and regression checks

The baseline is `a750fa6`. The console source digest and both runner
digests match [Window 16](window16.md#scope). Use the same cold NTSC
`I_boot` definitions, 8 MiB, no controller and the [two entry paths](pipeline-validation.md#scope).
All timing remains **UNPINNED**. No physical console was used.

- All [16 system-test logs](validation/systemtest.csv) and
  [14 additional logs](validation/additional.csv) matched byte for byte.
  Pipeline quick passed 6,395/6,395. The historical three images retain
  two failures in pipeline mode and 1,485 with default timing in the
  earlier run. These suites overlap.
- The full [external inventory](validation/external.csv) retained
  237/249 pipeline and 235/249 default passes. Across 498 results only
  elapsed times varied. All 69 systembench records were unchanged.
- The [20 paired probes](validation/paired-window17.csv) reproduced
  all 193 records between normal and silent logging in each mode. The
  [litmus image](pipeline-validation.md#independent-checks) passed 10/10
  at 461,177 steps in pipeline mode with a 50 million instruction bound.
- The 13 field-specific checks, ten display comparisons, three size
  exclusions and the paired RDRAM report matched their previous logs.
  NOR still misses 138 pixels and the temporary XOR control matches
  all 76,800. Standard capture verdicts remain unchanged.

## Timer order experiment

The [driver](../tools/external_suites/timer_order.py) crosses two
guest orders with four placements of `mtc0 $zero,$11` (word
`40805800`). Compare is already zero. Each modification replaces
one verified NOP. The test bodies and assertion words are unchanged.
[All eight image hashes](validation/timer-order.csv) include step
counts and the 200 million instruction bound. These pipeline runs
start at IPL3. Each cell below counts failed checks out of five.

| Guest order | Original | After first restore only | Before last restore | After last restore |
| --- | ---: | ---: | ---: | ---: |
| Count hazards before software interrupts | 2 | 2 | 0 | 0 |
| Count hazards last | 0 | 0 | 0 | 0 |

After the boot acknowledgement, IP7 first rises at `0x800C267C`.
Acknowledging it after the first restore works until the instruction
at `0x800C2BA0`. In that step Count goes from `FFFFFFFC` to `00000013`
over 47 clocks. The second rise explains why the original assertions
still see `8100` instead of `0100`. Acknowledging at `0x800C2CDC`
or `0x800C2CE4` clears the pending bit around the last restore at
`0x800C2CE0`. No guest failure was masked. A successful control
means the prediction was reproduced.

## Independent COP0 simulation

[GHDL 5.0.1 ran the pinned MiSTer COP0](../tools/external_suites/rtl_timer.py)
for 86 enabled rising edges in `I_synthetic`, without a ROM, CPU,
controller, external interrupts or stalls. The [bench](../tools/external_suites/cop0_probe.vhd.in)
disables the first-write boot adjustment, ties unused TLB RAM output
to zero and sets Status to `8001`. Edge spacing is simulation scaffolding.
The observations are the exported Count, Compare, IP7 and interrupt
request. This experiment does not execute an exception handler.

| Edge | Operation | Count | Compare | IP7 | IRQ |
| ---: | --- | ---: | ---: | ---: | ---: |
| 12 | Write Count zero | 0 | 0 | 0 | 0 |
| 15 | Last held edge | 0 | 0 | 0 | 0 |
| 16 | Sample equality | 0 | 0 | 1 | 1 |
| 20 | Restore Count | 100 | 0 | 1 | 0 |
| 21 | Release write enable | 100 | 0 | 1 | 1 |
| 22 | Write Compare zero | 100 | 0 | 0 | 0 |

The [RTL](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/cpu_cop0.vhd#L621-L628)
also retains IP7 across Count restoration. Write enable temporarily
suppresses IRQ. Compare clears the pending bit. In contrast to the
two-clock emulator waits, the RTL holds Count for three additional
edges after the write. Equal Compare writes at the first divider
half produce a hit one edge later. At the second half the counter
advances past equality and there is no hit over the next five edges.
These are register-level observations. The CPU instruction issue
and readback stages of the two implementations may differ.

## Wait sensitivity

Four isolated builds varied only the two wait constants. The waits
below include the write clock. The 4/1 case approximates the RTL wait
lengths within the emulator. It does not reproduce the RTL pipeline.
The [timer sweep](timer-boundary.md) used the [78 pinned points](validation/timer-boundary.csv)
at offsets 2–27 with five million steps each. All baseline logs and
traces matched Window 16. The [matrix](validation/systemtest.csv)
pins standalone and full timing inputs at 200 million and one billion
steps respectively.

| Count / Compare | Sweep passes | Standalone failures | Full timing failures | Runner SHA-256 |
| --- | ---: | ---: | ---: | --- |
| 2 / 2 | 72 | 2 | 0 | `1edeb2f9ea09d80b65b800f711e61fe4c629357d45a380c722c536160baf1dc7` |
| 2 / 1 | 74 | 2 | 0 | `f8a33a8d48d4026e2b283e3485175ffe4e4d691babe8aa99664dc6df72b442ae` |
| 4 / 2 | 72 | 3 | 1 | `a402638598c1b7893df23f5234c84dad357144b9bd0fceb2aebbbc90807a96c3` |
| 4 / 1 | 74 | 3 | 1 | `a3102d6e2f81dc359ed364d1c6571d1cc49cec78b6c94ea95370e7b798f717db` |

Shortening Compare inhibition recovers offset 3 in modes 0 and 1
but still misses mode 2 and all three offset 2 cases. It also fails
the earlier [synthetic acknowledgement test](timer-boundary.md#sensitivity-to-compare-acknowledgement).
Lengthening the Count wait breaks the fourth Count readback and
half-cycle calibration. Neither change resolves the two Cause failures.
We kept both waits unchanged and all six early points unresolved.
A console measurement of the same write and read sequences is still
needed to distinguish inhibit length from pipeline visibility.

## Other unresolved results

- [RSP](rsp17.md) tested 1,260 schedules. Only closely spaced LQVs
  before VSUM, V30 and V31 accounted for the 72 pipeline differences
  from the sequential helper. Four reserved images still fail in
  pipeline mode and six by default.
- [CPU and CP1](vi17.md) traced every measured iteration. One arithmetic
  stall can replace a clock of VI edge alignment. Both fixed-wait
  controls worsened the error. All 82 exact targets remain open.
- [RDP and VI](rdp17.md) separated color from coverage at the first
  differing frames. The original eleven triangle failures had 128
  differing color words and identical masks. The RGBA control exposed
  16 mask differences. Independent ramp and edge checks leave the
  original 469 PNG differences unresolved. Six display or memory
  images still fail in each timing mode.

## Verification scope

All 13 smoke suites and 90 host tests passed. The synthetic
[single-operation differential checks](../tools/diff_fuzz/README.md)
matched 36,833,856 comparisons across seed XOR masks 0–63 with no ROM
or controller. They do not exercise the multi-instruction
RSP histories above.

No console crates or proof axioms changed. The [previous proof replay](window16.md#verification-record)
covers the unchanged source tree. The clock, rendering and scheduling
observations are software evidence only.
