# Partial triangles across the 64-edge test budget

The five 64-edge failures are explained by the time allowed for the
corrected DP queue. On the exact sampled range, **69 edges** suffice
for the single [devchecks](devchecks/src/main.rt) DP test. All four
[devchecks2](devchecks2/src/main.rt) DP tests require **113 edges**
because their independent, uninterrupted reference also has to finish.
The original checks remain unchanged.

## Where the edges go

Times below count direct calls to `tick_rdp` since arming the list.
Every triangle is a four-word degenerate unshaded command.

| Event | No prefix or after rearming | Uninterrupted with PipeSync prefix |
|---|---:|---:|
| Startup ends | 23 | 23 |
| PipeSync admitted | — | 25 |
| PipeSync retires | — | 67 |
| Triangle issues or reports partial | 25 | 69 |
| Final SyncFull admitted if complete | 27 | 71 |
| MI.DP rises if complete | 69 | 113 |

At edge 64 after END extends the unprefixed list, CURRENT has reached
END but the final SyncFull has aged only 37 of 42 edges. In the prefixed
partial list, the first PipeSync has aged 39 of 42. It retires at 67
and the triangle needs two more edges to report partial. DMAs then
stop with CURRENT at the triangle, CMD_BUSY and CBUF_READY set.
Issuing a new END or releasing a frozen extension rearms the remaining
triangle and suffix. The already executed prefix stays retired.

Each devchecks2 reference gets just one budget of h edges. At h=69
through 112 the resumed path already has the intended final state.
Its reference still has a pending SyncFull or has yet to admit it.
Advancing the resumed side again cannot make that reference finish.

## Paired checks

The [plan](dp_partial-plan.md) fixed the windows before execution.
For each integer h from 63 through 128 the [witness](dp_partial/src/main.rt)
creates fresh complete, partial and peer states. It compares phase
endpoints and records every edge at h=128. Cases use the same original
addresses and initial byte counts.

| Base | Bytes | Extension | Partial ready | Full original pass |
|---|---:|---|---|---|
| 0x3000 | 8 | Direct, no prefix | 63–128 sampled | 69–128 |
| 0x3000 | 16 | After thaw | 69–128 | 113–128 |
| 0x000ffff8 | 24 | Frozen | 69–128 | 113–128 |
| 0x003fffd0 | 32 | After thaw | 69–128 | 113–128 |
| 0x1ff8 | 16 | Frozen | 69–128 | 113–128 |

In each read-order build all 330 trials finished with exactly one
triangle, one SyncFull and the intended prefix count after the extra
hold. Every queue was empty. A final hold after acknowledgement kept
MI.DP low and the other observed state unchanged. Both builds matched
the independent 10,624-sample prediction digest exactly. The full-state
comparison also checks divider, queue age, contents, register mirrors
and IRQ state. Zero unresolved differences within this model check.
A budget of 128 supplies 15 edges of margin over the later threshold
for this exact configuration.

NTSC 4 MiB `I_synthetic`, empty ROM SHA-256
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`,
halted RSP, no controller, guest instructions or new axioms. At most
896 direct DP edges on one instance. The two builds share the tested
path because CPU issue and posted writes are outside this test. No
silicon inference, timing UNPINNED. This says nothing about the AI checks.

## Reproduction

The [receipt](dp_partial.json) retains source, plan and trace digests
and contiguous passing windows by predicate. From `tools/timing_candidate`
run `python3 -B dp_partial.py` and `python3 -B -m unittest test_dp_partial`.
For a fresh comparison, apply the [corrected 23/42 tree](dp_device_boundaries.md)
for each read order. Run the witness once on each build and keep the
raw traces private.

```sh
(cd tools/timing_candidate/dp_partial && cargo-rattle run) > "$TRACE"
cd tools/timing_candidate
python3 -B dp_partial.py --build "$OVERLAP_TRACE" "$WAIT_TRACE" | cmp - dp_partial.json
```

The optional `--checks DIRECTORY` rechecks the DP output lines against
the projected windows. It was run on both sets of `devchecks.out`,
`devchecks2.out` and the corresponding `.128` logs from the separate
128-edge control. All 20 endpoint lines matched.
