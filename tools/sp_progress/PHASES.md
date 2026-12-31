# SI completion phase comparison

The [paired software traces](README.md) found that deferring SI
completion changed guest dispatch before the first graphics task.
This separate experiment asks whether those effects persist after early
startup and whether the same change applied later can restore progress.

The cohort contains the two high-poll cases, the active Super Mario 64
control, Body Harvest with early graphics and heavy polling, and Rat
Attack with few successful input reads. It is a selected diagnostic
cohort. None of these observations scores a release run.

## Protocol

Generate an independent, compact observer from the ordinary source
checkout. Keep all run paths and inputs private. Use the same PLAN, PANEL
and WORK as in the earlier comparison. Finish both earlier groups first.
The first command below needs a new build destination. The run requires
a new extension folder. The final command rechecks the frozen input
inventory, binary, sources, references and all logs without executing any
game.

```sh
umask 077
python3 -B tools/sp_progress/phase.py "$WORK/phasesrc"
(cd "$WORK/phasesrc/tools/rom_runner" && cargo-rattle build --release)
SP3="$WORK/phasesrc/tools/rom_runner/target/release/rom_runner"
python3 -B -m tools.sp_progress.extend "$FLEET" "$ROMS" "$IDENTITIES" "$PLAN" "$PANEL" "$WORK/phasesrc" "$SP3" "$WORK/primary" "$WORK/pairs" "$WORK/extension" --run
python3 -B -m tools.sp_progress.extend "$FLEET" "$ROMS" "$IDENTITIES" "$PLAN" "$PANEL" "$WORK/phasesrc" "$SP3" "$WORK/primary" "$WORK/pairs" "$WORK/extension"
```

Use two workers. The runner takes `--c1 ROM PAD CYCLES TV EEPROM MODE`.
It keeps the original default CPU step, VI cadence, synthetic IPL3,
controller stream, memory size and EEPROM configuration. The modes vary
the path for **new** SI requests. All queued transfers drain on the
existing RCP edges. A pending transfer retains its original schedule and
busy behavior across the boundary.

| Mode | VI indices 0–119 | VI indices 120 and above |
|---|---|---|
| Ordinary archived C1 | Immediate | Immediate |
| full | Deferred | Deferred |
| early | Deferred | Immediate |
| late | Immediate | Deferred |

VI 120 is an existing C1 observation boundary. In the earlier deferred
traces GT64 issued commands before it. Nightmare Creatures first issued
commands after it. Both changes in guest dispatch preceded it.
The observer records ISSUE before each TICK and END with cycle, cumulative
immediate issues, queued issues, busy rejections and a pending bit.
The sum of accepted issues must equal completed SI DMAs plus the pending
bit. Each window must use the specified issue path. Without a new queued
issue, only an already outstanding request can remain busy. It cannot
survive an immediate acceptance or the maximum modeled SI duration.
A busy rejection requires a previous pending transfer or a new queued
issue in that interval.

Check the full 20M projection against each matched earlier schedule.
Then run to 1B or 10,000 VIs, compare the control prefix and require the
full schedule's TICK and EDGE observations through 250M to match the
earlier paired experiment. Require shared TICK and EDGE rows through VI
120 between early and full and between late and ordinary. Keep every
input, binary, protocol and result hash in the private receipts.

For each run inspect deltas over the last four complete 60-VI intervals
before END. Report commands and syncs separately. Compare nonzero CRCs
only at adjacent retained ticks. This omits the partial final interval
from the tail comparison. The all-run CRC count still follows C1,
including the endpoint. A changing sampled CRC does not verify image
quality or gameplay. Actual packet latency, interrupt order on silicon
and the independent contributions of busy visibility and DMA completion
remain unresolved.

## Results on 2026-12-31

All 15 short controls and 15 one-billion-step runs passed the projection,
schedule and prefix checks. A separate verification invocation matched
the receipt byte for byte. Each cell below gives **commands / syncs /
adjacent CRC changes** across the full run, including END. Ordinary
values come from the earlier matched C1 panel. The other columns are
diagnostic only.

| Case | Ordinary | Full | Early only | Late only |
|---|---:|---:|---:|---:|
| Nightmare Creatures | 0 / 0 / 0 | 1447991 / 859 / 52 | 0 / 0 / 1 | 1438841 / 869 / 51 |
| GT64 | 0 / 0 / 0 | 467572 / 6241 / 0 | 8422 / 119 / 0 | 457822 / 6111 / 1 |
| Body Harvest | 52 / 2 / 0 | 3768092 / 2608 / 8 | 52 / 2 / 0 | 3809452 / 2628 / 7 |
| Rat Attack | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Super Mario 64 | 1110845 / 969 / 47 | 1081680 / 958 / 44 | 907693 / 469 / 46 | 930902 / 960 / 43 |

Both targeted cases reached VI 120 at step 43,748,391, with one
transfer pending under early deferral. Both pending transfers drained.
There were zero busy rejections in the observed phase runs. Under late
deferral GT64 first executed a command at 44,113,660 and Nightmare
Creatures at 71,602,067. Under early deferral GT64 reached 8,422
commands by VI 120 and added none thereafter. Nightmare Creatures
changed sampled CRC once under early deferral without any DP command.
No legacy stall stamp triggered in any of these runs.

Across the last four complete sample intervals, Nightmare Creatures,
GT64 and Body Harvest advanced both commands and syncs in **all four**
under full and late deferral and in **none** under ordinary or early
scheduling. Only Nightmare Creatures also changed CRC in all four
intervals with both full and late deferral. GT64 produced exactly 9,000
commands and 120 syncs per late interval in both schedules with a fixed
sampled CRC. Body Harvest likewise had no changes in those final
intervals. Rat Attack retained five P1 replies and zero commands across
all schedules. Super Mario 64 advanced commands and syncs in every
late interval on all schedules. Its supplied sample count changed from
969 to 957, 470 and 960 respectively. All other phase cases used empty
pads. The private phase.json retains counts, complete per-window issue
counters and the four final deltas for each run.

This supports an ongoing dependency on the SI completion schedule in
the default software model. The comparison cannot select a latency,
separate visibility from interrupt timing, certify a frame or predict
behavior on hardware. In particular a response to scheduling does not
justify changing the original scoring rules or timing defaults.

| SHA-256 scope | Digest |
|---|---|
| Compact source closure | `f239d3f25b921de84ffa463ed875fef9521ed99a6e837c81c29a15ac705ca70e` |
| Executable | `fb9034e0ff5b67db5270c03893e13d5d7855bbe8398f5fa803012b14db8bd9ea` |
| Original protocol | `85c78a31af38faa0974ed527b8456c470e975403d89de6648e0dfca176f0e09a` |
| Original receipt | `12c3a12ee837883b656b620cfde125670a41bb545da3961201ed38747adab8cd` |
| Reviewed protocol | `c9845474255a716ff8c032bb939938eeafc776d19ebb5a76fd69f06544b73adf` |
| Reviewed receipt | `12c3a12ee837883b656b620cfde125670a41bb545da3961201ed38747adab8cd` |

The [reviewed replay](README.md#reviewed-replay-on-2026-12-31)
validated the same inputs again against the original inventory. The schedule
checks include the pending request transitions described above. The
original protocol and logs remain separate.
