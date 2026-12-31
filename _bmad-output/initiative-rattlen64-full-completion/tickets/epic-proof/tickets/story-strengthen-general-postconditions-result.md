---
title: "Strengthen general postconditions"
ticket: 2
status: built
interactive: false
review: none
baseline_revision: "0091d7af6ed1d68b3e07af519871b87e374ed70a"
---

# Directed contract checks

The frozen comparison uses the staged renderer tree `d18ff495604f4c000c101db76248fe042aabfe5f`
plus the [reviewed inventory](../../../../../tools/proof_mutation/wave9.md). Both controls
proved on each tree. The 22 historical edits with distinguishing observations all
survived before hardening. All 22 witnessed edits failed their proofs after hardening, with zero invalid edits and zero timeouts. Only the separately reviewed VCH equivalence
stays outside the directed set. No new sample was drawn. The unseen release test stays open.

## Verification & AC Proof

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
|---|---|---|---|
| E04-REQ-04 | Owners below | [Directed runs](../../../../../tools/proof_mutation/strengthening/README.md#reprove) | All 22 witnessed edits failed their proofs after hardening, with zero invalid edits and zero timeouts. |
| E04-REQ-05 | `tools/proof_mutation/check_strengthening.py`, executable projection | `check_strengthening.py --sources "$work"` | Both projections match including all 49 input requirements. The changed-requirement test detects an added restriction. |
| E04-REQ-06 | [Plans and streams](../../../../../tools/proof_mutation/strengthening/) | `mutate.py score` on both streams and source check | 0 executable source bytes changed. 2691 → 2724 ensures declarations including supporting contracts. |
| INV-1 | [Synthetic inputs](../../../../../tools/proof_mutation/wave9_witness.rt) | Software proof jobs and local comparisons | Empty ROM examples. No hardware or sibling changes. Worktree index unchanged. |
| INV-2 | [Fresh proof](../../../../../tools/proof_mutation/strengthening/full-proof.txt) | `make proof-preflight`, `cargo-rattle check`, `cargo-rattle prove --no-cache`, `audit_static_hygiene` | Preflight passed. 55 proof steps across N64 and ten dependencies. History passed separately. 850 functions in 12 console crates. Maximum 60 lines and 26 arms. Zero hygiene violations. |
| INV-3 | `check_strengthening.py`, plan and result checks | `check_strengthening.py --sources "$work"` | All 22 site identities and five-line contexts matched. Two unmodified controls per tree. |
| INV-4 | `check_strengthening.py`, source checks | `test_strengthening` | Rejected wrong source digest, different edit, changed stream and duplicate ID. |
| INV-5 | `test_strengthening.py`, missing stream | Remove after stream from temporary copy | Missing evidence rejected. |
| OKR-4 | [Release ledger](../../../release-ledger.md#p1--contract-strength) | Directed verification only | Unseen panel and general transition proofs NOT VERIFIED. |

## Covered outputs

Paths below start at `crates/<crate>/src/`. Suffixes follow the
[spent plan](../../../../../tools/proof_mutation/strengthening/before.json).
The helper contracts and loop invariants support these 22 checks.

| Crate | Witness IDs | Functions and guarantees |
|---|---|---|
| n64 | E1, E2, E3, E8 | `rsp_ops.rt:151` in-bounds bytes of one DMA row starting at DMEM address zero, `rdp_ops.rt:313` RDRAM after an unclipped in-bounds single-pixel 32-bit fill with field filtering off, `mem.rt:567` live DMEM word entirely inside the first 4 KiB bank, `pipeline.rt:167` same-bank service counter for active video, no fill, idle ports and halted RSP. Timing is unpinned. |
| rsp | E2, E3, E8, E9 | `valu.rt:349` VCL lane zero for a valid destination, VCO bits 0 and 8 set and clear respectively, VCE bit 0 set and sum ≤ 65536, `vls.rt:504` base-zero LHV first lane with nonnegative offset and element zero, `lib.rt:86` reset outside a delay slot, `scalar.rt:219` XORI nonzero destination. |
| vr4300 | E1, E2, E5 | `mem.rt:299` SDR first byte at offset zero in a fully resident RDRAM doubleword, `alu.rt:197` DSUB nonzero destination and overflow, `lib.rt:304` delay-slot clearing for KSEG0/1 RAM fetches of store opcodes 40–46. |
| bus | E1, E2, E3 | `regs.rt:940` DP freeze clear command 4, `regs.rt:832` SP interrupt-on-break set command 256, `lib.rt:310` physical PIF RAM reads. |
| cache | E1, E6 | `ops.rt:151` D-cache hit writeback-invalidate clears valid, `ops.rt:33` I-cache hit-invalidate with tag mismatch leaves cache unchanged. |
| cop0_tlb | E6 | `translate.rt:207` valid kernel XKPHYS direct mapping and cache attribute. |
| rdp | E5 | `lib.rt:304` an unfrozen one-word buffer submission with valid START consumes the end latch, including a partial command. The original zero command distinguished current-pointer advancement. |
| pif | E1, E3, E8 | `controller.rt:47,154` in-bounds bytes from mapped Pak blocks and acknowledgement of well-formed reads with controller and Pak present, `cic.rt:141` reflected CRC-32 over bytes 64–4095. |
| vi_ai | E8 | `ai.rt:371` DMA enable from the AI control low bit. |

## Supporting checks

Each [helper ID](../../../../../tools/proof_mutation/strengthening/helpers.json) is
`helper-` followed by its function name. The checker joins the 22 historical edits
and 12 helper faults to the 34 functions whose contracts changed. DSUB extends
an existing clause, so the net increase in `ensures` declarations is 33.
All 12 helper defects failed their proofs with zero invalid edits or timeouts. The unmodified N64 and history controls both passed. These controls were scored separately.

| Historical ID | Supporting function and injected error |
|---|---|
| n64-E1 | `sync_dma_readback` clears a DMEM byte during register mirroring. |
| n64-E2 | `rdp_write_fill_pixel` clears the low nibble in the 32-bit pixel. |
| n64-E8 | `tick_rcp`, `tick_timers` and `stall` each clear the service counter independently. `service` wraps at 1501. |
| rdp-E5 | `write_mmio_word` writes a zero END. `step_dp` removes one command from the budget. `step_dp_bounded` restores the end latch. `step_one_cmd` skips completion at equality. |
| rsp-E3 | `load_packed` masks out the low shift bit. |
| vr4300-E5 | `exec_op_high` creates a delay slot after SDR. |

## Receipt

Frozen 2026-12-31 13:13:51 UTC. At 13:24:02 UTC the source comparison, preflight, all three score checks and 18 host-side tests passed. The [replay commands](../../../../../tools/proof_mutation/strengthening/README.md)
use isolated caches, six threads for the integrated proof and five workers with
five threads each and 900 seconds per proof for directed mutations.
Each directed run reported the same tool digests. All digests below are SHA-256.

| Artifact | Digest |
|---|---|
| Before console | `306be4642b5647d337148a570e97550b321fda499a0d029d019d7ff90cb25c7c` |
| After console | `833bf7c94fa3ada82e6b4709760e4719e851f60ab13de9f2817e95b2a63ca4dc` |
| `git diff --binary -- crates` against staged source | `8018725b0bac8c5aacaa1bd341429bb887e859bab4c186999d0f900caa85cc58` |
| Console executable projection, both trees | `291b1d249652f207e6d18b0a6ca3ddae2f3ad47f2bda29fc56692eb1a1f2c3ca` |
| Raw integrated proof log | `e751ca860105825a55fad652bf8d34f7ce39ea16870cbffe2825ed39b65695b4` |
| `mutate.py` | `0d2c0d5d5f3d41ca01b75bace754e20621d29cf13bc137d73f1ddeb41954307f` |
| `cargo-rattle` | `694aa997f0c80420e71549a0e141e453995bb6bd3992e6ead0ed767a7eadfc28` |
| `rattle` | `33525ba65db786494e1b135bd06d6937dfe7d22267247e68f6c09980a6676cc5` |
| `antt` | `57cd7e8b7eb50ec95aedd0ad5a2ce63eaeeac1b39d8dc445d31db278fd6fc7f4` |
| `antt-core` | `8f017e15895e08973d53e9db8303f9c68d5a62a4532913b826252759c6a6b2b4` |

### Runner comparison

The coordinator also built both runners before and after. I compared the supplied
`.text` sections byte for byte. Each pair differed at 15 bytes in the upper halves
of 15 `movabs` immediates. The low halves and destination registers matched.
The coordinator traced these to source locations in 14 bounds checks and one
failed operator. Binary identity therefore remains open. The executable source
comparison above excludes only `ensures` and ghost declarations.

| Runner | Tree | ELF SHA-256 | `.text` SHA-256 |
|---|---|---|---|
| `rom_runner` | Before | `c19dbed190896204fc2e971a8863447b7cbfc424ff59a64d8b7587aa83e24b79` | `6b4df966649ffec63c949248ca20183285a52213a8836b28ed4de94af7112cc1` |
| `nemu64_runner` | Before | `2e90ddcba6effa59f59d35ddbd7604468c63f903720a488471b97e447f1bbdae` | `4a1facf421011147be15f40cb45a14f6fa13e7242c04463ea529bb34751f9d6d` |
| `rom_runner` | After | `382c8d5ae04f8b8190c185c676cd3a9937d2cf035a8607595822403783f782f9` | `68b84c0c7238a6c7d960ea8bfed51a5c0f4cd61789e7a952b5bd77bef810c843` |
| `nemu64_runner` | After | `69d0c3c0d9a2c5bcfeb37aad996af283439f46c2f93982f0ebd74187b0bb0be9` | `d00dd57367592da510f22ba3aed17b7a7620db840321dc91ba0284b37ab67f0b` |

The 43 changed core and experiment files excluding this result hash to
`40661e8ffc3f6e62a9b5ea168d27a2c8e8a3f55bc302b0c01fbe9732b0c535a7`
in sorted repository path order with a NUL after each path and each file.
The combined patch hashes to `3f4342d7f109d3ab273aa57df339fcce46861e25a36525a26ebe961f78ddf4fa`.
It appends sorted new-file diffs for the ten experiment files to the core diff.

The [checker](../../../../../tools/proof_mutation/check_strengthening.py) pins the three plans,
three raw streams and the sanitized proof log. Early development runs had failed
obligations and invalid proof field references. The frozen proof supersedes them.
Independent kernel replay, the reversible transition, source-policy checks on the
integrated index and full regressions remain with integration. Recheck the archived
comparison after recording both transitions, then run the release matrix.
