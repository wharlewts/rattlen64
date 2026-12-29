# DP counter clears and redirects

The [first device panel](dp_device.md) tested individual interventions.
This second [witness](dp_device_boundaries/src/main.rt) tests combinations
at five DMA stages. Timing remains **UNPINNED**. No console run.

## Scope

The same synthetic `tick_rcp` setup applies. Empty ROM SHA-256
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`,
`I_synthetic`, no controller, 4 MiB NTSC, halted RSP, no guest instructions
or proof axioms. Direct MMIO writes follow the indicated edge. The
four-word lists run 318 RCP edges. The 28-word lists run 1,326. Include
edge zero. Each list ends in SyncFull after a sequence of PipeSyncs.

| Stage | Intervention edge | Commands queued | Divider |
|---|---:|---:|---:|
| Startup | 11 | 0 | 11 |
| First transfer | 25 | 0 | 2 |
| Transfer with earlier commands queued | 28 | 2 | 1 |
| Drain after CURRENT reaches END | 40 | 4 | 0 |
| Two-word batch blocked by capacity | 80 | 25 | 0 |

The [event oracle](dp_device_boundaries.py) keeps the same prices and
queue size. FREEZE lasts seven edges. Where specified, the second
intervention occurs three edges into the pause. A redirect sets START to
the final word and writes the same END. Already admitted words survive.
A partially transferred batch contributes no credit. Start anew if the
queue is empty. A frozen redirect during drain may latch addresses but
cannot initiate DMA before resume. Counter clears reset the raw counters
without cancelling work. A later startup completion can set the command
counter again. FLUSH alone changes the flag for seven edges and permits
progress. Combined FLUSH and FREEZE pause work.

## Results

The [first overlay](dp_device_boundaries-v1.json) disagreed with this
oracle in 17 of 45 cases. Each entry counts divergent samples in one
case, including internal state. The first 26 cases remain separate.

| Intervention | Startup | First | Queued | Drain | Blocked |
|---|---:|---:|---:|---:|---:|
| Repeat END while frozen | 0 | 0 | 0 | 0 | 0 |
| Redirect while frozen | 71 | 71 | 6 | 0 | 0 |
| Resume and clear command counter | 195 | 195 | 0 | 0 | 0 |
| Resume and clear pipe counter | 58 | 44 | 41 | 0 | 31 |
| Resume and clear both counters | 195 | 195 | 0 | 0 | 0 |
| FLUSH alone | 0 | 0 | 0 | 0 | 0 |
| FLUSH with FREEZE | 0 | 0 | 0 | 0 | 0 |
| Clear both counters while frozen | 188 | 197 | 171 | 4 | 1,127 |
| Redirect without pause | 0 | 0 | 2 | 0 | 0 |

The first overlay retained stale transfer credit after some redirects.
Clearing a busy counter could drop an activity flag or restart startup.
Of 23,427 samples, 2,791 differed and 2,390 differed on MMIO or MI.
The [second patch](dp_device_boundaries.patch) resets the divider when
START redirects active work. It handles status writes without using
the raw counter clear as a cancellation request.

The [second overlay](dp_device_boundaries-v2.json) has zero unresolved
rows under the stated assumptions. Its complete trace matches the
independent prediction digest. Replaying the first panel reproduced
the [same trace digest and report](dp_device-overlay.json). Neither
panel validates the assumptions against hardware. Command memory
changes during transfer, address wrap of a whole list, dynamic source
switches, simultaneous CPU and RSP writes, and rendering remain open.

## Reproduction

From `tools/timing_candidate` run
`python3 -B -m unittest test_dp_device test_dp_device_boundaries`.
For a fresh run start at the end of the [first recipe](dp_device.md)
with the first patch applied. Keep raw traces private.

```sh
p=tools/timing_candidate
(cd "$p/dp_device_boundaries" && cargo-rattle run) > "$FIRST_MATRIX"
python3 -B "$p/dp_device_boundaries.py" "$FIRST_MATRIX" | cmp - "$p/dp_device_boundaries-v1.json"
git apply "$p/dp_device_boundaries.patch"
(cd "$p/dp_device_boundaries" && cargo-rattle run) > "$SECOND_MATRIX"
python3 -B "$p/dp_device_boundaries.py" "$SECOND_MATRIX" | cmp - "$p/dp_device_boundaries-v2.json"
(cd "$p/dp_device" && cargo-rattle run) > "$RECHECK"
python3 -B "$p/dp_device.py" "$RECHECK" | cmp - "$p/dp_device-overlay.json"
```

Second overlay console tree digest before any extra annotations is
`982f166e3684558b0bd520dd949553ca4243cd06239b20af95f8007fa9e2a6b4`.
