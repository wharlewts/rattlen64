# DP FLUSH during a sync list

The [SDK 5.2 register header](https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm)
lines 310–361, 419 and 451 describe DP status and interrupt control.
[PipeSync](https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/n64man/gdp/gDPPipeSync.htm)
and [FullSync](https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/n64man/gdp/gDPFullSync.htm)
supply the two commands. The effect of FLUSH during an active list remains
an experimental question.

Use the [physical discovery procedure](README.md#physical-builds-and-offline-comparison).
The kernel writes 2,047 PipeSync commands and one terminal SyncFull to
uncached scratch RDRAM at physical addresses 0x002e0000–0x002e3fff.
It issues no drawing commands. A second SyncFull at 0x002e4100 checks
recovery after each trial.

Cases 1751, 1752 and 1753 write clear, set and clear respectively to
the FLUSH control, from one instruction site. The CPU samples status
immediately before and after the write, executes 131,072 iterations of
a three-instruction loop, samples again and clears FLUSH unconditionally.
This is an instruction horizon. No clock conversion is assumed.

| Index | Observation |
|---|---|
| 0 | MI.DP after initial acknowledgement |
| 1 | DPC_STATUS before writing the control |
| 2–4 | DPC_STATUS, CURRENT equals END, MI.DP after writing |
| 5–7 | DPC_STATUS, raw CURRENT, MI.DP at the end of the hold |
| 8–10 | Same three fields just after clearing FLUSH |
| 11–13 | Same three fields after waiting for idle |
| 14 | MI.DP after acknowledgement |
| 15–18 | Fresh SyncFull IRQ, idle status, CURRENT, acknowledged IRQ |
| 19–23 | Guards around the long list, both SyncFull high words and final guard |

DPC_STATUS is masked with 0x777, MI.DP with 0x20. The model drains the
list on DPC_END, so even its earliest sample is idle. On hardware,
use [flush.diagnose](flush.py) with the observed words keyed by case
and index. Its bracketed flag requires a busy DMA, command or pipe bit
on each side of SET_FLUSH, a latched FLUSH through the hold, both control
completions and successful recovery. The reads are sequential and cannot
establish the exact internal phase of the write. A short CURRENT with
no IRQ differs from a completed address with no IRQ. Neither alone
proves that a specific command was discarded.

Each poll is bounded by 16,384 reads. Check 1750.0 and the recovery fields
before repeating on hardware. A complete kernel writes 0x464c5331.
Other values identify an early return. Preserve its measurements and
the untouched 0xdeadbeef suffix. Stop DP submissions on a recovery
failure until the lab operator verifies DP idle and the source of the
failure. Keep the first capture.

| Stage | Failed condition |
|---|---|
| 1, 2 | SP halted without DMA, then DP idle and unfrozen |
| 3, 4 | DP ready in RDRAM mode, then MI.DP clear |
| 5, 6, 7 | Idle after release, MI.DP clear, CURRENT at END |
| 8, 9, 10, 11 | Ready for recovery, fresh SyncFull IRQ, idle, IRQ clear |
| 12, 13 | Recovery CURRENT at END, then guards and command sentinels intact |
