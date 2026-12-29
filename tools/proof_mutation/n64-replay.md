# Replaying the original ten n64 mutations

Nine mutations survived the [instruction fetch rerun](README.md#rerun-with-the-instruction-fetch-contracts).
Each changes a concrete execution in the model. The tenth mutation,
E4, is a previously rejected control. The [witness driver](n64_witness.rt)
uses public machine operations without calling private helpers. It runs
ten observations on the original and again on each independent mutation.
All 110 observations completed. Each mutation changed exactly its own
observation. The other 90 mutated observations matched their originals.

## Reproduction

From the repository root with the Rattle preview kit on PATH, run

```sh
python3 tools/proof_mutation/test_n64_replay.py
python3 tools/proof_mutation/n64_replay.py --workers 4 --prove > replay.json
```

Omit `--prove` for only the behavior comparisons. Use
`cargo-rattle` preview.3 at `5e4eded2ac5599c3f13a62d70219694c4853e85e`.
The script maps the original [sample](fetch-rerun-mutants.json) by file,
function and both lines of the edit. A missing or ambiguous match stops
the run. Drawing again with the old seed could select different edits.
The digest is the existing `mutate.py` digest over the crates tree.
Each proof uses an isolated tree, fresh AnTT cache and
`cargo-rattle prove --no-cache`. A timeout, tool failure, incomplete
sample or failed unmodified proof fails the run. Each behavioral check
uses a separate dev build, with no proof assumption. A proof rejection
alone does not establish a wrong result. The witnesses establish
observable differences in the synthetic domain.

## Concrete inputs and observations

The hardware-related names below follow the [VR4300 model](../../crates/n64/src/lib.rt)
and [SP interface](https://n64brew.dev/wiki/Reality_Signal_Processor/Interface).
Timings are UNPINNED model cycles. All values in the last two columns
are decimal.

| ID | Selected input and observed field | Original | Mutated |
|---|---|---:|---:|
| E1 | Timed ADDIU with matching PC but invalid decoded NOP, GPR 8 | 7 | 0 |
| E2 | SW to SP_RD_LEN with RSP running, first live DMEM byte | 42 | 0 |
| E3 | Joybus armed at power-on | 0 | 1 |
| E4 | Return of one neutral pad sample on channel 0 | 1 | 0 |
| E5 | Untimed NOP, Random starting at 31 with Wired zero | 30 | 31 |
| N1 | Timed cached LW with valid matching tag, cycles | 1 | 41 |
| N2 | Uncached LHU from RDRAM with running RSP, GPR 8 | 4660 | 0 |
| N3 | Timed CVT.W.D on positive one, cycles | 5 | 2 |
| N4 | One-byte IPL3 copy limit and two available bytes, second RDRAM byte at destination | 0 | 99 |
| N5 | Timed MTC0 to Compare, cycles | 2 | 1 |

Scope is `I_synthetic`, NTSC 4 MiB, k = one power-on for E3 and N4,
one trace sample for E4 and one step after explicit setup otherwise.
E4 uses one neutral input and no other case submits controller input.
The synthetic ROM argument is empty (SHA-256
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`)
except N4, which supplies 4,097 zero bytes followed by byte 99 (SHA-256
`2d9a034124570ff01da1960a9275d1e48f01662b1da4f854decd0be836667a2c`).
These states assume the recorded memory, register and pipeline fields,
including a stale decoded entry. No reachability from boot or hardware
accuracy is inferred. No new axioms or silicon observations are used.

## Original replay

The [record at 496aab1](n64-496aab1.json) shows both clean builds passed.
E4 was rejected at the channel bounds goal in `check_pad_trace`.
The other nine mutations survived, with zero invalid or unresolved
verdicts. That leaves nine observed behaviors outside this test of proof
sensitivity. All ten edits are distinguishable from the original.
