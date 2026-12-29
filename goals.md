# Console goals and results

## Completed window · December 29, 2026 UTC

The starting point was public `main` at `496aab1`. The
[combined review](docs/validation/combined-review.json) had six size
violations. The [new audit](docs/validation/console-audit.json) on
the console tree at `0a57f94` passed with zero violations. The earlier
12 instruction cases still apply. Both W12 handoffs are integrated.

| Work | Result | Remaining limit |
|---|---|---|
| Console contracts | Both kernels passed 8,912 modules each. 426 of 791 functions have explicit postconditions. 25/25 standard controls rejected. | 365 functions and 114 strict dependency names remain uncovered. |
| [Step proofs](docs/spec/toplevel.md) | 18 untimed LW/SW cases. Clean, invalid and dirty replacements with KSEG1 instruction fetch. | MI Repeat, cached fetch plus replacement, exceptions and timed execution remain open. |
| [Fixed mutation sample](tools/proof_mutation/release.md) | 52/107 rejected, including 7/10 N64. Ten native witnesses and all 25 deliberate LW/SW controls reproduced. | 55 survivors, one reviewed equivalent, two invalid, zero timeouts. E1, N3 and N5 survive in N64. |
| [Executable comparison](docs/cache-pairs.md) | All 791 function bodies agree with the start after removing annotations and normalizing formatting. All 834 case comparisons agree with the prior executable baseline. | Matching prior failures supplies no new pass. Six timer stops remain unresolved. |
| [Count and Cause](docs/count-restore-controls.md) | Per-field and full digest transfer scoring. The [new phase test](docs/count-phase.md) matched 23/24 selections. | Earlier g10-first readings 26, 27, 25 versus 21 remain unresolved. The new ph98-first repeat 3 missed its bound. |
| Clean refill timing | The [first offset test](docs/critical-word.md), [phase marker](docs/critical-phase.md) and [paired endpoints](docs/critical-pair.md) exposed distinct failed controls. The [bank experiment](docs/critical-bank.md) showed a shorter interval after moving the prime to a second bank. | No fixed cycle cost, no first-beat order and no timing promotion. The [upper-memory transfer](docs/critical-expansion.md) reproduced the direction. Three of 36 conflict sums missed the absolute band. |
| [Patent checks](docs/patent-checks.md) | 36 VI captures, 512 opaque depth observations and 128 channel replies matched synthetic expectations. | Restoration, range merging and real channel timing remain unvalidated. |

All 13 smoke suites passed on the DGX. The offline consistency check is
`python3 -B tools/verify_cleanroom/check_recorded.py`. Its inputs are the
published source and reports, including the failed timing controls.

The DGX CPU builder ran the proof jobs, mutation workers, model
regressions and host tests. Its first pod exhausted temporary storage.
The replacement used persistent scratch for complete runs. An interrupted
job contributed no pass. GPU count was zero. Serial console acquisition
remained under the lab lock. Swarm accounting reconciled 425 receipts with no duplicates, omissions
or unexpected IDs. These cover 112 seeded jobs, 27 deliberate jobs,
25 audit controls, 45 cache jobs and 216 console trials. The totals
include baselines and unsuccessful outcomes. All 216 warm captures
used distinct nonces and matched the ordered 92-record protocol.
The linked reports give the exact hashes,
inputs, horizons, assumptions and unresolved outcomes per experiment.

## Release verification

A fresh GitHub clone at `9cff74c` passed 31 clean-room tooling tests,
190 external-suite tests, 15 LW/SW witness tests and 10 proof mutation
tests. The offline consistency command also passed
in a source archive without Git metadata. The DGX release runner passed
13 additional capture tests.

## Next 90 minutes

Start from public `main`. Preserve the current audit until a new source
digest passes both kernels. Keep one integration owner. Put speculative
timing changes in disposable experiments.

| Minutes | Hardware and timing | Parallel proof or test work |
|---|---|---|
| 0–15 | Recompute the paired, bank and upper-memory scores from published rows. Freeze a new address matrix before upload. | Cross KSEG0 I-cache hit with clean D-cache LW and SW misses. Add two concrete witnesses before extending the contract. |
| 15–35 | Keep index 196, target and instruction addresses fixed. Change only the conflicting prime by XORing individual address bits 13 through 19. Check hot and bit-20 controls. | Check separate I-cache fills, including a dirty eviction overlapping instruction bytes. Capture the instruction before the victim writes back. |
| 35–55 | Hold out an unmeasured index and a second target. Vary VI activity separately. Require all masks and controls, both visits and all repeats. | Test stale decoded entry E1 with invalid and valid state. Specify when a decoded word may replace the fetched word without assigning a clock cost. |
| 55–75 | Compare the existing model against a per-bank open-page hypothesis using only calibration to set parameters. Keep remote placements separate. | Freeze a candidate. Run the line, inventory and full clean-room jobs. Reserve builder capacity for the independent kernel replay. |
| 75–90 | Score the held-out intervals without refitting. Publish measured disagreements alongside predictions. | Run the fixed mutation sample and compare all step witnesses. Publish a refreshed dashboard only if the exact tree passes. Report pending jobs explicitly. |

The highest-value document remains a retail RCP arbitration and memory
controller timing specification. See the [research notes](docs/r4300i-review.md)
and [patent checks](docs/patent-checks.md). After the cached-fetch
cross product, tackle ordinary versus MI Repeat writeback. Keep the
full-step theorem separate from timing hypotheses.

## Original schedule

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

### Starting checks

```sh
git fetch origin main
git status --short --branch
python3 -B -m unittest discover -s tools/verify_cleanroom
python3 -B -m unittest discover -s tools/external_suites
python3 -B tools/verify_cleanroom/proof_jobs.py "$(mktemp -d)/inventory"
```

The review baseline was 29/30 clean-room tests and 135/135 external
tooling tests. The inventory check blocked on the same six violations.
Do not change the 60-line limit, suppress the failure or compress proof
text to evade it. Require zero violations, all 12 step cases, fresh
kernel results, all controls and a matching dashboard before declaring
the audit restored. A timeout stays unresolved.
