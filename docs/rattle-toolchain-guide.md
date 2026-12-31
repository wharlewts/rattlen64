# Rattle, ANTT & `maraca` Toolchain Guide for `rattlen64`

## 1. Toolchain Components

- **Rattle & ANTT:** Formally verified Rust-dialect compiler (`rattle`, `cargo-rattle`) and type-checker/proof kernel (`antt`, `antt-core`).
- **Workspace Driver (`maraca`):** https://github.com/apenugon/maraca (Apache-2.0) — fast incremental builds, `[workspace]` support, parallel verification plans, and proof-pinned lockfiles.

---

## 2. Host Requirements & Build Workflow

- **Required Target:** `x86_64` Linux (AVX2 recommended for fast proof checking and native test-ROM execution).
- **Daily iteration:**
  ```sh
  make check
  make smoke
  ```
- **Full proof verification (fresh cache):**
  ```sh
  make recheck
  ```
  Or run the clean-room audit script across all 12 crates:
  ```sh
  python3 -B tools/verify_cleanroom/audit_proofs.py --crates-root crates --output -
  ```

---

## 3. Language & Proof Conventions in `rattlen64`

1. **Integer-modeled COP1 FPU (zero host `f32`/`f64`):** Rattle's default proof tactics do not rely on floating-point theories. All VR4300i COP1 single- and double-precision registers are represented as `u32`/`u64` bit patterns with verified integer IEEE-754 soft-float arithmetic in `crates/bits` (including VR4300i `FCSR` flush-to-zero and exception semantics).
2. **Explicit wrapping arithmetic:** In `#![dialect(Rust)]`, standard `+ - * << >>` and out-of-bounds indexing trap. All N64 register math and address calculations use `wrapping_add`, `wrapping_sub`, explicit bitmasks, and bounds-checked helpers.
3. **Standard crate layout:**
   - `src/*.rt` — implementation + `requires`/`ensures` contracts (`#![dialect(Rust)]`, `#![targets("x86_64-linux")]`, `#![total]`)
   - `specs/*.antt` — mathematical specifications (`abbrev pub` so tactics can unfold; predicates return `Type 0`)
   - `proofs/Invariants.antt` — loop invariants and termination measures
   - `proofs/Lib.antt` — `pub ruleset default_tactic = (auto, ...)` and proof obligations
4. **Total-subset discipline:** Zero `unsafe`, zero `#[partial]`, zero `axiom`, zero `sorry`/`admit`, zero `static mut`, and zero host I/O inside any library crate under `crates/`.

---

## 4. Open-Source Precedents

- **`mikolalysenko/ratnes`** (MIT): Inspired the pure `#![total]` console crate layout, explicit `PowerOn` state, and zero-axiom discipline.
- **`foggysteam/glassbox`** (Apache-2.0): Inspired the verified snapshot/rewind `Tape` with exponential thinning in `crates/history`.
