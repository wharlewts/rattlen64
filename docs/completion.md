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

Before a release run, build a clean checkout of the intended revision. Run every command in R1 through G3 of the ledger, retaining each raw result, including failures. The checker reads evidence offline. It never runs hardware, chooses a holdout seed, accepts a ticket, or publishes a release.

## Evidence handoff

Keep the bundle outside Git. Freeze expected identities independently of observed results. Have a reviewer check the complete case inventory against the ledger, including historical regressions, all oracle classes, tool versions, modes and budgets. Record its SHA-256 separately **before** collecting results. For a late-bound holdout, freeze the protocol first and bind the one generated manifest before grading.

```sh
RELEASE_BUNDLE="$BUNDLE" PLAN_SHA256="$REVIEWED_PLAN_HASH" make completion-check
```

Use the following files. All digests are lowercase SHA-256. Use the crates digest from the audited main tree as the common candidate ID. Store each derived tree's actual digest, overlay sequence and replay receipts in its evidence.

| File | Required content |
|---|---|
| `plan.json` | Object with `crates_sha256`, `commercial_plan_sha256` and a nonempty `cases` array. Each row has five identity strings (`gate`, `suite`, `case`, `mode`, `oracle`), a nonempty command array `argv`, `binary_sha256`, `input_sha256`, `provenance_sha256` and a list of `requirements` from the owning stories. |
| `results.json` | Object with `crates_sha256`, `plan_sha256` and a `cases` array. Repeat each identity, command and all three row digests. Include row-level `crates_sha256`, `status`, `evidence_sha256` and the observations below. Only adjudicated `pass` clears a row. |
| `objects/<sha256>` | The exact nonempty binary, input, provenance, measured output or evidence file with that digest. For manual checks bind the verifier and reviewed input record. Preserve logs, UTC, flags, tool versions, source and output hashes, original oracle, raw outcome, adjudication and reviewer in the evidence. |

Use the [checker’s exact suite names, modes and minimum counts](../tools/completion/check.py). Add all remaining ledger cases to the frozen inventory. The floors guard against truncation and do not define the full workload. Each case ID may appear once per gate, suite and mode. Both platform modes must use the same IDs, input hashes and oracle classes. Preserve their separate expectations and results. `argv` lists the executable and arguments as nonempty strings. Use the same symbolic paths in both records. Bind a provenance file recording revision, toolchain, oracle versions, flags and budget.

For rows without a specialized observation below, provide a frozen `expected_sha256` and matching `observed_sha256` for the measured output in `objects/`. For a predeclared numeric interval, supply the same bounds and observation fields as T1 instead. Mixing digest and interval declarations for one measurement fails the join. Preserve variable outcomes as ranges only where an independent oracle supplies bounds. Keep unpinned observations in the supporting evidence. A status alone cannot clear a row.

### Renderer inventory

Use the exact IDs and digests returned by [`inventories.renderer()`](../tools/completion/inventories.py). For each `(suite, case)` the first dictionary is the input descriptor. Store its UTF-8 JSON in `objects/` with sorted keys, two-space indentation and one final newline, using [`commercial_sweep.encoded`](../tools/commercial_sweep/__init__.py). Its digest is `input_sha256`. The second dictionary is `outputs`, identical in the plan and measured result. Store the bytes for each digest in both dictionaries in `objects/`. Keep the raw replay reports and independent byte comparisons as evidence.

* **R1** retains 20 fills, four copy, four one-cycle and 84 transfers. Use the original fill and texture case names and unprefixed transfer IDs. Preserve the original logical transfer TMEM digest. The transfer DPC digest covers the captured commands before the harness appends SyncFull.
* **R2 expanded** covers all 445 [frozen captures](../tools/renderer_diff/upstream-hidden.json) across 235 RDP suites. The checker joins all 72 historical expanded cases to that inventory. Retain separate scores for those 72 and the complete inventory. The 24 VI suite names remain a separate inventory. Bind DPC, initial RDRAM, TMEM and hidden RAM. Require all three final outputs, result `different_bytes` with integer zero for each of `rdram`, `tmem`, `hidden`, and integer `hidden_different_bits` equal to zero. For R2 and R1 texture cases use capture byte order for TMEM. Convert logical output back by index XOR 3 before hashing. Never substitute a raw hash for a logical TMEM hash in [the replay report](../tools/renderer_diff/hidden_score.py).

Use the same [hidden score report](../tools/renderer_diff/hidden_score.py) as `evidence_sha256` for every expanded row. Store the original generator receipt under its reported digest. The checker verifies reference revisions, the frozen inventory and every generator request outcome. The checker independently reconstructs the expected runner and helper identities, sync, one-bit and rejection controls, raw-to-logical TMEM conversion, command stream including appended transfer SyncFull, chunk boundaries, all initial and final hashes, zero differences and totals. Review the generator receipt, raw dual-renderer logs and provenance separately.

### Commercial inventory

Use the [private sweep](../tools/commercial_sweep/README.md) on the frozen revision. Under the private bundle’s `commercial/` make the original `fleet/`, `pads/`, `roms/`, `runner`, `build.log` and sweep output `batch/` available. Use the same Python version and scoped Git state. Freeze the digest of `batch/plan.json` in `commercial_plan_sha256` before controls. The checker reconstructs the plan from the original inputs, parses the 20M and full logs, compares prefixes and checks each receipt and the report. Keep the original batch layout including `.lock` and `attempts/`. The checker takes a shared read lock, rejects linked phase directories or report files and rechecks inventory and plan after reading the receipts. It never launches the runner.

Use the exact slug as `case`, the sweep runner as binary and the full receipt’s symbolic `argv`. Store the full `receipt.json` as evidence and its `identity` dictionary encoded with the same sorted JSON convention as the input object. Use `stimulus` equal to `stream` for 62 TAS entries or `attract` for 255 neutral entries. Copy [`commercial_fields(receipt)`](../tools/completion/inventories.py) into each result. This includes cycles, VI, SP, RDP, stall, exception-0 count, polls, P1 reads, reads with data, consumed samples, distinct frames and strict gameplay. Require active and clean independently for all titles and positive verified consumption per stream. Static frames can score clean. Report strict gameplay and partial consumption separately.

### G2 platform

Freeze one row per [host assertion](../tests/hw_probes/run.py) per mode. Use the 55 groups and 5,088 words returned by [`platform_records.inventory()`](../tools/completion/platform_records.py), including preflights. Set `case` to `<group>-<decimal ID>-<zero-based index>`, for example `next_ai-1124-0`, and `oracle` to `run.EXPECTED`. Use the integer prediction as plan `expected` and the measured integer word as result `observed`. Do not add ranges or digest measurements.

Use the same runner binary in both modes and the exact [Makefile](../Makefile) argument list `platform_records.COMMAND`, appending `--pipeline` only for pipeline. For each group store a sorted JSON object with the visible and silent profile names as keys and their original ROM SHA-256 values as strings. For example, the names for `next_ai` are `next_ai` and `next_ai-silent`. Use the same encoding as renderer inputs and use this object's digest for `input_sha256` in both modes.

Set `effective_controllers` to `neutral channel 0, no Pak` in every platform plan and result row. The [host command](../tests/hw_probes/run.py#L346-L351) omits `--no-controller`, so the [runner](../tools/nemu64_runner/src/main.rt#L132) retains the [PIF power-on defaults](../crates/pif/src/lib.rt#L139) for every profile. Preserve the original receipt's `controllers` label verbatim. It reads `neutral channel 0, no Pak` for SI profiles and `none` elsewhere. The legacy `none` label does not indicate a disconnected controller. The checker validates the declared configuration against command defaults. The log does not independently measure which controllers were connected.

Use one shared `evidence_sha256` for a JSON object keyed by `default` and `pipeline`. Each mode maps all 110 profile names to arrays of four strings in order.

1. SHA-256 of the native `<profile>.json` receipt
2. SHA-256 of the raw `<profile>.log` stdout
3. SHA-256 of the original `<profile>.z64` before nonce insertion
4. Session nonce as 16 lowercase hexadecimal digits

Store all referenced files in `objects/`. The checker re-decodes all 220 logs, checks distinct nonces, cold 8 MiB configuration, step budget, timing marker, checkpoint prefixes and native receipt contents, then compares both observers and every assertion. The checker never executes the runner. Independently verify the runner build, image provenance, actual commands and exit codes. The native receipts do not establish those facts.

### G2 pipeline-test

Use the [native matrix](../tools/external_suites/systemtest_matrix.py) and the unmodified `quick` group only. Freeze exactly 6,395 `G2` / `pipeline-test` / `pipeline` rows with `oracle` equal to `n64-systemtest/f53165dafa82e8fccf516527f797e8a7a9e4988d`. Store the pinned `all-quick.z64` privately as `input_sha256` (`b2e4c04c46bf1ea230e91c17345893a1a588bdf6f0047d76bb8e132f812d8899`). Use `["nemu64_runner","all-quick.z64","2000000000","--pipeline"]` for `argv`.

1. Independently review the source inventory, including argument variants. Freeze a JSON object with a nonempty `reviewer`, the independently determined integer `cic_seed` for the pinned image, a `cases` map from each unique plan ID to its category and a `registrations` list of the complete ordered guest lines beginning with `Running `, excluding line endings. Preserve repeated registrations. Use an independent reference for this list. Never derive case IDs from totals. Require Base 4,746, Timing 1,630, Cycle 9, CP0-hazards 5 and Poorly-understood-quirk 5. Add only `category` to the common plan and result row fields.
2. Build with `cargo-rattle build --release` in `tools/nemu64_runner`. Store the runner, original build log and reviewed JSON in `objects/`. Freeze the JSON returned by [pipeline_records.provenance](../tools/completion/pipeline_records.py) as the shared `provenance_sha256`. Its arguments are the candidate crates digest, runner digest, review object digest, toolchain version string and build log digest. The matrix command uses symbolic directories `roms` and `matrix`. Retain the exact commands, revision and UTC privately.
3. Run `make pipeline-test GROUP=quick SYSTEMTEST_ROMS="$SYSTEMTEST_ROMS"` on that candidate. Check that the rebuilt runner still matches the frozen digest. Preserve the original `summary.json` and the entire merged stdout and stderr in `all-quick.log` from the reported matrix directory. Bind both as objects. Use one shared JSON receipt for `evidence_sha256` with `provenance_sha256`, integer `exit_code` zero for the matrix, `summary_sha256` and `log_sha256`.

The checker reruns the native outcome parser offline and compares the report, registrations, five zero-failure totals and single final EMUX exit. It recomputes the [IPL3 CRC-32 and seed](../crates/pif/src/cic.rt#L141-L175) from image bytes `0x40..0x1000` and requires the reviewed seed and the terminal `cic_seed` to match. Retain the native `controllers` label `none`. The runner defaults to a neutral controller on channel 0 with no Pak. Result `status` records the category verdict for each reviewed member. The guest summary cannot establish 6,395 individually observed IDs. Independently check membership, review independence, build provenance and capture completeness before sign-off.

### T1 PI DMA

Freeze exactly 24,512 `T1` / `pi` / `pipeline` cases for `rasky-pi-dma/fea460b063f6f3069c67ff8c6c200455f2224db0` as `oracle`. Use IDs from `ram-780-rom-0-size-1` to `ram-7fe-rom-0-size-383`. RAM offsets use lowercase hex in steps of two. The sole ROM offset is zero relative to `counter.dat`. Sizes use decimal bytes without padding. Use the pinned [PI ROM](../tools/external_suites/generate_manifest.py) as `input_sha256`. Concatenate that revision’s 64 `data/pidma_ram*_rom0.log` files in increasing RAM order into a private object with SHA-256 `b665612dfb2301053e9d1ca5d7d9651a87004cd4934050ac45857e4d7f00d11c`. The [reader](../tools/completion/pi_records.py) extracts the original Count limits and post-transfer addresses from each 1,040-byte record.

Use the unchanged production runner for `binary_sha256`. Prepare a disposable observer with `python3 -B tools/completion/pi_stage.py OUT` in a new external directory. Build its `tools/nemu64_runner` with the same toolchain and flags. Keep both binaries in `objects/` and pin the distinct `observer_sha256` in plan and results. Record both builds, the stage script hash and actual commands in the shared provenance. The observer logs PI DMA starts and guest Count reads to stderr in decimal as `PI step dram_addr cart_addr raw_length` and `COUNT step pc_low32 value`. Steps are zero-based. It earns no proof credit.

Keep the PI staging code isolated so a change to another observer’s copy rules cannot change the frozen build inputs. Set `PI_FIXTURE` to the absolute path of the pinned upstream checkout, and `NATIVE` and `OBSERVER` to the absolute paths of the frozen binaries. Run from the repository root. Use a separate opt-in manifest to preserve the published suite inventory. The suite report retains only a tail, so run the production binary directly as well.

```sh
set -eu
capture=$(mktemp -d)
rom="$capture/tests/external_suites/roms/rasky-pi-dma/pi_dma_test.z64"
mkdir -p "$(dirname "$rom")"
cp "$PI_FIXTURE/pi_dma_test.z64" "$rom"
python3 -B tools/external_suites/generate_manifest.py \
  --rattlen64-root "$capture" --out "$capture/manifest.json"
sha256sum "$NATIVE" "$OBSERVER" "$rom" "$capture/manifest.json" > "$capture/inputs.sha256"
python3 -B tools/external_suites/run_external_suites.py \
  --manifest "$capture/manifest.json" --suite rasky-pi-dma --pipeline \
  --nemu-runner "$NATIVE" --workers 1 --timeout 1800 --json-out "$capture/pipeline.json"
native_exit=0
"$NATIVE" "$rom" 1000000000 --pipeline \
  > "$capture/native.stdout" 2> "$capture/native.stderr" || native_exit=$?
observer_exit=0
"$OBSERVER" "$rom" 1000000000 --pipeline \
  > "$capture/observer.stdout" 2> "$capture/observer.stderr" || observer_exit=$?
printf 'native_exit=%s\nobserver_exit=%s\n' "$native_exit" "$observer_exit" > "$capture/exits"
sha256sum -c "$capture/inputs.sha256"
test "$native_exit" -eq 0
test "$observer_exit" -eq 0
test ! -s "$capture/native.stderr"
cmp "$capture/native.stdout" "$capture/observer.stdout"
sha256sum "$capture/pipeline.json" "$capture/native.stdout" "$capture/observer.stderr"
```

Compare both binary hashes and the ROM hash to the frozen plan. Match the production runner and manifest to `nemu_runner_sha256` and `manifest_sha256` in `pipeline.json`. Match the ROM and direct stdout to the sole result’s `rom_sha256` and `stdout_sha256`. Keep the entire capture directory private.

Use symbolic `argv` of `["nemu64_runner","pi_dma_test.z64","1000000000","--pipeline"]`. All cases share one `evidence_sha256` JSON receipt with these fields.

- Repeat `crates_sha256`, `binary_sha256`, `observer_sha256`, `input_sha256`, `provenance_sha256` and `argv`. For `observer_argv` replace only the executable with `pi_observer`.
- Record integer `native_exit` and `observer_exit`, both zero. Use the SHA-256 of empty bytes as `native_stderr_sha256` and preserve the empty stream privately outside the object store.
- Run the native external suite with `--suite rasky-pi-dma --pipeline`. Store the unmodified report as `native_report_sha256` and its referenced manifest as a private object. The checker joins the manifest, runner, budget, status, log hash and parsed result.
- Store both complete stdout streams under their matching `native_stdout_sha256` and `observer_stdout_sha256`, including the pipeline marker and budget endpoint. Store the raw observer stderr under `trace_sha256`. The checker reruns the [native verdict parser](../tools/external_suites/run_external_suites.py) offline. Independently verify actual builds, exits and capture provenance.
- Include integer `outside_raw` counting observed means outside the unexpanded hardware ranges. Report this count separately from failures against the guest tolerance and the plan bounds.

The guest prints numerical times only for failures. `SUCCESS` alone cannot supply observations. For each case the checker requires four ordered DMA starts, each followed by two guest Count reads, then an eight-byte length-only transfer at the archived post-transfer addresses. The measured reads are at `0x800116fc` and `0x80011708` around the wait call in the pinned guest. The first immediately follows the length store. With interrupts disabled, the call and its delay slot, eight instructions in the wait routine and the second read require 11 steps from the first read. Each extra poll adds four steps. Reads at other PCs between transfers do not contribute. The integer mean of four unsigned Count differences must equal `observed`, satisfy the frozen T1 bounds and stay within the guest’s 10% tolerance around the hardware range. Keep the default-mode eight-error cutoff separately. It leaves the remaining timing comparisons unknown.

### P1 holdout

Use one `holdout` case per native crate, in `proof` mode with oracle `proof-mutation`. All twelve rows share the same symbolic [COMMAND](../tools/completion/holdout_records.py), `cargo-rattle` binary, provenance, input and evidence. Keep the following objects under their exact byte digests.

1. Before choosing the seed, freeze the JSON returned by [protocol(source, binary)](../tools/completion/holdout_records.py) as `provenance_sha256`. Supply the audited candidate and prover binary hashes. The protocol also records the mutation tool’s distinct source digest, which includes the entire crates directory outside target trees. Store the exact generator and scanner files under the hashes in the protocol. Preserve the original freeze, UTC, revision, tool versions and seed history for independent review.
2. Use one new seed after freeze. Preserve the original [native plan](../tools/proof_mutation/mutate.py) as `native.json`. Bind its existing edits to the frozen sources from the repository root with the command below. The [binder](../tools/completion/bind_holdout.py) replays the supplied plan in memory, adds `worker_sha256` and writes a new execution copy. It refuses to overwrite existing files. It also works on historical inputs for offline checks. Binding does not certify seed eligibility.

   ```sh
   python3 -B tools/completion/bind_holdout.py --crates crates --plan "$RUN_DIR/native.json" --out "$RUN_DIR/plan.json"
   ```

   Independently verify the printed SHA-256 and pin the execution copy’s exact digest as `input_sha256` in the reviewed bundle plan **before mutation jobs start**. Use that copy for both run and score. This activates native worker bindings, including the two controls. The checker compares every generated field and worker digest. It requires E1 through E9 per crate, with no unannotated draws on the fully annotated candidate.

3. Use a shared JSON receipt as `evidence_sha256`. Repeat the execution copy’s hash as `plan_sha256`, and include `binary_sha256`, `provenance_sha256`, a nonempty `reviewer`, `results_sha256` for the original worker JSONL and `equivalent_sha256` for the separate reviewed ID-to-reason JSON object. Use `{}` when no survivor is equivalent. Retain the raw and reviewed score reports, including both contract strata and denominators.
4. Record the reviewed integer counts `killed`, `survived`, `equivalent`, `invalid` and `timeout` on each result row. Include a `raw` object with the same five counts before adjudication. Both scores must reach 85% killed among killed plus survived, with ≥6 kills per nine draws in every crate and ≥7 in n64, rsp and vr4300. Invalid draws never earn credit. Timeouts keep the gate open.

The checker requires both unmodified controls to pass, checks dependent N64 coverage and validates diagnostics before recomputing all 108 verdicts. Only raw survivors with nonempty reviewed reasons can become equivalent. The checker rejects known spent seeds. Independently verify chronology, seed custody, proof execution and equivalence reasoning. Retain a failed panel without replacement.

### Other observations

- **T1** suites listed in the checker use frozen nonnegative integer `minimum` and `maximum` bounds and a nonnegative integer `observed` value in the same units, except that `bit-13` and `bit-20` contrasts allow signed integers for both bounds and the observation. Set both bounds equal for exact checks. Keep signed residuals, variable observations and individual traces in the supporting report.
- **P2 theorem** uses four proof-mode IDs M2 through M5 with Boolean `proved` true. Attach the independent specification, disjoint warm and cold records, transition proofs and reachable trace proof. Index the actual measurements separately.
- **G1** uses the [standard mutation IDs](../tools/verify_cleanroom/audit_proofs.py) and `timing-01` through `timing-13` with result `verdict` equal to `killed`. For standard mutations include Boolean `killed` true and integer `exit_code` 101. Use the same original private `audit_report.json` as `evidence_sha256` for all standard rows. The checker repeats static hygiene on this candidate, checks kit and kernel results, reconciles each crate’s proof result and rebuilds the complete audit summary. Skipped mutations keep the gate open even if the requested checks passed. The checker joins each ID, crate, source file, function, invariant and description to its audit ledger entry. It requires all 25 proof kills, integer exit 101, the prover verdict and a matching diagnostic excerpt. Preserve per-tree targets, baselines and rejection logs in evidence. For M24 the audit producer checks the grind expression and the failed instruction witness (55 or 63). The receipt retains only the diagnostic header. Excerpts omit surrounding diagnostics and the full proof context. Independently review original logs and verify the audited source and toolchain before sign-off.
- **G2 vnull** uses the [silicon observations](validation/vnull-silicon-replay.json) in both modes. Use `<stage>-<zero-based index>` for each ID, with the original hexadecimal word as plan `expected` and matching result `observed`.
- **G3 independent-review** requires a nonempty `reviewer` and zero integer counts for `open` and `disputed`.
- **D1 playback** requires positive integer `polls`, `samples`, `vi` and at least two `distinct_frames`. Consumed samples may not exceed polls. For **D1 restore**, freeze a nonempty `checkpoints` list of unique IDs. Results need a `continuations` object with `cold1`, `cold2` and `restored` maps keyed by those IDs. Each state records integer `cycle`, `polls`, `cursor` plus `state_sha256`, `memory_sha256` and `frame_sha256`. All three runs must agree at every checkpoint.

**Acceptance boundary.** The checker verifies the join, file hashes and selected numerical invariants. It cannot establish that the plan included every upstream case, that a human review was independent, or that an opaque log supports its verdict. The release owner must reproduce suite-specific checks, inspect adjudications and sign off the final ledger. A green preflight alone never certifies hardware equivalence.
