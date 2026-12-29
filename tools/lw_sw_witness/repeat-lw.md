# MI Repeat on a dirty LW miss

## Independent expectation

The [nemu64-test report](https://github.com/thelemmy/nemu64-test/pull/33)
describes the final doubleword as the repeated pattern. The pinned
[eviction test](https://github.com/thelemmy/nemu64-test/blob/2084333b19399632d9f33a734b3c053392d60b65/src/tests/mi/repeat.rs#L1462-L1512)
uses an 8 KiB alias and count 31. The separate
[wrap test](https://github.com/thelemmy/nemu64-test/blob/2084333b19399632d9f33a734b3c053392d60b65/src/tests/mi/repeat.rs#L1588-L1637)
uses a CACHE instruction and row offset 2,032. Combining the alias
load, short counts, partial dirty mask and row boundary here is a model
prediction. These references do not establish this combination on our console.

For a valid dirty victim at physical address B in RDRAM and armed count C,
write C+1 bytes starting at B, wrapping within the same 2 KiB row. Byte j
comes from lane 8 + (j mod 8) of the evicted line. Unwritten lanes of
that doubleword still participate. Other addresses remain unchanged.
Clear mode bit 7 and retain every other mode bit. A clean miss or a
cache hit leaves the armed mode intact. A disarmed dirty eviction writes
all 16 bytes in order.

## Reachable setup

Each [witness](repeat_lw.rt) starts from `N64::power_on` using a generated
18,432-byte buffer, `PowerOn::ntsc_4mb(0xA0001000)`, no controller input
and no direct state edits. Domain I_synthetic, k = 10 CPU steps, RSP halted,
pipeline timing off, KSEG1 fetch, kernel mode, CPU interrupt delivery
disabled. The initial 4 MiB RDRAM receives code and data through the
model's copy from offset 0x1000. No hardware assumptions or extra axioms.
Reachability is relative to that synthetic configuration.

Eight guest instructions establish the victim and write the command to
uncached MI_MODE. The ninth executes aligned LW from KSEG0. Address
0x800027f4 conflicts with 0x800047f0 at slot 127. Backing bytes 0x27f4
through 0x27f7 sign-extend to 0xffffffff81abcdfe. The dirty pattern is
`42 01 98 fa 16 27 38 49`. The [host oracle](repeat_lw.rt) describes
two explicit destination spans starting at 0x47f0 and 0x4000. It checks
all RDRAM, both cache arrays, counters, last writeback, all GPRs, PC and
flags and the whole MI mode. A tenth guest LW independently reads back
MI_MODE through MMIO. The [Python checks](test_repeat_lw.py) re-encode
the guest instructions from their fields and compare the two spans with
a cyclic reference.

| Row | Command | Before → after | Expected effect |
|---|---|---|---|
| 0 | 0x100 | 0x80 → 0 | One byte |
| 1 | 0x504 | 0x184 → 0x104 | Five bytes, retain EBus |
| 2 | 0x10f | 0x8f → 0x0f | Sixteen bytes |
| 3 | 0x110 | 0x90 → 0x10 | Sixteen bytes and one wrapped byte |
| 4 | 0x17f | 0xff → 0x7f | Sixteen bytes and 112 wrapped bytes |
| 5 | 0x080 | 0 → 0 | Ordinary dirty writeback |
| 6 | 0x110 | 0x90 → 0x90 | Clean miss, no writeback |
| 7 | 0x110 | 0x90 → 0x90 | Dirty hit at 0x800047f8, no fill or writeback |
| 8 | 0x10f | 0x8f → 0x0f | Same dirty data as row 2, sentinel in backing lane 15 |

## Differential results

The [recorded run](repeat-lw-results.json) at the 4fcd348 crate tree
passed all nine intact rows. Nine implementation edits produced exactly
33 changed and 48 unaffected mutant rows. Every edit had an observable
difference. Zero unresolved model comparisons. The runner treats
compiler errors, timeouts and unexpected rows as failures.

The initial eight-row diagnostic exposed an incorrect expectation for
row 2. Using C as the length omits byte 15, but 0x47ff already holds
0x49. Row 8 starts that byte at 0xe7 and writes the last word in cache
to recover the same dirty line. The omitted byte now leaves exactly one
incorrect RDRAM byte. Both results are required. This is a directed
retest after seeing that diagnostic. The nine hardware comparisons
remain unresolved.

| Row | Synthetic input SHA-256 |
|---|---|
| 0 | `b8df9ff0e96b160b566a87156c3bc5768c9648be90ae51b30a2d18cfca87ef14` |
| 1 | `6dcf0db7588ba64eb7ef4b65e9d88906cd75738d2f181f2bdd233912afcff75e` |
| 2 | `250c343354765617ccc37eb2d01ec44167d5a67e986ec0711f7b3734c7889327` |
| 3 | `562728dbca2390697f69d82a19a48d159a7e7da93eb9a559b1a20b29d5c4c676` |
| 4 | `cce557f5024b0530e8a3e8d19feb2356bb8b48f92f53f0c1812e61714a078974` |
| 5 | `e7739786a78369f1e5f90cf1af056cc119be458cebd9fc94e538a5c6e3114824` |
| 6 | `1be070d6f474b3f549568984bd57fa7f02214886608327f28988406e8e852c82` |
| 7 | `09ded3572b7c5e7691f9813736d94a69aa5e87d5132edf2a7be72bee201ae341` |
| 8 | `c8d224136cff87c45aa3ae0f976046750d019da3e2d0c54da9d1327e3868f920` |

From the repository root, the first command uses only Python. The
second requires cargo-rattle and runs the intact witness and each edit
in isolated source copies.

```sh
python3 -B -m unittest discover -s tools/lw_sw_witness -p test_repeat_lw.py
python3 -B tools/lw_sw_witness/run_repeat_lw.py
```

## One untimed step

The [overlay](repeat-step.patch) adds postconditions, specification terms
and proofs to the 4fcd348 tree. It retains all 30 earlier cases. It
changes no executable code and adds no `requires` or axioms. The same
[trust boundary](../../docs/spec/toplevel.md) applies, including
`Prim.Axiom.ac` and `Prim.Axiom.lem`.

`step_lw_fetch_uncached_data_repeat` concerns k = 1 step from an arbitrary
model state satisfying these premises. Rows 0–4 and 8 exercise the premises
at the ninth instruction. The ten-step setup and readback are executable
checks only. The statement quantifies over input states and has no ROM
or controller input parameter.

* Pipeline timing off, RSP halted, Status bits 4–3 zero and Status modulo
  eight different from one, excluding interrupt delivery.
* Fetch an aligned LW from sign-extended KSEG1, using the pre-step word.
  Use a matching base register and aligned, sign-extended KSEG0 effective
  address with Config.K0 different from 2. Both physical words end below
  0x03f00000.
* MI mode bit 7 set. The indexed D-cache entry exists, is valid and
  dirty and its tag differs from the physical data page.

The `repeat_fill` predicate records the victim address, one writeback and
one fill with counters modulo 2^64. The physical victim base is
`B = (tag mod 2^20) × 4096 + (index mod 256) × 16`. **Only for B below
0x03f00000** it specifies the cyclic write and final MI mode above,
including preservation of RDRAM length, every unaffected byte in the
row and all outside bytes. Only destinations in installed memory are
written. The replacement comes from post-writeback RAM with zero for
absent bytes. It is clean with a zero written mask. Other D-cache lines,
the I-cache and the invalidation count remain unchanged.

The nonzero destination register gets the sign-extended post-writeback
word. Other nonzero registers, TLB, RSP, Status and Config are unchanged.
PC takes the former next PC, next PC advances by four modulo 2^64 and
the delay-slot flag clears. No claim covers full device state, timed
execution, cached instruction fetch, SW or hardware correspondence.
The hit, clean and disarmed rows remain controls outside this clause.

## Proof controls

The [driver](prove_repeat_lw.py) accepts the exact base or overlaid
crate tree. It materializes both in private directories, verifies their
digests and creates a fresh proof cache per run. Run it from the
repository root with a new private log directory.

```sh
python3 -B -m unittest discover -s tools/lw_sw_witness -p 'test*repeat_lw.py'
python3 -B tools/lw_sw_witness/prove_repeat_lw.py --workers 4 --jobs 4 --logs NEW_DIR
```

The critical edit disables MI routing inside `prepare_dcache_access`.
The earlier helper contract constrained this path only when Repeat was
off. The driver requires the old proofs to accept the edit and the new
proofs to reject it. The eight other edits target lower-level cache
contracts. Their rejection would demonstrate sensitivity at that layer
only. The driver requires successful intact proofs and explicit non-limit
proof failures for each rejection. Missing diagnostics, compiler errors,
limits alone and timeouts stop the run. The checks use cargo-rattle and
are separate from an independent clean-room kernel replay.

In the first proof run, assigning the linear write address directly to
`addr` renamed a generated field from `wrapping_add` to
`wrapping_add-addr`. The resulting field lookup error counted as
unresolved. The retest keeps the original address expression and sets
both row masks to 32 one bits. This gives the same linear address while
preserving the proof field. The checker still rejects lookup errors.

The [recorded retest](repeat-lw-proofs.json) passed all three intact
checks. The original n64 proofs accepted the MI bypass. With the overlay
the bypass failed at n64 proof line 1623 in the new
`prepare_dcache_access` obligation. All eight cache edits failed in
cache proofs, including the corrected linear write at line 199.
All nine directed edits therefore had both a demonstrated behavior
difference and a proof rejection. Zero tactic limits and zero unresolved
directed proof diagnostics. The corrected executable rerun reproduced
the entire differential report byte for byte. These results establish
one newly detected routing error. They do not establish nine new
step-level detections or resolve the nine hardware comparisons.

## Independent replay and regression

The [overlay certificate](repeat-certificate.json) covers the patched
console tree with SHA-256
`252d6fb6be72bcb399c0e72b5d85d6d4b941984d17a5dccf7d5ecb152a429b5a`.
The two independent kernels each checked 8,966 modules in a fresh
rebuild. All 12 crates passed with zero hygiene violations and all
25 standard mutations rejected. The eight additional postconditions
bring the overlay to 1,680. The number of functions with postconditions
remains 428 of 791 (54.1%). The [main audit](../../docs/validation/console-audit.json)
continues to cover the unmodified 30-case release.

Two newly built runners reproduced all 336 [release logs](../timing_candidate/rdp-replay.json),
31,408 records including step counts, with zero changes. The
[matched ledger](../timing_candidate/matched-jobs.csv) pins the image
hashes and the [log review](../timing_candidate/log-review.md) defines
the reset, input and step limits. The separate platform regression
passed all 4,432 checks in both default and pipeline modes. These
regressions test model behavior. No physical accuracy score follows.

From a clean checkout, run `python3 -B tools/lw_sw_witness/repeat_certificate.py`
to reconstruct the two source trees in private temporary directories,
validate the recorded reports and compare the overlay inventory.
This does not invoke the kernels. For a new proof, work in a disposable
checkout and place all output in a new private directory outside it.

```sh
git apply tools/lw_sw_witness/repeat-step.patch
mkdir "$OUT/audit-cache" "$OUT/replay-cache"
ANTT_CACHE_DIR="$OUT/audit-cache" python3 -B tools/verify_cleanroom/audit_proofs.py \
  --crates-root crates --output "$OUT/audit.json"
ANTT_CACHE_DIR="$OUT/replay-cache" python3 -B tools/verify_cleanroom/replay_core.py \
  --out "$OUT/verify" -j 12
```

The private matrix directory must contain the matched replay inputs,
runner hashes, pilot and job receipts and replayed logs in the
[existing format](../timing_candidate/rdp_replay.py).
Use `python3 -B tools/lw_sw_witness/repeat_certificate.py --build "$OUT" "$MATRIX"`
to authenticate the logs, check the proof reports and reduce the results.
Only the reduction belongs in the repository.
