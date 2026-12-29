# RDP and VI held-out operator sample

This is a paired test of proof coverage within eight selected functions.
Selection uses the executable bodies in
`e811936b6287a164d8e2df2e2317386af504b902`. The comparison uses frozen
contracts in `6efac93460aec1649c1f5e824f0579918e0fa8cb`. The function list,
exclusion rule and use of the entire remaining pool were fixed before
evaluating mutants. The [generator](new_holdout.py) reads no outcomes.

## Selection and denominators

Enumerate [mutate.candidates](mutate.py) over RDP then VI/AI in its
existing file, line and operator order. Keep the named implementations
in the five files in `TARGETS`. In particular, `step_one_cmd` is the
implementation in `rdp/src/cmd.rt` and `new` is the RDP constructor.
No random draw, balancing, baseline success filter or survivor filter
is involved. All selected functions already had contracts.

The ten mutation plans present at the source freeze are explicitly
listed in `PRIOR`. They include architecture before and after, baseline,
rerun, fetch, fetch rerun, LW/SW, held before and after, and the original
hourly-held plan. The combined filename and contents digest pins that
inventory. New hourly plans, this panel's own output and JSONL results
cannot enter selection. The fixed audit controls in
[the independent proof audit](../verify_cleanroom/audit_proofs.py)
target other functions.

The 959 prior records give 361 distinct keys. Eleven keys occur in these
functions. Each key consists of source path relative to crates, function
and exact original line text. Exclude **every operator on a prior line**,
even when a different operator, ID, line number or contract annotation was
used previously. This eliminates 12 of 83 candidate edits. The generator
rejects duplicate edits, identified by key and replacement text.
[Relocation](replay_sample.py) requires both an identical body and a
unique statement offset with the same edit, preserving the original IDs
and annotation stratum.

| Function | Candidates | Excluded edits | Retained edits | Retained sites |
|---|---:|---:|---:|---:|
| RDP exec_command | 9 | 2 | 7 | 7 |
| RDP write_dpc_status | 32 | 2 | 30 | 15 |
| RDP step_one_cmd | 13 | 1 | 12 | 12 |
| Rdp::new | 7 | 1 | 6 | 5 |
| VI step_vi | 10 | 2 | 8 | 8 |
| VI vi_next_field | 6 | 1 | 5 | 5 |
| VI vi_cycles_per_halfline | 1 | 0 | 1 | 1 |
| VI coverage_byte | 5 | 3 | 2 | 2 |
| **Total** | **83** | **12** | **71** | **55** |

Use 71 for edit coverage and 55 for distinct statement coverage.
A site here is one physical source line. Forty-eight sites have one
edit, one has two, three have three and three have four. A single
line can contain several operations or only part of one expression.
The generator takes the first match of each supported pattern per line.
Reported operator outcomes are correlated, especially in the status
writer. These selected functions cannot estimate whole-console accuracy.
This is a holdout of prior mutation sites within known functions. It
does not establish that authors were unaware of the source statements,
or that any behavioral change is observable on hardware.

## Regenerate locally without applying mutations

Run from the repository root in a checkout with both commits.
Use the committed generator and the original plan files.

```sh
set -eu
t=tools/proof_mutation
work=$(mktemp -d)
mkdir "$work/before" "$work/after"
git archive e811936b6287a164d8e2df2e2317386af504b902 crates | tar -x -C "$work/before"
git archive 6efac93460aec1649c1f5e824f0579918e0fa8cb crates | tar -x -C "$work/after"
python3 -B "$t/new_holdout.py" "$work/before/crates" "$work/after/crates" "$work/plans"
cmp "$t/new-holdout-before.json" "$work/plans/new-holdout-before.json"
cmp "$t/new-holdout-after.json" "$work/plans/new-holdout-after.json"
python3 -B -m unittest discover -s "$t" -p test_new_holdout.py
```

## Replay on a proof builder

The [before](new-holdout-before.json) and [after](new-holdout-after.json)
plans each bind the exact crates digest. Keep separate new scratch
directories and output files, since the same edit IDs occur in both.
Use the archive directories above on the builder. The following commands
apply edits only in temporary copies. No ROM, controller, hardware
assumption, input horizon or physical measurement is involved.

```sh
for side in before after
do
    plan="$t/new-holdout-$side.json"
    results="$work/$side/results.jsonl"
    mkdir "$work/$side/scratch"
    python3 -B "$t/mutate.py" run --crates "$work/$side/crates" --mutants "$plan" \
        --scratch "$work/$side/scratch" --out "$results" --workers 4
    python3 -B "$t/mutate.py" score --mutants "$plan" --results "$results"
done
```

Require both clean controls to pass per tree. Compare by ID and retain
all transitions, including invalid edits and timeouts. Report those
unresolved counts separately from the killed and surviving counts.
Only failed theorems count as kills. A surviving edit may be equivalent
or may expose a missing guarantee. A score does not resolve that
distinction. No mutant outcomes are assumed by this protocol.

## Frozen results

The [earlier results](new-holdout-before.jsonl) rejected **12 of 68**
compilable edits (17.6%). The [later results](new-holdout-after.jsonl)
rejected **49 of 68** (72.1%). All 12 earlier rejections persisted,
37 survivors became rejections, and 19 survived both revisions.
Three invalid edits remained invalid. Both unmodified controls passed
on each revision. There were no timeouts.

Grouping by file and line gives 55 sites. Initially all edits at 11
sites were rejected and one site was mixed. In the later run, all
edits at 33 sites were rejected, 19 sites had only survivors, and
three sites had only invalid edits. The operators and sites are
correlated. Neither percentage estimates console accuracy.

The [executable checks](pixel_witness.md) found an observable effect
for all 19 surviving edits after a targeted extension to the field
test. The [paired-result tests](test_hourly_results.py) recompute the
transition counts and require every worker record and both controls.
