# `rattlen64` Clean-Room Proof Soundness & Mutation-Kill Gate

Independent, zero-cache proof-soundness and mutation-kill verification suite for the verified `rattlen64` crates (`bits`, `bus`, `cop0_tlb`, `cache`, `rdp`, `pif`, `vi_ai`, `history`, `vr4300`, `rcp_dma`, `rsp`, `n64`), modeled on `glassbox/proven/tools/break.py` and `ratnes` verification discipline.

## Safety & Isolation Guarantees

- **Strictly read-only on source `crates/`:** `audit_proofs.py` never modifies files in `crates/`.
- **Isolated `/tmp` staging:** Every run copies crates into `/tmp/rattlen64_audit_<pid>/` (and each mutant into `/tmp/rattlen64_mutants_<pid>/<mutant_id>/`) with a fresh `ANTT_CACHE_DIR` and `--no-cache`.
- **Guaranteed cleanup:** All `/tmp/rattlen64_audit_*`, `/tmp/rattlen64_mutants*`, and temporary ANTT cache folders are deleted in `finally` blocks.

## Usage

```bash
python3 tools/verify_cleanroom/audit_proofs.py \
  --crates-root crates \
  --output audit_report.json
```

Options:
- `--skip-mutations`: run static hygiene, kit check, clean-room proves, and `antt-core` only.
- `--rattle-dir`: path to the Rattle installation (defaults to `$MARACA_RATTLE_DIR` or `/opt/rattle`).

## What Is Verified

1. **Static Rattle Hygiene Audit:**
   - `#![dialect(Rust)]`, `#![targets("x86_64-linux")]`, and `#![total]` in every `src/lib.rt`.
   - Zero `#[partial]`, `axiom`, `sorry`/`admit` (across `.rt` and `.antt`), `unsafe`, `foreign`, and host `f32`/`f64` types or float literals.
   - Function sizing (`<= 60` lines) and match-arm bounds (`<= 40` arms), plus per-crate `requires` / `ensures` / `ghost` counts.
2. **Proof-Kit Integrity Check:** `cargo-rattle prove --check-kit` against `<rattle-dir>/prove/KIT.json`.
3. **Clean-Room `cargo-rattle prove --no-cache`:** Fresh `ANTT_CACHE_DIR` per crate in topological order.
4. **Independent Second-Kernel Verification (`antt-core --kernel both`):** Re-checks `<rattle-dir>/prove/prebuilt/checked_logic` and `<rattle-dir>/prove/prebuilt/checked_linux_logic` with both `new` and formally proved `proved` kernels.
5. **12 Surgical Mutation-Kill Tests:** Injects one well-typed semantic/safety bug per crate and verifies `cargo-rattle prove --no-cache` rejects every single one with a proof-goal diagnostic for the mutated crate. A compile error or tool failure does not count as a rejection.
