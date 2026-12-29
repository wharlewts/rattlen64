# Why two refresh schedules both score +158

**The same signed total comes from different loads.** At case 2925,
moving refresh to the line anchor only after the second phase wait
(01) gives the same +158 CPU clocks as starting at the anchor and
staying there (11). The extra refresh cost moves from load 19 of
the plain stub to load 36 of the packaged observer. Both images
have a positive sign in the contrast. In each instance the CPU
waits for 378 of the refresh's 486 ticks. That is 63 CPU clocks.

These are warm, model-only MB116 replays of the [split study](../../docs/validation/refresh-placement.md#follow-up-with-identical-history-through-the-phase-wait).
Scope is NTSC 8 MiB I_boot, no controllers, same-image warm primer,
pipeline mode, up to 50 million steps per leg and 120 seconds per
invocation. The [line-refresh archive](../../tools/timing_candidate/line-refresh.json)
pins image SHA-256s under `meta.images`, span 240. No new axioms or
hardware runs. Timing remains UNPINNED. All 576 position cells still
lack silicon scores. This study concerns one case only. It leaves
the earlier schedule rejection in force.

## What cancels

Totals below are measured by the guest. Indices start at one.
All three silent inputs yield the same numbers.

| Silent image | 01 total | 11 total | 11 minus 01 | Changed load costs out of 2,048 | First changed load |
|---|---:|---:|---:|---:|---:|
| Stub plain | 100,523 | 100,447 | −76 | 5 | 1 |
| Stub observer | 100,450 | 100,447 | −3 | 3 | 19 |
| ELF plain | 100,402 | 100,402 | 0 | 0 | — |
| ELF observer | 100,487 | 100,560 | +73 | 115 | 7 |

The contrast adds the first and last rows and subtracts both middle
rows. Thus −76 + 3 + 0 + 73 = 0. The following table applies those
same signs separately to each source of exposed delay. Use the common
562.5 MHz tick for the first four columns. Divide their sum by six for
the final column. A negative component is a signed difference across
images. The individual waits are nonnegative.

| Order and observer | Refresh | Base video transfer | Video row miss | Clock rounding | CPU clocks |
|---|---:|---:|---:|---:|---:|
| 00 silent | 2115 | 747 | 90 | 156 | 518 |
| 01 silent | 378 | 63 | 504 | 3 | 158 |
| 10 silent | 1620 | 693 | 135 | 144 | 432 |
| 11 silent | 378 | 99 | 477 | −6 | 158 |
| 00 normal | 171 | −99 | 0 | 6 | 13 |
| 01 normal | 0 | 0 | 0 | −12 | −2 |
| 10 normal | −801 | −297 | 0 | −30 | −188 |
| 11 normal | 0 | 0 | 18 | −6 | 2 |

The first bit specifies the original placement, the second the
placement for subsequent lines after the wait. Zero means the parent
schedule with refresh and the extra video fetch sharing a deadline.
One means refresh at the line anchor. For 11 minus 01 in the silent
arm the base video transfer rises by 36 ticks, the video row penalty
drops by 27 and rounding drops by nine. These cancel exactly.

## How the calculation is checked

The [Python reconstruction](vi_service.py) starts at the first setup
load with the pending slot, phase and bank state, including the
[additional video snapshot](../../tools/timing_candidate/vi-service.patch).
The model dispatches pending events at CPU service time. The scanline
is derived from video phase then, while the request deadline comes
from the RDRAM line anchor. Service uses one shared bus and separate
row state in CPU bank 2 and video bank 3. Every iteration fills CPU
row 261 then 257. Both accesses miss the open row, contributing a
constant 45-tick row penalty apiece. Only the second fill enters the
guest sum. The setup fill affects when the next service occurs.

For an isolated fill, arbitration, bus service, return and final CPU
delay cost 54 + 99 + 81 + 12 = 246 ticks, or 41 CPU clocks before
rounding. Add the eight clocks in the guest measurement for a baseline
of 49 clocks per iteration. At each request count only the portions
of refresh (486 ticks), nominal video transfer (99 ticks) and a video
row miss (45 ticks) that extend beyond arbitration, in that order.
Rounding includes alignment to the incoming nine-tick memory clock
and the outgoing six-tick CPU clock. This partitions the observed
wait locally. Removing a service would change later phases and requires
a new replay.

The reconstruction requires no inherited bank stall, no additional
deadline at the second arbitration, active video and a row miss on
each CPU fill. A failure of these scope checks stops reduction.
Advance by ten CPU clocks between setup and measured load and another
33 between measured load completion and the next setup. From the
single entry state, reconstruct all 4,096 load transitions per run
without reading the observed waits. Check the guest total and a hash
of both boundaries of each transition against the [reduced traces](../../tools/timing_candidate/vi-service.json).
All 96 traces matched, covering 393,216 loads with zero unresolved
boundary comparisons. Coordinates are relative to the 18-tick boundary
at or before loop entry. Each boundary includes clock, bus and bank-2
release, CPU row, line anchor and next slot, packed as six signed
big-endian 32-bit integers.

## Frozen one-clock intervention

Before running the [intervention](../../tools/timing_candidate/vi-phase.patch),
freeze [all predicted trace hashes and guest sums](../../tools/timing_candidate/vi-phase-plan.json),
SHA-256 `3ef280dda8ea514141cb1df22811211fd1db19035db1b398e533ead059c00ebb`.
Use the third archived input of each order, image and observer for each of
five arms. Reuse the same private input for all five. Leave all
earlier operations unchanged. Just before the first setup load at
0x80000a84, perturb a single model state element by nine ticks. Keep
the pending slot unchanged and require a matching pre-intervention
trace. Include an unmodified control for each of the 32 inputs.
Any mismatch in a control, entry state, load boundary hash or guest
sum rejects exact agreement. The challenge inputs were previously
seen. The perturbed trajectories are new.

| Arm | Perturbation | Predicted changed sums / 32 | Range in CPU clocks | Changed setup costs | Changed measured costs |
|---|---|---:|---:|---:|---:|
| 0 | None | 0 | 0 | 0 | 0 |
| 1 | Line anchor −9 | 30 | −143 to +13 | 2283 | 2706 |
| 2 | Line anchor +9 | 30 | −143 to +13 | 2362 | 2713 |
| 3 | VI accumulator −9 | 0 | 0 | 0 | 0 |
| 4 | VI accumulator +9 | 0 | 0 | 0 | 0 |

### Result

All [160 observations](../../tools/timing_candidate/vi-phase-result.json)
matched the frozen entry states, normalized load boundary digests and guest
totals. Every control passed. All 655,360 setup and measured loads across
these arms are covered by the digests, with zero unresolved model
comparisons. This validates the reconstruction on these states only.

A later line anchor (+9 ticks) split the previously equal silent +158
contribution into **+161 for 01 and +83 for 11**. In the ELF observer
alone the total changed by +10 clocks under 01 and −69 under 11.
An earlier anchor (−9) gave +158 and +162 respectively. The two VI
accumulator perturbations left the sums and individual load costs
unchanged. This is local sensitivity to the RDRAM event schedule. It does
not establish which schedule matches a console or bound the response to
larger perturbations.

A useful next test would introduce a deliberate one- or two-instruction
delay before the first setup load in a separately qualified guest, with
a matching instruction layout and identical cache footprint. Record both
setup and measured effects in the model before proposing a console
visit. A guest delay advances multiple clocks together. Do not treat it
as an exact implementation of an isolated nine-tick shift.

## Reproduction

The public reductions need only Python from the repository root.

```sh
python3 -B tests/hw_probes/vi_service.py
python3 -B tests/hw_probes/vi_phase.py
python3 -B tests/hw_probes/vi_phase_check.py
python3 -B -m unittest discover -s tests/hw_probes -p test_vi_service.py
```

For a private replay, generate each order with
[refresh_split.py](../../tools/timing_candidate/refresh_split.py), then
apply `vi-service.patch` and build the first set of runners. Apply
`vi-phase.patch` on top and build the second set. Put each set in
its own directory, executables named 00 through 11. Use the original
MB116 span-240 packaged manifest folder with its six pipeline inputs.
Provide the original split trace directory and a private image directory
with the four subdirectories stub-plain, stub-observer, elf-plain and
elf-observer. Use new output directories for seeds and interventions.

```sh
cd tests/hw_probes
python3 -B vi_service_replay.py "$MANIFESTS" "$TRACES" "$SEED_RUNNERS" "$IMAGES" "$SEEDS" --workers 4
python3 -B vi_service.py --build "$TRACES" "$SEEDS" | cmp - ../../tools/timing_candidate/vi-service.json
python3 -B vi_phase.py --predict | cmp - ../../tools/timing_candidate/vi-phase-plan.json
python3 -B vi_service_replay.py "$MANIFESTS" "$TRACES" "$SHIFT_RUNNERS" "$IMAGES" "$RESULTS" --shift --workers 4
python3 -B vi_phase_check.py --build "$RESULTS" | cmp - ../../tools/timing_candidate/vi-phase-result.json
```
