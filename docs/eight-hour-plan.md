# Eight hours on N64 timing and cache correctness

Start the clock at dispatch. This is a proposal, not a run report. Use public
`wharlewts/rattlen64` main for all integration, tests, tooling and reports.
One coordinator commits reviewed changes. Workers return patches against an
immutable snapshot in isolated scratch directories. Never publish ROMs,
savestates, private telemetry, operator details or credentials.

## Goal and baseline

By hour eight, deliver a reproducible masked Count/Cause case with a held-out
silicon prediction, plus independently checked cache contracts. Aim for one
timing correction and eight cache postconditions. A repeatable counterexample
with two distinguishable predictions is a useful result even if the correction
fails. Keep unresolved behavior out of the default model.

At public revision `642df37ad334baa9517521a32fd1514de94f3324` the
[function inventory](validation/console-functions.csv) counts 384 of 791
functions with postconditions. The [audit](validation/console-audit.json)
covers 255 of 389 strict dependency names and all 28 reported called names.
These are source counts, not silicon results. Recount at dispatch. Start with
the four read and four write widths in `crates/cache/src/dcache.rt` ending
in `_vi`. Prove byte order, address selection and preservation of unaffected
bytes under explicit alignment, mapping and cache-state preconditions.
Start with a resident line. Track misses and dirty eviction separately.
Keep denominators separate and reject vacuous or tautological contracts.

## Schedule

| Elapsed | Single console operator | DGX workers and coordinator |
|---|---|---|
| 0–1 h | Verify idle and acquire exclusive lock. Qualify telemetry with positive, corrupt and replay controls. | Pin main, tools, inputs and runner. Start clean baseline proof. Reproduce the current masked failure in both execution modes. Pilot one proof, timer shard and replay shard. |
| 1–2 h | Build handwritten MIPS pairs differing only in mask or Compare write spacing. Verify machine words and silent controls. | Compare delayed IP7 assertion, delayed acknowledgement and interrupt sampling. Record predicted Count, Cause.IP7 and handler entry per case before capture. Assign cache reads and writes to separate owners. |
| 2–3 h | Run three warm repeats per calibration image in rotated order with a known control between batches. | Sweep offsets 2–27 across three layouts in the [boundary driver](timer-boundary.md) as a separate diagnostic. Minimize the first masked divergence by instruction and cycle. Check read contracts against swapped lanes. |
| 3–4 h | Repeat unstable cells with observer disabled or relocated. Preserve all attempts. | Rank surviving hypotheses by distinct predictions. Freeze candidate and reserve unseen spacings and instruction orders. Check store contracts against wrong-byte and adjacent-byte mutations. |
| 4–5 h | Collect three warm repeats per reserved image. Run independent cold trials only with verified power control and reset class. | Score frozen predictions once. Test both runner modes and unrelated interrupts. Integrate passing contracts and tests. Keep any surviving timing edit isolated until all gates pass. |
| 5–6 h | Recheck the smallest disagreement with a fresh nonce and control. Release device if no experiment distinguishes candidates. | Freeze source digest. Start fresh full proofs, independent kernel replays, mutation controls, paired external inventory, smoke and system tests. Start earlier if pilot duration requires it. |
| 6–7 h | Audit reset classes, identities and duplicate captures. | Compare per-case output and framebuffer hashes at identical horizons. Reproduce every changed row. Retry only missing or transiently failed shards. |
| 7–8 h | Seal private evidence and release lock. | Audit receipts, recount contracts, publish sanitized evidence and unresolved cases on main. Verify remote SHA, free resources and record the next discriminating test. |

The historical boundary image tests a different question from the masked
failure. Never use its guest formula as a hardware oracle. If the failure
cannot be reproduced, compare pinned runner, reset and input differences
before fitting timing. If hypotheses tie, publish the tie and next probe.
If a held-out case fails, retire it as a holdout and leave timing UNPINNED.
If the lab is busy or invalid, redirect workers to proof mutations, cache
miss controls and offline trace minimization. Make no new hardware claim.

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
  reset. Require echoed random host nonce, increasing sequence and observed
  reset type. Reject invalid captures. Never pool cold and warm results.
  Use TCP RTSP if available and measure dimensions. Leave retired services off.
* Every report includes actual scope and unresolved count. Freeze dependent
  claims on unexplained differences. Require fail-before/pass-after, stable
  controls, fresh ANTT_CACHE_DIR, antt-core checks and discriminating mutations
  on the exact console tree. Recheck after any source change. Publish incomplete
  gates as pending. Bounded misses do not establish impossibility.
