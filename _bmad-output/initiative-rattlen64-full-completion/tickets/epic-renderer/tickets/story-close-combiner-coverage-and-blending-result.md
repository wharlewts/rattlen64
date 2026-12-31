---
title: "Close combiner coverage and blending"
ticket: 5
interactive: false
review: "none"
status: built
baseline_revision: "0091d7af6ed1d68b3e07af519871b87e374ed70a"
---

# Combiner, coverage and blending

The default model matched **445/445 frozen RDP cases** across 235 suites.
There were zero differing bytes on all three memory planes and zero
differing hidden bits. The [family table and reproduction commands](../../../../../docs/validation/hidden-rdp-replay.md)
accompany the [per-case receipt](../../../../../docs/validation/hidden-rdp-replay.json).
The historical 72 cases matched 72/72, including 8/8 one-cycle and 8/8
two-cycle combiner cases.

## Verification & AC Proof

| ID | Implementation | Executed check | Observation |
|---|---|---|---|
| E01-REQ-13 | crates/n64/src/rdp_color.rt lines 127, 140, 238 and rdp_ops.rt lines 1014, 1343, 1473 | hidden_score.py and repeat with --check | All three output memories matched byte for byte. Blender 10/10, coverage 8/8, color on coverage 1/1, rasterization 5/5. No unsupported or omitted rows. |
| E01-REQ-14 | crates/bus/src/lib.rt lines 173, 180 and tools/renderer_diff/hidden_score.py line 114 | Sync-only identity, altered last bit, six malformed seeds, test_failed_controls_stop_before_draws | Exactly one hidden bit differed at physical halfword 2097151. Both visible memories were identical. Failed controls prevented grading. |
| E01-REQ-15 | tools/renderer_diff/hidden_score.py lines 99, 146, 177 | Per-case and family comparison | 445 pairs of full RDRAM hashes, 445 TMEM pairs and 445 hidden pairs. 34 nonzero initial hidden buffers and 290 changed. Retained all 12 cases that changed no memory. |
| INV-1 | tools/renderer_diff/replay/src/main.rt lines 12, 62 | git diff --cached --binary and sibling git rev-parse HEAD | Software only. No worker staging. The integrator staged the first candidate before review. The reviewed staged diff was d2d0f9b7f9088c4eaaa64939c22deb4939eb85a28a66969cc8eb988de3609674. trueN64, gameReplays and frameZero remained at 144697b, de75582 and d1e9de2. |
| INV-2 | crates/n64/proofs/Invariants.antt, crates/n64/src/rdp_ops.rt and crates/rdp/src/cmd.rt | make proof-preflight, cargo-rattle check and prove in crates/n64, audit_static_hygiene | Passed. The library proof reused 33 steps. Static checks counted 893 functions, 2805 ensures, 49 requires and zero hygiene violations in 12 crates. Five independent address controls passed. The release integrator owns the reversible witness. |
| INV-3 | tools/renderer_diff/hidden_score.py lines 61, 177 | Full ordered ID comparison and independent stream decoding | Removing, duplicating or relabeling a row raised an error. Both long streams matched all 233 and 47 batch reports respectively. |
| INV-4 | tools/renderer_diff/hidden_score.py line 22 | Zeroed requested core digest and compared two independent reports | Wrong digest rejected. The two reports and the repeat were byte-identical. |
| INV-5 | tools/renderer_diff/verify_seeded.py line 30 | Removed controls and removed a row in separate copies, followed by original comparison | Both rejected. Original matched. A missing generator receipt also stopped intake before grading. |
| OKR-1 | tools/renderer_diff/test_hidden_score.py and check_seeded_cli.py | Renderer tests and legacy command-line controls | 39 tests and seeded controls passed. RDP sampling evidence only. |

## Failure witness and disposition

In the [prior run](../../../../../docs/validation/expanded-sampling.json),
`combiner-1cycle-0` reached current and end 288 with one SyncFull yet
left the initial RDRAM unchanged. It differed at 45,004 bytes starting at
offset 29,676. The expected halfword there was `03e7`. The current run wrote
it and matched full RDRAM SHA-256
`866fbf7a5a80a68e13d1980046f184f7361c0c6e9759b0d0a2d4bc4f018a8203`.
The [historical survey](../../../../../docs/validation/hidden-rdp-oracle.md)
had 177 exact visible cases, 266 different, two outside the former XBUS
length limit and no independent hidden comparisons.

The model decodes combiner selectors, preserves signed feedback until
clamping and uses edge samples, shade and depth derivatives to compute
pixel writes. It stores coverage and low depth bits by physical halfword.
The texture path separates source transfer width from destination layout,
applies coordinate gradients and LOD, and reads ahead into valid spans.
The runner submits whole commands through the XBUS ring and records actual
current, end and sync count. No scene or suite identifier enters the core.

The proof checks include neutral combiner terms, clamp intervals, coverage
destination modes, blending bypass, aligned span starts, bounded hidden
reads and masked writes that preserve visible RDRAM and ROM. They do not
prove full pixel equivalence. The deterministic noise policy follows the
software generator. Silicon behavior remains unadjudicated.

## Review corrections

The original 445 samples missed three defects. The [directed controls](../../../../../docs/validation/hidden-rdp-replay.md#command-and-combiner-controls)
failed six of eight checks before the repair. All eight passed afterward.

* At rdp_ops.rt line 1303 the depth port returns zero outside physical RDRAM. Changing DMEM from zero to all ones no longer changes the last 12 pixels of a 16-pixel draw crossing the device boundary.
* At rdp_color.rt lines 124 and 133 the second combiner stage swaps both RGB and alpha inputs. One-cycle TEXEL1 still reads ahead.
* At rdp_ops.rt line 1061 the model captures the current triangle before writing any pixels. RDRAM and XBUS agree over the entire visible and hidden buffers even when color writes overwrite the command's shade, texture or depth coefficients.

All 445 comparisons and six families within the earlier 72-case panel
were unchanged after the fixes. Only the recorded build identity changed.

## Earlier regressions

The release integrator independently checked 112/112 normalized outputs
on this build, including 20 fills, eight seeded draws and 84 transfers.
The archived 72 visible cases also matched with exact TMEM. The full
inventory includes 144 transfers, flipped rectangles and the longer streams.
Broader graphics diagnostics, overlay compatibility and historical witness
integration are tracked separately by the release integrator.

## Run identity

The first worker run on 2026-12-31 lasted from 13:39:55 through 13:40:58 UTC.
The repeat with `--check` ran from 13:41:22 through 13:42:09 UTC.
The builder used cargo-rattle 0.1.0-preview.3+5e4eded2ac55 with the release
profile. The [capture manifest](../../../../../tools/renderer_diff/upstream-hidden.json)
binds seven inputs and outputs per case. The candidate receipt binds the
runner manifest, runner source, diagnostic sources and generator receipt.

| Item | SHA-256 |
|---|---|
| Crates | c4c09c72170249123b5d0fd85b1631b377deefd319a6fe8d839fff9a733a7372 |
| Initial worker model and replay diff including rdp_color.rt | c144ee8d3246f41ec45cd89cb9afd9a85110833d38e9503f758d15aa5f55ff8e |
| Review correction to the staged core | e78760dde4f9c794bdbe4d2f5396372bc1049957967d619544affb498db02190 |
| Release runner | 265e7c88ba03a42e09cf294d4edd18dab9af5b2734d2a0afb6353fee879856dd |
| Build log | 9e7be9b4d2041c6e441754ce7061e01a8a89fc2f35aa9dad5030dd1f838d9ba1 |
| Library check and proof log | 0f19ff6fe8c0e64e907f354d01513cfea0edb5744ae18f9d9e87ed24862fe9f0 |
| Independent 112-case regression | ab08e2c4892d49150b68d7f4383abf04b98c6304d5b60e611805472bcda3de92 |
| Independent 72-case regression | 60a6abcee0178fe221fd39e59beb753a1966adf184cd1b101e20e9f28bb1b350 |
| Full result and repeat | 6f8e16a540cb3a451c77d38aaecfb8ff924506deaad918aaf544d5d6ab095170 |
| Repeat summary | c5a35e18bc7707dcd872728d96c27e4da03d6f5903392a41ee1d5a0191b14cd4 |
| Independent control and receipt fault log | 43f885493a17e940c8b34223eb1471080dae4546f8bc2089bb70749a1f52c29e |

**Failed during development.** The earlier visible-only run and preliminary
candidates missed pixels. The static scanner interpreted nested tuple
projections as floating-point literals. Binding the inner tuple by name
preserved all three signed bounds and cleared the six findings. The final
run repeated the full comparison after that change.

**Blocked rows.** None. **Skipped.** Physical execution and new mutations.
**Unrun by this worker.** Silicon checks, VI outputs, pipeline timing,
unselected generator iterations and workspace certification. The legacy
unshaded triangle fast path, some texture width combinations and the
rectangle path retain restrictions outside the measured inventory.

**Next command.** After integration rerun the [recorded comparison](../../../../../docs/validation/hidden-rdp-replay.md#repeat-the-comparison)
against the same export with `--check docs/validation/hidden-rdp-replay.json`.
A changed source or runner requires a fresh receipt. Retain the recorded
one for comparison.
