---
title: "Reproduce seeded replay on a compliant build"
ticket: "1"
status: built
interactive: false
review: medium
baseline_revision: "308264d715571e8da2891b701be481f8b18d56d5"
---

# Seeded replay qualification

[Story 1.1](story-reproduce-seeded-replay-on-a-compliant-build.md) · [R1](../../../release-ledger.md#r1--renderer-reproduction) · [Receipt](../../../../../docs/validation/seeded-replay.json)

2026-12-31 11:43:56 UTC (receipt). The starting tree included uncommitted texture storage, drawing, loads, the replay CLI and two new manifests. The 62-line command step failed hygiene. I moved its partial-command transition to a contracted helper and removed one duplicate clause. The runner now checks submission and optionally prints the observed DP state. The host checks the full output buffers independently of the pointer.

## Verification & AC Proof

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
|---|---|---|---|
| E01-REQ-01 | tools/renderer_diff/replay/src/main.rt:46 | verify_seeded.py, sync-only stream 2900000000000000 | All 4194304 RDRAM and 4096 logical TMEM bytes survived the asymmetric control and each of eight capture seeds. CURRENT and END both reached 8 with one sync. |
| E01-REQ-02 | tools/renderer_diff/replay/src/main.rt:11 | seeded.py controls and check_seeded_cli.py | RDRAM lengths 4194303 and 4194305 and TMEM lengths 4095 and 4097 each returned the error marker with neither output file. All 12 CLI checks passed. Check stdout because the runner reports errors by marker. |
| E01-REQ-03 | tools/renderer_diff/seeded.py:44 | verify_seeded.py --check | The receipt records both lengths, CURRENT, END, sync count and both SHA-256 values under texture.checks.sync and each capture's sync entry. A fresh run matched. |
| INV-1 | tools/renderer_diff/check_seeded_cli.py:1 | git diff --cached --binary and sibling pin check | Software build and file replay only. Original index diff SHA-256 af79653d4d53b66ab31e2a009764302cd49c0502884964edd0ad126359d37844 unchanged. trueN64 stayed at 144697b with core pin 7ca736c. |
| INV-2 | crates/rdp/src/cmd.rt:380 and tools/lw_sw_witness/prove_repeat_lw.py:59 | make proof-preflight, make audit, witness tests | 12/12 crates, 848/848 functions with postconditions, 2670 postconditions, zero hygiene failures and 25/25 standard mutations rejected. Setting cmd_busy false in the extracted helper failed its return proof with exit 101. Both new reversible transitions passed reconstruction. |
| INV-3 | tools/renderer_diff/seeded.py:80 | renderer tests and both platform runs | Missing, duplicate and relabeled cases rejected. Each mode matched 5088/5088 records across 55 packs. VNULL model checks retained the accumulator in both profiles and modes. Mode ownership and variable brackets stay unchanged. |
| INV-4 | tools/renderer_diff/verify_seeded.py:21 | independent SHA-256 recomputation and --check with altered crates_sha256 | Matched the executable, ten source and fixture inputs, 32 capture inputs and 24 capture output hashes. An all-zero source digest failed. |
| INV-5 | tools/renderer_diff/verify_seeded.py:30 | --check on a disposable receipt without transfers | Rejected. Original receipt remained intact. Unit checks also rejected absent draw or fill evidence and a Boolean sync count. |
| OKR-1 | tools/renderer_diff/verify_seeded.py:36 | R1 reproduction below | Unseeded fill 20/20, copy 4/4, one-cycle 4/4 and transfers 84/84. Broader suites and hidden-state coverage remain open. |
| independent 24-bit counter | tools/rdp_smoke/src/main.rt:55 | make smoke | RDP 6/6 including 0xFF123456 read as 0x123456 and counter clear preserving both texture sentinels. All 13 smoke suites passed. |
| exactly one detected last-bit fault | tools/renderer_diff/seeded.py:62 | seeded.py controls | One differing byte at offset 4194303, 255 to 254. |
| 14538 differing fb4 bytes | tools/renderer_diff/seeded.py:95 | copy-16bpp-fb4-0 | Sync alone differed from the drawn oracle at 14538 bytes. Actual draw differed at zero. |

## Reproduce

Set CASES to the eight original Wave 9 captures. Use the binary below for exact receipt comparison. A different build needs its own reviewed receipt. The verifier runs the CLI controls, fill, seeded draw and load suites. It applies 10 seconds per fill and 15 seconds per seeded invocation. The captures use paraLLEl-RDP 1cecd042b2619bc505c12bfdc713808386f2b54d and Angrylion 31bdb1f0a79dd726017a38432540c6b5db0fa117. Compare logical TMEM after reversing each four-byte word. Leave RDRAM lanes unchanged.

```sh
python3 -B -m unittest discover -s tools/renderer_diff
(cd tools/renderer_diff/replay && cargo-rattle build --release)
runner=tools/renderer_diff/replay/target/release/rdp_reference_replay
python3 -B tools/renderer_diff/verify_seeded.py "$runner" "$CASES" --check docs/validation/seeded-replay.json
```

The software builder supplied Rattle and ANTT 0.1.0-preview.3+5e4eded2ac55. Local cargo-rattle was unavailable. The ignored x86_64 Linux executable is installed at the runner path. Keep raw logs outside Git in scratch run seeded.vlpHN4D1.

| SHA-256 scope | Value |
|---|---|
| Crates before split | 04c702891ad4cf25fffcba67353d2ad32d62bf5cb82b6e357d85752b701d76b1 |
| Crates after split | 1c08085853e1add7e1e6c35656b979d41cf30932fa3458acdc1b1c6ea5c6e989 |
| git diff --binary HEAD -- crates | 7e8efc511b4c8224bc2b3b13be6a1f9d501b4e22717e627c2fa84ba2af0f598b |
| Replay binary | 1aa4f00c3209db8309646cb00ec14d2b3313074c936ec8d9003a4705a20d3b91 |
| Seeded receipt | f73c93d74f10209966e213cfef9fd3be0b7073a0ff3be6d15f64e218f94200e8 |
| Platform binary | 1f3b83665f0f5ddd82f788336351fb4d268b56ea54159c796ec8e93a7657ca58 |

## Review

Medium independent two-pass review covered core contracts, CLI callers, scoring, witness transitions, patch application and timing dispatch. No rejected findings. Review caught an auxiliary streaming receipt generated from the main harness directory. I discarded it and reran from the isolated overlap-lane tree with its actual runner source. The primary receipt uses the main tree throughout.

**Passed.** Six renderer unit tests, workspace check, smoke, proof preflight, clean-room audit, 8591 boundary checks with eight negative controls, 21/21 directed RDP kills (zero survivors, equivalent, invalid or timeout), reversible witness tests, platform regressions and model VNULL checks. The direct RDP panel used two positive bases separately. I repaired the historical RDP verifier's Wave 5 cutoff by using the existing digest-checked version chain. The standalone evidence check initially found an obsolete function count. The refreshed [console audit](../../../../../docs/validation/console-audit.json) records 9245 modules per kernel, including the 1564 logic subset. [Dependency coverage](../../../../../docs/validation/dependency-coverage.json) used builder Maraca 0.1.12 in place of 0.1.17 and returned strict public 402/402 and used functional 29/29.

**Timing controls.** The current overlay first failed to apply around the changed PIF code. After refreshing that context, all four replays failed compilation on a removed unshaded_triangle call. The overlay now shares the exact six draw branches between immediate and streaming execution and refreshes live XBUS DMEM before fetching. It leaves the release core timing unchanged. The overlap-lane diagnostic used a scratch replay host with pipeline_timing enabled, checked busy with zero submission progress at arm and ticked 1044 times. All R1 outputs matched. Its source SHA-256 is b1143e6dbc5f9371f0e65c72800a97cd87c0b62abe832a62ced569e8b6d989de, binary af32cee92c8a6fcce3eefad1ec09de69721541ac7a06d9880610c32d440c0e23 and corrected scratch receipt 29227f20c255a6053a6d7ad176d5e71348cd3f93552b9e75762b084482b204ca. TANDEM_CHECKS passed 9/9, DEVCHECKS 2/2 and DEVCHECKS2 8/8.

**Failed separately.** Experimental VIBUS matched 0/24 groups. For address 8192 at tick 2904 without refresh the blank endpoint was 3051 versus 3060. All 24 blank endpoints were nine ticks early. A 308264d control with only overlay context and triangle call compatibility repairs reproduced every row. No expected value changed. The historical VI schedule tool also cannot apply the baseline or revised overlay to 71740da. Its diagnostic remains blocked. The optional historical dp-retirement patch conflicts with both lane trees. Reconcile these experiments before using them for timing claims.

**Unrun and open.** No hardware, fresh holdout, full RDP breadth, release-wide timing mutation panel or downstream certification. The current timing generator lists 11 edits. Positive bases cannot count as kills. Proof replay checks the specified contracts. It does not establish silicon equivalence or executable correctness. Keep every release gate open pending its own evidence.

## Proof receipts and handoff

Run `python3 -B tools/verify_cleanroom/replay_core.py --out cert -j 24` in each fresh tree with no prior cert directory. The software builder used separate caches and both kernels at 500000000 steps. For the [four experimental variants](../../../../../docs/validation/wave4-timing-replay.json) apply tandem.patch, then drain.patch for wait and lane.patch for lane, restricted to crates. Each replay checked 9288 modules per kernel. Each experimental inventory has 874/882 annotated functions. The remaining eight keep the corresponding contract coverage gate open.

Three parallel reviewers checked dispatch, variant tests and the ledger. Four concurrent CPU jobs ran on the project builder with 24 jobs each. The main replay took 974.89 seconds and the slowest variant took 951.28 seconds. No GPU or household runners participated. No single-worker speedup was measured.

Rerun `make evidence-check` after integration. Use the exact R1 command above before [locking the copy and one-cycle cases](story-lock-copy-and-one-cycle-results.md). Retain the untracked renderer sources and manifests with this candidate. Changes to the executable or sources require a new receipt.

**Final checks.** make evidence-check passed, including exact reconstruction of all four variants. I compared both raw kernel reports with the input counts for all 59 roots in each of five builds. The swarm ledger accounted for all ten assigned units. Its scope excludes the failed VI experiment. The isolated index passed make source-check with 2113 entries, zero rejected and five policy tests. The SHA-256 of the binary Git diff from 308264d for crates, renderer_diff, rdp_smoke, lw_sw_witness, rdp_contracts.py and tandem.patch is aff329e7e925f4fd5fc90c0a1381f63bcd7f0aa5c64950a4622f016bbdd66ac2. The original index is unchanged.
