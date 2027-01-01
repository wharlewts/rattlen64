# RattleN64 & N64 Suite Handoff · 2026-12-31

Resume from `main @ f908e43` in `rattlen64` (or spawn from the umbrella workspace `rattle/`).
Work offline by default. Physical N64 hardware access, flashing, and power cycling require explicit user authorization.
Always commit inside each repo separately and push after committing when authorized.

---

## 1. Mission & Definition of Completion
- **`rattlen64`**: Formally verified, deterministic Nintendo 64 hardware model in `#![total]` Rattle with ANTT proofs — the verified source of truth for downstream emulators.
- **`trueN64`**: Playable downstream Rust/SDL2 N64 emulator + debugging/tracing suite pinned to `rattlen64` via `core/PIN.json` and `scripts/sync_core.py`.
- **`molt64` + `n64decompile`**: Clean-room (`MIT OR Apache-2.0`) byte-exact N64 decompiler and game decompilation targets (currently Super Mario 64 USA), verified end-to-end via byte-exact ROM SHA-256 and deterministic `trueN64` replay.

---

## 2. Current Verified State (Ground Truth)

| Repo | Branch / HEAD | Clean? | Verified Accomplishments |
|---|---|---|---|
| **`rattlen64`** | `main @ f908e43` (pushed to `origin/main`) | Clean | **901/901 (100%)** functions annotated & proved in `#![total]` Rattle, **0 hygiene violations**, **25/25** standard mutations, **9,261** dual-kernel modules, all 4 timing variants (`overlap`, `overlap-lane`, `wait`, `wait-lane`: 9,313–9,314 modules, 13/13 directed mutations killed each). **445/445** ParaLLEl-RDP cases (72/72 expansion, 235 suite names). **`#![total]` FlashRAM (MX29L1100, 128 KiB)** proved & wired (`--flashram`). **Active-scanout VI bank-conflict** modeled & proved in `--pipeline` mode (`+3,181.5` mean Count vs. `+3,215` physical N64 silicon on `next_vibank`, and `+3,181.5` vs. `+3,231.5` on disjoint holdout `next_vimid` with zero retuning). **`Platform regression` CI 100% GREEN** (`make source-check` 2,400/0, `make evidence-check` 329 tests OK, `make regression-images` 613/613 OK). |
| **`trueN64`** | `main @ f2b8b6d` (local, no remote) | Clean (preserves untracked `crates/truen64-cli/examples/probe.rs`) | Synced to certified `rattlen64 @ f908e43` (63 `.rt` files). Fixed `N64::restore_from` hidden-buffer + `bus.flash` parity with regression tests. Added `SaveType` (`auto\|none\|sram\|eeprom4k\|eeprom16k\|flashram`) ROM-header/cart-ID auto-detection (Command & Conquer auto-enables FlashRAM and renders 151,443 non-black pixels). Added **`truen64-debug`** crate + `truen64-cli trace` (PI DMA, `JAL`/`JALR`/`JR $ra` call-graph, `--capture-fn` CEGIS snapshots, read/write watchpoints) and `truen64-cli gdb` (MIPS Big-Endian GDB RSP TCP stub) with zero overhead on the 25M+ cycles/s fast loop. **18/18** workspace tests PASS, **5/5** 250M-cycle `.m64` replays PASS. |
| **`molt64`** | `bmad/verification-1221 @ f32b11d` (pushed to `origin/bmad/verification-1221`) | Preserves pre-existing uncommitted files (`AGENTS.md`, `ARCHITECTURE.md`, `src/analysis.rs`, `src/main.rs`, `_bmad/`, `scripts/`) | Full `.rodata`/`.data`/`.bss` placement, overlap validation, per-unit linker scripts, and splicing in both `split_rom_asm_first` and `build_c_project`. Added `discover-sections` CLI + IDO flag grid-search (`src/discover.rs`). Added `trace-import <trace.jsonl> [--compare <other.jsonl>]` consuming `truen64-cli trace` JSONL for DMA segment discovery, live call-graph, and CEGIS snapshot diffing. **45/45** tests PASS, `clippy -D warnings` 0 warnings, **0 clean-room violations**. |
| **`n64decompile`** | `main @ 25f3c1e` (local, no remote) | Clean | Scaled SM64 (USA) from **15 → 1,187 byte-exact functions** (**1,131** non-trivial + **56** small; **129,056 B / 1,048,576 B = 12.308%** of main code segment, +20B `.rodata`, +8B `.data`). Verified via `molt64 build-c --verify --json`: `byte_exact_rom: true` (`17ce077343c6133f8c9f2d6d6d9a4ab62c8cd2aa57c40aea1f490b4c8bb21d91`), `replay_passed: true` on `trueN64`, **0 clean-room violations** (797 files). |

---

## 3. Key Architectural Decisions & Discoveries
1. **Keep `rattlen64` and `trueN64` as separate Git repos** (unanimous Lock In + Claude/Grok Blind Study): `rattlen64/crates/` stays pure `#![total]` Rattle with zero host I/O, zero unsafe, zero external crates, and fast proof hygiene; `trueN64` owns the standard-Rust host, SDL2, savestates, and `truen64-debug` observer/GDB/trace suite. Use the symlinked `rattle/` umbrella workspace (`n64/`, `gamecube/`, `ps3/`, `shared/`) for single-window ergonomics without merging Git histories.
2. **Physical N64 `DP_STATUS = 0x20` (`PIPE_BUSY`) on cold boot:** True cold-boot testing (via `foundation` MCP `garagestrip_set_outlet_state("Nintendo64", "off")` → 4s discharge → `sc64deployer upload` while N64 OFF → `on`) proved `DP_STATUS & 0x770 == 0x20` even on a clean cold boot with zero SC64 menu. Masking `0x20` (`0x750`) in `next_vibank_asm.S` unlocked clean 6-run physical silicon measurements (`+3,192..+3,237` Count on `next_vibank`, `+3,219..+3,247` Count on disjoint `next_vimid`).
3. **Avoid BMad meta-governance loops:** Keep goals tight (2–3 concrete engineering milestones per repo with single runnable pass/fail checks).
4. **Conflict-free VRAM sharding for SM64 decomp:** Parallelizing 4 subagents across disjoint VRAM ranges (`0x8024..0x8025`, `0x8026..0x8027`, `0x8028..0x8029`, `0x802A..0x8032`), writing only `.c` files + `/tmp/shard*-entries.json`, then merging into `functions.json` scales at ~300+ byte-exact functions per 10-minute wave with zero merge conflicts.

---

## 4. Known Limitations & Remaining Open Gates
- **`rattlen64` P1 unseen mutation holdout (≥85% gate):** Raw scores on recent unseen seeds were `80.95%` (`20261237`), `81.9%` (`20261238`), and `70.8%` (`20261239`). Spot-fixing individual survivors from one seed is whack-a-mole; clearing ≥85% reliably requires systematic multi-branch postcondition hardening across `crates/n64` and `crates/rsp`.
- **`rattlen64` VI pixel output (R2) & M2–M5 (1:1 MIPS III spec):** Open. Analog S-Video via RetroScaler 2x is too noisy for pixel-exact VI comparison (a digital tap like RetroGEM Basic or lossless S-Video capture is needed for silicon VI comparison).
- **`molt64` branch hygiene:** `bmad/verification-1221` still has old uncommitted files from a prior session; merge clean engineering commits to `main` when ready.

---

## 5. Key Commands
```sh
# rattlen64 CI gates (local)
make source-check && make evidence-check && make regression-images

# trueN64 sync, tests, replays, and debugging
python3 scripts/sync_core.py && cargo test --workspace && python3 scripts/verify_replays.py
target/release/truen64-cli trace <ROM> --cycles 50000000 --dma --calls --out trace.jsonl
target/release/truen64-cli gdb <ROM> --port 1234

# molt64 build, trace import, and SM64 byte-exact verification
cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test
target/release/molt64 trace-import trace.jsonl [--compare other.jsonl]
target/release/molt64 build-c --rom <SM64_ROM> --functions <SM64_DIR>/functions.json --work-dir /tmp/sm64-work --verify --json
target/release/molt64 audit-repo <SM64_DIR>
```

---

## 6. Standalone Continuation Prompt
```text
Resume from AGENT_HANDOFF.md (rattlen64 main @ f908e43, trueN64 main @ f2b8b6d, molt64 bmad/verification-1221 @ f32b11d, n64decompile main @ 25f3c1e with 1,187 byte-exact SM64 functions / 12.31% code).

Highest-value next options:
1. Continue 4-shard VRAM swarm on SM64 in n64decompile (1,187 -> 1,500+ byte-exact functions, >15% code segment) using molt64 build-c --verify --json.
2. Systematically harden multi-branch postconditions in rattlen64 crates/n64 and crates/rsp (preserving <=60 lines/fn, 0 hygiene violations, 12/12 ANTT proofs on DGX-2) and clear >=85% on a fresh unseen P1 mutation holdout seed.
3. Merge molt64's verified engineering commits (layout, pipeline, discover, trace_import) cleanly to main.
```
