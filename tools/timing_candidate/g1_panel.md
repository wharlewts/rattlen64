# Directed timing panel for G1

The [historical panel](proofs.md) still has eleven edits. Its frame-only
builds admitted timing-11. Keep those results separate from new work.

In each disposable copy, apply `tandem.patch`, then `drain.patch` only for
wait, then `lane.patch` only for lane builds. Apply `timing-contracts.patch`
last to all four. Reverse the patches in reverse order with `git apply -R`.
The last patch adds contracts and invariant support. In particular, all
four now specify both the selected word and preservation of the other
word on timed uncached loads. The lane builds retain their original
additional clause. Run the overlay tests with
`python3 -B -m unittest discover -s tools/timing_candidate -p test_g1_panel.py`.

## Replay

From the repository root, use a unique absolute directory for each tree.
For example, this prepares wait-lane. Keep all receipt hashes and logs
with the run. Use a separate cache for the full audit and for independent
kernel replay.

```bash
set -euo pipefail
p="$PWD/tools/timing_candidate"
work=$(mktemp -d)
cp -r crates "$work/"
for patch in tandem drain lane timing-contracts; do
    (cd "$work" && git apply --no-index --include='crates/*' "$p/$patch.patch")
done
mkdir "$work/scratch"
python3 -B "$p/g1_panel.py" "$work/crates" > "$work/plan.json"
sha256sum "$work/plan.json"
python3 -B tools/proof_mutation/mutate.py run --crates "$work/crates" \
    --mutants "$work/plan.json" --scratch "$work/scratch" \
    --out "$work/results.jsonl" --workers 4
sha256sum "$work/results.jsonl"
python3 -B "$p/g1_receipt.py" wait-lane "$work/crates" "$work/plan.json" \
    "$work/results.jsonl" --out "$work/g1"
python3 -B "$p/g1_panel.py" "$work/crates" --check "$work/plan.json" "$work/results.jsonl"
```

Regenerate the plan from the scored tree. The checker pins edit content
independently of line movement, checks exact tree digest and locations,
recomputes verdicts, requires the failing function's return obligation and
requires two successful base proofs. Each plan includes expected digests
for all thirteen edited trees. Each worker hashes its unmodified copy and
the actual tree immediately before proof. Each result binds those digests,
its ID and the SHA-256 of the exact plan bytes. Resume, scoring and receipt
verification check the bindings, including both controls. Regenerate G1
plans and start fresh outputs when upgrading from unbound runs. Preserve
the plan and results hashes together in an independently trusted run record.
These consistency checks cannot authenticate a deliberately rewritten run.
The panel is directed. It supplies no fresh holdout or silicon evidence.

The evidence checker reconstructs each tree and matches the three files
in `tools/timing_candidate/g1/<variant>/`. It rejects reused worker output.
A verified survival, timeout or invalid mutation leaves a completion gap,
even when the receipt itself checks out. To check only the historical
records from the repository root, run
`PYTHONPATH=tools/timing_candidate python3 -B -c 'import check_evidence; check_evidence.main()'`.

## Distinguishing inputs

These are source-level counterexamples to equivalence. They describe
function inputs and predicted differences, without claiming measurements.
Use pipeline timing unless explicitly disabled.

| Edit | Input and differing effect |
|---|---|
| 01 | Enqueue into an empty FIFO. The mutated length stays zero instead of becoming one. |
| 02 | MI mask write at 0x0430000C. The delay changes from 63 to 108 ticks. |
| 03 | One queued write, issue and current tick zero, zero lookahead, stall 46. Deferral drops the entry. |
| 04 | Active VI type 2, half-line zero, both start registers 1, origin 0x00800000. Bank changes from 0 to 8. |
| 05 | Disable timing, use a cached mapped KSEG0 fetch with invalid I-cache line. Prefetch fills the line despite the disabled mode. |
| 06 | Frozen busy DP with CURRENT equal to END. The mutant clears DMA busy. |
| 07–08 | A direct uncached word load with HI and Status initially zero changes HI or Status respectively to one. |
| 09–10 | Dispatcher opcode 0x37 with HI and Status initially zero changes HI or Status respectively to one. This dispatch takes the 64-bit route and bypasses 07–08. |
| 11 | Uncached word zero at physical address zero. Lane zero becomes one. |
| 12 | At tick six the arbitration clock rounds to zero instead of nine. |
| 13 | At tick nine the processor clock rounds to six instead of twelve. |
