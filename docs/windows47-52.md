# Windows 47–52 · First architecture results

**The SP DMA summary now includes writes after a 24-bit row wrap.**
The [paired regression](window47-reviews.md) failed on the previous
revision and passed after the fix. The detailed row log and bytes
written are unchanged. The guest execution path discards the aggregate
summary, so game compatibility is unchanged.

The [console experiments](window49.md) isolate two open problems. Busy
is visible immediately after a transfer on the console. Elapsed Count
also disagrees when the program only writes an address register.
Hardware equivalence for these paths remains blocked.

## Formal scope

The [inventory](validation/windows47-52.csv) has 264 functions with
explicit postconditions out of 785 (33.6%), up from 218 of 782 (27.9%).
It contains 635 postcondition blocks. These numbers measure annotation
coverage. The 521 remaining functions still have totality obligations.
The [full goal](../GOAL_WINDOW_47.md) requires independent reference
behavior and trace equivalence.

| Window | New model results | Missing for closure |
|---|---|---|
| 47 | J and JAL target, delay slot, link and register preservation. CPU exception vector, nested EPC preservation and delay-slot EPC. | Complete dispatch, Cause effects, fetch faults and trapping instruction semantics. |
| 48 | COP0 pending predicate and selected register writes, MI set/clear and VI interrupt comparison. | Device phase, observed Count latency and interrupt sampling under stalls. |
| 49 | Every RDRAM byte outside the conservative SP output range survives. Indexed cache writeback clears dirty metadata and preserves other lines. | Exact byte ordering and visibility during asynchronous transfers. |
| 50 | Binary32/64 ordered comparisons including signed zeros and NaNs, condition evaluation, selected flush and overflow paths, integer root digit recurrence and grouped bounds. | Full arithmetic, exceptions, signaling behavior and FCSR integration. |
| 51 | Accumulator saturation, VSAR through dispatch, operand forwarding and flag read/write preservation. | Complete vector arithmetic, flag interactions, scheduling and retirement. |
| 52 | The actual step samples interrupts after MI synchronization. It consumes software deferral once, preserves CPU, bus and Count during sampling and uses the updated Cause. | A reference state relation and its preservation across all CPU, RCP and peripheral steps. |

The `check_pad_trace` helper applies one input before each architectural
step, for any representable finite slice and channel index. It checks the
selected pad before each step for valid channels and register zero
after each step. Its return is proved true. Empty traces execute no steps.
This proves those observations only. A pad supplied at this rate need
not be sampled by the game.

The software obligations quantify over typed states under the source
requirements. No fixed ROM, boot class, controller restriction, or
silicon timing premise is used. The scope is one invocation, with the
trace horizon equal to the supplied slice length. No game exclusion
or hardware equivalence theorem follows.

## Independent arithmetic checks

The [integer test](../tools/window47/sqrt.rs) scales the operand by
an even power of two, computes an integer square root and compares the
exact square at the midpoint to decide nearest rounding. The other
rounding modes use the exact remainder. Across all four modes with
flush disabled, the executable Rust bodies agreed on result bits and
returned flags for all 2,139,095,039 positive, finite, nonzero binary32
encodings (8,556,380,156 comparisons). For binary64, both endpoints
of each of 2^20 consecutive equal-size encoding bins in [1,4) passed
(8,388,608 comparisons). The Rust run removes specification blocks and
uses integer arithmetic throughout. It does not test instruction-level
traps or cover the other binary64 inputs.

```sh
python3 tools/window47/check.py
python3 tools/window47/sqrt.py --full
python3 tools/window47/summarize.py docs/validation/window49.csv
```

## Release checks

The [release report](validation/window52.json) records 12/12 crate
proofs, zero hygiene violations, 25/25 main mutation rejections and
8,687 modules accepted per kernel. The fresh antt-core replay covered
crate tree SHA-256
`34ac409cd867965c671fa1f9c51ef244fb8f26c469bda871908830dda48c394c`.
The logic allows Prim.Axiom.ac and Prim.Axiom.lem with native char,
nat and string. No new hardware axiom was added.

The emulator revision is `d0ff092`. The later audit changes keep its
crate tree intact. The first audit could not classify the RSP no-op
mutation when the VSAR proof added arguments to the grind tactic. The
updated check accepts the expanded argument list and still requires the
instruction witness and matching theorem failure. The independent
[transition mutations](validation/window52-mutations.json) include
six further rejected defects, one per window. Run them in a fresh
directory with `python3 tools/verify_cleanroom/transition_mutations.py OUT`.

All 16 cases in seven system-test groups and both sets of 249 external
records reproduced Window 46 results apart from wall time. Nine pipeline
and fourteen default images still fail. All 64 differential masks passed
36,833,856 comparisons. All 100 previous cold and warm emulator probe
digests were reproduced. The release binary SHA-256 values are
`3b3fab975694fdf3b4b36aad0f218bd2eb5563d789930343842529dde08e4eda`
for nemu and
`1707a3df62ed154af8fec00afd981172ab9cc37de43bfeb3fa6b25d5a2f91344`
for rom. The warm diagnostics use a separate runner.
