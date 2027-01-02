# RattleN64

A deterministic, headless Nintendo 64 model written in total Rattle with ANTT proofs. The verified console core supplies downstream emulators.

**Release open.** Thirteen of [27 stories](_bmad-output/initiative-rattlen64-full-completion/initiative-rattlen64-full-completion.md) are built (48.1%) and one is blocked (3.2). Story counts measure delivery. Production requires every gate to pass on one frozen candidate.

## Production goals

| Goal | Measured result | Required for release |
|---|---|---|
| [Rendering](docs/validation/hidden-rdp-replay.md) | 445/445 sampled RDP cases (100%, 235 suite names), 72/72 expansion (100%), 112/112 seeded (100%). VI suites open | Every pinned RDP and VI suite, including hidden state and VI pixel semantics |
| [Commercial execution](_bmad-output/initiative-rattlen64-full-completion/devomile-122238-result.md) | Fresh paired 1B run: active 313/317 (98.7%), clean 284/317 (89.6%), changing 283/317 (89.3%), inputs 57/62 (91.9%) | 317/317 for each measure on a fresh run |
| [Timing](docs/validation/wave8-vi-cadence.md) | Cadence/contention rejected: 114/114 no-VI controls, CP1 0/40, CPU 0/42 (0%); bank-conflict phase 0/36 (3.2 blocked) | All exact and bounded targets, including active scanout and independent holdouts |
| [Proof strength](docs/validation/wave9-mutation-hardening.md) | Spent 20261236 panel 80/102 reviewed (78.4%); 22/22 surviving edits + 12/12 helper faults now killed. Fresh holdout unrun | ≥85% on one new frozen panel, per-crate floors and M2–M5 |
| [Certification](_bmad-output/initiative-rattlen64-full-completion/devomile-122238-result.md) | 5,088/5,088 records per mode (100%), 656/656 tie-breakers, 44/44 D-cache controls, 5/5 proof trees dual-kernel verified | All five proof trees, software suites, negative controls and adjudicated diagnostics |
| [Consumers](_bmad-output/initiative-rattlen64-full-completion/release-ledger.md#d1--consumers) | gameReplays 101/101 validated (72/101 local carts); isolated trueN64 build passed 9/9 tests, `restore_from` bug reproduced 8/8 | All five playback receipts plus identical cold and restored continuations |

### Contract coverage

[Main audit](docs/validation/console-audit.json) &nbsp; 901/901 functions (100%), 2,853 postconditions, 9,261 dual-kernel modules, 25/25 standard mutations rejected (100%). [Timing variants](docs/validation/wave4-timing-replay.json) &nbsp; 935/935 functions each (100%), 2,923–2,924 postconditions, 9,313–9,314 dual-kernel modules each, 13/13 directed mutations rejected per tree (100%).

### How close are we to a 1:1 proof?

M1 verifies the core against its own contracts (`#![total]`, zero `unsafe`, zero `#[partial]`, zero user axioms). The [top-level theorem](docs/spec/toplevel.md) still needs an independent specification (M2), silicon validation (M3), transition proofs (M4) and timed trace soundness for every reachable state (M5).

### Adjudicated Release Matrix & Mode Scope

Default owns functional behavior with synchronous PI. Pipeline owns timing. Preserve raw fixtures, the VNULL accumulator override (96/96 in both modes), gap 17 old (288/288) and variable IP2 gaps 18–22. [Full scoring rules](VALIDATION.md#adjudicated-release-matrix--mode-scope)

## How we test the console

From the repository root with Python 3.10+ and Git, run the offline checks. Core builds also need x86-64 Linux and the Rattle/ANTT toolchain.

```sh
make completion-tests                 # test the evidence checker
make completion-check                 # exits nonzero while evidence is incomplete
make check proof-preflight smoke      # software build and subsystem checks
```

[Completion plan and tests](docs/completion.md) · [Release ledger](_bmad-output/initiative-rattlen64-full-completion/release-ledger.md) · [Build and runner commands](VALIDATION.md#quick-start) · [Validation history](VALIDATION.md) · [Architecture](docs/architecture.md)

## Credits

- Rattle and ANTT for the total-Rust compiler and proof checker
- `ratnes` and `glassbox` for the `#![total]` console crate and snapshot tape patterns
- N64brew wiki and the NEC VR4300 User's Manual for hardware documentation
- `thelemmy/nemu64-test`, `PeterLemon/N64`, `Dillonb/n64-tests`, `rasky/n64-systembench`, and `parallel-rsp` for the test suites and oracles

## License

MIT — see [LICENSE](LICENSE).
