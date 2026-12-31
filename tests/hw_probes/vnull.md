# VNULL accumulator retention

[Project64 #1939](https://github.com/project64/project64/issues/1939) points to the Peter Lemon V073 fixture. RattleN64 passes its four V073 cases and fails its four VNULL controls. The [pinned fixture](https://github.com/PeterLemon/N64/blob/7085543e4a19d8c539fc9e0a4d2869e788b4ed4b/RSPTest/CP2/RESERVED/V073/RSPCP2V073.asm) expects VNULL to clear the accumulator after a V073 program leaves known data in its low slice. The model retains that data. The directed probe lets a physical N64 adjudicate the discrepancy without inheriting the fixture's assertion.

The probe runs six bounded SP programs with a halt and explicit PC restart between programs. Each stores the destination vector and the high, middle and low accumulator slices using SQV and VSAR.

| Case | Instruction | Controlled input |
| --- | --- | --- |
| 5500 | V073 `0x4a01003b` | Fixture case D operands. ACCLO should contain `FFDC BB98 7754 3310 EECC AA88 6644 2200`. |
| 5501 | VNULL `0x4a00003f` | Fixture's first VNULL operands reloaded through LQV with the previous accumulator intact. |
| 5502 | VMUDM `0x4a010005` | Signed −32,767 multiplied by unsigned 32,529 in all lanes. The accumulator slices should be `FFFF:C077:FF11` per lane. |
| 5503 | VNOP `0x4a000037` | Matched nonzero operands and full accumulator. This controls for accumulator survival across a halt, IMEM rewrite and restart. |
| 5504 | VNULL `0x4a00003f` | The same nonzero destination and accumulator as VNOP. |
| 5505 | VMUDM `0x4a010005` | Zero operands exercise the observation path's explicit clearing control. |

The zero destination in the first fixture case cannot distinguish preservation from clearing. The later VNULL run uses a nonzero destination. No CPU reset intervenes between those starts.

## Reproduction

Build a physical bundle from the locally authorized and qualified libdragon ROM and license.

```sh
python3 -B tests/hw_probes/vnull.py --build REFERENCE.z64 LIBDRAGON_LICENSE OUT
```

The packager verifies both IPL3 stages, wraps the payload in the expected ELF envelope and emits a strict case manifest per ROM. Capture normal and silent separately using fresh nonces and the lab's dual-read transport verifier. To independently re-decode and score saved captures, use the loader checkout for the strict N64P codec:

```sh
python3 "$LOADER/tools/hw_diff/n64p.py" inspect-dual \
  "$CAPTURE/manifest.json" "$CAPTURE/window-a.bin" "$CAPTURE/window-b.bin" > "$ROWS"
python3 -B tests/hw_probes/vnull.py "$ROWS"
```

This requires all 97 records in order, checks the launch count, opcodes, arithmetic seed, VNOP and explicit clear controls, then classifies the two VNULL observations. A transport pass alone only establishes the launch count and record validity.

Both packaged images completed with matching results in both model timing modes. Each result contained 96 observations and one launch check. The model retained the low accumulator pattern across the fixture handoff, then retained all three full accumulator slices and the nonzero destination in the second VNULL case.


## Silicon result

Three normal and three silent warm console captures used distinct nonces, two identical 24 KiB cartridge reads per capture, and 720×480 frames. An independent decode recovered all 97 records each time. All 96 measured words matched across the six captures and the four model replays. The [compact receipt](../../docs/validation/vnull-silicon-replay.json) preserves the words and capture hashes.

Silicon retained the exact low-accumulator pattern across the V073 case D to first VNULL transition. It also retained all three nonzero accumulator slices and the nonzero destination in the matched VNULL run. The fixture’s expected zero accumulator after its first VNULL disagrees with hardware. This experiment does not adjudicate the fixture’s flag checks or every VNULL operand encoding.

Run the permanent hardware-backed model regression:

```sh
make -C tests/hw_probes -f Makefile -f Makefile.vnull vnull-regression \
  RUNNER=/absolute/path/to/nemu64_runner
```
