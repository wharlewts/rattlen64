# Count write and software interrupt observations

The first observable disagreement is the Cause read at `0x80000b24`,
one instruction after writing Count at `0x80000b20`. With Count set to
`0xffffffff` and Compare left at zero, default mode returned `0x30008000`
and pipeline mode returned `0x30000000`. Timing is UNPINNED. This initial sweep was
emulator-only. See [the subsequent warm console measurements](window20-warm.md)
for the hardware results and remaining differences.

## Scope and replay

The runner was built from the code at the Window 17 baseline carried
forward to `78de63d`, SHA-256
`282f3375cc0c102c421056251e213f1882b56502c2a8ec573546225f3b4210ad`.
Every attempt starts at cold I_boot with 8 MiB and no controller input.
Each boot has a 50,000,000 step limit and a 120 second timeout.
No additional axioms or formal claims are involved.

The [replay tool](../tools/external_suites/timer_prefix.py) lists all ten
base ROM SHA-256 values. It requires local copies of the Window 20
diagnostic images under k0 through k4, each containing next_order.z64
and next_order-silent.z64. Run from the repository root.

```sh
python3 -m unittest discover -s tools/external_suites -p test_timer_prefix.py
python3 tools/external_suites/timer_prefix.py "$RUNNER" "$IMAGES"
```

Each boot uses zero padding and a fresh eight-byte nonce at cart offset
`0x03f00fc0`. The reader checks termination, sequence numbers, echoed
nonces, record keys, completion, CRC and checkpoint prefixes. All ten
checkpoint/silent pairs agreed across 92 records each. After the first
observation, the other 91 records were stable across prefix lengths
within each mode. A separate 20-boot replay reproduced the reported
values. The checkpoint comparison only bounds observer effects at these
sample points.

## Open questions for hardware

1. **IP7 visibility.** Each extra NOP moves both reads four bytes later.
   Pipeline visibility changes between k=3 and k=4. These are separate
   boots. Count is read one instruction after Cause.

   | NOPs | Default IP7 | Pipeline IP7 | Default Count | Pipeline Count |
   |---:|---:|---:|---:|---:|
   | 0 | 1 | 0 | 1 | 0xffffffff |
   | 1 | 1 | 0 | 2 | 0xffffffff |
   | 2 | 1 | 0 | 3 | 0 |
   | 3 | 1 | 0 | 4 | 0 |
   | 4 | 1 | 1 | 5 | 1 |

2. **Compare acknowledgement.** Both SW1 checks saw Cause `0x8100`
   with Count hazards first and either no acknowledgement or only an
   early acknowledgement. Writing unchanged Compare immediately before
   or after the final Count restore produced `0x0100`. With hazards last
   all four variants produced `0x0100`.
3. **Saved EPC.** Both SW1 checks in all eight orders reported
   `0x80001318` in default mode and `0x8000131c` in pipeline mode.
   Retain the hazard check even when the Cause values agree.
4. **Poll exhaustion.** At offsets 2 and 3 all three layouts exhausted
   4,096 iterations in both modes. At offset 4 only the default delay-slot
   layout exhausted the poll. See the [earlier boundary sweep](timer-boundary.md)
   for the distinction between original and extrapolated expectations.
