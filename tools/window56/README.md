# Replaying the external controls

The [findings](../../docs/window56.md) distinguish the isolated runner
experiment, the startup candidate and the fractional VI experiment.
Use a checkout of `b1ce5af22044ddf699c5580e1dfd0cb917508cdd` as BASE,
a separate checkout applying the N64 startup change to that source as
START, a fresh output directory OUT and a local [suite manifest](../external_suites/README.md)
as MANIFEST. Use absolute paths. No guest inputs or captures are supplied.

The runner-only history change adds one assignment after construction.
The fractional divider changes the VI accumulator units only in the
temporary copy. These are separate builds. The experiment tool refuses
an already changed startup source. It writes each output once.

```sh
set -eu
python3 tools/window56/experiment.py baseline "$OUT/base" --source "$BASE"
python3 tools/window56/experiment.py history "$OUT/history" --source "$BASE"
python3 tools/window56/experiment.py fraction "$OUT/divider" --source "$BASE"
(cd "$BASE/tools/nemu64_runner" && cargo-rattle build --release)
(cd "$START/tools/nemu64_runner" && cargo-rattle build --release)
(cd "$START/tools/rom_runner" && cargo-rattle build --release)
```

For the independent post-execution dump checks, set COVERAGE to the
local CoverageTest directory. Both controls leave guest execution intact.

```sh
python3 tools/window56/experiment.py geometry "$OUT/geometry" --source "$BASE"
python3 tools/window56/experiment.py bypass "$OUT/bypass" --source "$BASE"
python3 tools/window56/capture_model.py "$COVERAGE" "$OUT/base" \
    --geometry "$OUT/geometry" --bypass "$OUT/bypass"
```

Prepare the exact subsets. Keep the original CSV lines including their
order and line endings. The report tool checks the original inventory
digest even when a newer release updates the scoreboard.

```sh
inv="$BASE/docs/validation/external.csv"
grep -E '^(id,|peterlemon(_extra)?/)' "$inv" > "$OUT/peter.csv"
grep -E '^(id,|n64-|nemu64/)' "$inv" > "$OUT/other.csv"
grep -E '^(id,|peterlemon/CP[1U]TIMINGNTSC,)' "$inv" > "$OUT/timing.csv"

run_window56_suite() {
    name=$1
    shift
    test ! -e "$OUT/$name.json"
    python3 "$BASE/tools/external_suites/run_external_suites.py" \
      --manifest "$MANIFEST" --timeout 500 --workers 3 \
      --json-out "$OUT/$name.json" "$@" || test "$?" = 1
    test -s "$OUT/$name.json"
}

for mode in '' --pipeline; do
    run_window56_suite "baseline$mode" --suite peterlemon,peterlemon_extra \
      --rom-runner "$OUT/base" --require-inventory "$OUT/peter.csv" $mode
    run_window56_suite "operand$mode" --suite peterlemon,peterlemon_extra \
      --rom-runner "$OUT/history" --require-inventory "$OUT/peter.csv" $mode
    run_window56_suite "extra$mode" --suite nemu64,n64-tests,n64-tests-simpleboot,n64-systembench \
      --rom-runner "$OUT/base" --require-inventory "$OUT/other.csv" \
      --nemu-runner "$BASE/tools/nemu64_runner/target/release/nemu64_runner" $mode
    run_window56_suite "start$mode" --suite all --require-inventory "$inv" \
      --rom-runner "$START/tools/rom_runner/target/release/rom_runner" \
      --nemu-runner "$START/tools/nemu64_runner/target/release/nemu64_runner" $mode
done
run_window56_suite fraction --suite peterlemon --filter TIMINGNTSC \
  --pipeline --rom-runner "$OUT/divider" --require-inventory "$OUT/timing.csv"
python3 tools/window56/report.py "$OUT" "$inv"
```

The suite exits 1 for unresolved images. The final comparison checks
the image IDs, digests, limits, results and mode. Only host elapsed
time is removed from each result before comparison. The output also
records the runner identities. Binary hashes can differ between builds.
No extra tolerance or changed reference is used.

For an audit of the eight retained reports only, add `--archived` to
the final command. It checks the full default run, the isolated history
comparisons in both modes, the unrelated 59 baseline cases and the
fractional divider. It explicitly returns a null pipeline startup score.
Use the normal command for new runs. It requires all nine files.
