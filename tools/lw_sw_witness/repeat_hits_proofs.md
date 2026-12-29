# Directed proof controls for MI Repeat

The [behavioral panel](repeat_hits.md) exercises 144 synthetic rows per
build, with one load or store followed by MI_MODE readback. These tests
ask whether the development prover accepts the same implementations
before and after strengthening the contracts. Baseline success is required
for each tree.

## Controls

All six local errors in the behavioral panel are included. Every extra
D-cache index now has a bounds guard. This avoids incidental bounds
failures over arbitrary cache lengths. The 144-row diagnostic vector
must be identical to the original for each guarded edit. Existing local
contracts can reject some faults on both trees.

Three further edits clear MI_MODE bit 7 at the end of `N64::step`.
Each selects exactly the LW to register 8 at the fixture's address and
one pre-execution cache condition. The faulty cases use the same load
instruction, preserving all other tested behavior.

| Pre-execution condition | Armed rows with mode and readback wrong |
|---|---:|
| Matching valid tag, clean or dirty | 6 |
| Clean valid line with another tag | 3 |
| Invalid line | 9 |

These are deliberately narrow tests. The pre-execution selectors are
for this witness only. Adding control flow can exceed a proof tactic's
limits even when a mutation is irrelevant to the statement. A proof
refusal on its own cannot establish a counterexample.

## Diagnostic policy

The [driver](prove_repeat_hits.py) runs each source in its own target-free
temporary tree and fresh cache. Compiler, syntax and unrecognized errors
are unclassified. A recognized theorem failure requires exit 101 and
an N64 theorem refusal. A resource limit makes the result inconclusive.
A named failing function must match the edit. In a manual proof the
reported line is mapped to the enclosing named clause. For the top-level
LW edit the hit targets are clauses 4, 8 and 12. Clean and invalid paths
use clauses 14, 17 and 18. The latter two combine several cases.
Mixed and outside-target failures stay separate.

The [paired review](review_repeat_hits.py) checks the witness digest
and each complete output digest, including expected mode changes.
It only credits a new refusal if the original proof passed and the
strengthened proof refused the same edit at the target with no other
failure. Development checks do not substitute for independent kernel
verification. No added axiom, guest reachability or hardware claim.

## Paired results

Both the [earlier](repeat_hits-before.json) and [strengthened](repeat_hits-after.json)
unmodified controls proved. Every expected behavioral response matched
across 20 builds. Each build reused the same 144 synthetic inputs.
No new selective refusal was established by this experiment.

| Control | Earlier diagnostics | Strengthened diagnostics |
|---|---|---|
| Each of three step edits | One failed clause and three limits | Five failed clauses and nine limits |
| Consume on hit, skip clean, accept invalid | Preparation clause 2 | Preparation and clauses 2 and 4 |
| Lose dirty, drop mask, skip zero | Named local refusal | Named local refusal |

All three step edits produced identical lists of failed clauses within
each tree despite affecting disjoint sets of rows. All three remain
inconclusive. In the preparation group, clause 2 requires a valid
dirty victim with a different tag. The behavioral rows exercise hits,
clean misses or invalid lines. That prior failure therefore cannot
isolate any of these faults. The stronger tree also reported failures
outside the intended condition for those edits. The remaining three
local refusals already occurred on the earlier tree. The narrower
[KSEG1 experiment](repeat_projection.md) separates the mode guarantee
from these additional control-flow obligations.

Scope is `I_synthetic`, NTSC 4 MiB, kernel mode, halted RSP, no
controller or pending interrupt. A zero-filled 4096-byte ROM has
SHA-256 `ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7`.
Two untimed guest steps per row. Zero unresolved output comparisons
and three inconclusive top-level comparisons.

Run `python3 -B -m unittest test_prove_repeat_hits` here to verify the
source trees and the recorded diagnostics. To replay, first materialize
the same pair of fresh trees as in the KSEG1 experiment.

```sh
for name in before after
do
  python3 -B prove_repeat_hits.py --crates "$PRIVATE/$name/crates" \
    --logs "$PRIVATE/$name/logs" > "$PRIVATE/$name/report.json"
  cmp "$PRIVATE/$name/report.json" "repeat_hits-$name.json"
done
python3 -B review_repeat_hits.py "$PRIVATE/before/report.json" "$PRIVATE/after/report.json" \
  --sources "$PRIVATE/before/crates" "$PRIVATE/after/crates"
```
