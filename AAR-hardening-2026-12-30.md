# After Action Report — P0/P1 Hardening & Smoke-Gate Run (2026-12-30)

## Outcome
Implemented and verified **P0 #1** (`dam_beam.py` off `/tmp` + `shlex.quote`), **P0 #2** (`framezero-turbo preflight` passing on `GoldenEye 007` in `23.32 ms` and `Perfect Dark` in `23.49 ms`, deployed to `DGX-1` + `DGX-2`), and **P1 #4** (`trueN64/scripts/verify_replays.py` passing `cargo test`, `cargo build --release`, and `5/5` `.m64` replays in `13s`, committed `d271f9f`). The run succeeded in ~4 minutes, but surfaced two subtle verification blind spots: **generator drift** (`gen_crates.py` missing `serde` derives) and a **too-short 50M-cycle replay horizon** (`4/5` games logged `0` controller polls).

## Root Causes & Friction
- **Generator drift (`gen_crates.py` vs hand-edited `crates/`):** Earlier checkpoint work added `serde` derives directly to generated `crates/`, so regenerating `crates/` broke `ckpt.rs` until `gen_crates.py` was updated to emit `serde` + `serde-big-array` derives automatically.
- **Shallow smoke horizon in `verify_replays.py` (`50M` cycles):** Only `Super Mario 64` reached controller input (`8` polls); `007 GoldenEye`, `Majora's Mask`, `F-Zero X`, and `Yoshi's Story` all logged `32` VI frames and **`0` polls**. The gate currently proves cold-boot + VI scanout, not `.m64` input playback.
- **Ad-hoc `/tmp/fz-turbo/` deployment on DGX:** Binary deployment to `DGX-1` and `DGX-2` is still manual `scp` into `/tmp`, which is ephemeral and unversioned across hosts.

## Recommended Improvements

### P0 — Fix Before Scaling
1. **Require `polls > 0` in `trueN64/scripts/verify_replays.py`:**
   - **What:** Increase default `--cycles` (or per-game horizon, e.g. `150M–250M` cycles) and assert `polls >= 1` + `vi_frames > 0` for every game in the 5-game smoke gate.
   - **Why:** Eliminates the false-green blind spot where `0` polls still marks a replay test `PASS`.
   - **Impact:** Guarantees `trueN64` actually consumes `.m64` controller frames on every core sync.

### P1 — High Leverage
2. **Add `frameZero-turbo/scripts/deploy_fleet.sh` with persistent paths + SHA-256 check:**
   - **What:** Single script that runs `cargo build --release`, runs `framezero-turbo preflight`, deploys to a persistent non-`/tmp` directory on `DGX-1` and `DGX-2`, and verifies matching SHA-256 hashes.
   - **Why:** Eliminates manual `scp` drift and `/tmp` wipe surprises across fleet nodes.
   - **Impact:** One-command, auditable fleet updates.

### P2 — Worthwhile Follow-Up
3. **Add a generator-roundtrip check (`gen_crates.py` / `sync_core.py` → `cargo check`):**
   - **What:** Assert that re-running `gen_crates.py` (`frameZero-turbo`) or `sync_core.py` (`trueN64`) leaves a compiling workspace with zero hand-patch loss.
   - **Why:** Prevents generated-crate drift like the `serde` break from ever recurring.
   - **Impact:** Keeps one-way sync from `rattlen64` 100% idempotent.

## Recommended Next Step
Fix **P0 #1** (`verify_replays.py` `polls >= 1` assertion) and **P1 #2** (`deploy_fleet.sh`) so both the emulator smoke gate and fleet deployment are genuinely airtight.
