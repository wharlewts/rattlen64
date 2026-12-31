---
title: "Lock copy and one cycle results"
ticket: "2"
status: built
interactive: false
review: "none"
baseline_revision: "0091d7af6ed1d68b3e07af519871b87e374ed70a"
---

# Seeded draw controls

[Story 1.2](story-lock-copy-and-one-cycle-results.md) · [R1](../../../release-ledger.md#r1--renderer-reproduction) · [Draw receipt](../../../../../docs/validation/seeded-draws.json) · [Qualification](../../../../../docs/validation/seeded-replay.json)

The default XBUS replay matched all eight dual-renderer captures on 2026-12-31 at 12:34:52 UTC. The receipt records the exact ParaLLEl-RDP and Angrylion revisions. No core or qualification file changed.

## Verification & AC Proof

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
|---|---|---|---|
| E01-REQ-04 | tools/renderer_diff/draws.py:176 | draws.py --check | Matched every byte of each 4194304-byte image. All eight sync-only controls preserved both buffers. Every draw reached END with one sync and unchanged 4096-byte logical TMEM. |
| E01-REQ-05 | tools/renderer_diff/draws.py:148 | test_draws.py and disposable replay_case fault | Crossing 65536 and final-byte spans passed. The original input hash rejected an altered oracle. With a separate scratch hash for that fault, the real replay found three mismatches and reported the first span [26398,26400), expected feed, actual 4045. The third mismatch was byte 4194303. |
| E01-REQ-06 | tools/renderer_diff/draws.py:208 | draws.py and independent direct CLI replays | All four copy and four textured rows contain commands, initial raw and logical seeds, expected RAM and actual submission hashes. |
| INV-1 | tools/renderer_diff/draws.py:85 | local file replay, git diff --cached --binary, sha256sum | Software only. The initial worker index diff was empty. Review used an isolated index. trueN64 HEAD remained 144697b830358e4594532036b0e49dca9452e10d and PIN.json SHA-256 remained b63d3b8390a8008a3656ebd0530a2f8b22d2bd55e1b680bc4298964d83394f3a. |
| INV-2 | tools/renderer_diff/draws.py:195 | git diff HEAD -- crates and independent tree hash | No core changes. Console SHA-256 remained 1c08085853e1add7e1e6c35656b979d41cf30932fa3458acdc1b1c6ea5c6e989. |
| INV-3 | tools/renderer_diff/draws.py:57 | renderer unit tests and draws.py --check | Missing, duplicate, relabeled, wrong-cycle and load cases rejected. One copy rectangle and three triangles, two one-cycle rectangles and two triangles. |
| INV-4 | tools/renderer_diff/draws.py:195 | independent scratch verification and --check | Rehashed the executable, console, replay and diagnostic sources, manifests, 32 capture inputs and original, complemented, clipped and perturbed outputs. All matched. All-zero crates digest in a disposable receipt failed with exit 1. |
| INV-5 | tools/renderer_diff/draws.py:229 | --check after removing cases[0].first_write from a copy | Exit 1. The untouched receipt verified again. |
| OKR-1 | tools/renderer_diff/draws.py:208 | full verify_seeded.replay plus exact historical comparison | Fill 20/20, copy 4/4, textured 4/4, transfers 84/84. Broader rendering remains open. |
| First write | tools/renderer_diff/first_texel.py:91 | complemented seed and scissor controls | All eight clipped outputs matched the expected subset in full. Perturbing the addressed texels changed all seven sampled pixels. FB4 still wrote zero after inverting all TMEM. |
| Packed neighbors | tools/renderer_diff/draws.py:41 | test_packed_neighbors_and_odd_row and first_write | Preserved the adjacent nibble during the 4-bit texture perturbation. FB4 changed 14538 bytes across 14606 writes. Adjacent span bytes remained 32 and 67 hex. |

## Reading the trace

Ruling: Reconstruct the first sample in host diagnostics - the qualified executable exports buffers only - this cannot establish internal event timing or hidden coverage.

These opaque streams each have one forward primitive. A second run complements every initial RAM byte. Equal output bytes across runs locate writes even when the original byte already matched. Preserved bytes must follow their respective seeds. The first contiguous run gives a half-open span. The clip keeps this span for copy and one pixel for one-cycle. A single-pixel copy clip can exclude fractional triangle edges. The captured full image remains the oracle throughout.

Each first_write record includes framebuffer position, byte mask, tile words, S and T in units of 1/32, masked tap coordinates, logical TMEM offsets, raw texels and weights out of 32. Coverage bit i denotes the i-th staggered sample in row order. Copy bypasses coverage. The FB4 path has no source tap. For example, the conversion triangle at (184,28) sampled tile 0 at (0,0), logical byte 8, texel 289f hex. Its reconstructed mask 57 hex has five samples. Both visible bytes were written as 7c0b. The perturbed result was 703d.

## Reproduce

Use Python 3.12.3, the existing qualified Rattle and ANTT preview.3+5e4eded2ac55 build from [1.1](story-reproduce-seeded-replay-on-a-compliant-build-result.md), a private TMPDIR and CASES pointing to the eight original captures. Set runner to the qualified rdp_reference_replay binary. The limits remain 10 seconds per fill and 15 seconds per seeded invocation.

```sh
python3 -B -m unittest discover -s tools/renderer_diff
python3 -B tools/renderer_diff/verify_seeded.py "$runner" "$CASES" --check docs/validation/seeded-replay.json
python3 -B tools/renderer_diff/draws.py "$runner" "$CASES" --check docs/validation/seeded-draws.json
```

| SHA-256 scope | Value |
|---|---|
| Qualified runner | 1aa4f00c3209db8309646cb00ec14d2b3313074c936ec8d9003a4705a20d3b91 |
| Draw receipt | 804e00c211b10231b21df14c7f920e01b4a9a4afb280e2389f73e1579663012f |
| Isolated git diff --cached --binary for renderer tools and draw receipt | 073ad9dd64dc8c9082cb270bd9e9745ed9ca6b905052fa52f95b1b3138f1a696 |
| Scratch draws.keh3LnQc, verify.log | 2dfa801b832785493a1376f4f492f9fed928701b734865e78f1351c40f6e658d |
| Scratch draws.keh3LnQc, fault3.log | c677aaa8a3ff7ccdc66ab325036dee402b4b6730f66a05c274396da7c5fdae64 |

A future candidate needs separate qualification. In an isolated candidate tree run verify_seeded.py without --check into a new file. Independently review its source and executable provenance, unchanged manifests, controls and outputs. In a separate candidate copy of draws.py bind QUALIFICATION and its literal SHA-256 to that reviewed file, retaining both identity comparisons and the full replay. Generate a distinct candidate draw receipt and verify it with --check. Review the diagnostic source diff and new receipt before using them. Keep both historical receipts and the original verifier intact.

**Next dependency.** [Story 1.3](story-verify-transfers-and-flipped-rectangles.md) can rerun these controls before testing its independent asymmetric flip vectors. No input here exercises opcode 0x25. No flip, hidden-bit, pipeline, proof, silicon or release certification claim follows from these results.

**Passed.** Renderer unit tests 14/14, both receipt checks, make evidence-check and make source-check with an isolated index and five policy tests. The disposable controls failed as expected. No unresolved failures or blocked checks in this panel. **Skipped.** New runner build, since the task requires the exact qualified binary and cargo-rattle was unavailable. **NOT VERIFIED.** Expanded suites, hidden memory, hardware, fresh proof and release-wide checks.

**Review correction.** test_fb4_perturbation_preserves_both_bytes initially failed because changing only the second clipped byte from 00 to 01 escaped detection. The no-tap control now compares all 4194304 bytes with the clipped output. All 13 tests passed after the fix. The new receipt differs only in the draws.py source hash.

**Second review correction.** test_replay_faults reproduced eight reporting failures through a controlled executable. It now passes for RDRAM-only faults, simultaneous RDRAM and TMEM faults, and extra or truncated bytes in either buffer during seed and draw. The diagnostic reads both files from the same submission before checking either. Failures include case, phase, total differing bytes per buffer and the first contiguous mismatch in each affected buffer. An empty hex string denotes bytes missing on that side. The independent qualification still uses the pinned seeded.py. Only the diagnostic hash changed in the refreshed receipt.
