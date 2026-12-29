# Blinded transfer panel for RDP contracts

All 21 single-site edits changed an executable observation on all three trees.
The controls, changed fields and changed values agree across the
[release](rdp-transfer-release-witness.json),
[candidate](rdp-transfer-candidate-witness.json) and
[final](rdp-transfer-final-witness.json). This confirms that
the edits have concrete effects under the synthetic inputs. Proof
rejection is a separate question.

## Results

| Source | Prior executable edits rejected | New directed edits rejected |
|---|---:|---:|
| Release at 71740da | 49/68 | 10/21 |
| First 33 added postconditions | 68/68 | **15/21 blinded** |
| Another 13 after inspecting survivors | 68/68 | **21/21 targeted** |

The inventory counts written clauses. One of the initial 33 repeats
the existing partial-command readiness condition on `step_one_cmd`
(lines 293 and 304 of [cmd.rt](../../crates/rdp/src/cmd.rt)).
That leaves 32 distinct additions in the first revision and 45 across
both revisions. The certified source retains the redundant line.

The first revision addresses all 19 surviving [prior edits](pixel_witness.md).
Three further prior entries, new-001, new-002 and new-004, were invalid
in every tree. They remain unresolved. The original holdout score stands.
The six missed transfer edits exposed an exact-capacity error (T05),
unrequested counter resets (T10–13) and a TMEM counter reset at SyncFull
(T18). The second revision rejects those six edits. For T05 the new
bound rules out a partial result when at least 22 aligned words are
available. It does not give an exact readiness theorem per opcode. No edits
in either executable panel survive that revision. These are model
properties only. Neither test establishes physical RDP conformance.

Run `python3 -B tools/proof_mutation/rdp_contracts.py` at the repository
root to reconstruct both earlier trees by deleting only the added
postconditions and verify the [worker results](rdp-panels.json),
source identities, behavioral witnesses and intact controls. The release
historical results come from [the original ledger](new-holdout-after.jsonl).
Pass `--out NEW_DIRECTORY` to retain the reconstructed `release` and
`candidate` crates. The final tree is the current `crates` directory.
The [first](../../docs/validation/rdp-initial-audit.json) and
[final](../../docs/validation/console-audit.json) clean-room reports
record the separate proof checks and their assumptions.

## Selection and scope

The panel author knew the previous edit families and the intended
areas of investigation. The author selected the edits from release
`71740da` and froze the [plan](rdp-transfer-release.json) and primary
expected outputs before seeing candidate contracts or new proof outcomes.
The operator list is deterministic and deliberately directed. It cannot
estimate a random defect detection rate.

The SHA-256 of the ordered operators and primary expectations is
`4fa2630d0de9c8dfd450053a86cf904ec216aaf7eba33282444bf8477890ea6b`.
The release plan file SHA-256 is
`db88ab4b537f21f377d2d494556cc931585c57e0bfb38bdb192a1f42a60c9edd`.
The [tests](test_rdp_transfer.py) compare the 21 edits across 20
statements against 70 distinct prior RDP edits in eight earlier plans.
Fourteen statements are new. The remaining six have different
replacements from the earlier panel. Relocation allows line numbers
to change while keeping identical source and replacement text,
function, annotation status and ID.

The [executable](rdp_transfer.rt) uses isolated `I_synthetic` RDP
states. No ROM, controller, display, external timing assumptions or
new proof axioms apply. Each state receives one lookup, one status
write, one SyncFull or at most one command step. Directly seeded
counter values exercise boundary conditions without assuming boot
reachability. Clock and counter semantics here are those of the release
model. Physical timing remains UNPINNED.

## Frozen questions

| Edits | Fault | Distinguishing observation |
|---|---|---|
| T01–04 | Drop a triangle extension, shorten a flipped rectangle or discard opcode bit 5 | Word counts for 0x09, 0x0E, 0x25 and the 0xE4 alias |
| T05–06 | Reject exact capacity or advance four bytes per word | A one-word NOP executes and a two-word rectangle advances 16 bytes |
| T07–09 | Read the adjacent pair's clear bit while setting XBUS, FREEZE or FLUSH | Both own bits written together preserve the original false value |
| T10–13 | Also reset another counter during a selected counter clear | Pipe, buffer, clock and TMEM sentinels stay 3, 5, 7 and 9 respectively |
| T14–16 | Omit the 24-bit mask, charge per command or saturate the 64-bit count | A rectangle from maximum counters gives clock 1 and command count 0 |
| T17–19 | Narrow SyncFull accounting or clobber TMEM or clock | Crossing 32 bits gives 4,294,967,296 and preserves 11 and 13 |
| T20–21 | Erase the clock on a partial command or drop a pending IRQ while frozen | Incomplete triangle preserves 17 and the frozen call retains the IRQ |

Each tree has 22 executable runs including an unmodified control.
The checker requires 23 distinct observations per run. A NOP length,
an untouched tile counter after a zero status write and SyncFull IRQ
remain constant throughout. T04 affects four observations because it
also shortens the flipped and executing rectangles. Each other edit
changes just its designated field. That gives 24 changed fields over
483 mutant-field comparisons per tree, zero unexpected or missing
executable outcomes. All 21 edits remain in the proof denominator
regardless of the size of their behavioral effect.

## Reproduce

Start in each source checkout with the same panel tooling and its own
new, empty output directory in `OUT`. Never resume one tree using
a different tree's completed IDs.

```sh
P=tools/proof_mutation
python3 -B "$P/rdp_transfer.py" gen --crates crates > "$OUT/plan.json"
python3 -B "$P/rdp_transfer.py" witness --crates crates --workers 4 > "$OUT/witness.json"
python3 -B "$P/mutate.py" run --crates crates --mutants "$OUT/plan.json" \
  --scratch "$OUT" --out "$OUT/results.jsonl" --workers 8 --timeout 900
```

From the proof mutation directory run the offline tests and compare the
release directory with each later directory separately, release first.

```sh
python3 -B -m unittest test_rdp_transfer
python3 -B rdp_transfer_check.py "$RELEASE_DIR" "$CANDIDATE_DIR"
```

The comparison requires both unmodified proof controls and all 21
individual IDs for each tree. A successful local RDP proof requires
a dependent N64 check. Only a theorem rejection counts as a kill.
Timeout, invalid and surviving rows stay unresolved. The executable
observations and mutation checks do not replace independent clean-room
proof replay.
