# Which SP reads move with dispatch?

**Only the first ACK at gap 18 changed IP2** in the held guest-delay
experiment. Changing delay length moved issue residues through trial 3.
Moving the same delay from before to after the seven reference stores
preserved every sampled queue trace. These are offline model results.
All 38 historical warm misses and three physical differences on matching
recorded trajectories remain unresolved. Timing stays UNPINNED.

## Protocol and controls

The [frozen plan](sp-dispatch-plan.json), SHA-256
`3e3cadb49154c0870268901b2808dc4aa19d7844d0114fe973246b3ce96e3861`,
pins the 80 images and three overlap runners. Use the
[carryover panel](spram.md) as training only. Index issue templates
by schedule, NOP count and origin inferred from Count and DPC_CLOCK
deltas. Neither the true origin, absolute clocks, status result nor
resident observations enter the lookup. Predict the bit by comparing
the [posted write deadline](sp_window.md) with the early read, taking
the new bit on a tie. Predict that moving equal padding across the
reference stores preserves the issue template and visible bits.

Start with all 48 verified private carryover images. In memory only,
relocate one or two existing NOPs after the seven handwritten stores
starting at 0x80000d54 in the unpadded payload. Check every store,
return and delay slot, regenerate the header CRC with the existing
loader, and preserve the resident code and return PC at each length.
No new platform image. Use ordinal 19 from the offline challenge
generator, separate from training ordinals 15–18. Scope is synthetic
warm I_boot, same-image primer, pipeline, NTSC 8 MiB, no controllers,
50 million steps per leg and 120 seconds per invocation. No hardware
runs or new axioms. Handler entry is outside scope.

Each treatment crosses three origins, four schedules, two reporters
and clock versus status. The [receipt](sp-dispatch-results.json) contains
240 runs. All 120 pairs passed origin classification, status validity,
Count equality, context, control, issue, resident and snapshot digest
checks. Every run passed the 480-snapshot queue check covering ordered
PCs, empty queue before posting, address and action, acceptance,
deadline, stalls, retirement and sampled IP2 versus the guest.
The 48 relocated clock runs also matched the corresponding original
clock runs in reference words, guest words, step count and trace digest.

## What changed relative to zero NOPs

Counts are clock-arm comparisons. Each row below holds for either
placement of the delay. The SP columns count changed issue residues
among 2,304 SP targets at gaps 17–22 per length. The all-trial column
also includes control gaps across all 2,880 observations.

| NOPs | Repeat | Swap | Margin | Tail | SP total | All trials | Changed IP2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 8 | 6 | 4 | 8 | 26 | 32 | 2 |
| 2 | 2 | 8 | 2 | 2 | 14 | 16 | 4 |

At origin zero, repeat's first ACK returns IP2 **1, 0, 0** for zero,
one and two NOPs. Swap returns **0, 0, 1**. Both reporters agree.
At origins 3 and 6 both schedules return **1, 1, 1**. The exposed
change uniquely identifies origin zero among these three overlap
variants. It cannot distinguish the other two, establish uniqueness
against other timing models or identify physical phase. Residue 3
makes the deadline exactly 114 ticks, while 0 and 6 miss by three
and six ticks respectively. Later moves between 0 and 6 preserve the
old bit. No gap-18 assertion changed here.

The frozen predictions matched all 14,400 clock-arm residues and bits,
including 11,520 SP targets. The earlier conservative rule abstained
on 46 of these targets (8, 9, 10, 9, 10 in treatment order). The 122
prior abstentions remain part of the training panel. One fresh input
and deterministic paired treatments give limited transfer evidence.

## Next independent test

Freeze a first-trial **assertion** at gap 18 with a matching ACK,
keeping the timed store and Cause PCs fixed. Include gap 17 and 19
controls and all three displacements. Test both overlap and wait-first
on fresh matched challenges. Predict the issue residue and read bit
before replay. A polarity reversal at equal residue tests the deadline
rule. Reject origin identification if both timing policies reproduce
the same shift pattern at different origins. Retain physical visit gates.

## Reproduction

From this directory, use the public summaries or regenerate with the
private carryover bundles and three pinned queue binaries.

```sh
python3 -B sp_dispatch_check.py
python3 -B -m unittest test_sp_dispatch test_spram test_spref
python3 -B sp_dispatch.py "$CARRY" | cmp - sp-dispatch-plan.json
python3 -B sp_dispatch_check.py --run "$CARRY" "$P0" "$P3" "$P6" | cmp - sp-dispatch-results.json
```
