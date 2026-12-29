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

## Contract replay

On the [combined candidate](n64-6aac9ea5.json) the proof rejected **3 of 10**
mutations, up from 1 of 10. Both unmodified roots passed. Every
behavioral observation, including every mutated value, matched the
original replay. There were no invalid, timed out or unresolved verdicts.

* E3 now violates the `power_on` requirement that Joybus starts disarmed.
* E5 now violates the [untimed Random contracts](../../crates/n64/specs/Lib.antt).
  For Wired ≤ 31, the timer compares the low five bits of Random to
  Wired. It resets Random to 31 at or below Wired and otherwise
  decrements that five-bit value. The witness exercises the decrement.
* E4 still fails the channel bounds obligation. The concrete channel-zero
  trace separately demonstrates a wrong return value.

Seven mutations still pass. E1 changes timed instruction selection,
E2 changes live RSP DMA visibility, N2 changes an uncached halfword load
and N4 changes the boot copy limit. N1, N3 and N5 affect the UNPINNED
cycle observations above. No surviving edit was excluded as equivalent.

The cleanroom `replay_core.tree_digest` for this candidate is
`6aac9ea5961eb3ff7d203c6f3a80fc41f5a69efe4d9410cba7131b817a8c8295`.
It hashes file contents separately before combining them. The linked
JSON uses `mutate.digest`, which incorporates the full file contents
directly. This comparison measures proof sensitivity to a fixed sample.
The checks here do not independently replay the proof kernels.

## Four decoded-entry controls

The later [release replay](release.md) expands E1 while keeping its
original invalid, matching-PC NOP and reported scalar observation.
Each row below starts with an independent I_synthetic state, k = 1,
in the same timed model scope as E1 above. The memory instruction
writes 7. Except for the original NOP, the saved ADDIU writes 13.
No hardware comparison or cycle assumption enters this test.

| Valid | Saved PC matches | Original r8 | With E1 |
|---|---|---:|---:|
| No | No | 7 | 7 |
| No | Yes | 7 | 0 |
| Yes | No | 7 | 13 |
| Yes | Yes | 13 | 13 |

The [proof](../../crates/n64/proofs/Lib.antt) checks the mapped,
non-interrupt return path before binding any untimed LW hypotheses.
Either invalidity or a mismatched PC disables decoded selection. With
an uncached in-range address, a skipped entry reads the word at the
translated address. A matching valid entry with pipeline timing active
selects the decoded word at the point of use. This is a fetch decision
check. It does not establish all timed ADDIU postconditions.
