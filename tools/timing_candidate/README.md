# Experimental pipeline review

The [source patch](tandem.patch) combines the eight tandem changes
with the subsequent CPU and device repairs. Two additional frame
guarantees now preserve the architectural state while recording
uncached LW data. This closes the earlier aligned-load obligation.
The [overlap](overlap-proof.json) and [wait-first](wait-proof.json)
builds each passed 12/12 crates and 25/25 standard controls. Both
independent kernels checked 8,983 modules per version. The reported
assumptions and limits are in each proof record. The extra contracts
did not change any of 336 matched model logs.

The additional [lane postcondition](proofs.md) rejects a one-bit
COP2 recording error that the frame guarantees allowed. Both timing
variants passed a second independent replay with that guarantee.
All 11 directed mutations were then rejected, including the one
used to develop the postcondition.

The [read-order study](read-order.md) isolates the extra IP2 misses.
Neither experimental build belongs in the release model yet. Timing
is UNPINNED. The [third-visit score](../../tests/hw_probes/phase_holdout.md#results-after-the-freeze)
uses one fixed phase and retains all misses.

## Reproduce in an empty scratch directory

From the repository root with the Rattle toolchain available, use a
fresh archive. The smoke packages expect to live directly under tools.

```sh
set -eu
d=$(mktemp -d)
git archive HEAD | tar -x -C "$d"
cd "$d"
git apply --check tools/timing_candidate/tandem.patch
git apply tools/timing_candidate/tandem.patch
# Optional, only for the wait-first experiment
# git apply tools/timing_candidate/drain.patch
git apply tools/timing_candidate/lane.patch
cp -R tools/timing_candidate/{tandem_checks,devchecks,devchecks2,vibus} tools/
(cd tools/tandem_checks && cargo-rattle run) | grep -Fx 'TANDEM_CHECKS ALL 9/9 PASSED'
(cd tools/devchecks && cargo-rattle run) | grep -Fx 'DEVCHECKS ALL 2/2 PASSED'
(cd tools/devchecks2 && cargo-rattle run) | grep -Fx 'DEVCHECKS2 ALL 8/8 PASSED'
(cd tools/vibus && cargo-rattle run) | grep -Fx 'VIBUS 24/24 MATCHED'
```

These are executable software diagnostics with synthetic machine
state and no controller requests. There is no external ROM, no
hardware or additional proof axiom. Bounds and instructions are in
the [CPU tests](tandem_checks/src/main.rt) and [device tests](devchecks/src/main.rt).
Read the final summary because the binaries can exit normally on a
failed observation.

* The original mixed write sequence moved the last acceptance time
  from 666 to 630 model ticks. It now advances to 684. A VI read no
  longer retires a posted acknowledgement before an intervening edge.
* Failed SC and SCD no longer drive the modeled bus or consume write
  slots. The bus records loaded data even when the destination is zero.
* Partial DP commands keep the ready flag until END advances. The
  status mask changed from 320 to 192. The 76-clock AI batch now
  prefetches 16 bytes like the split calls. It previously fetched 8.

Two of the nine CPU checks passed before repair. All eleven checks
passed after repair. [Eight additional checks](devchecks2/src/main.rt)
passed on both timing variants. Four DP tests vary partial submission,
freeze and resumption. Four AI sweeps compare complete states and
interrupts across 13 horizons each. Timing remains UNPINNED. In particular, the VI
scheduler still uses fixed bursts instead of following the active
horizontal window and X scale.

## Measured predictions

The [incoming](cp-first.json) and [repaired](rp-first.json) runs
used the same 78 warm 8 MiB I_boot inputs on one N64, with no controller
requests. These include the first two hourly visits, their two resident
repeat panels, the first margin panel and both tail panels. See
[the study](../../docs/validation/hourly.md) for manifests and hashes.
Each simulated boot primes the image using the
[warm-entry patch](../external_suites/warm-entry.patch), then re-enters
IPL3. This initial state is an assumption. Each leg is bounded by
50 million model steps. No instrumented cold observation is included.

| Model | Phase 0 | Phase 3 | Phase 6 | Best phase per reset | Outside all phases |
|---|---:|---:|---:|---:|---:|
| Incoming | 498 | 648 | 260 | 227 | 39 |
| Wait first | 442 | 640 | 236 | 236 | 67 |
| Repaired | 602 | 306 | 342 | 238 | 121 |

Counts are mismatched words. Immediate visibility missed 3,470.
The two rightmost columns use hindsight, first choosing a different
phase per reset, then allowing a different phase per word. Neither is
a boot-time predictor. Repairs improved local invariants but **raised
the phase-zero mismatch count by 104**. The [read-order study](read-order.md)
identifies 38 shared SP misses at gaps 19 through 22. No phase was chosen for release.

To regenerate, build the warm runner separately for each initialization
of `RdramTiming::new().tick_562` (0, 3, 6), changing only that literal.
Supply three executables in that order and the chronological private
[campaign inventory](../../tests/hw_probes/campaign.py) to
[phase_replay.py](../../tests/hw_probes/phase_replay.py). The incoming
result uses the original eight patches through `c7f59a6` applied to
`2608615`. The distributed patch adds proof annotations to the repaired candidate.
[Offline tests](../../tests/hw_probes/test_phase_replay.py) reconstruct
all three scorecards from the recorded sparse predictions and public
measurements. No transport or regression gate is relaxed.

In a separate matched-input sweep, all 168 default jobs passed.
Forty of 98 pipeline regression jobs stopped at a changed expectation
and 40 of 70 pipeline discovery jobs differed from their embedded
prediction, both before and after repairs. These are compatibility
failures. The earlier table compares against hardware directly.


## New discriminators

The [paired read probe](../../tests/hw_probes/drain_ip2.md) found
Count differences in 202 of 576 matched synthetic trials. Early IP2
and register readbacks alone did not distinguish the two models.
[Equal-span VI tests](../../tests/hw_probes/geometry_replay.md) still
missed all eight interaction verdicts in each of two separate warm
visits. See [the reconstructed comparison](geometry.json). No new
silicon measurement was made in this round.

The [one-step VI test](vibus/src/main.rt) isolates the scheduler using
a cold D-cache LW with an uncached instruction fetch, halted RSP,
empty ROM, synthetic NTSC 4 MiB state and no controller inputs or extra
axioms. Both lane-checked models reproduced all 24 groups of five
independent steps. The endpoint is the modeled bus-free tick. These
are characterization tests for a known limitation.

* The load targets the same row, its neighbor or a different bank.
  The video origin stays at 0x2000. Setting RI refresh bit 17 delays
  the first group by 486 ticks with and without video. That difference
  vanishes by the later three sampling points.
* At tick 4926 the same-row request with active video finishes 45
  bus ticks earlier than the blank control. At 4938 it finishes 54
  ticks later. The earlier burst leaves the row open and the later
  request contends for the bus. Both other placements show a zero
  difference followed by a 99-tick delay.
* Within each group, all four nonempty horizontal windows from
  [the geometry study](../../tests/hw_probes/viiso.md) produce
  identical endpoints. The scheduler checks for a nonempty window,
  then issues the same slots regardless of its width or X scale.
  [Two exploratory changes](../../tests/hw_probes/geometry_replay.md#horizontal-window-diagnostics)
  test whether limiting those slots is sufficient.

## Proof and runtime boundaries

Run `python3 -B tools/timing_candidate/check_evidence.py` before applying
any patch. The [proof report](proofs.md) separates preservation of
architectural state from the actual COP2 lane value. Every postcondition
is about the model. Nothing in these four replays establishes the
physical read-service order or the launch phase of the RCP.
