# Compare frozen C1 sweeps

Keep evidence and output in private scratch. This command reads archived
evidence only. First run [commercial_sweep verify](../commercial_sweep/README.md)
in **each original frozen worktree** with its original ROMs, streams, fleet,
runner, build log and timeout. Require exit zero and save the single JSON
line of stdout separately for each run. Immediately record each verifier
log SHA-256 independently. Keep these hashes outside the archives. Use the SHA-256 values retained from
the original `plan` and `run` commands as external pins. Do not derive pins
from an archive under review. Preserve the command, verifier logs and exit
codes. Verification checks the source, binaries and input bytes. The report
depends on those trusted verification records and independent pins.

From the reviewed checkout with the strict checkpoint validator, run

```bash
python3 -B -m unittest discover -s tools/commercial_report
python3 -B -m tools.commercial_report \
  --primary "$BATCH" "$PLAN_SHA256" "$REPORT_SHA256" "$VERIFY_LOG" "$VERIFY_SHA256" \
  --repeat "$OTHER" "$OTHER_PLAN_SHA256" "$OTHER_REPORT_SHA256" "$OTHER_VERIFY_LOG" "$OTHER_VERIFY_SHA256" \
  > "$PRIVATE/score.json"
```

Each verification log must have a distinct identity and digest, positive
integer job count, and ordered canonical UTC timestamps. The tool requires identical core revision and crate digest, boot settings,
budgets, timeout, classifier, inventory and per-title configurations. It
retains both source, diff, binary and build identities. Each batch must
independently reproduce both receipt sets, checkpoint comparisons and
the original report using the reviewed parser. All 634 pairs of raw stdout
files must be byte-identical, with empty stderr. Separate file identities
exclude direct reuse of a batch. Copies cannot prove independent execution.
Retain separate execution records. Matching observations cannot establish
equivalence of the binaries or behavior outside these inputs and horizons.

* Exit 1 with a subset or invalid evidence diagnostic withholds the score.
  Missing, duplicated, altered and mismatched evidence all fail closed.
* Exit 2 with a JSON scorecard means at least one diagnostic gate failed.
  Invalid CLI syntax also exits 2 with usage text and no scorecard.
* Exit 0 requires all 317 active, all 317 clean and zero newly inactive or
  newly non-clean titles. Independent review and release gates still apply.

`diff` compares full runs against the latest historical labels and SP/VI
metrics after Wave 4 and Wave 5 overrides. `inactive_controls` identifies
the four previously inactive titles. `cases` retains their results alongside
every other title, including receipt and frame-series digests. Frame-series
hashes cover ordered cycle, VI and CRC triples, including END and zero CRCs,
using the sweep's canonical JSON encoding. Frame changes count transitions
between sampled nonzero CRCs. Strict gameplay requires two such distinct
CRCs, active SP+VI and positive DP syncs. Static frames can still score clean.

`groups` separates 62 TAS and 255 attract titles. Boolean counts (for example
`consumed`) count titles. `ctrl_polls`, `p1_reads` and `with_pad` sum events.
`samples` sums distinct supplied VI indices read per title. A poll alone
earns no playback credit. Partial consumption cannot establish a full replay.
