# RSP reserved vector operations

**Six ROMs fail by default and four with `--pipeline`.** The table and single-op replay below describe the default path. With the [Window 16 spacing hypothesis](../../docs/window16.md), VACC and VSAC pass and 16 rows remain unresolved.

In default mode, the expected low accumulator slice differs from the emulator output in all eight lanes of 28 out of 48 rows. The destination, middle and high accumulator slices and control flags match. The external suite continues to count those rows as failures.

## ROM observations

The [PeterLemon reserved CP2 probes](https://github.com/PeterLemon/N64/tree/7085543e4a19d8c539fc9e0a4d2869e788b4ed4b/RSPTest/CP2/RESERVED) each exercise two function codes, four rows per code. The failing operations below are identified by the encoded six-bit function. For example, the four failures in V073 occur during VNULL.

| RSPCP2 probe | Failing function | Failed rows | ROM SHA-256 |
|---|---|---:|---|
| V073 | VNULL (0x3f) | 4/8 | `228a3323a0b9d9ca5c97a3e57ecbe56753c73f3c25e461afd17eae704ecc273c` |
| VACC | V30 (0x1e), V31 (0x1f) | 8/8 | `67eebd8f353b454c191031cb14531bd55995d458cdb20a98db178d057e0f51bc` |
| VEXTN | VINSN (0x3e) | 4/8 | `e6f063fb980aed273dd71cc63dcfa01573e98313b92a040a385d05f602c03940` |
| VEXTQ | VINSQ (0x3d) | 4/8 | `16fafc6927d1ce9a71a2ab6d5536ec7d43fd2f878ce0860647f63d1855f6b924` |
| VEXTT | VINST (0x3c) | 4/8 | `d1dd6494102c433e07536a574921de13717dd38d78756544ab42b0e66886730c` |
| VSAC | VSUM (0x1c) | 4/8 | `5b265ef51e77259c51b81189ef8f51789c5992a739b7e30d4988ed57b68ed457` |

The emulator run used `d36b1d6`, `rom_runner` with its trailing `--pipeline` option, and the post-IPL3 `I_boot` model with NTSC CIC-6102, 8 MiB and the ROM header entry point. There was no controller input. All six reached the VI loop within the 20,000,000-step limit per image. Timing is UNPINNED.

For this diagnostic run a temporary observer read the RSP's DMEM result block after each halt. The encoded operations and expected tables were checked against the ROMs. Replaying each operation with its input lanes and prior accumulator in both single-instruction harnesses reproduced the corresponding DMEM result in 48 of 48 cases. The replay and full ROM tests exercise different scopes. In particular, instruction replay cannot settle hazards across operations or task boundaries.

## Independent differential tests

The default generator now covers all 64 function codes. Its original 132,576 RSP inputs and labels remain unchanged when filtered to the original 44 codes. It adds 3,000 inputs per new code plus one explicit signed overflow, wraparound and register aliasing case per new code. The `I_synthetic` RSP tests execute one instruction per input, without ROM or controller data.

With [parallel-rsp at 9ab776a](https://github.com/Themaister/parallel-rsp/blob/9ab776a2ce28899769c4f911403234cac62fc799/rsp_jit.cpp#L875-L887), all 192,596 RSP comparisons passed. The companion COP1 and CPU tracks passed 249,433 and 133,500 comparisons respectively. No proof axioms changed.

The upstream dispatcher maps 0x3f to VNOP, which preserves the accumulator, and the other 19 added codes to [RSP_RESERVED](https://github.com/Themaister/parallel-rsp/blob/9ab776a2ce28899769c4f911403234cac62fc799/rsp/vfunctions.cpp#L835-L845). That operation writes zero to the destination and the wrapping lane sum to the low accumulator. The [ares decoder](https://github.com/ares-emulator/ares/blob/620acad1fa87ad7e04abc1994621e21932693064/ares/n64/rsp/decoder.cpp#L271-L335) and [MiSTer decoder](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/RSP_core.vhd#L1170-L1176) make the same distinction.

These checks establish agreement between software implementations. No console measurement was made. Silicon behavior remains unresolved for all 28 disputed rows. A discriminating follow-up would vary the prior accumulator, the spacing of vector operations and whether the RSP halts between them while holding the operand lanes fixed.
