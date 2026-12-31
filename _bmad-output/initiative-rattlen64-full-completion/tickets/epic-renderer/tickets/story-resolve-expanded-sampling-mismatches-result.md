---
title: "Resolve expanded sampling mismatches"
ticket: 4
interactive: false
review: "none"
status: built
baseline_revision: "0091d7af6ed1d68b3e07af519871b87e374ed70a"
---

# Expanded sampling

The [72-case receipt](../../../../../docs/validation/expanded-sampling.json) matches **56/56 sampling images** on the [frozen inputs](../../../../../tools/renderer_diff/upstream-sampling.json). The nine failing images had 7,878 incorrect bytes before the change. All 16 combiner images still differ by 262,038 bytes in total. Their output hashes are unchanged. The comparison covers all 4,194,304 RDRAM bytes and verifies unchanged logical 4,096-byte TMEM on every submission.

## Verification & AC Proof

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
|---|---|---|---|
| E01-REQ-10 | crates/n64/src/rdp_ops.rt:469, 514, 761, 782, 829, 873 | sampling.py and independent full replay | Copy 32/32, I8 7→8/8, interpolation 6→8/8 and conversion 2→8/8. Both paired axis controls passed before scoring. |
| E01-REQ-11 | tools/renderer_diff/sampling.py:149 | test_sampling.py:42,55 | Removing the input directory preserved all 72 original IDs as blocked. A missing combiner also held the gate open. Wrong suite and conflicting logs failed. |
| E01-REQ-12 | tools/renderer_diff/sampling.py:133 | sampling.py --check, test_sampling.py:22 | Exactly 72 recovered. Sampling 56/56. Combiner one-cycle 0/8 and two-cycle 0/8. Every stream reached END with one SyncFull. |
| INV-1 | tools/renderer_diff/sampling.py:110 | git diff --cached --binary, git rev-parse HEAD | Software only. Worker index diff empty before and after. trueN64, gameReplays and frameZero HEADs remained 144697b, de75582 and d1e9de2. No assets went to the isolated builder. |
| INV-2 | crates/n64/src/rdp_ops.rt:782 | make proof-preflight, cargo-rattle check and cargo-rattle prove --no-cache in crates/n64, check_projection.py | N64 and dependency proof passed on the builder. Static inspection counted 850 functions, 2691 ensures and zero hygiene violations over 12 crates. Five directed red controls caught the prior renderer. Integrated reversible witness and full certification belong to the parent. |
| INV-3 | tools/renderer_diff/sampling.py:35,133 | test_sampling.py:64 and direct join | Missing, repeated and relabeled rows rejected. Independent command, input, output and byte-count checks matched both runs. |
| INV-4 | tools/renderer_diff/sampling.py:44 | sampling.py --check | Zeroing crates_sha256 in a disposable receipt returned 1. Restored file passed. |
| INV-5 | tools/renderer_diff/sampling.py:161 | sampling.py --check | Dropping the last output row returned 1. Original receipt passed again. |
| OKR-1 | tools/renderer_diff/sampling_trace.py:141 | verify_seeded.py, sampling.py, 27 renderer unit tests | R1 retained 20/20 fill, 8/8 seeded draws and 84/84 transfers. All 27 tests passed. The 235 RDP and 24 VI suite names are distinct inventory counts. Full breadth and hidden memory remain open. |

## Reductions

Each of the nine first differences and two trailing coverage errors survived a one-pixel scissor reduction on both runners. Perturbing the predicted source taps changed each isolated pixel and preserved all neighbors. The receipt lists old and new masks, coordinates, weights, source addresses and output bytes. The masks reconstruct geometric coverage from the edge words. The oracle supplies only the visible framebuffer bit.

| Case and pixel | Before | After | Cause |
|---|---|---|---|
| tex-rect-i8-5 (41,6) | df | 7a | The flipped T coordinate remained below the fractional high endpoint. Its relative value was 526 in units of 1/32, previously truncated to 512. |
| interpolation-color-texture-rgba4-2 (183,40) | 739d | 6b5b | The absolute 10.2 comparison retained five more fractional units and sampled TMEM byte 68. |
| Same draw (295,79) | 294b, mask fd | 294a, mask 11 | The right scissor excluded subpixel samples. |
| texture-convert-1cycle-RGBAplain-1 (177,129) | fe21 | 0fff | The interpolated reciprocal reduced T from 26630 to 26629 and moved the tap from byte 80 to 60. |
| texture-convert-1cycle-RGBAplain-6 (5,12) | b001 | 17e3 | Masking the first T row to eight bits moved the tap from byte 4086 to 2038. Filtered neighbors retain the signed row step. |

Two pinned renderer tables agree on 65 reciprocal endpoints. All are nearest integers to 2^20/d for d from 64 through 128 except d = 70, which rounds down to 14979. The independent host check extracted just the three Rust-dialect arithmetic bodies without their contracts. It compared 32,767 positive W values across 65,536 signed coordinates each, plus five controls for every nonpositive W. All 2,147,418,112 positive-W products and 163,845 controls matched. This diagnostic is separate from the Rattle proof and the release runner.

**Recovered failures.** The first candidate left conversion case 6 open. The next corrected the T row. The initial proof attempt could not normalize a quotient involving wrapped additions. The final equivalent contract keeps the exact denominator mask and both 32-bit reductions explicit. Fresh proof passed in 55 steps. The baseline failed clip-4-1, clip-4-2, clip-2-4, before-limit and row-mask. The final runner passed all ten additional synthetic controls, which do not increase the frozen denominator.

## Reproduction

Use Python 3.12.3 and cargo-rattle 0.1.0-preview.3+5e4eded2ac55 on x86_64-linux. Set BASELINE to the qualified [1.1 runner](story-reproduce-seeded-replay-on-a-compliant-build-result.md), CASES to the eight Wave 9 captures, EXTRA to the 72 Wave 10 captures, UPSTREAM to the pinned checkout and TMPDIR to an empty private directory outside the source tree. The pinned ParaLLEl-RDP revision is 1cecd042b2619bc505c12bfdc713808386f2b54d with Angrylion 31bdb1f0a79dd726017a38432540c6b5db0fa117. The archived dual-renderer logs must record agreement. For each suite and iteration the exporter used `--suite "$suite" --range "$i" "$i"`. R2 uses the default XBUS path with a 15-second limit per submission.

Keep the earlier three receipts intact. Their runner and source identities describe the earlier build. Run verify_seeded.py to produce a separate R1 receipt for this candidate. Compare its SHA-256 below before checking it again. Use the exact isolated builder binary for exact receipt checks. Future compiler or source changes require new evidence.

```sh
(cd tools/renderer_diff/replay && cargo-rattle build --release)
runner=tools/renderer_diff/replay/target/release/rdp_reference_replay
python3 -B -m unittest discover -s tools/renderer_diff
python3 -B tools/renderer_diff/verify_seeded.py "$runner" "$CASES" > "$TMPDIR/r1.json"
sha256sum "$TMPDIR/r1.json"
python3 -B tools/renderer_diff/verify_seeded.py "$runner" "$CASES" --check "$TMPDIR/r1.json"
python3 -B tools/renderer_diff/sampling.py "$BASELINE" "$runner" "$EXTRA" --check docs/validation/expanded-sampling.json
python3 -B tools/renderer_diff/check_projection.py "$UPSTREAM"
```

For the detailed R1 diagnostics compare the unchanged oracle sections against fresh submissions. These comparisons supplement the full candidate identity above.

```sh
python3 -B - "$runner" "$CASES" <<'PY'
import json,sys
from pathlib import Path
sys.path.insert(0,'tools/renderer_diff')
import draws,seeded,transfers,verify_seeded
runner,folder=map(Path,sys.argv[1:])
prior=Path('docs/validation')
draw_manifest=json.loads((seeded.HERE/'upstream-texture.json').read_text())
rows=[draws.replay_case(runner,folder,c) for c in draw_manifest['cases']]
verify_seeded.compare(json.loads((prior/'seeded-draws.json').read_text())['cases'],rows)
print('8 detailed draw controls OK')
transfer_manifest=json.loads((seeded.HERE/'upstream-loads.json').read_text())
ram=bytearray(4<<20)
ram[0x200000:0x240000]=bytes(range(256))*1024
expected=json.loads((prior/'seeded-transfers.json').read_text())
rows=[transfers.transfer(runner,c,ram) for c in transfer_manifest['cases']]
verify_seeded.compare(expected['transfers'],rows)
verify_seeded.compare(expected['boundary'],transfers.boundary(runner,ram))
verify_seeded.compare(expected['rectangles'],[transfers.rectangle(runner,op) for op in (36,37)])
print('84 detailed transfer controls, wrap and axes OK')
PY
```

## Evidence identities

Final independent projection, control, R1 and R2 checks ran 2026-12-31 13:00:18–13:01:08 UTC. The isolated index includes baseline_revision plus the ten prerequisite files from 1.2 and 1.3 and these seven source, test and evidence files. It excludes this result and local notes. The full source digest hashes each index-ordered path including NUL followed by the file's 32-byte SHA-256. Tree b2b81f72593c244214ea945ee38b81b5b1a5bc5f passed make source-check with 2,133 entries, no rejections and five policy tests.

| Scope | SHA-256 |
|---|---|
| Full candidate source | 27a96f008ecd62ace7b158bbdc7b33fcad349b826155ec6b1847cee14cbf966d |
| git diff --cached --binary | 66a6d5c106a65ae1d959faccb434be78b1e33f2be75490e48a1474c086cb718a |
| Crates | 306be4642b5647d337148a570e97550b321fda499a0d029d019d7ff90cb25c7c |
| Crates diff | 8f169d669d165abab5571ae1963182259221b04267d6b9ffbbff7fb0b80b764a |
| Baseline release runner | 1aa4f00c3209db8309646cb00ec14d2b3313074c936ec8d9003a4705a20d3b91 |
| Candidate release runner | c437f9b04ac1c83b42a21733e5ed376276994826a006642efbdebe778759febd |
| Capture exporter | 1814ada5f1547329f0189792126d6280d4999e42ca2d5461c306a3a13c5b4e92 |
| Frozen upstream-sampling.json | 630558fd8ace01bd9586a7d1a04ae430a22f2e9fd96d4f1ced120b1a5df64fcd |
| RDP suite list | 5430c430b6a8e3b1afff788396c0acd9cd309117648219cfaeb683189458aea6 |
| VI suite list | 4cde1669b156dd90d7924ff39e60dfb130a22f2cbaa8ed54de4024a22be4a214 |
| Candidate R1 output | 9f03ce0db4d63bf5307d95c989d6269f16066bd0db04360f954bc6425ef8bd96 |
| Candidate R2 receipt | 9f0bb02bbe5d78dde0cfca00b5a3daadd0cb583dea20a1f68d8db9791adf7403 |
| Independent R2 baseline | 86d2a670d8a528f95fde29222fdcc95b1227ecbce0674bd03f04ad707047a02a |
| Independent R2 candidate | a2c04a45ce2c219ccc4923e7fa99da68688834e7645156f5657fba934f1b967c |
| Builder log | c84eef321bf53460c06066bcca5147bd087d76b9fa6c755be9d74c25d47398b3 |
| Preflight, check and proof log | 378ce2d3a02971bb49c7134b86547123d50f90108b89303c7e9572ea72b337c6 |
| Renderer unit log | fd4bc173c4c3311878589b477f0245d170b17b00409a108efcb6e9fe56ee6427 |
| Projection diagnostic binary | 7271858e3973b999fdc40356014de151c2c321740a1e36bb000684209bc4c447 |
| Isolated source-check and hygiene log | 773465c76ca2aa3634104abacf8a70321d83b094fe1e0f6ad10c465cb1ebded7 |
| Host projection, detailed R1, controls, independent R2 and receipt fault log | 55497e1628b446641f0005d63c77f2f14f5c9ae03df1e9cc7ed390561b3e4fe6 |
| Red mask and malformed marker tests | 7549703ec326d2158f4a8585686380774aeec3b840dfd3c1419865901065192b |
| Original contract countermodels | f56a62ad4083ccd22a35c2c1cc9f908e8c1b81a293089860a13884fafafd6efb |

## Review corrections

1. The original I8 trace recorded null masks. The flipped rectangle at (41,6) covers all eight samples in both traces. The geometric test uses both rectangle and scissor bounds. Only RGBA16 checks a visible coverage bit.
2. A malformed runner marker put private stdout into blocked rows. The new tests first failed on both the missing masks and the leaked sentinel. Blocked rows now use only unavailable_input, invalid_submission or runner_error.
3. The old clauses admitted shift zero for all 16,382 middle denominators and projection zero for all 32,767 nonzero unsaturated inputs at W = 1/2. The new constraints specify every positive 15-bit denominator interval and exact doubling of both signs throughout that range of coordinates at W = 1/2. Exhaustive host comparison covers every positive W separately.

**Failed outside this gate.** All 16 combiner rows remain mismatches. **Blocked.** Hidden memory is unavailable in this capture format. No original sampling identity is blocked. **Skipped.** No live hardware or fresh mutation runs. **NOT VERIFIED by this worker.** Pipeline timing, silicon behavior, full-suite breadth, historical witness integration and workspace certification. Emulator agreement is differential evidence.

**Next dependency.** [Story 1.5](story-close-combiner-coverage-and-blending.md) can reuse the 16 named residuals with sampling.py. Run it without --check to report new output hashes after a change. Retain the original receipt and establish an independent hidden-memory round trip before claiming coverage.
