# C1 commercial regression controls

Use this software-only observer from a frozen Git worktree on Linux. Keep
the runner, private inputs and all outputs in private scratch. This is
diagnostic evidence for [C1](../../_bmad-output/initiative-rattlen64-full-completion/release-ledger.md#c1--commercial-scoring).
It cannot certify a candidate, establish a cause or adjudicate hardware.

## Reproduction

Build with `cargo-rattle build --release` in `tools/rom_runner` on this exact
source. Preserve the build command, toolchain versions and build output in
a separate log. Check that the supplied binary came from this build.
The harness hashes the executable and optional build log independently.
It does not establish their correspondence. Use Python 3.10+.

```bash
python3 -B -m unittest discover -s tools/commercial_sweep
options=(--fleet "$FLEET" --roms "$ROMS" --pads "$PADS" --identities "$IDENTITIES"
         --runner "$RUNNER" --build-log "$BUILD_LOG" --out "$PRIVATE/batch"
         --jobs 4 --timeout 1200)
python3 -B -m tools.commercial_sweep plan "${options[@]}"
python3 -B -m tools.commercial_sweep controls "${options[@]}"
# Review fixed-budget controls and compare to the earlier controls before proceeding.
python3 -B -m tools.commercial_sweep run "${options[@]}"
python3 -B -m tools.commercial_sweep verify "${options[@]}"
```

Save stdout, stderr and exit status of each invocation externally. Successful
output includes UTC times and hashes. Choose a fresh batch directory with
sufficient space. Default concurrency is one process. Timeout is in seconds
per invocation. Keep all options except concurrency fixed. For input locations
and optional identity file format see [commercial_inputs](../commercial_inputs/README.md).

* `plan` checks **all** input bytes and both historical joins before creating
  a path-free plan. The pinned fleet script is only parsed with Python AST.
  The provenance includes the Git revision, scoped binary diff against HEAD,
  clean-room crates digest, and a separate digest covering actual source,
  proof, manifest and Python files including untracked edits in the scopes
  listed in `SCOPES`. These include the runner, parser, input validator,
  sweep implementation and digest helpers. Separate diagnostics and their
  tests are excluded. Freeze the tree through verification.
* `controls` runs each ROM independently from synthetic 8 MiB IPL3 for 20M
  default steps. `run` first revalidates every control. It then restarts each
  ROM for 1B cycles or 10,000 VIs, whichever comes first. The harness checks
  shared 60-VI windows, first events, edge witnesses and cumulative bounds.
  The short END need not coincide with a long TICK. These comparisons cannot
  establish equality at unsampled cycles.
* `verify` performs no emulation. It reconstructs the plan, both sets of
  receipts and the report from all original inputs, pinned rules and logs.
  Compare its report hash against the separately retained run hash. A changed
  source, binary, configuration or input requires a new batch. A missing or
  invalid case withholds library results. Never reuse an old report after a
  failed check.
* After interruption, repeat the same phase. Each validated directory is
  renamed into place atomically. Unfinished or failed attempts stay private
  under `attempts/` and never count. Completed rows must pass revalidation
  before reuse. A failed process, timeout, stderr output or malformed log
  stops the batch. Inspect the attempt and keep any failure evidence. The
  exclusive lock prevents two instances from writing to the same batch.

## Reading the evidence

`plan.json` records the identities behind each symbolic command. Inspect
`20000000/<slug>/` and `1000000000/<slug>/` for raw stdout, stderr and the
corresponding `receipt.json`. Full receipts include the control hash, original
manifest status, latest historical label, available Wave 4/5 log reference,
polls, successful P1 reads, reads with pad data, distinct sampled VI indices,
EXL code-zero count, confirmed interrupts, MI transitions, framebuffer CRC
windows and status.
MI falls alone do not establish the instruction responsible for an acknowledgement.

`report.json` indexes every full receipt by hash. Counts are diagnostic only.
Active requires more than 100 VIs and positive SP tasks. Clean follows the
frozen classifier and may include static frames. Strict gameplay independently
requires active, positive DP sync count and at least two distinct sampled
nonzero framebuffer CRCs. The `polled` count includes armed SI polls.
The `p1_read` count requires a successful read from controller one, which can
also occur in attract mode. Only `consumed` requires a
verified P1 read with a supplied sample. Partial consumption cannot establish
complete replay. Review newly inactive or newly non-clean cases
individually against the latest historical controls. Preserve the full 317
denominator and the 62/255 split even when incomplete. Exit zero means the
requested evidence operation succeeded. The active and clean release gates
each still require 317/317 and independent review.
