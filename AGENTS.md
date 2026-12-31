<!-- Verified 2026-12-31 against ff4a16e. -->

# RattleN64

Formally verified, deterministic Nintendo 64 hardware model written in
total Rattle with ANTT proofs. The verified console core is the source
of truth for downstream emulator implementations.

## Policy

- Preserve functional correctness, determinism and proof soundness.
- Never weaken an acceptance criterion to make a test pass.
- Never fabricate evidence, measurements or certification results.
- Never introduce game-specific fixes into the hardware model.
- Keep commercial ROMs, BIOSes, saves and proprietary assets outside Git.
- Keep credentials, private infrastructure addresses and machine-specific
  paths out of tracked reports.
- Require explicit authorization before accessing physical N64 hardware,
  flashing cartridges, power cycling or executing hardware probes.
- When authorized to cold-boot or recover a hung physical N64 (where soft
  reset does not respond or a full RDRAM clear is needed), use the garage
  power strip MCP control and wait 3–5 seconds between OFF and ON so
  capacitors/RDRAM discharge and SummerCart64 re-initializes cleanly.
- Use software-only experiments during unattended runs.
- Preserve existing user changes and unrelated working-tree changes.
- Require authorization before publishing, deploying or pushing changes.

## Where things are

- Changing hardware boundaries: read `docs/architecture.md`.
- Making formal correctness claims: read `docs/spec/toplevel.md`.
- Changing language or proof conventions: read `docs/rattle-toolchain-guide.md`.
- Changing workspace membership: inspect `maraca.toml` and `Makefile`.
- Changing console integration: start at `crates/n64/src/lib.rt`.
- Changing boot configuration: inspect `crates/n64/src/power_on.rt`.
- Changing RSP synchronization: inspect `crates/n64/src/mem.rt`
  and `crates/n64/src/rsp_ops.rt`.
- Changing RDP commands: inspect `crates/rdp/src/cmd.rt`.
- Changing framebuffer behavior: inspect `crates/n64/src/rdp_ops.rt`.
- Changing renderer validation: inspect `tools/renderer_diff/`.
- Changing contract strength: inspect `tools/proof_mutation/`.
- Changing certification: inspect `tools/verify_cleanroom/`.
- Changing timing experiments: inspect `tools/timing_candidate/`.
- Changing historical witnesses: inspect `tools/lw_sw_witness/`.
- Changing loader behavior: read `docs/console-loader-design.md`.
- Changing CI: inspect `.github/workflows/regression.yml`.
- Resuming ongoing work: read `AGENT_HANDOFF.md` when available.
- Keep BMad planning artifacts under `_bmad-output/`.

## Running and verifying

- Run commands from the repository root unless a package requires otherwise.
- Use `cargo-rattle` for Rattle packages.
- Use `make doctor` to inspect the installed toolchain.
- Run `make check` for console workspace type checking.
- Run `make proof-preflight` after changing loop invariants.
- Run `make prove` for console contract verification.
- Run `make recheck` for fresh-cache proof verification.
- Run `make smoke` for subsystem smoke coverage.
- Run `make runner-tests` for host-side regression coverage.
- Run `make source-check` against the intended Git index.
- Run `make evidence-check` to verify recorded evidence consistency.
- Run `make regression` for default and pipeline platform regression.
- Run `make audit` for clean-room proofs and standard mutations.
- Independently replay both kernels with
  `python3 -B tools/verify_cleanroom/replay_core.py --out <new-directory>`.
  The output directory must not already exist.
- Run renderer-specific tests separately when renderer behavior changes.
- Record the exact source digest, binary digest, commands and input identities
  for certification and differential comparisons.
- Report failed, blocked, skipped and unrun checks separately.
- Never describe CI success alone as full release certification.

## Conventions that differ from defaults

- Keep all verified console crates `#![total]`.
- Keep functions within 60 lines and matches within 40 arms.
- Maintain explicit, meaningful functional postconditions.
- Keep proof helpers and loop invariants alongside their owning crates.
- Use explicit wrapping arithmetic and bounds-checked memory access.
- Represent COP1 operations using integer bit patterns and soft-float.
- Exclude host floating-point arithmetic, unsafe code, partial functions
  and unproved assumptions from the verified console core.
- Keep host I/O, file handling and diagnostic instrumentation in tools.
- Preserve pure, deterministic console state transitions.
- Preserve CPU cache visibility and DMA physical-memory semantics.
- Keep default functional behavior and pipeline timing separately scored.
- Treat emulator agreement as differential evidence.
- Require silicon adjudication for disputed hardware behavior.
- Preserve upstream fixtures when physical evidence establishes an override.
- Grade contract hardening on fresh unseen mutation seeds.
- Freeze candidate sources and scoring rules before generating holdouts.
- Report equivalent, invalid and timed-out mutants independently.

## Known pitfalls

- `make source-check` examines indexed files. Verify unstaged candidates
  using an isolated index when necessary.
- `make evidence-check` validates recorded receipts. Regenerate legitimate
  evidence when source digests change.
- Preserve reversible historical witness transitions when changing crates.
- Use `PowerOn::ipl3_8mb_for_rom(&rom)` for ROM-specific IPL3 boot tests.
- Record EEPROM configuration, TV type, input stream and execution horizon.
- Measure controller polls before claiming successful input playback.
- Report active SP+VI, changing framebuffers and clean execution separately.
- Trace complete IMEM views before concluding that a handoff is empty.
- Dispatch RDP primitives by opcode and cycle type together.
- Verify seeded RDRAM and TMEM identity before diagnosing rendering failures.
- Keep texture storage independent of the DPC_TMEM counter.
- Compare full-memory results and preserve untouched bytes.
- Preserve silicon-confirmed VNULL accumulator retention.
- Keep variable warm-reset interrupt visibility explicitly unpinned.
- Validate active scanout separately from no-VI timing controls.
- Avoid fitting hardware timing constants to individual failing fixtures.
- Use isolated scratch directories with sufficient storage for large runs.
- Refresh downstream generated cores through their synchronization tools.
