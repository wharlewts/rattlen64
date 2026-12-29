# Software observations for RDP and VI mutations

The [published replay](pixel-witness.json) changed at least one output
for each of the 68 compilable edits in the [71-edit sample](new_holdout.md).
Of those, the proofs rejected 49 and accepted 19. The three invalid edits
(new-001, new-002 and new-004) remain excluded. All seven targeted proof
rechecks changed outputs too. There were zero timeouts, execution errors
or unresolved comparisons among these 75 replays.

The first 40-output run distinguished 74 of 75 edits. Only new-060,
which reverses the even-field condition, was unchanged. With serration
set, an even field length and old field 1, both toggling and clearing
produce zero. After seeing that result we added the same wrap starting
from field 0. The new vi-even output is 1 on the control and 0 on this
edit. All 40 original observations retained the same deltas in the rerun.
This extra test was selected after examining the result. It adds no
independent evidence about the general mutation rate.

Check the saved report, pinned changes, exclusions and proof identities
without invoking a compiler.

    python3 -B -m unittest discover -s tools/proof_mutation -p test_pixel_witness.py

Run from the repository root on a builder with cargo-rattle. The script
requires the crates from `6efac93460aec1649c1f5e824f0579918e0fa8cb`,
the two pinned plans, and their complete checked proof results.

    python3 -B tools/proof_mutation/pixel_witness.py --control
    python3 -B tools/proof_mutation/pixel_witness.py --workers 6 > pixel-witness.json

The intact control must match all 41 expected values before replay.
Each trial applies one body edit to a temporary copy and runs the same
program in a separate package. No crate in the checkout changes.
The [new sample](new_holdout.md) supplies every edit with a killed or
survived proof result. The additional seven cases from
[hourly-final-architecture](hourly-final-architecture.json) are
rdp-E3, E5, E6, E8 and vi_ai-E1, E7, E9. They are targeted rechecks.
Keep their counts separate when summarizing held-out behavior.

| Direct synthetic calls | Observable quantities |
|---|---|
| RDP reset and five command dispatches | Status, scissor, IRQ, primitive counts, synchronization counters, Z |
| One texture rectangle, first truncated and then complete | Two step results, individual busy flags, busy counters, status, current address, clock and executed count |
| Six status writes on fresh states, one resume and one counter clear | Set, clear, inactive and simultaneous flag commands, pending words with end_valid clear, clock and status |
| One five-pixel row | Center red 40 with two full-coverage neighbors at 80 and weight 3 gives 55 |
| Three field wraps on separate states and two fractional steps on a third | Field, IRQ return and latch, frame count, half-line, period and residue |

Each result retains its proof verdict. The `changes` mapping gives each
changed output's value. Look up its original value under `base`. A
difference in an internal field does not imply a guest-visible or
physical difference. An unchanged observation leaves equivalence open.
The unresolved total covers unchanged, timeout and error rows among
selected edits. Excluded proof failures to compile or timeouts are
listed separately under `excluded`. The default limit is 300 seconds
per build and run. Execution errors and timeouts cause a nonzero exit
after the report is written. A control failure stops replay immediately.

Scope is I_synthetic with the bounded direct calls above. There is no
ROM, controller stream, CPU instruction horizon, hardware measurement,
added axiom or proof claim. Timing remains unpinned. The selected
inputs target known edits, so this is a diagnostic of the sampled
mutations and cannot estimate general test coverage.
