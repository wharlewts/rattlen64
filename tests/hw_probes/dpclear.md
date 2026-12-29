# Guest counter clears during a paused list

The [device-boundary experiment](../../tools/timing_candidate/dp_device_boundaries.md)
exercises raw writes on synthetic clock edges. This test issues the writes
from a VR4300 guest through CPU execution, posted MMIO and the guest readback
path. It compares the original retirement proposal with both subsequent
device patches applied. It cannot assign the difference to one patch in
isolation or determine which behavior occurs on silicon. Timing remains
UNPINNED.

Each trial rebuilds a guarded 70-command list with a final SyncFull. The
guest issues FREEZE, reads the counters, writes the selected mask, reads
again and releases unconditionally before polling. The two images order the
masks forward and backward. The [predictions](dpclear-plan.md) held on
192/192 trials, including 48 no-op controls across the two models. These
are the values while frozen after the intervention. STATUS uses mask 0x777.

| Write | BUFBUSY | PIPEBUSY | Initial STATUS | Corrected STATUS |
|---|---:|---:|---:|---:|
| 0 | 1 | 1 | 0x162 | 0x162 |
| 0x80 | 1 | 0 | 0x142 | 0x162 |
| 0x100 | 0 | 1 | 0x122 | 0x162 |
| 0x180 | 0 | 0 | 0x102 | 0x162 |

Of 96 paired trials, 72 changed only the targeted activity bits.
CURRENT held at command 30 in trial one and 28 in all subsequent trials
in both orders, then advanced after release. IRQ remained low through
the intervention and was high by the long hold. All ACKs, idle checks,
guards and recovery lists passed. Zero unresolved model prediction
differences, zero observer differences. Hardware comparison is open.

## Reproduction

[The receipt](dpclear.json) pins every image and binary by SHA-256. Each
row identifies model version, read order, group, silent transport and
challenge ordinal. Scope is warm NTSC 8 MiB I_boot, same-image primer,
no controller, 50 million steps per leg, 120-second invocation limit and
no new axioms. Each job records the 125 output words and stdout digest.
Both models use 23/42 timing, two-command fetches and queue capacity 26.
The normal and silent images use the same checked 318-instruction kernel
for each order. The static guest comparison table describes a synchronous
baseline. The discovery analysis scores observed values independently.

Run from this directory. Full replay needs the cross-toolchain, a licensed
reference and the original runners named `overlap-23-42` and `wait-23-42`.
Corrected executables are named `overlap` and `wait` in their own directory.

```sh
python3 -B dpclear.py
python3 -B -m unittest test_dpclear
make dpclear-images
python3 -B dpclear.py --build "$ROOT" "$REFERENCE" "$LICENSE"
python3 -B dpclear.py --model "$ROOT" "$INITIAL" "$CORRECTED" | cmp - dpclear.json
```
