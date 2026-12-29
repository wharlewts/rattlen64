# Synthetic single-step immediate instructions

All **248 baseline rows** matched an independent Python integer oracle.
All six individual implementation errors changed exactly the destination
values predicted in the [fault plan](immediate-plan.md), with zero
unexplained comparisons in the [recorded runs](immediate.json).

| Instruction | Rows | Injected error | Wrong destinations |
|---|---:|---|---:|
| ORI | 48 | Truncate source to 32 bits | 16 |
| ANDI | 48 | Sign extend the immediate | 12 |
| XORI | 48 | Use OR | 12 |
| LUI | 24 | Zero extend the result | 8 |
| ADDIU | 32 | Zero extend the result | 12 |
| DADDIU | 48 | Zero extend the immediate | 24 |

For example, with register 9 holding `0x7fffffff`, ADDIU word
`0x25280001` writes `0xffffffff80000000` into register 8. DADDIU
word `0x65280001` writes `0x0000000080000000`. Each error uses a
fresh model copy. The 248 rows repeat across builds. They are
behavioral controls and do not count as proof refusals.

## Scope

The [Rattle fixture](immediate.rt) injects a single big-endian word
into RDRAM at physical 0x1000. Each case starts with a fresh synthetic
NTSC 4 MiB system, zeroed 4096-byte ROM SHA-256
`ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7`,
kernel mode, Status 0, Config 3, no pending interrupt, halted RSP
and no controller. Domain `I_synthetic`, horizon one untimed
`N64::step`, uncached KSEG1 instruction fetch. No added axiom,
hardware validation or guest reachability claim.

The [host check](immediate.py) reconstructs each word, register number
and expected destination. Cases include zero source, zero destination
and in-place writes. LUI uses source zero. ADDIU omits the two
source patterns outside sign-extended word range. The paired arm
changes MI Repeat, an initial delay-slot flag and a stale CPU
exception code together. It cannot attribute effects among these
three settings. The guest must leave no pending CPU exception code.

Each row checks the GPR frame, HI/LO, FPR, FCSR, LL bit, PC pair,
delay flag, Status, Config, TLB, halted RSP flag, MI mode, RDRAM
and cache state. Other RSP fields, timers, other COP0 fields,
exceptions and timing are outside this behavioral comparison.

## Replay

Run `python3 -B -m unittest test_immediate` here to verify the pinned
plan, all source and output digests, affected registers and sample
boundary values. To rerun the seven Rattle builds, supply a fresh
private directory and the Rattle toolchain.

```sh
python3 -B - "$PRIVATE" <<'PY'
from pathlib import Path
import sys
from prove_repeat_lw import MASKED, materialize
materialize(Path(sys.argv[1]),MASKED)
PY
python3 -B immediate.py --crates "$PRIVATE/crates" > "$PRIVATE/report.json"
cmp "$PRIVATE/report.json" immediate.json
```
