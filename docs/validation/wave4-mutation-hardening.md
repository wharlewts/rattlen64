# Wave 4 contract hardening

The follow-up adds 11 postconditions to the certified Wave 4 model in
`rsp`, `n64`, and `vr4300`. The changes cover vector carry and compare
state, RSP control and single-step results, selected MMIO and unaligned
store results, and VR4300 arithmetic and load behavior. The source
comparison verified that executable function bodies were identical to
Wave 4. The five timing trees passed static hygiene.

## Targeted replay

The same mutation sites from seed `20261231` were replayed before and
after the contract changes. This comparison covers the three bottleneck
crates and uses the same scoring rules on both trees.

| Crate | Wave 4 | Hardened contracts |
| --- | ---: | ---: |
| RSP | 2 / 9 | 7 / 9 |
| N64 | 3 / 8 | 7 / 8 |
| VR4300 | 4 / 8 | 7 / 8 |
| Total | 9 / 25 (36.0%) | 21 / 25 (84.0%) |

Both targeted runs contained two invalid mutations. Each valid mutant
either triggered a proof failure or survived. The unmodified proof
controls passed.

## Blinded replay

The contracts were frozen before seed `20261232` was generated. DGX-1
ran 108 mutants with 64 workers. The audit verified 110 receipts,
including the two unmodified controls. Of the 106 valid mutants, 85
were killed and 21 survived, for an **80.2%** kill rate. Two generated
mutants were invalid and none timed out.

| Crate | Killed / valid |
| --- | ---: |
| bits | 9 / 9 |
| bus | 7 / 9 |
| cop0_tlb | 6 / 9 |
| cache | 8 / 8 |
| rdp | 7 / 9 |
| pif | 6 / 9 |
| vi_ai | 8 / 9 |
| history | 9 / 9 |
| vr4300 | 6 / 9 |
| rcp_dma | 7 / 9 |
| rsp | 6 / 9 |
| n64 | 6 / 8 |

The run fell short of the 85% overall target and the seven-kill target
in each focus crate. The targeted before-and-after comparison measures
the gain on known sites. The blinded run uses a different sample.
