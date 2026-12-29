# Integrated DP source controls

This is the host portion of the [Figure 6A question](../../docs/patent-checks.md#memory-and-bus-contention).
The [fixture](src/main.rt) drives [DP MMIO](../../crates/n64/src/rdp_ops.rt)
directly. Each of 16 rows starts in a new untimed NTSC 4 MiB
`I_synthetic` model with no controller input and k = 0 CPU steps.
The unused 4096-byte zero ROM has SHA-256
`ad7facb2586fc6e966c004d7d1d16b024f5805ff7cb47c7a85dabd8b48892ca7`.
No added axioms, proof, CPU read phases or hardware measurements.
One physical question remains open, whether concurrent CPU reads
distinguish the two paths. Timing stays UNPINNED.

Each source starts with the opposite XBUS setting. The two selected
paths run the same five words at `0x200` in RDRAM or SP DMEM. They set a
four-pixel RGBA32 image at `0x100000`, select fill mode, set color, fill
a rectangle and issue SyncFull. The checker compares both command
buffers, both selector states, start/end/current, DP and RSP mirrors
of current and status, command and sync counts, MI DP, the color
register and four framebuffer words including two guards.

| Variant | Observation for each selector |
|---|---|
| 0, idle | No START or END write. Zero commands and pointers. Status `80/81` for RDRAM/DMEM. |
| 1, identical lists | Five commands, CURRENT = END = `228`, one SyncFull, one integrated completion and MI DP set. Pixels 1 and 2 equal `11223344`. |
| 2 and 3, decoy in RDRAM or DMEM | The unselected decoy changes nothing. Selecting it writes only pixel 1 with `55667788` and raises no DP interrupt. |
| 4, SyncPipe replaces SyncFull | Same five commands consumed and same pixels as variant 1. No completion interrupt. |
| 5 and 6, change only rectangle or color | Only pixel 1 changes from the guard, or both change to `55667788`, respectively. SyncFull still completes. |
| 7, START = END = `200` | Zero commands and unchanged pixels. Status `A8/A9` retains PIPE_BUSY and START_GCLK, unlike idle. |

Values in backticks in the table are hexadecimal. A drained list and a
SyncFull event are independent observations. [Results](results.json)
pin the console tree, fixture, big-endian lists and stdout. All 16 rows
matched using Rattle 0.1.0-preview.3. To reproduce from this directory run

```sh
python3 -B check_paths.py > /tmp/dp-results.json
diff -u results.json /tmp/dp-results.json
python3 -B -m unittest discover
```
