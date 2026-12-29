# Why two Count readings changed in the wait-first model

**All four held misses remain.** The packaged silent phase-3 reads at
trial indices 33 and 34 took **41 CPU clocks** on each of the three
matched challenges. They returned 20, 20 and 21 Count ticks. The
half-clock phase at the first Count instruction changed. The read
service time stayed the same. The [packaged study](drain_qualification.md)
still has four missed interactions out of 264 primary comparisons.

This is an offline explanation of a known discrepancy. The [plan](count_drift_plan.md)
pins the four images and original binary. The [second plan](count_wake_plan.md)
records the narrower question after the first trace. The three challenges
are the original wait-first silent phase-3 inputs from calibration batches
one and two and the held batch. Each was replayed on both loaders and both
observers. The 12 original outputs matched their instrumented repeats
byte for byte, including primer and measured step counts. All three ELF
silent runs matched their archived receipts and the follow-up repeats.
All 1,152 measured trials passed controls. No range was widened.

## Timing of the discrepancy

The [trace patch](../../tools/timing_candidate/count-drift.patch) logs
four instruction boundaries before and after each instruction, for
96 trials per leg. The load targets MI_INTR at index 33 or MI_INTR_MASK
at index 34. In both cases SP_STATUS is written three CPU clocks after
the opening Count read. Eight NOPs follow. The linked addresses of the
two opening instructions are 0x80002300 and 0x80002500.

For all 24 measured windows at these indices the queue was empty.
Using 562.5 MHz model ticks, the write was accepted nine ticks after
issue and due 108 ticks later. The load began 54 ticks after issue.
The remaining 63 ticks required 11 CPU clocks of waiting. No extra
synchronization clock was needed. MI service added 14 clocks to the
16-clock instruction spacing. The 41 clocks advance Count by
floor((41 + starting half bit) / 2). The [checker](count_drift_trace.py)
reconstructs each gap and read type independently, including the
other 94 windows. It also checks the primer windows before reduction.

| Silent ELF input | Primer exit cycle | Entry cycle at 33 | Entry cycle at 34 | Both half bits | Both raw Counts |
|---|---:|---:|---:|---:|---:|
| First | 737,384 | 1,162,393 | 1,163,575 | 0 | 20 |
| Second | 737,510 | 1,162,585 | 1,163,767 | 0 | 20 |
| Held | 737,447 | 1,162,489 | 1,163,671 | 1 | 21 |

Only the first two terms of the following interactions involve a posted
write. The order is write plus read, write alone, read alone, neither.
Compute the first minus the next two plus the last. Both calibration
rows gave the same four terms in each case.

| Index | Calibrations | Held | Held result | Frozen interval |
|---|---|---|---:|---|
| 5 | 24, 6, 17, 6 | 24, 6, 16, 6 | 8 | 7–7 |
| 6 | 20, 8, 16, 8 | 21, 8, 15, 8 | 6 | 4–5 |
| 7 | 20, 8, 16, 8 | 21, 8, 15, 8 | 6 | 4–5 |
| 14 | 24, 12, 23, 12 | 24, 12, 22, 12 | 2 | 1–1 |

The lower **read-only** controls contribute to all four misses. In 5
and 14 they account for the entire difference. A wider prediction for
just trials 33 and 34 would leave those cases unexplained.

## Primer publication and warm timing

In the silent ELF traces the primer's last closing Count instruction
finished at cycle 442,663, step index 89,677 in all three trials.
[CRC publication](common/n64p.c) began at cycle 454,354. Its inner
loop takes 193 fixed instructions per word plus one conditional XOR for
each selected bit. The [follow-up trace](../../tools/timing_candidate/count-wake.patch)
counts those XORs at 0x800043d8 across 993 words. The input challenges
differ, while the primer timed windows end at the same boundary.

| Input | XORs | CRC instructions | Other primer instructions | CRC cycles | Clocks since Count reset relative to first at trial 33 |
|---|---:|---:|---:|---:|---:|
| First | 15,748 | 207,397 | 174,066 | 207,490 | 0 |
| Second | 15,916 | 207,565 | 174,066 | 207,658 | +66 |
| Held | 15,854 | 207,503 | 174,066 | 207,596 | +33 |

The XOR totals explain the complete instruction-count differences.
Other stalls also affect cycles. At warm step 33 the ELF path reset
Count. At the end of step 34, Count was zero with half bit one in
every trial. Thus the original half bit cannot directly explain the
later difference. The [wake checker](count_wake.py) compares elapsed
clocks from this common Count state. It checks 31,239 stall or entry
records per input through step 85,000. Thirteen step durations differed.

The first divergence is step 64,229. The next refresh was scheduled at
tick 6,796,073 and could start on the memory clock at 6,796,080.
The second run reached it at that step. Held reached it at 64,245 and
first at 64,277. The same 486-tick refresh blocked each at a different
point. By step 64,293 this shifted elapsed time by +18 clocks for
second and +33 for held relative to first. Another group near step
66,197 left those offsets intact. At 67,790 only second blocked on
refresh, adding 50 clocks. At 71,229 and 71,682 it saved one clock each.
These 13 duration changes account for the complete relative shift to both
target trials. The odd +33 changes the held half bit. This tests model
accounting at instruction boundaries. It cannot determine physical
refresh service or exclude other models with the same timing.

## Why the MI.VI bit differs

All six measured normal runs entered with MI.VI pending, then cleared it.
The display initialization in the two versions of each observer uses
identical linked payload bytes. The loader changes the time of the clear
relative to the retained VI phase. VI interrupts were set for line 2.

| Normal loader | Half-line at clear | Cycles from clear end to first MI_INTR issue | Cycles from clear end to next IRQ step end | MI.VI high |
|---|---:|---:|---:|---:|
| Stub | 512 | 89,322–89,352 | 42,267–42,353 | 72/72 |
| ELF | 292 | 89,328–89,361 | 697,301–697,305 | 0/72 |

Both silent loaders left scanout unconfigured and read MI.VI low on
all 144 MI_INTR reads. These matched results concern the six-bit payload
of the read. They do not imply enabled VI delivery to the CPU. No new
physical reset or observation was made.

## Reconstruction and limits

The [archive](../../tools/timing_candidate/count-drift.json) contains
ordered raw discovery words, measured timing fields in packet order,
VI events, primer endpoints and the differing warm timing rows. It omits
the private challenges, images, raw transcripts and unrelated registers.
The public replay verifies the pinned reduction and calculations. It
cannot authenticate execution or recover discarded fields.

From this directory run the following commands.

```sh
python3 -B count_drift.py
python3 -B -m unittest test_count_drift test_drain_ip2 test_drain_qualification
```

For the two instrumented runners make two independent scratch trees.
From the repository root, for each of `drift` and `wake`, set `name`
and a fresh `d` and use the following commands.

```bash
git archive 4fcd348 crates tools/nemu64_runner | tar xf - -C "$d"
base=$PWD/tools
(
    cd "$d"
    for p in timing_candidate/{tandem,drain,lane}.patch external_suites/warm-entry.patch; do
        git apply --include='crates/*' --include='tools/nemu64_runner/*' "$base/$p"
    done
    sed -i 's/tick_562: 0,/tick_562: 3,/' crates/n64/src/pipeline.rt
    git apply "$base/timing_candidate/count-$name.patch"
    cd tools/nemu64_runner
    cargo-rattle build --release
)
```

The historical runner digests are pinned. Exact replay also needs the
original three private receipt directories, the two stub images and the
qualified ELF bundle. Keep temporary files outside the checkout. From
`tests/hw_probes`, use a new private output directory.

```bash
python3 -B count_drift_replay.py "$STUBS" "$BUNDLE" "$ORIGINAL" "$TRACE" "$OUT" "$FIRST" "$SECOND" "$HELD"
python3 -B count_drift_replay.py --wake "$STUBS" "$BUNDLE" "$ORIGINAL" "$WAKE" "$OUT" "$FIRST" "$SECOND" "$HELD"
python3 -B count_drift.py --build "$OUT" "$FIRST" "$SECOND" "$HELD" > "$OUT/reduced.json"
```

Scope remains warm NTSC I_boot, same-image primer, 8 MiB, pipeline
wait-first phase 3, no controller input, k ≤ 50 million instructions
per leg. No new proof axioms. All timing remains UNPINNED. All 22
primary interactions per observer remain unresolved on silicon.

## Future lab readiness only

* **VI.** Freeze the model and phase hypotheses before a new visit.
  Qualify the two physical-layout position pairs separately. Retain
  three normal and three silent warm measurements per span, both CPU
  banks, exact signed bounds and phase, hot-loop and restore controls.
  Compare each historical visit separately. Keep the stub and crossed
  emulator images out of the lab.
* **SP.** First verify the new phase reference and matched control
  leave the resident loop unchanged. Keep assertion and acknowledgement
  apart, split gap 18 from 19–22 and separate Cause reads from handler
  entry. Record a phase reference and VI state for a held visit. The
  matched model inputs here are never physical challenges.
* **Count.** Measure both the posted and the read-only controls. A phase
  observation added to the timed region changes the experiment. Qualify
  any new reference in a separate matched control before interpreting it.
  Do not select phase or update the 22 predictions from these results.

Any physical work requires separate approval, exclusive ownership,
verified private images, explicit reset type, manifest, fresh echoed
nonce and monotone sequences. Separate cold and warm populations and
stop at the first failed gate. Leave serialized SI queued pending a
safe discriminator for the unexplained +56. The spent overlap
authorization remains closed.
