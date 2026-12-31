---
title: "Recover the survivor inventory"
ticket: 1
status: built
interactive: false
review: "none"
baseline_revision: "0091d7af6ed1d68b3e07af519871b87e374ed70a"
---

# Survivor inventory

[Story 4.1](story-recover-the-survivor-inventory.md) · [P1](../../../release-ledger.md#p1--contract-strength) · [Inventory, inputs and replay commands](../../../../../tools/proof_mutation/wave9.md)

The original manifests and logs remain **unverified**. The repository and local archives supplied historical tables and nine names. The independent software reconstruction uses the commits that published the Wave 6 and Wave 9 reports plus the immediate pre-Wave 9 tree. These snapshots may differ from the original uncommitted sources. No holdout was drawn.

## Verification & AC Proof

| ID | Implementation (file:line) | Executed test or command | Observed result |
|---|---|---|---|
| E04-REQ-01 | tools/proof_mutation/wave9_inventory.py:37 | `mutate.py score` on reconstructed ff4a16e | Both controls proved. The worker stream accounts for 80 kills, 23 survivors, 5 invalids, zero equivalent exclusions and zero timeouts by ID. |
| E04-REQ-02 | tools/proof_mutation/wave9.md:3 | `test_same_seed_different_plans` | Original receipts missing. Independent 20261235 worker streams reproduce 78/107 and 77/108 separately. Both controls passed on each tree. The two N64 strata have 9+0 and 9+1 edits. |
| E04-REQ-03 | tools/proof_mutation/wave9_witness.py:95 | `wave9_witness.py --workers 4` and `test_reconstruction` | Twelve crate reports. Twenty-two single edits changed the observed field. RSP E7 preserves all eight VCO bit indices modulo 16. The independent agent review scores 80/102 separately, retaining 80/103 raw. |
| INV-1 | tools/proof_mutation/wave9_witness.py:55 | `git ls-files -s` and coordinator pin comparison | Offline software only. Before staging, both index listings had SHA-256 aaa98f2f2b71b6822c133f44880c9993d4bc98558e5da1ee831bf29b295a9d5a. The main index stayed unchanged. The isolated 2,132-entry listing at review hashed to 6bea8d63b29d6fdb5a84345d598995240290c8f9920196d07c60612311a2a94d before this receipt clarification. Siblings remained at gameReplays de75582, trueN64 144697b (7ca736c) and frameZero d1e9de2. |
| INV-2 | tools/proof_mutation/wave9_witness.py:68 | `git diff HEAD -- crates` and `replay_core.tree_digest` | Zero core diff, SHA-256 1c08085853e1add7e1e6c35656b979d41cf30932fa3458acdc1b1c6ea5c6e989 unchanged. Private access changes only in witness scratch copies. |
| INV-3 | tools/proof_mutation/wave9_inventory.py:49 | `test_relabelled_results`, `test_missing_duplicate_and_bad_base` and `test_witness_receipts` | ID, verdict and witness checks rejected missing, repeated and swapped observations. Timing remains unpinned. |
| INV-4 | tools/proof_mutation/wave9_inventory.py:68 | `wave9_inventory.py --sources "$work"` and `test_cli_fails_closed` | Three regenerated plan hashes and 24 instrumented source hashes matched. Altered manifest digest and wrong tree rejected. The witness stream binds 24 binary hashes and 24 stdout hashes. |
| INV-5 | tools/proof_mutation/test_wave9_inventory.py:115 | `test_cli_fails_closed` | Removing a required receipt from each panel from a copy returned failure with an open gate. Restored copies checked successfully with original provenance still unverified. |
| OKR-4 | tools/proof_mutation/wave9.md:29 | `wave9_inventory.py` | Spent seed only. The 85% threshold and 6/9 minimum remain unmet. N64, RSP and VR4300 also miss 7/9. Fresh scoring and M2–M5 remain open. |

## Evidence

The software builder supplied worker output and binary digests with Rattle 0.1.0-preview.3+5e4eded2ac55. SHA-256 pins for plans and worker output are in [the checker](../../../../../tools/proof_mutation/wave9_inventory.py). The mutation and witness programs used these inputs.

| Input | SHA-256 |
|---|---|
| mutate.py | 0d2c0d5d5f3d41ca01b75bace754e20621d29cf13bc137d73f1ddeb41954307f |
| audit_proofs.py | 7b400e243f66536f5d90e1bd75607e35f0e9c996c7ad1d41fbfafa62b7579698 |
| wave9_witness.py | 970cebe9d3917097dd20bb395cf6ad745bc9a7e2027ffae73cb4866cdae9d404 |
| wave9_witness.rt | 2cf4bc79537abbf1f5f8d469cd6d1a63abc6fd156c2114148fbaa351752e7eb3 |
| lw_sw_witness/Rattle.json | 42d76bb10b4b3acfbb0234af563ce9dde7fc611d1b3c7ec024bd4071e1a1aa4c |
| cargo-rattle | 694aa997f0c80420e71549a0e141e453995bb6bd3992e6ead0ed767a7eadfc28 |
| rattle | 33525ba65db786494e1b135bd06d6937dfe7d22267247e68f6c09980a6676cc5 |
| antt | 57cd7e8b7eb50ec95aedd0ad5a2ce63eaeeac1b39d8dc445d31db278fd6fc7f4 |
| antt-core | 8f017e15895e08973d53e9db8303f9c68d5a62a4532913b826252759c6a6b2b4 |
| 36c3806 workers | 854858fc1699d7ca7aa9ece202b44f05b4faecc1678ab25f093e694434af4db8 |
| 2a0406f workers | aadbb416b155301b5eeabfbb6509083e296cab8a86efdb6a08fe66f2baade619 |
| ff4a16e workers | 7d96b161c1b5f48802acc2ebd09e5f1e4215e20e4b82d2e29a917403fe3c5c5b |
| 36c3806 score | da86e0466e2ab093ff86474046ce70f0403f62f6b18d58de8cd0e9ce5fa14e42 |
| 2a0406f score | 78319cdb3c6459c0c598cb82680463e5bf37600627d18511c59763be294d30a4 |
| ff4a16e raw score | bccd7d9cccaa0c8e0bb9345bdbd18d7cb093a3f54b65dd5e2c4736ec89929922 |
| ff4a16e reviewed score | 660c3f10e46a1dedd2f13cb51c21759172433cd0e9a3cc0ac45f5e1a24c61341 |
| Witness stream | 11bc35f50605aedbb1dd0e85a4df6d93bd1c4e9ced8f8ae81b3ca808377d4e27 |
| Repeat witness stream | a8c671a48989c3bac192b7362f25a834603ef290c272827fa360a50748c7f4da |
| Private witness log | 9cece250954d1f87412d58fe9bc05a415f02c41026f0543ce7da4f9d06e6ecfa |
| Private repeat log | b7360f6c3ee3506ef25b330482ae447bfb984c9ffa1c68bc2158b2bd5188727f |
| Source verification stdout | 4314dcd4b99b77b75b78c3a1904e75bd634ed25debd88d7fbe661ba0b6956769 |
| Private evidence-check log | 3cd87680b90c68abbc56a47654d360611c336fc0abc6ccf139ebba7c02933bf6 |

The software receipts arrived on 2026-12-31 UTC. Witnesses arrived at 12:32:42, ff4a16e proofs at 12:37:00, repeat witnesses at 12:40:23 and the equivalence review at 12:49:34. The 36c3806 and 2a0406f streams arrived at 12:51:42 and 12:53:12. Recomputed scores matched all four score files byte for byte. The three proof commands wrote their results to JSONL and left empty console logs.

The isolated candidate excluding this result file has SHA-256 24eb8a84413064ed393814b35786ac9c27c45fe95b55ac39a2195829ffc5f938. In Git index order, hash the concatenation of each of 2131 paths, a NUL byte and the raw SHA-256 digest of its blob. The self-excluding `git diff --cached --binary HEAD -- tools/proof_mutation` digest is d1b99aa324d33202e6ef3e3d905c212f236ea5507448d26e04e607fe0b70c8b3.

**Passed.** `make evidence-check` passed 254 tests, including 41 mutation tests. `make source-check` accepted all 2132 indexed entries and passed five controls. The repeat checked 24/24 binaries with both hashlib and sha256sum. All IDs, source digests, values and stdout hashes matched the first build.

**Limitations.** All 24 rebuilt binary SHA-256 values differed. The reason remains unresolved. Local `make doctor` failed because Rattle was absent. The software builder ran the dedicated proof and witness jobs. Full certification, platform regression, silicon behavior and state reachability are NOT VERIFIED. No built-in workflow review, hardware or fresh grading.

**Incidental finding.** The first VCH witness used opposite signs and exercised the identical statement on line 439. I replaced it with same-sign inputs for line 447 and reran all 24 builds. A local Rust projection also matched the 24 output hashes. Only the Rattle receipts supply the reported observations.

**Next command.** At a fresh 4.2 baseline run `python3 -B tools/proof_mutation/wave9_inventory.py` before porting the 22 differences. Recheck site context for cache E6, RSP E7 and RDP E5. Keep VCH in the raw score and apply the reviewed exclusion separately.
