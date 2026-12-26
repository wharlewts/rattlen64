# Emulator validation · 2026-12-26

## What changed

The previous Controller Pak handler acknowledged writes but always read zeroes. The new T07 smoke test failed before the change and passed afterward. Each PIF now owns four independent 32 KiB RAM regions. Attached ports retain bytes across commands and detachment. The stateless dispatch helper remains available for callers that supply no backing storage.

The model assumes valid [Joybus address check bits](https://github.com/NicoHood/Nintendo/wiki/N64) and uses the upper eleven bits for block selection. It treats addresses above the SRAM window as reads of zero and ignored writes. Bad transfer lengths return a length error. These are emulator assumptions. Address-error signaling, disk persistence, formatting, banking, Rumble Pak and Transfer Pak behavior remain outside this test.

The PIF smoke suite starts from synthetic reset state with no ROM. T08 writes and reads all 1,024 blocks on each of four attached ports in two passes with different byte patterns, for 16,384 PIF frames. T07 checks the boundary blocks, malformed writes, accessory address isolation and unplug/reinsert. Both are functional tests with no physical controller. All eight subsystem smoke programs passed. The Makefile now checks the success marker as well as process status.

The MI Repeat doubleword path bounds the shift operand locally to three bits. Its caller already passes an offset in 0–7. T19 checked all 24 SDL, SDR, SWL and SWR offsets against a byte reconstruction of the model.

## Reproduction and scope

Use `make smoke`, `make audit`, and the [probe instructions](../tests/hw_probes/README.md). The ROM runs below used `I_boot`, cold IPL3, 8 MiB RDRAM, no controller inputs and no injected faults. Runner SHA-256 was `34fe68d646b711d7f44e2d8f023331273f539fadc3fecc06c0e0db2a364a06d3`. All completed via EMUX exit. The step budget is per image. The probe hashes refer to built images before the per-run nonce. Logs and ROMs stay local.

| Image | SHA-256 | Budget | Observed steps |
|---|---|---:|---:|
| base4742 | 1cb29b9b005fe940305f37295bb0153dbf44b3a2805a2a2fa1253fba82abb314 | 500000000 | 350776672 |
| combined4746 | 2c695c26b97f9431c5738f132f8a11b74f15f39b4693735ff26953f95040b220 | 500000000 | 350867578 |
| compact4746 | a94e419c4f371b2244b2cee21b8e48d7628bf9b4238b67c3afb17c891498fbb2 | 500000000 | 355780225 |
| next_cf | ff5cacf30f2b57ee28d26f602f65340a5216082f4423722a4f66d7aef4ab3e83 | 50000000 | 2142274 |
| next_cf-silent | 7939e711683cb06fe9842ad76102b300469e41b0a927e845ddc0961a74c6f0ff | 50000000 | 243629 |
| next_ch | a33c62c2745139863e13d3e350aa91c03f05cce7a5cbb6f79538a88fb5bc71db | 50000000 | 1435270 |
| next_ch-silent | 10e3083b9e3f417446481f870cbb486255f3b06a29f18ade79b426a76201f091 | 50000000 | 122778 |
| next_tc | 7ecebc2b953e8968f53196f7d12d6d9be3be497785f871428b0e9e3081cfdbe5 | 50000000 | 3917302 |
| next_tc-silent | 79c8f8de2f4ec2b6eff651b566ba6027e955f67ff1ecb8c66c522032e5dcb17e | 50000000 | 337164 |
| next_tm | b10715af80f210faa0eb09a51db8bfda1e0e51f2ea5388d32f925b3af72f9d17 | 50000000 | 1911816 |
| next_tm-silent | f1d4ee5c1a2626b28374c376fc07231f894b7b9d1688e261bd2991ab56560afd | 50000000 | 157294 |

The upstream build at `2084333b19399632d9f33a734b3c053392d60b65` passed 4,742 cases. The separate combined build at `f53165dafa82e8fccf516527f797e8a7a9e4988d` passed 4,746 in both reporting modes. Those totals overlap. Each of the four paired probes matched its silent twin and its prior emulator baseline, covering 193 records per set. This includes 14 assertions, 24 MI model comparisons and 155 discovery records. T01 exhausted the 4,096-poll limit at five points on baseline. All 20 probe cases await physical comparison. Timing remains UNPINNED.

The [differential fuzzer](../tools/diff_fuzz/README.md) used eight workers, default vectors and parallel-rsp revision `9ab776a2ce28899769c4f911403234cac62fc799`. Synthetic inputs produced zero mismatches for 132,576 RSP, 249,433 floating-point and 133,500 CPU vectors. These are comparisons with software oracles.

## Verification boundary

The public audit previously enumerated ten crates and omitted PIF and VI/AI. It now checks the inventory against every crate manifest. The fresh run with cargo-rattle 0.1.0-preview.3+5e4eded2ac55 verified the kit, passed static hygiene, ran `cargo-rattle prove --no-cache` on 12 of 12 crates with a fresh cache per crate and rejected all 12 deliberate mutations. The three open shift goals in the MI helper no longer occurred. The audit now requires a proof-goal error and the corresponding crate theorem failure. Process failures alone cannot pass a mutation.

`antt-core --kernel both` checked the prebuilt logic kit (1,564 modules and 76,185 items). This used the logic axioms `Prim.Axiom.ac` and `Prim.Axiom.lem` and native extensions for char, nat and string. The preview kit lacks unpacked standard-library caches for independent per-crate replay. The crate verdicts therefore come from cargo-rattle. Independent kernel replay of the application theorems remains unresolved. These checks do not certify full console equivalence.

## Gaps

The earlier PeterLemon timing and extra-hardware failures remain open. This run did not retest those ROMs. Priority follow-ups are the CP0 Count/Compare boundary, interrupt delivery, COP2 memory operations and the remaining RSP cases. Full RDP rasterization and host audio/video output are still missing. No physical validation or game reachability claim follows from this report.
