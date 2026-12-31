# `rattlen64` Clean-Room Proof Soundness & Mutation-Kill Gate

Independent, zero-cache proof-soundness and mutation-kill verification suite for the verified `rattlen64` crates (`bits`, `bus`, `cop0_tlb`, `cache`, `rdp`, `pif`, `vi_ai`, `history`, `vr4300`, `rcp_dma`, `rsp`, `n64`), modeled on `glassbox/proven/tools/break.py` and `ratnes` verification discipline.

## Safety & Isolation Guarantees

- **Strictly read-only on source `crates/`:** `audit_proofs.py` never modifies files in `crates/`.
- **Isolated `/tmp` staging:** Every run copies crates into `/tmp/rattlen64_audit_<random>/` (and each mutant into `mutants/<mutant_id>/`) with a fresh `ANTT_CACHE_DIR` and `--no-cache`.
- **Guaranteed cleanup:** Each invocation cleans up its own temporary workspace and caches.

## Usage

`make prove` first runs `make proof-preflight`. Run the preflight by
itself before sending N64 invariant changes to the proof builder.
The source check catches stale generated imports and
omitted invariant fields for simple, uniquely named range loops in
`crates/n64/proofs/Invariants.antt`. It uses Python without loading the
proof kit or proving dependencies. Compiler-generated termination
measures, more complex loops, and proof obligations are checked by
`cargo-rattle prove`.

```bash
python3 tools/verify_cleanroom/audit_proofs.py \
  --crates-root crates \
  --output audit_report.json
```

Options:
- `--skip-mutations`: run static hygiene, kit check, clean-room proves, and `antt-core` only. The exit code reflects `requested_checks_passed`. A partial run always sets `overall_passed` to false.
- `--rattle-dir`: path to the Rattle installation (defaults to `$MARACA_RATTLE_DIR` or `/opt/rattle`).

## What Is Verified

1. **Static Rattle Hygiene Audit:**
   - `#![dialect(Rust)]`, `#![targets("x86_64-linux")]`, and `#![total]` in every `src/lib.rt`.
   - Zero `#[partial]`, `axiom`, `sorry`/`admit` (across `.rt` and `.antt`), `unsafe`, `foreign`, and host `f32`/`f64` types or float literals.
   - Function sizing (`<= 60` lines) and match-arm bounds (`<= 40` arms), plus per-crate `requires` / `ensures` / `ghost` counts.
2. **Proof-Kit Integrity Check:** `cargo-rattle prove --check-kit` against `<rattle-dir>/prove/KIT.json`.
3. **Clean-Room `cargo-rattle prove --no-cache`:** Fresh `ANTT_CACHE_DIR` per crate in topological order.
4. **Independent Second-Kernel Verification (`antt-core --kernel both`):** Re-checks `<rattle-dir>/prove/prebuilt/checked_logic` and `<rattle-dir>/prove/prebuilt/checked_linux_logic` with both `new` and formally proved `proved` kernels.
5. **25 Surgical Mutation-Kill Tests:** Injects one well-typed semantic/safety bug per crate plus seven additional COP0 errors covering Compare acknowledgement, timer transitions and delay-slot EPC, plus an RDP scissor error and an in-range cache selector error, plus decoder, memory, vector and controller corruptions. The audit verifies `cargo-rattle prove --no-cache` rejects every single one with a proof-goal diagnostic for the mutated crate. A compile error or tool failure does not count as a rejection.

## Replay the console proof modules

Run this additional check with the Rattle preview kit, `cargo-rattle` and
`antt-core` on PATH. Use a new output directory for each invocation.

```sh
python3 tools/verify_cleanroom/replay_core.py -j 16 --out /tmp/console-replay
```

The script copies the crate sources without existing targets, assigns
fresh AnTT caches and proves the two roots, `history` and `n64`. The
`--recheck` build of `n64` also rebuilds the library proof caches.
Both kernels then check the two logic directories and the contracts,
theorems and typing inputs for the seven libraries and twelve console
crates. The inventory must match across kernels. Missing crate source
theorems, statement-only inputs, kernel limits and incomplete runs fail
the check. The preview kit's heap proof can exceed the default per-task
limit of 50 million steps. This replay allows 500 million.

The evidence directory retains build and kernel logs. A successful run
also writes `input_counts.json` and `replay.json` with a source digest, input counts, kernel names,
allowed native extensions (`char`, `nat`, `string`) and the two logic axioms
(`Prim.Axiom.ac` and `Prim.Axiom.lem`). The count is per kernel, with
duplicate modules counted once. These checks cover the expressed
contracts. Hardware equivalence requires independent evidence.

Every input directory must contain compiled modules. For each directory the sum of checked and duplicate modules must match the number of input files.

## Isolated proof jobs

From the repository root, choose a fresh output directory for each run.
Omit the crate flags to generate only the declaration inventory. A worker
uses a private copy of the snapshot and a fresh cache. Run only trusted
code. The working directories isolate build state and provide no security
sandbox.

```sh
python3 tools/verify_cleanroom/proof_jobs.py /tmp/proof-batch \
  --crate bits --crate bus --crate rsp --workers 2 --threads 2
python3 tools/verify_cleanroom/check_dashboard.py \
  docs/validation/window52.json docs/validation/windows47-52.csv
```

Inspect jobs.json and individual logs for failures. Retry a failing crate
with a new output directory. A successful job is a candidate. The dashboard
checker detects changes in source, clause counts, mutation inventory and
replay policy. It trusts supplied reports and cannot authenticate them.
Use the full audit and both-kernel replay for release.

The full audit runs serially by default. Set RATTLE_AUDIT_WORKERS to the
number of independent build or mutation slots available. Each positive
job copies the clean snapshot and uses a fresh cache. Each mutant also
has a separate workspace and cache. Reports preserve inventory order.
The time totals sum job durations, which can overlap.

## VIPT D-cache hit, fill and writeback controls

The [combined run](../../docs/validation/cache-release-controls.json) on
`505dd83c` passed the unmodified cache job and rejected 44 distinct changes.
This counts 33 original sites, eight physical wrappers and three additional
cross-line faults. The resident suite reuses other sites. The first run
matched only 33 diagnostics because AnTT printed eleven equality goals
with infix `≡` in place of `Path`. The matcher now checks both spellings.
The same original logs matched, then a fresh run confirmed every rejection.
Use an empty output location with the standard suite.

```sh
python3 -B tools/verify_cleanroom/cache_mutations.py /tmp/cache-all --workers 4 --threads 4
```


For each of the four read and four write widths in `crates/cache/src/dcache.rt`,
the first clause covers a hit and the second covers a miss. Both require an
in-bounds index (VA bits 12–4). The virtual and physical ranges must each
fit within a single 16-byte line. The API allows unaligned accesses and
distinct virtual and physical offsets. Whether all such input pairs are
reachable through the TLB is a separate question. Cross-line operations
remain open.

A hit requires a valid line with matching PA tag (bits 31–12). A read
returns the big-endian bytes and preserves all state. A write updates
the selected lanes, sets their mask bits and marks the line dirty.

On a miss, a valid dirty victim writes every in-bounds byte of its line to
RDRAM. A clean or invalid victim leaves RDRAM unchanged. Exactly one fill
uses the resulting backing bytes, with zero beyond the end of RDRAM.
A read returns the selected big-endian value and leaves a clean line.
A write overlays its big-endian lanes on the refill and sets just their
mask bits. The contracts also describe the writeback diagnostics, counter
wraparound and preservation of every other line.

These eight access functions pass MI mode zero. The separate line-residency
and writeback helpers also cover MI Repeat. Below physical address 0x03f00000,
an enabled repeat consumes its enable bit and copies 1 to 128 bytes from
the victim's last doubleword. The address wraps within the starting 2 KiB
block. See `crates/cache/specs/Lib.antt` for the exact byte relations.
These properties describe the console model. Hardware equivalence and
bus timing remain separate.

Run from the repository root with a fresh output directory. The first
command needs rustc for executable witnesses. The second needs cargo-rattle.

```sh
python3 -B -m unittest discover -s tools/verify_cleanroom -p test_cache_mutations.py
python3 -B tools/verify_cleanroom/cache_mutations.py /tmp/cache-controls --workers 2 --threads 4
```

The [access report](../../docs/validation/cache-access-controls.json) covers
a successful unmodified proof job and 33 targeted rejections for its
source digest. Each job uses a fresh cache. The 13 general access mutations
must break both clauses. The mask control replaces OR with AND so it also
changes a freshly cleared mask. Eight faults gated on a change in the
writeback counter must break only the miss clause. The remaining 12 test
fill and writeback helpers. A rejection must identify the intended return
goal, loop invariant or explicit proof and affected term.
The [hit report](../../docs/validation/cache-hit-controls.json) and
[helper report](../../docs/validation/cache-controls.json) refer to
earlier source digests.

A timeout, unrelated failure or invalid mutation fails the test. These
diagnostics depend on the proof kit. If their format changes, inspect
the logs before updating the matcher. Use the full replay for kernel checks.

Each host witness runs the executable Rust subset with overflow checks
against a separate byte-array oracle. Its synthetic domain uses no ROM
(SHA-256 inapplicable), no controller and zero CPU steps. Each hit case calls
one read and one write. At fixed line bases, the 1,462 cases cover every
in-line offset pair for widths 1, 2, 4 and 8, each with a clean line
(mask zero) and a dirty line (mask 0xa55a). Each hit mutation must cause
a concrete mismatch at the expected access and width. The fixtures make
no timing or hardware assumptions and add no proof axioms.

The access-miss fixture checks 13,158 cases. Each case begins with a new
cache and calls one read or one write. It combines 731 in-line offset
pairs across the four widths, three victim states (valid clean, invalid
dirty, valid dirty), two operations and three memory lengths (full,
truncated refill, truncated victim writeback). The fill and writeback
counters start at their maximum. The eight dirty-only faults must agree
on every hit and first differ at a dirty eviction of the intended width.

The helper fixture calls the line-residency helper once per case.
It exercises 2,048 synthetic states with all 256 low MI mode bytes, fixed
upper bits and eight combinations of victim and backing size. These include
a hit, invalid and clean victims, a threshold address, truncated memory
and a dirty line at the end of a repeat block. All 33 controls were resolved
on the access report's tree.

## Identity-indexed D-cache controls

The eight physical-address wrappers pass the same address for indexing and
tag lookup. Their contracts cover hits and misses at an in-range index
when all accessed bytes fit in one line. MI Repeat preparation in the
console caller is separate. Run only these eight controls with

```sh
python3 -B tools/verify_cleanroom/cache_mutations.py /tmp/cache-physical --physical-only --workers 2 --threads 4
```

The [physical report](../../docs/validation/cache-physical-controls.json)
records a fresh baseline and eight rejections, zero unresolved on that
source digest. Each fault flips address bit 4 for virtual indexing only
and must fail both the hit and miss goals of the intended wrapper.
These are compiler proof checks. Release evidence requires core replay.

The host fixture runs one read or write per case in I_synthetic, with
no ROM (SHA-256 inapplicable), no controller, k = 0 CPU steps, no hardware
or timing assumptions and no added axioms. Its 512 cases combine four
widths, 16 offsets at base 0x1ff0, two operations and four combinations
of dirty hits and dirty victims at indices 511 and 0. It checks both
line contents, byte masks, writeback order, memory and cache metadata.
The physical report's 88 spanning cases were bounded tests on that tree. Each injected
fault must also change the expected operation and width in the host test.

## Resident reads spanning D-cache lines

The 16-, 32- and 64-bit reads now have a third clause in both interfaces.
Every lane must select an in-range valid line with the required tag in the
original cache. The byte offset, index and tag are computed separately
for each lane, including address wrap. The result is big-endian and the
entire cache and RDRAM are unchanged. There is no assumption that virtual
and physical offsets agree. The lookup fallback is immaterial because
each lane requires a successful lookup. This claim excludes misses and
does not establish spanning writes, CPU alignment behavior or MI preparation.

```sh
python3 -B tools/verify_cleanroom/cache_mutations.py /tmp/cache-resident --resident-only --workers 2 --threads 4
```

The [resident report](../../docs/validation/cache-resident-controls.json)
covers a fresh baseline and 12 rejections, zero unresolved on its source
digest. Three byte-order faults and three shifted wrapper indices must
break all three clauses. Three dirty-eviction faults must break only the
miss clause. Three faults that zero the return value at physical offset
15 must break only the new clause. Full kernel replay remains separate.

The virtual-index host witness adds 576 one-read cases in I_synthetic.
It combines three widths, 16 common offsets, four virtual and three
physical line bases, including 32- and 64-bit address rollover. Each
offset-15 fault must first diverge there in both host interfaces. There
is no ROM (SHA-256 inapplicable), no controller, k = 0 CPU steps, no
timing or hardware assumptions and no added axioms.

## Dependency coverage

Run the same Maraca 0.1.17 inventory with a local binary. The script
creates a temporary copy, derives explicit sibling dependency paths from
each Rattle.json, and sets the policy key to `level` in the copy.
It verifies the audit scope and counts unique function names within
each dependency. A name with several call sites is counted once.
The recorded digest covers the original console sources before staging.

```sh
python3 tools/verify_cleanroom/coverage_inventory.py "$MARACA" > coverage.json
cmp coverage.json docs/validation/dependency-coverage.json
```

A successful inventory command means both audit outcomes were readable
and consistent. Inspect `policies` for their verdicts. The strict policy
still fails on uncovered public names. The smaller used_functional
policy passes for the reported called names. Neither result certifies
that a postcondition fully specifies a function.

### Current proof tree and host comparison

The dashboard uses the full tree digest for all 12 crates, including
standalone test inputs. Every file must match the replayed tree.
The proof covers the Rattle declarations and their contracts. The
standalone host comparisons provide separate evidence.

The separate `check_recorded.py` checks the earlier 30-case LW/SW release.
It validates the current dashboard and coverage first, then reconstructs
the historical tree digest using the explicit file digests in
`RECORDED_FIXTURES`. The native N64 witnesses use a later source tree.
For those, the checker removes the two [RDP contract revisions](../proof_mutation/rdp_transfer.md)
in scratch, checks both intermediate and original identities and verifies
that the deliberate edit sites have stayed the same. Run `make evidence-check`
from the repository root for these checks and the timing candidate archives.

The optional standalone soft-float differential test still reports a
disagreement at vector 4904 of 35,738 with the synthetic inputs. With FS
enabled and rounding mode 0, multiplying `00800000` by `3f7fffff`
returns zero in the model and `00800000` in the host oracle. The
comparison alone cannot settle hardware behavior.
