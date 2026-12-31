# Short PI DMA console observations

Three probe pairs were run on the physical N64, with three normal and three silent warm captures per pair. The board passed the transport canaries and completed each profile without a power restart during the measured captures. The auditor checked independent 24 KiB reads, a 720×480 frame and a unique nonce for each run. The polling and one-shot cases use the same cartridge-domain register values as the pinned Rasky ROM, an isolated cartridge-to-RDRAM transfer and a known 16-byte cartridge source. The idle holdout triggers no DMA. They use their own instruction stream and Count placement, so their numbers are not directly interchangeable with the Rasky timing summary.

The [decoded observations](pi-dma-short-observations.csv) contain every trial in all 18 console acquisitions and both modes of the warm-primer models. Blank previous-state timestamps mean the first sample already saw the new state. Count timestamps are relative to the instruction before the PI_WR_LEN store. The warm model uses the current geometry core with the experimental same-image primer, SHA-256 `de289e5bec555334f5e3cd624b192105c67ece0814d54f28d4ffff237a59bcaf`. The model's retained state is an approximation.

## Polling crossover

The [polling kernel](../../tests/hw_probes/probes/next_pi_short_asm.S) sweeps three lengths at each of ten offsets, including the three Rasky failures and adjacent controls. Exchanging the order of PI_STATUS and MI_INTR reads changes which register reaches the CPU first. Raw records retain the last old state and first new state for each register. These are CPU-visible sample times and only bound the underlying device event.

| Three-byte target | Read order | Console last BUSY | Console first idle | Model last BUSY | Model first idle |
| --- | --- | ---: | ---: | ---: | ---: |
| `0x7c2` | PI first | 108–109 | 138–141 | 115 | 128–129 |
| `0x7d0` | PI first | 108–109 | 138–139 | 115 | 128–129 |
| `0x7d6` | PI first | 108–109 | 138–139 | 115 | 128–129 |
| All three | MI first | 87–88 | 118 | 102 | 116 |

The BUSY-to-idle brackets overlap in all 36 matched target comparisons. All matched IRQ brackets overlap or share an endpoint. Hardware reaches these observations in five polls, compared with ten in the pipeline model. Across the panel, the last BUSY-to-idle gap is 30–31 Count in 345 of 360 hardware trials and 13–14 in 116 of 120 pipeline-model trials. The default model reaches idle on its first poll, consistent with synchronous PI completion. The gap discrepancy motivated an independent one-shot read measurement.

## One-shot deadline sweep

The [one-shot kernel](../../tests/hw_probes/probes/next_pi_edge_asm.S) repeats fresh transfers at seven Count deadlines from 100 to 148. It uses only one PI_STATUS or MI_INTR load inside the measurement window. Count immediately before and after that instruction bounds observation time without polling either MMIO register earlier in the trial. Cleanup polls after the timed read.

| Register read | Physical N64 bracket span in Count ticks | Pipeline model bracket span in Count ticks |
| --- | --- | --- |
| PI_STATUS | 11 (91), 12 (175), 13 (18), 14 (10) | 1 (96), 24 (2) |
| MI_INTR | 6 (191), 7 (103) | 1 (98) |

Parentheses give the number of observations. At the same programmed deadline, 7–12 of 98 bits differ per hardware run from the corresponding pipeline profile. The hardware read itself spans more Count ticks, so an equal programmed deadline does not establish an equal service time. Eight sweep groups show nonmonotonic responses across separately started transfers, preventing a stationary edge estimate from those sweeps. The original three short misses are therefore not evidence of a separate fixed PI DMA startup cost. The repeated read-service gap identified a separate timing error that affects guest polling.

## Read-service correction

The tested pipeline build charges 22 extra PClocks before a PI_STATUS word load and 10 before an MI_INTR word load. The values derive from the active one-shot read spans and the half-rate Count, with a one-tick baseline. This changes when the status is sampled as well as when the load returns. It adds no PI DMA startup time.

| Check | Geometry baseline | Read-service candidate |
| --- | --- | --- |
| Pinned Rasky PI DMA sweep | 24,512 vectors, three timing failures | 24,512 vectors, guest `SUCCESS` |
| Platform checks, pipeline | 5,088/5,088 | 5,088/5,088 |
| PI_STATUS one-shot span | 96 at 1 Count, two at 24 | 96 at 12 Count, two at 35 |
| MI_INTR one-shot span | 98 at 1 Count | 98 at 6 Count |
| PI_STATUS state differs at same programmed deadline | 34/294 | 28/294 |
| MI_INTR state differs at same programmed deadline | 19/294 | 27/294 |

All differing one-shot bit pairs have overlapping read windows in both models. The candidate improves typical read-service widths and the Rasky verdict. The count of same-deadline bit mismatches grows from 53 to 55. These absolute sampling times do not identify the internal service phase.

The held-out [systembench PI slice](pi-dma-buffer-timing.md#startup-experiment) measured 198, 1,571, 12,188 and 778,139 RCP clocks with the candidate, for lengths 8, 128, 1,024 and 65,536 bytes. The corresponding console values are 193, 1,591, 12,168 and 777,807. The errors improve in three of four lengths compared with the geometry baseline. The 128-byte error grows from 10 to 20 RCP clocks.

## Held-out idle reads

The [idle kernel](../../tests/hw_probes/probes/next_pi_idle_asm.S) issues no DMA. It measures a single instruction between Count reads, checks PI idle and MI.PI clear, and collects six repeats per register in each capture. The arithmetic control also samples a single instruction. Validated values remained consistent across captures.

| Read | Console Count span (observations) | Geometry model | Read-service model |
| --- | --- | --- | --- |
| PI_STATUS idle | 11 (11), 12 (20), 13 (1), 14 (1), 16 (3) | 1 (10), 24 (2) | 12 (10), 35 (2) |
| MI_INTR, PI clear | 6 (22), 7 (5), 9 (3), 13 (3), 14 (1), 15 (2) | 1 (12) | 6 (12) |
| PI_DOM1_LAT | 11–18 (36) | 1 (12) | 1 (12) |
| MI_MASK | 6–15 (36) | 1 (12) | 1 (12) |
| ADDU | 1 (36) | 1 (12) | 1 (12) |

The 12- and 6-tick medians also occur in the independent idle controls. The correction covers only the tested PI_STATUS and MI_INTR word loads in pipeline mode. The two 35-tick PI_STATUS samples are outliers already present with the geometry model's 24-tick samples. Adjacent registers still lack comparable timing in the emulator, and this correction does not reproduce either hardware tail distribution.

## Reproduction

Build a pair from a locally verified libdragon reference ROM and its license. Run only physically packaged images on hardware. The scorer accepts separately sealed captures in dispatch order and validates identities before decoding.

```sh
python3 -B tests/hw_probes/pi_short.py build "$REFERENCE" "$LICENSE" "$POLL_BUNDLE"
python3 -B tests/hw_probes/pi_short.py --edge build "$REFERENCE" "$LICENSE" "$EDGE_BUNDLE"
python3 -B tests/hw_probes/pi_short.py --idle build "$REFERENCE" "$LICENSE" "$IDLE_BUNDLE"
python3 -B tests/hw_probes/pi_short.py model "$WARM_RUNNER" "$POLL_BUNDLE" --warm
python3 -B tests/hw_probes/pi_short.py --edge model "$WARM_RUNNER" "$EDGE_BUNDLE" --warm
python3 -B tests/hw_probes/pi_short.py --idle model "$WARM_RUNNER" "$IDLE_BUNDLE" --warm
python3 -B tests/hw_probes/pi_short.py audit "$POLL_BUNDLE" warm "$POLL_CAPTURE"
python3 -B tests/hw_probes/pi_short.py --edge audit "$EDGE_BUNDLE" warm "$EDGE_CAPTURE"
python3 -B tests/hw_probes/pi_short.py --idle audit "$IDLE_BUNDLE" warm "$IDLE_CAPTURE"
```

| ROM | SHA-256 |
| --- | --- |
| `next_pi_short` | `1182935c79c364478845f122d618ad3d13d2a6432dd9be53db79e8b074f2fc3e` |
| `next_pi_short-silent` | `74677a39a63e3dfae0f6e4b036e9a98caa5e4b3631c9fd24148e5f6f23d60078` |
| `next_pi_edge` | `9b4314734fe64191e4967b6b3ca2cd0943829430fbf9f67c970fe31677136279` |
| `next_pi_edge-silent` | `d4166424549a3d9f17aff9714ce2fcb9cfcc518a34dc5d93dc4eb0281de0d6ec` |
| `next_pi_idle` | `92b158cdca7858402843f4f9d9ab7dc7c8f26521fee7a7350a6b46ed75ce41ac` |
| `next_pi_idle-silent` | `3cbfecd62d853fb0dd9ff1c6a17957cfed88bb29e9b26e7dd66a88f163eeb675` |

| Acquisition | Nonce | Matching capture-window SHA-256 |
| --- | --- | --- |
| next_pi_short-1 | `10cf7dd14b924bb2` | `0aa08d86e37cd596102f636f8b7cdc33ef57d02a07a1593f7b1b273a8cd3e6b9` |
| next_pi_short-silent-1 | `7ad802cb8eb4158a` | `b172a341ba29537fe65044fae254097539e32e0e88491f005b30f7e968fc79b6` |
| next_pi_short-2 | `1d775f9177e37087` | `c79bf6d63b56d2eb24fa3ff52aefa975f5090a4ab9039e21ce2520a0d7fa46ff` |
| next_pi_short-silent-2 | `925efb29459f80f2` | `7696a44681d14dedd35f245e6c2b9243e77b8a6f0e189d30fd909ce085b74670` |
| next_pi_short-3 | `053de176c689a27e` | `55ebd829272730359562d80bc46cbcbe8803ddf562635029639e3a28e08c8898` |
| next_pi_short-silent-3 | `127df8ed61cfafb6` | `d4f3894c56d2d942cb56b4c49e816a042772b78f6488e6a2448821e6744b6a84` |
| next_pi_edge-1 | `8095d33bbf418d85` | `e76a3d7ac7f7cb5bf765b79cec737f0edb85b3b2c6fd73056e0c79cb57351805` |
| next_pi_edge-silent-1 | `d47900b4ec99cad8` | `1562b75551a08c7abf819712d831b819829e0710860fb392d991890081b3e321` |
| next_pi_edge-2 | `e56e06522034b2f4` | `36cd252b2730e82ce6d669870005819a074bb0c7f0684a46072b9eaa0f31cbff` |
| next_pi_edge-silent-2 | `e5233503b7362d66` | `1f5a10144f5622d247685f902a7757b20be563e7867192a922722032cec8a72d` |
| next_pi_edge-3 | `86171e461dd531a8` | `b87c5f695385b697a42abe7ef59e0deb3f69db723ae9163400bc916fc8a71328` |
| next_pi_edge-silent-3 | `9cc230f64a829c9b` | `7a6dfea1d5a7303ad7aa9fa6ad88629e9b142abdf30555fa0afe9360bf6667c4` |
| next_pi_idle-1 | `51db55c744906bff` | `18bc906f083a24947f30e188f7a8c7d7556c789780220a5b8ac0211a4696c069` |
| next_pi_idle-silent-1 | `325ab6b5aafed3e7` | `b0589c2a2ce2a1d44f6cdf925ea5f64457f796301264ffd23a696c8972f1ab2a` |
| next_pi_idle-2 | `3497f6ecbf294b9f` | `7d3171d4ee528c02c9eb591b1ce81a9afceb964cddf5418a7fa2167611a21a67` |
| next_pi_idle-silent-2 | `6b4d599c101b38f6` | `6b34385fc02f5b78e3a98039bb95063e850509d4e5e40e2624fe1df19de53af4` |
| next_pi_idle-3 | `614b04c9c4ebe43c` | `dcedeb02a53d980eba10f79e6b800903d31d233bee66079b728120d12017dfda` |
| next_pi_idle-silent-3 | `db8e2806bf344449` | `5608cdbfb5e23b90b46c0ea7d9b095715afbb90cee559c52b900aa94d9a0f918` |
