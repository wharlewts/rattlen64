# Switching between sync fetch and SetFillColor

The [sync-only panel](dp_source.md) tests where the model reads an
opcode. This panel asks **when the replacement can issue**. The
corrected model retains partial transfer credit across a source change
even when the replacement belongs to another command class. One or
three accumulated edges let SetFillColor issue one edge earlier than
it would with a fresh slot. Two accumulated edges change only internal
state in these cases.

## The observable difference

The [frozen schedules](dp_mixed-plan.md) predict both a shared divider
and a fresh transfer slot. Each of the 24 schedules runs in both
source orientations. The two sources disagree at the target word.
One encodes PipeSync and the other encodes SetFillColor. Both end with
SyncFull. Different fill colors identify which source the model used.
Every list crosses the 4 KiB XBUS boundary starting at 0x1ff8.
The switch occurs after the listed edge.

| Switch | Prior PipeSyncs | First changed read | Shared | Fresh | MI.DP asserted at shared / fresh |
|---|---:|---|---:|---:|---:|
| PipeSync to color at 24 | 0 | CURRENT advances one word | 25 | 26 | 69 / 70 |
| Color to PipeSync at 24 | 0 | CURRENT advances two words | 27 | 28 | 111 / 112 |
| PipeSync to color at 28 | 2 | CURRENT advances one word | 112 | 113 | 156 / 157 |
| Color to PipeSync at 112 | 2 | CURRENT advances two words | 115 | 116 | 199 / 200 |

With two earlier syncs, a switch after edge 28 retains one edge of
credit through the second retirement at 111. SetFillColor executes on
112. The potentially distinguishing MI.DP window is only one RCP edge.
An ordinary polling loop may miss it. A later sample of the final
color or IRQ alone cannot distinguish the two schedules.

The [witness](dp_mixed/src/main.rt) trace matches the shared schedule
on 14,448/14,448 samples, zero unresolved. The fresh schedule disagrees
in 16/48 cases and 1,220 samples. Of these, 12 cases and 32 samples
differ at a DP register or MI. The other four cases differ only in
divider state. This measures the modeled divider policy. The hardware
policy is unknown. Timing remains UNPINNED.

## Scope and replay

The corrected 23/42 model uses NTSC 4 MiB `I_synthetic` with halted RSP,
empty ROM SHA-256
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`,
no controller, no guest instructions and no new axioms. Direct writes
follow the specified RCP edge. Compare edges zero through 300. No
rendering, hardware session or source memory updates during execution.

The [receipt](dp_mixed.json) records the witness and raw trace digests,
first differences and totals for each policy. Case 2n begins in RDRAM,
case 2n+1 in DMEM for plan row n. The public scorer regenerates the
shared trace and compares both schedules. From `tools/timing_candidate`
run `python3 -B dp_mixed.py` and `python3 -B -m unittest test_dp_mixed`.
For a fresh trace use the corrected tree at the end of the
[second overlay procedure](dp_device_boundaries.md) from repository root.

```sh
p=tools/timing_candidate
(cd "$p/dp_mixed" && cargo-rattle run) > "$TRACE"
python3 -B "$p/dp_mixed.py" --build "$TRACE" | cmp - "$p/dp_mixed.json"
```
