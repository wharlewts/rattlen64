# Does reporting during the primer change the next warm measurement?

**Yes for the clock references, with no change to the sampled SP bits.**
Altering one discarded expected-detail word changed the seven-word
warm reference in 206 of 216 matched model pairs. It preserved every
one of the 25,920 warm store residues and early IP2 bits.

## Intervention and predictions

The [previous experiment](sp_flip.md) changed the first warm command.
Here the guest commands and measured values stay fixed. In the
[host patch](../../tools/timing_candidate/sp-detail.patch), after
all 120 primer reads, we toggle bit 10 of the expected value for
case 3100 column 0 just before the guest records it as metadata.
The executed instruction is the recorder call at 0x80002ed8 for
normal or 0x800023f8 for silent. The marker requires the original
expected value 0x01010202. Exactly one call is affected. No command
or observed data argument is changed. The intervention assumes a
register edit with no simulated elapsed time. The warm leg executes
the original guest without an intervention.

The 216 passive controls reproduced the warm records of the original
arms in [the previous panel](sp-flip-results.json). We used the cold
sample bits and the linked CRC loop to predict the treated primer
step count before running it. Cold reference slots are suppressed.
Normal reporting includes a checkpoint and a final packet, silent
only the final packet. The [frozen plan](sp-detail-plan.json) has
SHA-256 `6f154ce9d5664479509b6f9f5cca86dd25c71e3d641916377f45a8ca275ce2bc`.
It predicts some changed reference words and deltas, and unchanged
inferred origins, issue residues and IP2 bits.

## Held result

The [treated runs](sp-detail-results.json) matched all 216 primer
step forecasts. The primer's 120 logged IP2 samples and their clocks
agreed in every pair. The reporting change added between −301 and
+609 retired instructions. End-of-primer CPU cycles changed in 206
pairs. Those same 206 pairs had changed warm references. Count deltas
changed in 107 and DPC_CLOCK deltas in 14. The latter 14 are a subset
of the 107. The first warm timed store changed CPU cycle in 189 pairs
and Count in 200. The joint reference identified the expected model
origin in every case. There were zero unexplained forecast mismatches.

This shows a mechanism for changing warm references without changing
the SP observations. It does not attribute the earlier 105 differences
between guest images to a single cause. The failed equal-step
prediction in the prior experiment stands.

## Scope and replay

Synthetic warm I_boot, 8 MiB NTSC, no controllers, timed pipeline,
same-image primer, 50 million steps per leg, 120 seconds per process.
Use ordinal 22 and the 36 clock images whose SHA-256s are recorded in
the [polarity plan](sp-polarity-plan.json). Pair order matches the
[command experiment](sp_flip.md). The runner hashes are in the
detail plan. Cold observations predict primer work only. No physical
runs or new axioms. Timing remains UNPINNED. The 38 common hardware
misses and three colliding observations remain unresolved.

Run the first two commands with the public files. For full replay,
apply the detail patch directly to each original queue observer,
without the command intervention. Use the same overlap and wait
binary names as in the command experiment. Keep private files
outside the checkout.

```sh
python3 -B sp_detail_check.py
python3 -B -m unittest test_sp_detail
python3 -B sp_detail_run.py "$CARRY" "$BINARIES" > "$CONTROLS"
python3 -B sp_detail_plan.py "$BINARIES" "$CONTROLS" | cmp - sp-detail-plan.json
python3 -B sp_detail_run.py "$CARRY" "$BINARIES" --held | cmp - sp-detail-results.json
```
