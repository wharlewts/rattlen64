# `rattlen64` Clean-Room Proof Soundness & Mutation-Kill Gate

Independent, zero-cache proof-soundness and mutation-kill verification suite for the verified `rattlen64` crates (`bits`, `bus`, `cop0_tlb`, `cache`, `rdp`, `pif`, `vi_ai`, `history`, `vr4300`, `rcp_dma`, `rsp`, `n64`), modeled on `glassbox/proven/tools/break.py` and `ratnes` verification discipline.

## Safety & Isolation Guarantees

- **Strictly read-only on source `crates/`:** `audit_proofs.py` never modifies files in `crates/`.
- **Isolated `/tmp` staging:** Every run copies crates into `/tmp/rattlen64_audit_<random>/` (and each mutant into `mutants/<mutant_id>/`) with a fresh `ANTT_CACHE_DIR` and `--no-cache`.
- **Guaranteed cleanup:** Each invocation cleans up its own temporary workspace and caches.

## Usage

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

## VIPT D-cache hit controls

The four read and four write contracts in `crates/cache/src/dcache.rt` cover
an in-bounds, valid line indexed by VA bits 12–4 with a matching PA tag
(bits 31–12). Both address ranges must stay within their respective 16-byte
lines. This includes unaligned accesses and distinct virtual and physical
offsets. Some input pairs exercise the cache API beyond what translation
normally produces. No claim here depends on those pairs being reachable
through a particular TLB mapping.

A read returns the big-endian bytes at the physical offset and preserves
the cache and backing memory. A write sets the corresponding lanes and
written-mask bits, marks the line dirty and preserves all other bytes,
lines, counters, I-cache and backing memory. These clauses leave misses,
dirty evictions and cross-line operations open.

Run from the repository root with a fresh output directory. The first
command needs rustc for executable witnesses. The second needs cargo-rattle.

```sh
python3 -B -m unittest discover -s tools/verify_cleanroom -p test_cache_mutations.py
python3 -B tools/verify_cleanroom/cache_mutations.py /tmp/cache-controls --workers 2 --threads 4
```

The [control report](../../docs/validation/cache-hit-controls.json) records
the input source digest, successful unmodified proof job and 13 targeted
rejections. Each job uses a fresh cache. A rejection must identify the
intended return goal or its explicit proof location and affected field.
A timeout, unrelated failure or invalid mutation fails the test. These
diagnostics depend on the proof kit. If their format changes, inspect
the logs before updating the matcher. Use the full replay for kernel checks.

The host witness runs the executable Rust subset with overflow checks
against a separate byte-array oracle. Its synthetic domain uses no ROM
(SHA-256 inapplicable), no controller and zero CPU steps. Each case calls
one read and one write. At fixed line bases, the 1,462 cases cover every
in-line offset pair for widths 1, 2, 4 and 8, each with a clean line
(mask zero) and a dirty line (mask 0xa55a). The test requires exact baseline
agreement and a concrete mismatch at the expected access and width for each
mutation. It makes no timing or hardware assumption and adds no proof axiom.
All 13 controls were resolved on the recorded tree.
