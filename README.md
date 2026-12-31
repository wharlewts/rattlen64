# RattleN64

A deterministic, headless Nintendo 64 model written in total Rattle with ANTT proofs. The verified console core supplies downstream emulators.

**Release open.** One of [27 stories](_bmad-output/initiative-rattlen64-full-completion/initiative-rattlen64-full-completion.md) is built and awaiting review (3.7%). Story counts measure delivery. Production requires every gate to pass on one frozen candidate.

## Production goals

| Goal | Measured result | Required for release |
|---|---|---|
| [Rendering](docs/validation/seeded-replay.json) | 112/112 sampled cases (100%). Earlier expansion 47/72 (65.3%) | 72/72 expansion and every pinned RDP and VI suite, including hidden state |
| [Commercial execution](docs/validation/wave5-commercial.md) | Historical active 313/317 (98.7%), clean 286/317 (90.2%) | 317/317 for each measure on a fresh run |
| [Timing](docs/validation/wave8-vi-cadence.md) | Historical CP1 0/40, CPU 0/42 (both 0%), paired conflicts 1/36 (2.8%) | All exact and bounded targets, including active scanout and independent holdouts |
| [Proof strength](docs/validation/wave9-mutation-hardening.md) | Last unseen panel 80/103 (77.7%) | ≥85% on one new frozen panel, per-crate floors and M2–M5 |
| [Certification](_bmad-output/initiative-rattlen64-full-completion/tickets/epic-renderer/tickets/story-reproduce-seeded-replay-on-a-compliant-build-result.md) | 5,088/5,088 records per mode (100%). Experimental VIBUS 0/24 (0%) | All five proof trees, software suites, negative controls and adjudicated diagnostics |
| [Consumers](_bmad-output/initiative-rattlen64-full-completion/release-ledger.md#d1--consumers) | Current pin and restore parity unverified | All five playback receipts plus identical cold and restored continuations |

### Contract coverage

[Main audit](docs/validation/console-audit.json) &nbsp; 848/848 functions (100%), 25/25 standard mutations rejected (100%). [Timing variants](docs/validation/wave4-timing-replay.json) &nbsp; 874/882 functions each (99.1%). Each still needs eight postconditions and a complete directed panel.

### How close are we to a 1:1 proof?

M1 verifies the core against its own contracts. The [top-level theorem](docs/spec/toplevel.md) still needs an independent specification (M2), silicon validation (M3), transition proofs (M4) and timed trace soundness for every reachable state (M5).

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
