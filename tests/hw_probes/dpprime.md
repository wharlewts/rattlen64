# Four I-cache fills explain the 74 then 70 pattern in this model

The first short trial in the [boundary study](dpedge.md) made more
progress than the second even after reversing FLUSH. With the same
76-command list and a service of 47 RCP clocks, the first 1024 CURRENT
read had time to see commands 72 and 74 arrive. Preloading just four
instruction lines removed both arrivals from that sample. The resulting
70 then 70 pattern matched the [prediction](dpprime-plan.md).

| First two trials | Immediate CURRENT tick | After 64 | After 1024 | Commands at 1024 for service 47 |
|---|---:|---:|---:|---:|
| Original or matched control, first | 45–46 | 281–282 | 2307–2308 | 74 |
| Prefilled, first | 45–46 | 219–220 | 2183–2184 | 70 |
| All arms, second | 46 | 220 | 2184 | 70 |

The initial reads reported 10 commands in all arms. After 64 iterations
the readings were 30. MI.DP was low at 1024. The [arrival recurrence](../../tools/timing_candidate/dp_fit.py)
gives RCP ticks 2193, 2287 and 2381 for the paired transfers ending at
72, 74 and 76 at service 47. At service 42 they are 1963, 2047 and
2131. Both first and second reads therefore returned 76 at service 42.

## Accounting

The times count RCP clocks starting from submission. Include the tick
already consumed during the END store (0 or 1 as observed in the model
divider) when differencing later register clocks. The first three line
misses at 0x80000840, 0x80000860 and 0x80000880 cost 47 CPU clocks
each including the instruction. The fourth line starts on the CURRENT
load itself at 0x800008a0. Its fill adds 46 to that read's normal cost.
Four fills contribute 184 CPU clocks. The paired net difference includes
MMIO alignment too. Across 24 matched control versus prefill jobs the
first sample moved earlier by 185 CPU clocks and 124 RCP clocks in
23 pairs and 183 CPU clocks and 123 RCP clocks in the remaining pair.

The matched arms add an entry trampoline while retaining linked words
after the first two instructions and all measured addresses. The payloads
differ only in the four CACHE Fill I offsets, targeting these lines or
disjoint lines at 0x80001440 through 0x800014a0. All 72 instrumented
model jobs reproduced plain runner stdout exactly. The [trace](dpedge-trace.patch)
covered four submissions per job, 3099 instructions each. For every
instruction from END through the 1024 MI read, 892,224 in all, the
predicted CURRENT, queue depth, service age and IRQ agreed. All 96
short trials in the two new arms passed. No observer drift, recovery
failures or unexplained model discrepancies. These findings are limited
to the modeled paths. Four new images await hardware comparison.
All timing is UNPINNED. No new axioms.

## Reproduction

The [receipts](dpprime.json) pin the image hashes and runner hashes
in the order in [the first study](dpedge.md), first the four plain
runners then the four with the host observer patch. Use the same
warm NTSC 8 MiB I_boot, same-image primer, no controller, limit of
50 million steps per leg and 120 seconds per invocation. The three
fixed model challenges match across all arms. Each private trace is
represented by its digest, non-unit CPU costs, fill locations and
sample ticks. Public scoring rechecks the guest fields, recurrence at
the samples and CPU to RCP conversion. Per-instruction verification
requires the private traces.

Run `make dpprime-images` for linked-word checks, then
`python3 -B -m unittest test_dpprime` or `python3 -B dpprime_score.py`.
To replay privately, supply the original even and odd order-one bundles,
a licensed reference and a directory containing executables named
`{42,47}-{overlap,wait}-{plain,trace}`.

```sh
python3 -B dpprime.py --build "$PAIR" "$REFERENCE" "$LICENSE"
python3 -B dpprime.py --run "$INPUT" "$PAIR" "$OUT" "$RUNNERS" > "$PRIVATE"
python3 -B dpprime_score.py --build "$OUT" "$PRIVATE" | cmp - dpprime.json
```
