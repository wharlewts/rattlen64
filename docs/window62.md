# Window 62 · Tiny values and cancellation

**132 of 864 warm comparisons differed in each emulator mode.**
The CPU helper proofs describe the model's rounding and exception
policy. These hardware observations show why a proof of that policy
cannot establish agreement with the VR4300.

| Operation, both widths | Payload matches | FCSR matches | Both |
|---|---:|---:|---:|
| DIV | 216 | 216 | 216 |
| MUL | 204 | 192 | 180 |
| ADD | 192 | 168 | 168 |
| SUB | 192 | 168 | 168 |

* Multiplying the smallest normal by the predecessor of one in
  round-to-nearest returned signed zero on hardware. The emulator
  rounded to the smallest normal instead. Both set underflow and inexact.
* The successor of the smallest normal times the second predecessor
  of one produced the smallest normal in nearest and outward modes.
  The emulator also set underflow where the console set only inexact.
* Adding equal and opposite smallest normals, or subtracting equal
  smallest normals, returned underflow and inexact on hardware. Directed
  rounding could produce a signed minimum normal. The emulator treated
  cancellation as an exact zero.

All three examples appeared in both precisions. Further tests must
separate tininess before rounding, at full significand precision and
after alignment to the subnormal grid. Timing and exception behavior
outside these observations remain open. The report covers production
revision `663756d` and its warm diagnostic runner.

## Scope

Eight I_synthetic images, three warm runs per image, FR enabled, 8 MiB,
no controller, no enabled exception traps. FCSR starts at 0x01000000
plus the rounding mode before each operation. Each image executes 36
guarded operations in handwritten MIPS and ends after 108 observations.
All 20 kernel words and the input tables were pinned offline. Emulator
cap 50 million steps. No cold state or game replay, no extra proof axiom.
The [CSV](validation/window62.csv) gives raw operands, initial FCSR,
result and final FCSR. See the [SHA-256 pins and input generator](../tools/window47/tiny.py).
Run `python3 tools/window47/tiny.py docs/validation/window62.csv --score`.

## Isolated multiplication experiment

A private experimental build changed only multiplication's tiny-result
handling. It asks whether rounding the normalized product at full
significand precision crosses the minimum normal boundary before any
alignment for subnormals. It leaves the original policy in place with
FS off. Both emulator modes matched 216/216 warm MUL observations
and left the other operations unchanged. The 96 cancellation differences
remain. This is a development sample and the experiment is outside
the production crates. See [the separate observations](validation/window62-experiment.csv)
and the [experimental binary pin](../tools/window47/experiment.py).
