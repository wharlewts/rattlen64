# Does the step contract catch clearing MI Repeat?

**All six strengthened KSEG1 statements caught the same fault.** The
[previous build](repeat_projection-before.json) passed with and without
the extra clear. The [strengthened build](repeat_projection-after.json)
passed unchanged and refused all six faulty wrappers by name.

| Instruction and cache state | Armed rows with wrong mode and readback per faulty build |
|---|---:|
| LW hit | 4 |
| LW clean miss | 2 |
| LW invalid | 6 |
| SW hit | 4 |
| SW clean miss | 2 |
| SW invalid | 6 |

The [plan](repeat_projection_plan.md) separates these individual
postconditions from the full set of obligations on `N64::step`. An
earlier experiment changed the step body and hit tactic limits in
existing dirty replacement proofs. That result remains inconclusive.

In this panel each wrapper calls the unmodified step and promises
one existing hit, clean miss or invalid-line postcondition. In the
faulty build every wrapper adds exactly the same final operation,
`n.bus.mi.mode &= !0x80u32;`. Six functions compile together, giving
two builds per tree. This tests one error against six statements.
The old statements all required Repeat clear on entry and omitted
the final mode. The new statements cover both entry settings and
require exact MI_MODE preservation. The change in results reflects
both a broader input domain and a stronger output guarantee.

## Evidence and reproduction

The [witness](repeat_hits.md) supplies 144 rows per build. Only the
first step of KSEG1 rows uses a wrapper. KSEG0 and the second guest
read remain unchanged. Both faulty builds altered the same 24 rows.
Every changed row failed exactly the immediate MI_MODE comparison and
the guest readback. The other 120 rows matched. Zero unresolved
comparisons in this panel. Scope is `I_synthetic`, NTSC 4 MiB,
4096-byte zero ROM SHA-256
`ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7`,
no controller, two untimed guest steps, kernel mode, halted RSP,
no pending interrupt and no added axiom. These are development
prover results and synthetic observations. They carry no hardware
or independent kernel claim.

Run `python3 -B -m unittest test_repeat_projection` here to reconstruct
the four sources and check the plan, witness, complete expected output
digests and verdicts. For full replay supply a new private work directory
and use the Rattle toolchain.

```sh
python3 -B - "$PRIVATE" <<'PY'
from pathlib import Path
import sys
from prove_repeat_lw import EXTENDED, PRESERVED, materialize
for name,tree in (("before",EXTENDED),("after",PRESERVED)):
    materialize(Path(sys.argv[1])/name,tree)
PY
for name in before after
do
  python3 -B repeat_projection.py --crates "$PRIVATE/$name/crates" \
    --logs "$PRIVATE/$name/logs" > "$PRIVATE/$name/report.json"
  cmp "$PRIVATE/$name/report.json" "repeat_projection-$name.json"
done
```
