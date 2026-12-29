# Next eight hours of N64 testing

**Primary goal — predict when the CPU observes MI interrupt changes on
previously untested instruction sequences.** Keep the current model if
a candidate cannot explain the controls. A documented counterexample
with a reproducible probe is a useful result.

Use the [launch prompt](goal-prompt.md). The [previous goals](goals-history.md)
and [completed load/store plan](docs/eight-hour-plan.md) are historical.

## Starting evidence

Use public `main` and record the actual commit at dispatch. The reference
revision for this plan is `70db07c`. See the [testing process](README.md#how-we-test-the-console),
[hardware report](docs/validation/platform-followup.md) and
[per-run evidence](docs/validation/platform-followup.json).

| Evidence | Consequence for this run |
|---|---|
| 1,556 checks across 22 paired probes passed both model modes. | Keep every existing case as a control. |
| Ten stable profiles initially differed on 103 of 849 words. Correcting 18 audio predictions left 75 IP2 and 10 SI differences. | Score IP2 and SI separately. The earlier five IP2 cases remain separate. |
| Six additional placement runs each had 39 differences, but 1345.6 and 1345.7 traded values in one silent run. | Exclude this pair from stable totals. Compare individual words and preserve every run. |
| All 131 audio observations matched after the fix. | Keep the two audio pairs green. Their length tests cannot establish the pending source address. |
| All 12 crates passed, both kernels checked 8,907 modules and the prover rejected 25/25 standard mutations. | These are baseline proof results. Verify any changed console tree afresh. |

## Schedule and ownership

The coordinator owns the lab lock, shared build lists, integration, release
evidence and public `main`. Up to three subagents work in disjoint files.
Use the DGX swarm for independent model jobs and comparisons. Serialize
physical captures. Record the start time, available equipment and useful
capacity before dispatch.

| Elapsed time | Coordinator and lab | Parallel work |
|---|---|---|
| 0–30 min | Sync and pin HEAD. Run source, image and model baselines. Qualify the lab and reserve the final verification window. | Assign case IDs and file ownership. Write predictions and holdouts before examining new captures. |
| 30–120 min | Repeat `next_phase` under the original warm 8 MiB configuration, then reverse the order of normal and silent runs. | A builds phase controls. B builds SI state controls. C verifies audio observability and prepares interrupt tests. |
| 2–4 h | Capture A's controls first, then B's. Audit each set before moving to the next configuration. | Compare default and pipeline outputs, verify machine words and deliberately corrupt one instruction and one output per new profile. |
| 4–6 h | Test held-out IP2 predictions and the highest-value ready device probe. Keep the first failures. | Evaluate candidate changes against controls. Freeze the model tree by hour six so slow proofs can finish. |
| 6–8 h | Repeat affected hardware pairs. Audit captures, verify release checks, update the README and results, push and check CI. | Run independent clean builds and proof jobs, verify receipts and publish exact remaining gaps. |

## A — IP2 visibility and interrupt delivery

1. Reproduce the original SP mask-clear cases in `next_sp`, `next_ip`,
   `next_gap`, `next_fine` and `next_phase`. Keep store and Cause sample
   addresses fixed within each comparison. Preserve the pre-read, early
   read, mask readback, pending source and late read.
2. Vary pre-store work independently of which instruction line is
   invalidated. Include matched no-op controls. Record instruction counts
   and cache preparation. Treat clock phase as unknown unless measured.
3. Test mask enable and disable separately from source assertion and
   acknowledgement. Include an independent MI source. Hold back a placement,
   a gap near 11 instructions and a source until predictions are recorded.
4. Report each observation by case, index, variant and repeat. Accept a
   timing change only if it predicts the stable holdouts, preserves negative
   controls and explains the earlier cases within its declared scope.
   No per-address delays or majority voting. Keep unresolved drift explicit.

## B — SI state across resets

Repeat INFO and READ with documented channel 0 accessory state. Capture
SI status before any transfer, after status acknowledgement, after each
DMA and after a controlled warm reset. Compare the four combinations
of retained bit 3 and accessory presence from [the SI study](tests/hw_probes/si_study.py).
If cold power is available, collect a separate cold set. If it is
unavailable, report that limit and continue with warm controls.

Success means identifying a reproducible transition that sets or clears
bit 3, or narrowing the earliest point where it is already set. Keep the
default initial state unchanged without evidence for its origin.

## C — Audio source and simultaneous interrupts

First rerun `next_fifo` and `next_queue`. Determine whether the lab can
independently observe the played sample source. If it can, use distinct
synthetic signals with equal lengths and reverse buffer order. Include
a two-buffer control and a blinded third-write trial. Length and IRQ
fields alone cannot identify the address.

If independent audio capture is unavailable, move directly to concurrent
MI sources. Raise two sources, acknowledge one and verify IP2 remains
asserted until both clear. Test reassertion during the handler and guard
against duplicate delivery after ERET. Bound every wait. Keep nested EXL,
active DP flush, competing DMA and same-bank VI timing in the
[remaining backlog](docs/validation/platform-review.md#results-of-this-pass).

## Release checks

- For each new probe, cite the manual or label the hypothesis, pin the
  emitted instructions, run both model modes and audit three normal plus
  three silent captures per hardware configuration. Use the
  [physical build and audit guide](tests/hw_probes/README.md#physical-builds-and-offline-comparison).
- Record ROM SHA-256, source and dirty-diff identity, initial-state domain,
  controller inputs, memory, reset class, horizon, assumptions, axioms and
  unresolved count. Separate invalid transports, timeouts, drift and stable
  differences. Keep raw images, private traces and licensed material out of Git.
- Run `make source-check`, `make regression`, `make smoke` and
  `make runner-tests`. For console source changes, rerun the clean-room
  audit and both kernels with fresh caches. Refresh affected inventories
  and witnesses. Verify the dashboard and recorded release checks.
- Publish the new report under `docs/validation/` with the baseline,
  holdout predictions, actual outcomes, commands and unresolved cases.
  Link it from the README. Verify GitHub CI and a clean synchronized
  public branch. Release the lab lock and only this run's compute resources.


## December 29 execution

The [warm campaign](docs/validation/architecture.md) and
[mutation checks](tools/proof_mutation/architecture.md) record the
results. The measurement series stopped after two of seven hourly
visits. Five blocks are missing. Preserve the original warm series.
A future session needs a power cycle and fresh lab qualification before
collection. Give any post-power-cycle series a separate identity and
never pool cold and warm results. The highest-priority retest is the
gap-19 held-out miss at 1853.2 with the adjacent gap-18 controls.
Keep timing UNPINNED.
