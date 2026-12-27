# Windows 35–46 proof review

**218 of 782 functions have an explicit postcondition (27.9%).** The previous
revision had 134 of 775 (17.3%). Both counts use the corrected scanner.
Nine functions returning fixed arrays were missing from the old inventory
because the scanner treated the semicolon in an array type as an end of
declaration. This affected reporting. The compiler still processed those
functions.

## Window 35 inventory

The [source inventory](validation/windows35-46.csv) gives one row per
function with a location relative to `crates/`. A clause is one `ensures`
block. A block may express one bound or a conjunction of many cases, such
as ten different VR4300 shifts. Counts measure where contracts exist.
They say nothing about whether a specification matches silicon.

| Crate | Window 34 functions with postconditions | Clauses | Current functions with postconditions | Clauses |
|---|---:|---:|---:|---:|
| bits | 0 / 125 | 0 | 34 / 126 | 34 |
| bus | 0 / 48 | 0 | 16 / 52 | 37 |
| cop0_tlb | 17 / 45 | 17 | 20 / 45 | 56 |
| cache | 7 / 59 | 7 | 14 / 59 | 21 |
| rdp | 27 / 36 | 55 | 27 / 36 | 121 |
| pif | 23 / 47 | 56 | 23 / 47 | 58 |
| vi_ai | 24 / 34 | 71 | 24 / 34 | 71 |
| history | 27 / 64 | 46 | 27 / 64 | 46 |
| vr4300 | 3 / 68 | 3 | 11 / 70 | 11 |
| rcp_dma | 3 / 40 | 5 | 7 / 40 | 23 |
| rsp | 1 / 74 | 1 | 11 / 74 | 11 |
| n64 | 2 / 135 | 2 | 4 / 135 | 13 |
| Total | 134 / 775 | 263 | 218 / 782 | 502 |

There are 564 functions without explicit postconditions. Totality still
applies to them. Even an annotated function may have unspecified outputs
or lack a preservation property. The [job runner](../tools/verify_cleanroom/README.md)
can regenerate the inventory and isolate candidate proof checks.

### Independent review

The [100-job ledger](window35-reviews.md) includes 99 structured Hermes
responses and one manual review after three timeouts. All 14 independent
Rust controls passed against the pinned Window 34 helper bodies. The
controls check selected inputs and identify useful proof targets.

## What the contracts cover

Each new claim below refers to the executable model for the x86_64-linux
target. Inputs range over the types and requirements in the source. The
claims apply to a single invocation, including calls the function makes.
There is no ROM, game-state domain, controller sequence, search horizon
or hardware timing assumption. No reachability or exclusion follows.

| Window | Checked relation | What remains open |
|---|---|---|
| 36 | Extract six instruction fields and reconstruct every 32-bit input, sign-extend values and assemble big-endian bytes | Relate every decoded instruction to an architectural transition |
| 37 | Direct segment translation, byte effects and four store/load round trips | TLB faults, MMIO side effects and cache visibility |
| 38 | [Register access and 24 ALU cases](instruction-contracts.md) | Arithmetic shifts, trapping paths and full dispatch |
| 39 | JR and JALR targets, link value, branch offsets and existing exception checks | Delay slot and interrupt priority across the full step |
| 40 | [Cache fields and SP DMA preservation](window40.md) | Exact DMA transfer order, contention and visibility |
| 41 | [RSP lanes, vector bytes and no-op identity](instruction-contracts.md) | General vector arithmetic and retirement timing |
| 42 | [Binary32 and binary64 helpers](instruction-contracts.md) | End-to-end arithmetic, rounding and FCSR exceptions |
| 43 | [Command lengths, state changes and cursor conditions](window40.md) | Coverage, blending, raster output and VI filtering |
| 44 | [Count, Compare, IP7 and phase](window40.md) | Actual tick placement and interrupt sampling |
| 45 | MI to COP0 Cause, including preservation of Status and Count | Relative order of asynchronous device events |
| 46 | Selected power-on and controller effects, plus the existing register-zero step invariant | Initial simulation relation and its preservation over all admitted traces |

### Composition examples

* For each width of 1, 2, 4 or 8 bytes, the full byte range must fit
  both the installed RDRAM vector and the region ending at 0x03F00000
  exclusive. Writing and then reading the same physical address returns
  the original value and preserves memory length. The write contracts
  specify the resulting list by updating only the addressed positions.
  These helpers do not establish CPU alignment or fault semantics.
* Synchronizing MI tests the low six bits of the masked interrupt vector.
  A nonzero result sets Cause bit 10. Zero clears it. Every other Cause
  bit retains its previous value.
* Writing a pad sets the selected channel for indices 0–3 and leaves all
  pads unchanged for higher indices. The operation preserves CPU, bus and
  elapsed cycles. It does not establish when a Joybus poll samples the pad.

## Release checks

The [release report](validation/window46.json) records 12 of 12 crate
proofs, zero hygiene violations and 25 of 25 rejected mutations. Both
antt-core kernels accepted 8,660 modules each on the fresh rebuild.
The crate tree SHA-256 is
`0be483bedfa0c634b18f3b23036c1e404dbf4987947c4d12397adb6475f43da5`.
Allowed axioms are Prim.Axiom.ac and Prim.Axiom.lem. Native extensions
are char, nat and string. No hardware axiom was introduced.

The emulator revision is `447bce3`. It separates signed ADD and SUB into
helpers to keep the ALU dispatcher within the 60-line budget. The audit
revision `a6dd18e` has the same crate tree. It recognizes an explicit
AnTT failure for a vector no-op only with the expected proof expression
and an instruction witness of 55 or 63. The earlier classifier rejected
this diagnostic as unrecognized. The corrected audit starts from a
fresh snapshot.

Four additional deliberate errors corrupt the decoded instruction,
a 32-bit read after a write, the accumulator during a vector no-op,
and the selected controller value. These challenge specific claims.
Other defects could still escape these checks.

### Regression evidence

* The two release runners have SHA-256
  `b1c37aa0546a64dca1a5fdf5ded612decab9978b98b45752cd938b384c6743e3`
  for nemu and
  `54005ff60797e2ae7aeebb1e1edb6e365291fc9772256887a69a41f702442aec`
  for rom.
* The [external inventory](validation/external.csv) pins the image hashes
  and step budgets. All 249 per-image records in each mode agree with
  the Window 34 run except for elapsed time. Pipeline passed 240,
  default passed 235. Nine and fourteen images respectively still fail.
* All seven system test groups retained identical results across 16
  cases, including the 6,395 passing quick tests and existing failures.
  The [software differential suite](../tools/diff_fuzz/README.md) matched
  all 36,833,856 vectors across 64 masks. Smoke checks passed.
* Rebuilding the 25 probe images and comparing all 100 emulator digests
  against [Window 28](validation/window28.csv) and
  [Window 29](validation/window29.csv) found zero changes. The diagnostic
  warm runner is separate from the cold runner. No new console runs were
  used. [Existing hardware discrepancies](window34.md) still block
  dependent equivalence claims.

### Next proof target

The largest unannotated group is the top-level console crate. Pick one
interrupt path through the CPU step, specify its observable events in
order, then connect the MI and timer helper contracts to those events.
The current Count and Compare facts are conditional on when ticks occur.
Use independently observed Count and Cause traces to resolve timing
before claiming the hardware takes the same path.
