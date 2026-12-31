# EEPROM capacity sensitivity

This read-only diagnostic verifies a frozen software experiment outside the
[C1 score](../../_bmad-output/initiative-rattlen64-full-completion/release-ledger.md#c1--commercial-scoring).
Its two questions are whether changing the configured EEPROM capacity affects
logged behavior and whether the configured arm reproduces ordinary C1 output.
Agreement among software catalogs cannot establish the cartridge hardware.

## Reproduce the review

Use Python 3.10+ from the frozen checkout. Keep all inputs and outputs in
private storage. Use the original primary build log and executable, both
ordinary sweep directories and the separate directory of sensitivity logs.
Set `EMULATORS` to the directory containing `avenues/full_317_swarm`, its
sibling TAS library under `avenues`, and the three catalog source trees.
See [input validation](../commercial_inputs/README.md) and
[ordinary sweep](../commercial_sweep/README.md) for input and build conventions.

```bash
python3 -B -m unittest discover -s tools/capacity_review
options=(--emulators "$EMULATORS" --identities "$PRIVATE/inputs317.json"
         --runs "$PRIVATE/capacity-private" --primary "$PRIVATE/C1full"
         --repeat "$PRIVATE/C1repeat" --runner "$PRIVATE/c1build3/rom_runner.stall3"
         --build-log "$PRIVATE/c1build3/stall3.log")
python3 -B -m tools.capacity_review "${options[@]}" >"$PRIVATE/review.json"
```

Require exit zero and `complete-unscored` for all 52 executions. Preserve
`records_sha256` separately, then supply `--expect-records "$RECORDS_SHA256"`
on rechecks. This digest covers the sorted run keys and SHA-256 of each
canonical JSON execution record using the ordinary sweep JSON encoding.
It stays fixed as ordinary results arrive. The report hash may change as
more comparisons become available. For a live snapshot only, `--progress`
allows long runs with no JSON yet and requires every control. Ignore stale
reports after a failed check.

## Frozen design

The verifier pins all three plans, rehashes the primary runner and build log,
and checks the scoped source and crates digests from the primary plan. It
reads the pinned fleet script as AST only, then validates all 317 inputs and
their historical joins. It intersects the unconditional 2 KiB choices in
ares and Gopher64 with Cen64's 16 kbit entries, including region. Matching
uses bytes 59–61 and 62 of each big-endian ROM. The 13 selected identities
include one configured 16 kbit control (Mario Party 3) and twelve ordinary
4 kbit cases. No capacity setting in C1 changes.

Each arm starts independently from synthetic 8 MiB IPL3 in default mode.
For each selected ROM use its original pad stream, TV type and CIC. The
original invocation for each combination was

```bash
"$RUNNER" --c1 "$ROM" "$PAD" "$BUDGET" "$TV" "$CAP"
```

Use capacities 4 and 16 kbit. Complete all 20,000,000-cycle controls before
the 1,000,000,000-cycle runs. The VI limit is 10,000 and the timeout is
7,200 seconds per process. The frozen directory has a plan and three files
per `slug.capacity.budget` stem with suffixes `.stdout`, `.stderr` and `.json`.
The verifier reads these files without launching any emulator. It checks
UTC ordering, elapsed time, successful exit, raw hashes, empty stderr,
C1 configuration, telemetry and common prefix observations. It reconstructs
ordinary receipts for delivered rows and compares their stdout byte for
byte to the configured arm. It ignores unfinished sweep attempts.

## Interpretation

Each pair lists all changed parsed fields, the first different observed
window and metric changes in **[4 kbit, 16 kbit]** order. A window is a
60-VI sample or the final observation. It cannot locate the exact first
divergent instruction. The frame series digest includes cycle and VI
coordinates. Read clean execution, SP+VI activity, strict gameplay, frame
changes, polls and consumed samples separately. `ordinary_matches` names
only the delivered ordinary runs checked for that configured arm.

The original execution records contain timestamps, exit status and stream
hashes. They omit the actual process arguments and input hashes. The plan
binds inputs to filenames, and ordinary matches check the configured arm.
These checks cannot independently attest which ROM or executable produced
a counterfactual log, or prove that the build log produced the supplied binary.

## Optional second panel on Linux

Use the **same frozen checkout and input paths** for all three commands.
The second panel has its own declaration, logs, controls checkpoint and
receipt. Keep this directory private because it records absolute native
arguments. Keep the three stdout files and their hashes outside the panel.
Use private scratch outside the checkout, input trees and ordinary sweeps.
Both declaration and launch check the resolved output directory.
The original directory remains read-only. Start with the first complete
review's independently saved `records_sha256` and the `options` array above.

```bash
set -e
second=(python3 -B -m tools.capacity_review.corroborate "${options[@]}"
        --out "$PRIVATE/panel2" --expect-records "$RECORDS_SHA256")
"${second[@]}" declare >"$PRIVATE/declare.json"
declaration=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["declaration_sha256"])' <"$PRIVATE/declare.json")
"${second[@]}" launch --declaration "$declaration" >"$PRIVATE/launch.json"
receipt=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["receipt_sha256"])' <"$PRIVATE/launch.json")
"${second[@]}" verify --declaration "$declaration" --receipt "$receipt" >"$PRIVATE/verify.json"
```

* `declare` requires a new directory and a complete, pinned first panel.
  It records the launcher and verifier hashes, primary build provenance,
  first panel identities, UTC time, 52 commands and expected stdout hashes.
  The caller must retain the printed SHA-256 before launch.
* Only `launch` starts the runner. Two workers share an affinity mask of at
  most two CPUs. Each invocation uses the direct native argument list above,
  an empty environment and closed input via the null device. Each private
  record includes argv, UTC interval, exit, stream hashes and runner, ROM
  and pad hashes measured immediately before and after the subprocess.
  All 26 short controls must pass parsing and byte comparison with the first
  panel before any long run starts. Preserve a failed or interrupted attempt
  and start any new attempt with a separate declaration in a new directory.
* `verify` runs independently without launching the emulator. It rebuilds
  the declaration, checks timing and concurrency, checks the control and
  receipt digests, verifies each observed prefix and compares the 52 raw
  stdout and stderr streams against the first panel. Require exit zero,
  `matched-unscored` and `matched` equal to 52. Keep the original records
  separate from the new run. Matching outputs corroborate
  the observations but cannot recover missing process metadata retroactively.
