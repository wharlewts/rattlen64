# What does the model see at the SP visibility boundary?

**Two console resets disagree at three early IP2 reads even though
their instrumented model traces agree for all 120 trials.** The resets
are `t1:tail` run 2 and `t2:tail` run 3, numbered from one. Both used
the silent tail image with SHA-256
`f2aec1485e92efbebb7bfaee5d55781cbf46b71621ef357165c0190ff4714664`.
At 2841.8 (gap 22 assertion), 2842.4 and 2842.5 (gap 21 assertions)
the first reset returned the old bit and the second returned the new
bit. For each initial phase independently, the four model snapshots
per trial match in all 21 recorded fields over the entire leg. This
was the only equal trace pair among 66 same-image reset pairs in each
phase. Even a deterministic rule given that whole recorded trajectory
and the absolute trial number would have to miss at least three words.

The records come from the [historical SP inventory](sp_history.md)
and a separate **model-only diagnostic**. No hardware clocks, queue
entries or physical bus transactions were observed. Equal model
snapshots leave actual reset state and hidden device state unknown.
The comparison cannot establish random behavior or a physical latency.

## Panel and checks

The [runner patch](../../tools/timing_candidate/sp-queue.patch)
logs to stderr before and after the SW at `0x80001788` and the early
MFC0 Cause at `0x8000188c` on the measured leg only. It reads model
fields directly and executes the original step once. Each snapshot
records step, PC, boundary, CPU cycles, 562.5 MHz model tick, queue
length, last acceptance, head deadline, tail issue, deadline, address
and value, MI interrupt and mask, Cause, GPR 24, JR target, Count,
bus-free tick, line tick and event index. GPR 24 after MFC0 supplies
the sampled bit. The boundary times do not resolve intra-step events.

The 30 chronological warm `I_boot` inputs use 8 MiB, no controller
requests and the same-image primer assumption. See the [archive](sp_history.md#scope-and-reconstruction)
for the six ROM hashes and original console scope. Each run allows
50 million steps per leg and 120 host seconds for the runner. The
instrumented overlap model reproduced every [archived prediction](../../tools/timing_candidate/rp-first.json)
and measured-leg step count on all 90 replays at initial ticks 0, 3 and
6. Each yielded a validated signature and 120 paired trials. No new
proof axioms apply. Timing remains UNPINNED.

| Initial tick | Model misses / 3,600 | Gap 18 misses / 576 | Shared misses / 3,600 | Pending at early read | Same queue state in contrasting same-slot peers / 76 | Shared misses with such a peer / 38 |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 370 | 332 | 38 | 702 | 45 | 32 |
| 3 | 52 | 14 | 38 | 1,044 | 76 | 38 |
| 6 | 52 | 14 | 38 | 1,044 | 60 | 33 |

Each row compares to the same 3,600 historical observations. The
720 controls agree at every phase. The shared misses are the 38
observations missed by all three read orders at all three phases,
at gaps 19–22. Each has two same-slot comparisons in the same reset
where the model matches the console. These failures remain unresolved.

## Where the model changes its answer

Every watched SW entered an empty queue. The first available acceptance
tick was the next multiple of nine at or after issue plus six.
The previous acceptance never delayed this slot. The deadline lay
108 ticks after acceptance for SP or 63 for the MI mask. The early
read started exactly `6 × (gap + 1)` ticks after issue. Both watched
steps consumed one model CPU cycle. All three initial phases followed
the same rule. The new bit appeared when the read started at or after
the deadline. In every replay the MI state at that boundary agreed
with the returned bit and the final guest observation of that bit.

At phase 0, 342 gap-18 reads landed on the deadline and 234 landed
three ticks early. At phases 3 and 6 all 576 were early. At phase 3
every gap-19 read landed exactly on the deadline. Among the 38 shared
misses, 17 landed on it and 11, 8 and 2 landed **6, 12 and 18 ticks
after** it. All shared misses had empty queues at the read at every
phase. Changing only the model's equality convention cannot recover
the later observations.

For the local comparison, group observations by write address and
value, issue tick modulo nine, relative acceptance, posted delay,
sample offset, read duration, queue occupancy, MI.SP, MI mask and
Cause.IP2 at the four boundaries, plus the sampled bit. Even allowing
a separate majority prediction per group chosen with hindsight leaves
**52/3,600 errors in each phase**. This bound applies only to functions
of those fields. A useful next discriminator would measure an independent
phase reference before entering the resident sequence and test whether
it separates otherwise indistinguishable runs. Any added read needs
a matched observer control and a held-out visit.

## Reproduce

From this directory run `python3 -B sp_queue.py` and
`python3 -B -m unittest test_sp_queue test_sp_history test_phase_replay`.
The [receipt](../../tools/timing_candidate/sp-queue.json) records 60
distinct local states indexed by a 120-character sequence per leg.
It also retains a SHA-256 digest of all four snapshots over the whole
leg and per-trial digests for comparisons where a shared miss occurred
at that image and absolute trial. Digests use compact JSON integer
arrays in the patch's field order. The offline checks reconstruct
the schedule, MI states, deadlines, archived predictions, paired
comparisons and unresolved counts. Digests support equality checks,
without recovering absolute clocks from the reduced file.

For regeneration, save the runner patch from this revision. In a disposable checkout of `71740da`, apply
`tools/timing_candidate/tandem.patch`, `tools/timing_candidate/lane.patch`,
`tools/external_suites/warm-entry.patch` and the saved
`tools/timing_candidate/sp-queue.patch` in that order. Build three
separate release runners in `tools/nemu64_runner` with
`cargo-rattle build --release`, changing only the initial
`RdramTiming::new().tick_562` literal to 0, 3 or 6. From the analysis
directory with the original private chronological inventory and binaries
available, run

```sh
python3 -B sp_queue.py --replay "$INVENTORY" "$PHASE0" "$PHASE3" "$PHASE6" \
  --workers 4 | cmp - ../../tools/timing_candidate/sp-queue.json
```

The instrumented executable hashes are included in the receipt.
A different build can change those identities. The inventory and
captures remain private. No console interaction is involved.
