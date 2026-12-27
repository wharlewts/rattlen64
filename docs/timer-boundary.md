# Count and Compare at the write boundary

The [pipeline](pipeline-validation.md) passes all seven original
CompareInterruptSignalling2 cases. The original offsets are 4 (three
instruction layouts), 50, 100, 500 and 2,000. Extending the probe to
every integer offset from 2 to 2,000 in all three layouts gives
**5,991 passes and six failures**. Offsets 2 and 3 are outside the
original set. The expected iteration count at those offsets is an
extrapolation of the guest formula. There is no hardware verdict here.

## Scope and reproduction

Use a local copy of the N64P v1 boundary probe, SHA-256
`de74aca06593b878e9cbb637bdc27bfdacbe4aa18cdc54544ce4e4b071b75c7e`.
This historical diagnostic image is separate from the stock suite and
is not distributed. The [driver](../tools/external_suites/timer_grid.py)
checks its digest and constructs a temporary cart image for each run.
It zero pads to byte offset `0x03F00FC8` and appends one big-endian
32-bit word, `(offset << 8) | mode`. The [point table](validation/timer-boundary.csv)
gives individual SHA-256 values for offsets 2 through 27 and both
longer retries. For all 5,997 points, hashing the lowercase hex SHA-256
strings in ascending (offset, mode) order with one LF after each yields
`9a1d4fa0c70b7020b4be6122b161da16375d6cd0fb1b28f48515c035a586f1d3`.

All runs used `I_boot`, cold NTSC with IPL3 execution, 8 MiB RDRAM,
no controllers, no warm resets and the UNPINNED pipeline timing model.
Runner SHA-256 was
`6c6737ab3d6c368b56da83ac00275b0f121b9f98e284369941d1cbd8b7b0964c`.
No new axioms or physical measurements were used. Limits count CPU steps.

```sh
runner=tools/nemu64_runner/target/release/nemu64_runner
probe=/path/to/boundary.z64
out=$(mktemp -d)
python3 tools/external_suites/timer_grid.py --rom "$probe" --runner "$runner" \
  --out "$out/grid" --last 2000 --steps 5000000 --workers 16
python3 tools/external_suites/timer_grid.py --rom "$probe" --runner "$runner" \
  --out "$out/retry" --last 3 --steps 50000000 --workers 6
python3 tools/external_suites/timer_grid.py --rom "$probe" --runner "$runner" \
  --out "$out/wrap" --last 3 --steps 8000000000 --timeout 1650 --workers 6
```

Run the commands independently. Each exits 1 when any point fails or
exhausts its budget. Each output directory includes the manifest, raw
logs and hashes in `points.jsonl`, and status totals in `summary.json`.
A completed case requires an EMUX exit, Timing summary, and a checked
96-byte N64P record with case ID 542 and valid CRC.

| Offsets | Limit per run | Pass | Budget | Guest failure |
| --- | ---: | ---: | ---: | ---: |
| 2–27 | 5,000,000 | 72 | 6 | 0 |
| 2–2,000 (includes preceding row) | 5,000,000 | 5,991 | 6 | 0 |
| 2–3 | 50,000,000 | 0 | 6 | 0 |
| 2–3 | 8,000,000,000 | 0 | 0 | 6 |

The short runs at offsets 4 and above completed in 4,660,815 to
4,667,474 steps. At offsets 2 and 3, the longest runs completed in
7,163,052,639 to 7,163,053,033 steps. All six recorded **1,431,655,765
iterations** against an expected zero. A second run of the six points using the
published driver reproduced each full guest log byte for byte. The step
budget counts instructions. Each loop takes six processor
clocks, including the interlock after reading Cause. Count advances
three ticks per loop. Three times the observed iteration count is
2^32 − 1, consistent with waiting for Count to wrap.

## Write timing

The [instrumented runner](pipeline-validation.md#why-two-standalone-checks-remain)
recorded the second Compare write after warmup. Removing the trace
lines reproduced all 12 ordinary logs at offsets 2 through 5 byte for
byte. The table shows Compare minus Count immediately **after** the
CPU step containing that write, in Count ticks.

| Mode | Three instructions | Offset 2 | Offset 3 | Offset 4 | Offset 5 |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 | Write, NOP, NOP | −1 | 0 | +1 | +2 |
| 1 | Write, branch, NOP | −1 | 0 | +1 | +2 |
| 2 | Branch, write in delay slot, NOP | −2 | −1 | 0 | +1 |

The write clears IP7, with one inhibited clock still left after the
step. In mode 2 at offset 4, Count is in the first half of the tick.
Equality survives the remaining inhibited clock. In modes 0 and 1 at
offset 3, the divider is in the second half and advances past equality
during that clock. The other four failing writes already trail Count
in mode 2 or at offset 2.

## Sensitivity to Compare acknowledgement

Two isolated builds changed only the Compare inhibition period in
`write_compare`. Each repeated the first 78 points at five million
steps, the standalone COP0 and full Timing images with their
[matrix bounds](validation/systemtest.csv), and the [seven-case timer
image](validation/additional.csv) at 50 million steps for the variants
(500 million in the original run).
The [synthetic acknowledgement check](../tools/cop0_hazards_smoke/src/main.rt)
starts from `I_synthetic` with no ROM or controller and runs four
instructions. It writes zero to Count, writes zero to Compare and
executes two NOPs. It checks for Count progress with IP7 clear.

| Inhibited clocks | Pass | Budget | Synthetic acknowledgement | Runner SHA-256 |
| ---: | ---: | ---: | --- | --- |
| 2 | 72 | 6 | Pass | As above |
| 1 | 74 | 4 | Fail | `a90e406617275dd21b80b0f2d2edebf821e627e82fb4299bc598672c58ce87d3` |
| 0 | 75 | 3 | Fail | `8cb61c71b49ffb3da4973f5742135ecda4d7f9ea81d0d2ef5e6bb70e6cc1d5db` |

Both variants still pass 1,630/1,630 Timing cases and 7/7 timer cases,
and still fail two of the five standalone COP0 checks. The default
pipeline keeps the two-clock window. Distinguishing these hypotheses
requires independent evidence for the Count phase and pending IP7
around the write, including a bounded poll that can report a missed
interrupt without waiting for wraparound.

## Window 16 clock samples

A diagnostic build of `5553ece` recorded Count, divider half, both
write waits and IP7 before the timer tick, then the comparator result
and IP7 after the tick. It sampled clocks with equality or a pending
write wait. The runner SHA-256 was
`35f1074ef16c18f59a6512664ae50f32f5734997551f53bda965001351b9acc8`.
All nine runs below used the [probe table](validation/timer-boundary.csv)
inputs at five million steps in the same cold pipeline domain as above.
Their guest logs and instruction-level traces matched the uninstrumented
core with `--timer-trace`. The two wait columns show **Count minus
Compare** at the start of each inhibited clock, before the divider can
advance. A dash indicates no observed hit before the step bound.

| Offset | Modes | Wait 2 | Wait 1 | Divider half at first hit after write | Result |
| ---: | --- | ---: | ---: | --- | --- |
| 2 | 0, 1 | +1 | +1 | — | budget |
| 2 | 2 | +1 | +2 | — | budget |
| 3 | 0, 1 | 0 | 0 | — | budget |
| 3 | 2 | 0 | +1 | — | budget |
| 4 | 0, 1 | −1 | −1 | first | pass |
| 4 | 2 | −1 | 0 | second | pass |

Offset 2 is already late at the start of the first inhibited clock.
Offset 3 encounters equality only during inhibition. At offset 4 all
three layouts still see equality on the first eligible clock.

The same build ran [standalone COP0 and restore-compare](validation/systemtest.csv)
and [count-last](validation/additional.csv), each bounded at 200 million
steps. The three guest logs and all 74 instruction-level trace rows
were unchanged. In standalone COP0, steps 33,736,476 and 33,736,477
sampled Count and Compare both zero with Count waits of two and one.
Step 33,736,478 at `0x800C267C` sampled equality with both waits zero
and raised IP7. The next half tick also matched with IP7 already set.
The two standalone Cause failures and six early misses remain unresolved
on hardware. This trace explains the software model only.
