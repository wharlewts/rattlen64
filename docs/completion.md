# Completing RattleN64

**Release remains open.** The target is a deterministic model whose observable traces agree with an independent specification, supported by console measurements, repeatable software results and downstream replay. The [27 stories](../_bmad-output/initiative-rattlen64-full-completion/initiative-rattlen64-full-completion.md#execution-order) own 81 requirements. The [release ledger](../_bmad-output/initiative-rattlen64-full-completion/release-ledger.md) defines the scoring rules and commands. Keep every inherited gate, including unresolved diagnostics, in the release inventory.

## Execution order

1. **Review the transport before extending rendering.** Independently reproduce [story 1.1](../_bmad-output/initiative-rattlen64-full-completion/tickets/epic-renderer/tickets/story-reproduce-seeded-replay-on-a-compliant-build-result.md). Verify the four invalid lengths, one-bit fault and fb4 no-op control. After acceptance, run story 1.2 to lock the eight draws. Verify all 84 transfers and flipped rectangles. Recover the 72 expanded inputs before comparing the earlier 47 matches. Reduce each mismatch to a general hardware rule. Freeze the complete upstream RDP and VI inventories and check untouched bytes and hidden state.
2. **Start independent investigations now.** In separate workspaces run 2.1 (first DK64 divergence), 3.1 (active versus empty scanout), 4.1 (mutation survivors) and 6.1 (input library). Follow the dependencies in each epic. Preserve a minimal failing example, a negative control and the first passing revision. Keep commercial inputs private. Require all 317 titles active and clean separately. Report changing frames and consumed input independently.
3. **Resolve timing before composing proofs.** Reproduce the nine-tick VIBUS discrepancy against the control. Test timing hypotheses on disjoint observations. Keep variable warm-reset brackets unpinned. The timing adjudication, native EEPROM latency and M3 validation need independent records. Use authorized offline records only. Missing evidence blocks these gates. Review MIPS III reference functions with a person, prove CPU and device transitions, then prove timed step preservation and trace induction from every supported reset. See the [theorem scope](spec/toplevel.md).
4. **Freeze one candidate.** Repair eight missing postconditions per experimental variant. Reconcile the eleven directed timing edits with the thirteen required kills. Positive bases do not count. Integrate reviewed changes, retain reversible witness transitions, then freeze the source, tools, strata, scoring rules and budgets before drawing the single unseen panel. Preserve all 108 draws. Report raw and reviewed outcomes and require both the overall and per-crate targets. Never reroll a failed panel.
5. **Reproduce and decide.** Run stories 5.1 and 5.2 in parallel with clean caches for all five trees and separate default and pipeline scores. Reconcile the core in 5.3. Independently verify the exact pin in disposable consumers and compare input cursors, polls, memory, frames and cycles across two cold runs and checkpoint restore. Repeat the final join including consumers. A failed, missing, skipped, pending or disputed required observation keeps the release open. Record any repair on a new candidate and rerun affected gates.

## Offline validation

```sh
make completion-tests
make completion-check
```

The first command tests the checker with synthetic data. CI runs it through `make evidence-check`. The second also checks the Git index, verifies archived evidence, reconstructs the four timing trees, counts distinct proposed edits and checks the private release bundle. Expect a nonzero exit on today's tree. A test of the checker can pass while the product remains incomplete.

Before a release run, build a clean checkout of the intended revision. Run every command in R1 through G3 of the ledger, retaining each raw result, including failures. The checker reads evidence offline. It never runs hardware, generates a holdout, accepts a ticket, or publishes a release.

## Evidence handoff

Keep the bundle outside Git. Freeze expected identities independently of observed results. Have a reviewer check the complete case inventory against the ledger, including historical regressions, all oracle classes, tool versions, modes and budgets. Record its SHA-256 separately **before** collecting results. For a late-bound holdout, freeze the protocol first and bind the one generated manifest before grading.

```sh
RELEASE_BUNDLE="$BUNDLE" PLAN_SHA256="$REVIEWED_PLAN_HASH" make completion-check
```

Use the following files. All digests are lowercase SHA-256. Use the crates digest from the audited main tree as the common candidate ID. Store each derived tree's actual digest, overlay sequence and replay receipts in its evidence.

| File | Required content |
|---|---|
| `plan.json` | Object with `crates_sha256` and a nonempty `cases` array. Each row has five identity strings (`gate`, `suite`, `case`, `mode`, `oracle`), `binary_sha256`, `input_sha256` and a list of `requirements` from the owning stories. |
| `results.json` | Object with `crates_sha256`, `plan_sha256` and a `cases` array. Repeat each identity and both binary and input digests. Include row-level `crates_sha256`, `status`, `evidence_sha256` and the observations below. Only adjudicated `pass` clears a row. |
| `objects/<sha256>` | The exact nonempty binary, input or evidence file with that digest. For manual checks bind the verifier and reviewed input record. Preserve logs, UTC, flags, tool versions, source and output hashes, original oracle, raw outcome, adjudication and reviewer in the evidence. |

Use the [checker’s exact suite names, modes and minimum counts](../tools/completion/check.py). Add all remaining ledger cases to the frozen inventory. The floors guard against truncation and do not define the full workload. One unique ID per case is required. Use the same IDs in both platform modes.

- **R1 and R2** use identical plan and result `outputs` objects for fill, copy, one-cycle, transfer and expanded cases. Include full-buffer SHA-256 values for `rdram`, `tmem` (except unseeded fill) and every applicable hidden output. Preserve byte comparisons separately.
- **T1** suites listed in the checker use frozen nonnegative integer `minimum` and `maximum` bounds and an integer `observed` value in the same units. Set both bounds equal for exact checks. Keep signed residuals, variable observations and individual traces in the supporting report.
- **C1 commercial** uses a unique title ID with plan `stimulus` equal to `stream` (62) or `attract` (255). Report integer `vi`, `sp`, `rdp`, `exception0` and Boolean `stall`. Streams also need positive `polls` and `samples`.
- **P1 holdout** uses one proof-mode summary per crate with integer `killed`, `survived`, `equivalent`, `invalid` and `timeout`. Preserve individual verdicts and equivalence reviews. Require ≥85% killed among killed plus survived, ≥6/9 per crate and ≥7/9 for n64, rsp and vr4300.
- **P2 theorem** uses four proof-mode IDs M2 through M5. Attach the independent specification, disjoint warm and cold records, transition proofs and reachable trace proof. Index the actual measurements separately.
- **D1 playback** requires positive integer `polls`, `samples`, `vi` and at least two `distinct_frames`. For **D1 restore**, freeze a nonempty `checkpoints` list of unique IDs. Results need a `continuations` object with `cold1`, `cold2` and `restored` maps keyed by those IDs. Each state records integer `cycle`, `polls`, `cursor` plus `state_sha256`, `memory_sha256` and `frame_sha256`. All three runs must agree at every checkpoint.

**Acceptance boundary.** The checker verifies the join, file hashes and selected numerical invariants. It cannot establish that the plan included every upstream case, that a human review was independent, or that an opaque log supports its verdict. The release owner must reproduce suite-specific checks, inspect adjudications and sign off the final ledger. A green preflight alone never certifies hardware equivalence.
