# Eight hours on RDRAM timing and untimed load/store proofs

**[Results and next experiments](validation/step-and-timing.md)** ·
30/30 untimed cases. The timing controls still leave open discrepancies.
The original plan follows.

**Start at dispatch.** The goal is to predict the cost of a clean cache
fill at previously untested addresses and extend the verified one-step
LW/SW cases from 18 to 30. Keep the two results independent. A failed
timing prediction must remain visible even if every instruction proof passes.

## Starting point

Use public `wharlewts/rattlen64` on `main`, one integration owner and
isolated worker copies. Record the actual HEAD at dispatch. The reference
is `ff25168`, console digest
`57bacfa8b2041a0f3c5e16bab39414250b1448277d760404180ee6bec7fb5914`.
The [prior window](../goals-history.md) and [earlier eight-hour plan](https://github.com/wharlewts/rattlen64/blob/ff25168/docs/eight-hour-plan.md)
remain available for comparison.

| Measure | Baseline | End-of-window check |
|---|---:|---|
| [Function contracts](validation/console-functions.csv) | 426/791 (53.9%) | Report new and lost contracts by name. Review their strength. |
| [Strict dependency names](validation/dependency-coverage.json) | 275/389 (70.7%) | Account for all changes and preserve all 28 called names. |
| [Untimed step cases](spec/toplevel.md) | 18/30 (60.0%) | Aim for 30/30 with positive and negative witnesses. |
| [Fixed sample](../tools/proof_mutation/release.md) | 52/107 (48.6%), N64 7/10 (70.0%) | Recheck identical sites. Target E1 for 8/10 with a concrete witness and meaningful rejection. |
| [Absolute upper-memory predictions](critical-expansion.md) | 33/36 (91.7%) | Preserve the three misses. Publish a new prediction before opening new validation data. |

Run from the repository root before making changes.

```sh
git fetch origin main
git status --short --branch
git rev-parse HEAD origin/main
python3 -B tools/verify_cleanroom/check_recorded.py
python3 -B -m unittest discover -s tools/external_suites
python3 -B -m unittest discover -s tools/verify_cleanroom
```

The offline checker is tied to the recorded release. Use a clean copy of
the starting revision for subsequent historical comparisons. A changed
console tree needs a new inventory and fresh proof evidence.

## Schedule

| Elapsed | Console and timing | Concurrent proof and DGX work |
|---|---|---|
| 0–1 h | Reproduce the [paired](critical-pair.md), [bank](critical-bank.md) and [upper-memory](critical-expansion.md) scores. Qualify the lab and confirm the scratch map. | Pin the toolchain, input hashes and worker budgets. Save the original 18 cases, executable bodies, invariant list and mutation sites. |
| 1–2 h | Assemble and independently decode a prime-address sweep. Freeze ROM hashes, trial order, controls, predictions and scoring rules before upload. | Add reachable synthetic inputs for I-cache hit plus clean and invalid replacements. Check sign extension, register zero and store masks. |
| 2–3 h | Run the calibration group in three rotated passes. Retain every failure. Check the two visits independently. | Prove the six I-cache-hit additions, including dirty eviction. Run corruption tests for wrong tags, stale bytes and missing writes. |
| 3–4 h | Compare the existing service rule, bank-only timing and a per-bank page model. Lock parameters and validation predictions. | Extend to I-cache fills plus clean and invalid data misses. Check original frames before merging. |
| 4–5 h | Collect the untouched address group. Score all repeats against the frozen predictions. | Tackle dirty data eviction after instruction fill. Check aliasing with the instruction line and the order of reads and writes. |
| 5–6 h | If the controls pass, vary VI activity in a separate matched pair. Otherwise isolate the smallest failed control. | Test E1 with valid and invalid decoded entries. Freeze the strongest passing console candidate by hour six. Start clean builds immediately. |
| 6–7 h | Re-reduce sealed captures. Compare normal and silent software profiles and both instruction visits. | Run both proof kernels, the standard audit, all 44 cache controls, the fixed mutation sample, the deliberate cases and the smoke suites. Reserve capacity for kernel replay. |
| 7–8 h | Publish a table of predictions, observations, residuals and unresolved counts. Document the next discriminating test. | Audit worker receipts, compare executable bodies and replay paired regressions. Refresh percentages only for a passing digest. Push and verify a fresh checkout. |

## Address experiment

The [original bank contrast](critical-bank.md) measured a reduction of
about 6.89–8.04 clocks under the paired-read assumptions. The [software
phase analysis](critical-service.md) could explain only one of 36 paired
conflict sums by choosing a different initial service phase. The immediate
question is whether previous accesses within a bank predict more than
the bank number alone. The [register drawings](patent-checks.md) motivate
this hypothesis without fixing a retail page size.

1. Start with physical target line `0x00200c40`, D-cache index 196.
   Prime the target itself, then use one separate layout per XOR bit
   13 through 20. Use load offsets 0 and 8. This gives 18 calibration
   images and 54 warm trials. Bits 13–19 vary the tag within a bank.
   Bit 20 supplies the bank contrast. Verify effective addresses against
   installed RAM, code, stack and telemetry before building.
2. Reserve `0x00600d40`, index 212, for validation. Repeat the same
   18 layouts and add bit 22 at both offsets for 20 images and 60 trials.
   Verify each clean prime and dependent request. If the scratch map
   conflicts, choose and freeze a replacement before measuring it.
3. Use [paired endpoints](critical-pair.md), 32 warmups and 2,048
   iterations per visit. Keep marker and load error masks zero. Require
   hot totals of 18,432 on the unchanged measured sequence. Score the
   endpoint padding control in a separate layout. A failed control
   freezes its dependent interpretation. Preserve both raw sums and
   differences against the matching hot reference.
4. Fit only on calibration. Compare absolute errors against the original
   pipeline and a simpler same-bank versus split-bank predictor. Report
   median, maximum and every signed residual by visit. Use the earlier
   ±1,024 summed-clock band for the proposed point prediction. A missed
   band leaves exact timing unresolved. If all same-bank addresses
   behave alike, the sweep cannot identify a page boundary. Do not infer
   a unique page size or arbitration order from that outcome.

Keep timing experiments isolated from default execution. Before any
promotion, require independent replication, complete trace comparisons
and an explanation of the existing Count/Cause and padding discrepancies.

## Proof matrix

Each cell counts LW and SW separately. The five data paths are uncached,
resident hit, clean replacement, invalid replacement and dirty eviction.
The three fetch paths are KSEG1, KSEG0 hit and KSEG0 fill.

| Fetch | Uncached data | Hit | Clean | Invalid | Dirty | Current |
|---|---:|---:|---:|---:|---:|---:|
| KSEG1 | 2 | 2 | 2 | 2 | 2 | 10/10 |
| KSEG0 hit | 2 | 2 | 0 | 0 | 0 | 4/10 |
| KSEG0 fill | 2 | 2 | 0 | 0 | 0 | 4/10 |

Retain the [current preconditions](spec/toplevel.md#conditions) apart
from the fetch restriction being discharged. Keep kernel mode, a halted
RSP, aligned accesses, MI Repeat off, no interrupt and untimed execution.
Use synthetic k = 1 witnesses with no controller input. Include a dirty
victim that overlaps the fetched instruction. The instruction must come
from the pre-writeback bytes and the data refill must see the required
post-writeback memory. Check unrelated lines and architectural frames.

Score a new case only after both kernels accept it and a deliberate
implementation fault produces the predicted wrong observation. Keep
E1 separate from the untimed matrix. Leave N3 and N5 cycle hypotheses
UNPINNED. If the combined proof stalls, release the verified subset with
a count of missing cells and the smallest unresolved obligation.

## Release checklist

Run `make audit`, `make smoke`, `make runner-tests` and the [independent
kernel replay](../tools/verify_cleanroom/README.md) on the frozen tree.
Recompute each denominator, preserve the earlier reports by revision and
publish the evidence behind each new percentage. Have one owner update
the README, goals and validation reports on public main. Verify a clean
fresh checkout, identical local and remote SHAs and zero unaccounted jobs.
If a gate is still running at hour eight, record it as pending and retain
the last passing dashboard. If the console is unavailable, prioritize
proofs and offline experiments and report zero new hardware trials.

## Swarm sizing and evidence

* Recheck ready pods, resource limits, actual reservations, other tenants,
  storage, queue and model availability. Use hardened civilian Kubernetes
  workers on DGX2 only. Reserve builder capacity for clean proofs first.
  Pilot 1, 2, 4 and then larger waves while verified cases per minute rise.
  Cap nested threads. Use the swarm planner with remaining CPU, memory and
  slot budgets. A running pod alone establishes no capacity.
* Compile once per target. Shard native jobs by image digest, mode, layout,
  offset and seed. Give independent reviewers the decoder, arithmetic
  assumptions, missing negative tests and evidence checks. Audit expected IDs
  against receipts, independently replay anomalies and count every unresolved
  shard. Report worker peak, throughput, CPU hours and actual GPU time.
* For a large uniform integer sweep only, benchmark a leased GPU against
  the CPU reference including queue and transfer time. Require bit equality
  including flags. Use dgx.ai and hostlease.py, verify device and expiry,
  and release promptly. No GPU access from DGX2 pods.
* Before each run record ROM SHA-256, commit, dirty diff digest, Expansion
  Pak, reset intent, initial domain, controller domain, exact step cap k,
  assumptions and axioms. Use I_boot for boot probes with no controllers.
  Keep synthetic post-IPL3 tests separate. Upload, enable ROM writes, then
  reset. For these trials use the [warm protocol](count-restore-hardware.md)
  on one NTSC console with 8 MiB and no controller input. Require 92
  ordered records within three seconds, matching dual dumps, a fresh
  echoed nonce, verified reset type and stale-replay rejection. Reject invalid captures. Never pool cold and warm results.
  Use TCP RTSP if available and measure dimensions. Leave retired services off.
* Every report includes actual scope and unresolved count. Freeze dependent
  claims on unexplained differences. Require fail-before/pass-after, stable
  controls, fresh ANTT_CACHE_DIR, antt-core checks and discriminating mutations
  on the exact console tree. Recheck after any source change. Publish incomplete
  gates as pending. Bounded misses do not establish impossibility.
