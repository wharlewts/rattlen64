# Wave 5 contract hardening

Wave 5 adds 16 postconditions across the bus, COP0/TLB, N64, PIF, RDP,
RSP and VR4300 crates. They describe MMIO preservation, direct uncached
translation and XContext fields, SP and COP0 effects, Joybus packet and
Rumble Pak results, the address CRC, RDP command accounting and write
bounds, RSP issue and vector results, and VR4300 trap and unaligned
load behavior. Executable source compared equal after proof erasure
and whitespace normalization. The firmware and release timing runtimes
did not change. The headless runner separately gained explicit EEPROM
and PAL handoff options.

## Frozen panel

All 108 mutations from seed `20261232` were replayed. The rebase
preserved each mutation's identity, crate, file, function, and exact
before/after source texts. Both proof controls passed, and all 110
receipts verified. The same two mutants were invalid. None timed out.

| Crate | Wave 4 killed / valid | Wave 5 killed / valid |
| --- | ---: | ---: |
| bits | 9/9 | 9/9 |
| bus | 7/9 | 9/9 |
| cop0_tlb | 6/9 | 8/9 |
| cache | 8/8 | 8/8 |
| rdp | 7/9 | 9/9 |
| pif | 6/9 | 9/9 |
| vi_ai | 8/9 | 8/9 |
| history | 9/9 | 9/9 |
| vr4300 | 6/9 | 8/9 |
| rcp_dma | 7/9 | 7/9 |
| rsp | 6/9 | 9/9 |
| n64 | 6/8 | 8/8 |
| **Total** | **85/106 (80.2%)** | **101/106 (95.3%)** |

The strengthened contracts killed 16 previously surviving mutations
and retained all 85 earlier kills. Five mutations survived, covering
TLB valid-bit selection, VI filter bounds, the single-precision
signaling-NaN combination, and SP and PI DMA source advancement.
This panel informed the contract work. The independent seed is the
generalization check.

## Independent seed

Seed `20261234` was generated after the contracts were frozen. The
sweep killed **81/107 valid mutants (75.7%)** out of 108 generated.
There was one invalid mutant, with both unmodified controls passing,
zero timeouts and 110 verified receipts. The builder restart interrupted
the initial attempt. The reported result comes from a complete rerun
against the unchanged source digest and seed.

| Crate | Killed / valid |
| --- | ---: |
| bits | 9/9 |
| bus | 8/9 |
| cop0_tlb | 8/9 |
| cache | 6/8 |
| rdp | 7/9 |
| pif | 7/9 |
| vi_ai | 8/9 |
| history | 6/9 |
| vr4300 | 5/9 |
| rcp_dma | 7/9 |
| rsp | 3/9 |
| n64 | 7/9 |

The fresh sample scored below 90%. Its mutation sites differ from
the frozen panel, so the result gives no paired before-and-after
estimate for unseen mutants.
