# Next 90 minutes · restore the audit and isolate the next hardware gap

Start on public `main`. The [combined review](docs/validation/combined-review.json)
records the exact source digest. Both kernels checked 8,911 modules and the
standard controls rejected 25/25 mutations. Six overlong functions block
the audit and inventory export. Preserve the last passing dashboard from
`3204a08` until a fresh run passes.

## Schedule

| Minutes | Main proof work | Parallel work |
|---|---|---|
| 0–10 | Reproduce the six size violations and the inventory test failure. Save the current contract list and all 12 [step cases](docs/spec/toplevel.md). | Reproduce the [prefill and transfer scores](docs/count-restore-controls.md#review-of-the-warm-runs) using the published ROM hashes. |
| 10–35 | Extract shared preconditions and frame conditions into named AnTT predicates under the cache and N64 specs. Start with the repeated clauses on `step`, then `execute`, `exec_word`, `exec_aligned_load`, `exec_store_n64` and `icache_fetch_u32_vi`. Update proofs without changing runtime behavior. | Add a transfer scorer that checks all five fields and the full digest separately. Test duplicate rows, missing repeats, wrong ROMs and swapped auxiliary fields. Preserve the predictions. |
| 35–50 | Run the line check, inventory export and focused proofs. Check every original implication and frame against the extracted predicates. Freeze one source digest once all six fit. | Reproduce the nine surviving N64 mutations from the [seeded sample](tools/proof_mutation/README.md). Classify each as reachable, equivalent with evidence, outside the theorem or unresolved. |
| 50–75 | Run the full audit and both kernels on the same frozen source with fresh caches. Run all 25 standard mutations and the LW/SW witness controls. | Draft one clean D-cache miss witness for an aligned untimed LW with KSEG1 fetch. Check returned word, sign extension, destination, PC, fill tag, bytes and unrelated lines. Keep it separate from the frozen source. |
| 75–90 | Review logs and source hashes. Regenerate coverage, dashboard and README only on a clean pass. Commit reviewed changes to public main and verify the remote SHA. | Record unresolved cases and choose the next experiment. Keep the three first-visit Count misses visible. |

Use the existing authorized DGX CPU builder for independent proof and
mutation jobs. Reserve capacity for the full replay. These jobs need no
GPU. Keep one integration owner and one writer per source file. If the
refactor takes longer, prioritize the audit over adding new theorems.

## First checks

```sh
git fetch origin main
git status --short --branch
python3 -B -m unittest discover -s tools/verify_cleanroom
python3 -B -m unittest discover -s tools/external_suites
python3 -B tools/verify_cleanroom/proof_jobs.py "$(mktemp -d)/inventory"
```

The review baseline is 29/30 clean-room tests and 135/135 external
tooling tests. The inventory check blocks on the same six violations.
Do not change the 60-line limit, suppress the failure or compress proof
text to evade it. Require zero violations, all 12 step cases, fresh
kernel results, all controls and a matching dashboard before declaring
the audit restored. A timeout stays unresolved.

## Next major goals

1. Extend the clean LW miss witness into a theorem through one step.
   Follow with SW allocation and dirty eviction, including MI Repeat.
   Keep timed execution, interrupts and exceptions outside this claim.
2. Turn a reachable surviving N64 mutation into a regression with a
   concrete incorrect result and a contract that rejects it.
3. Separate first-fetch latency from Count visibility. Freeze a new
   prediction before collecting any additional console data. Follow
   the [hardware protocol](docs/count-restore-hardware.md), keep cold
   and warm runs separate and leave timing changes experimental while
   the complete traces disagree.
