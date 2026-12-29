# Frozen redirect contrast

Before the first model job, fix four guest images and the following
predictions. All use 23 PipeSync commands followed by SyncFull. After
submitting the same 24-command list, read STATUS and delay one or
64 iterations, then FREEZE. The former targets startup, the latter
drain after all 24 words have been admitted. While frozen either
write END twice or write START at the final SyncFull and the same END.
Release unconditionally, sample CURRENT first, then monitor MI.DP,
acknowledge the first interrupt and check for a second after a long hold.
The critical polling path has a bounded count and fits one I-cache line.
Keep first versus subsequent trials separate.

Compare the original 23/42 retirement proposal with the first device
overlay and both corrections together. At startup expect frozen CURRENT
at the base with masked STATUS 0x122. The explicit redirect should
move CURRENT to command offset 23 while still frozen. Predict the
first CURRENT sample immediately after release in completed commands
relative to the original list base as follows.

| Startup intervention | Original | First overlay | Both overlays |
|---|---:|---:|---:|
| END twice | 0 | at least 2 | at least 2 |
| Redirect | 23 | 24 | 23 |

The original restarts startup regardless of a new START. The first
overlay preserves even superseded startup credit. The second discards
credit only for the explicit redirect. Expect one interrupt in all
startup arms, with MI.DP clear after ACK and at hold.

For drain expect frozen CURRENT at 24 with masked STATUS 0x62 and MI.DP
low. A redirect should move CURRENT to 23 while frozen. Expect 24
immediately after release for both interventions. Predict a low sample
after the first IRQ acknowledgement, then a second IRQ only for the
drain redirect. The original trailing SyncFull should retire before
the newly submitted copy. Require idle, recovery, guards and final
ACK everywhere. Preserve all misses, including observer disagreement.

Use both read orders, normal and silent, three shared offline challenges
0–2, warm NTSC I_boot with 8 MiB and same-image primer, no controller,
50 million model steps per leg, 120 seconds per invocation. No hardware,
new axioms or parameter selection. Timing remains UNPINNED.
