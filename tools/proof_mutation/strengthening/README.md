# Directed proof controls

These are the 22 observable edits from the [spent Wave 9 reconstruction](../wave9.md).
The original manifests remain unverified. The common seed and count identify the
historical draw. No new draw took place. The reviewed, equivalent VCH edit
`rsp-E7` remains in the historical inventory. This experiment applies no score
adjustments. It cannot grade release resilience.

The [before](before.json) and [after](after.json) plans carry the original edit IDs,
text and functions. The checker uses two lines of context on either side of every
edit. In particular, cache E6 is hit invalidation, the first of two identical lines
in one function. RDP E5 moves from 309 in the reconstruction to 315 before hardening.
The checker compares all 12 console source packages byte for byte after removing
`ensures` and `ghost` declarations. It leaves input requirements in place.
The two plans also bind the complete crates directories including the separate loader.

The separate [helper plan](helpers.json) injects twelve targeted faults into the
supporting functions. Together, the two after plans exercise every changed function
exactly once. The source check joins edits to their owning function bodies and
compares each header to its predecessor, including the extended DSUB clause.
The helper plan is independent of the historical mutation score.

The [fresh proof](full-proof.txt) covers N64 and its ten dependencies. The two
absolute directory prefixes in the log have been replaced with `./` and
`<toolchain>`. The worker streams retain the separate history and N64 controls.
Worker order, elapsed times and proof diagnostics can vary on a new run.

## Check receipts

From the repository root, use the first command to validate the retained streams.
To additionally check historical sources, use the reversible witness transitions
from a recorded core. This requires the Git object for the reconstruction.

```sh
set -eu
m=tools/proof_mutation
python3 -B "$m/check_strengthening.py"
work=$(mktemp -d)
mkdir "$work/ff4a16e"
git archive ff4a16e9db11bdafb393c380a7eb0e7e2dff44ca crates | tar -xf - -C "$work/ff4a16e"
PYTHONPATH="$m:tools/lw_sw_witness" python3 -B - "$work" <<'PY'
from pathlib import Path
import sys
from check_strengthening import CORES
from prove_repeat_lw import materialize
for name, digest in CORES.items():
    materialize(Path(sys.argv[1]) / name, digest)
PY
python3 -B "$m/check_strengthening.py" --sources "$work"
PYTHONPATH="$m" python3 -B -m unittest test_strengthening test_wave9_inventory test_results
```

## Reprove

Use the same fresh working directory after the source check. Run the three
fixed plans. Each stream includes controls for N64 and history. The dependent
N64 check runs after every accepted own-crate mutant outside N64 and history.

```sh
set -eu
export TMPDIR="$work"
mkdir -p "$work/after/tools/verify_cleanroom"
cp tools/verify_cleanroom/invariant_preflight.py tools/verify_cleanroom/audit_proofs.py "$work/after/tools/verify_cleanroom/"
cp maraca.toml "$work/after/"
python3 -B "$work/after/tools/verify_cleanroom/invariant_preflight.py"
(cd "$work/after/crates/n64" && export RAYON_NUM_THREADS=6 ANTT_CACHE_DIR="$work/cache" &&
    cargo-rattle check && cargo-rattle prove --no-cache)
for stage in before after helpers; do
    source="$stage"
    if test "$stage" = helpers; then source=after; fi
    mkdir -p "$work/$stage/jobs"
    plan="$m/strengthening/$stage.json"
    rows="$work/$stage/results.jsonl"
    RAYON_NUM_THREADS=5 python3 -B "$m/mutate.py" run --crates "$work/$source/crates" \
        --mutants "$plan" --scratch "$work/$stage/jobs" --workers 5 --timeout 900 --out "$rows"
    python3 -B "$m/mutate.py" score --mutants "$plan" --results "$rows"
done
```

Use the reports for directed before/after comparison only. The synthetic examples in
[the witness runner](../wave9_witness.rt) do not establish reset reachability or
agreement with physical hardware. Timing parameters remain unpinned.
