"""AI source controls, Nintendo SDK 5.2 rcp.h lines 448 and 609–658.

Each trial starts with 1,280 zero frames. Follow with a 512-frame marker
and one or two equal-length submissions. Each square wave uses amplitude
±8192 on both channels. The periods in stereo frames are 64 (marker),
32 (A) and 16 (B). DACRATE 1519 and BITRATE 15 select nominally 32 kHz.
The final zero buffer also drains. No sample identity is inferred from
registers or length. Playback and timing require an external observation.

Preflight records completion (or the one-based failed wait), initial
status and IRQ, OR of all frame readback errors for silence, marker, A
and B, then trailing silence status, drain and cleared IRQ. Trial rows
0–2 record the same three checks for the leading silence. Rows 3–7 show
marker status and IRQ, queue status before and after the optional third
submission and cleared IRQ. Rows 8–13 cover promotion status, nonzero
length, IRQ and its acknowledgement, drained status and final IRQ.
Rows 14–15 are submitted pointers, zero if omitted.
"""
from ai import BUSY, FULL, IRQ

BASE = 0x002A0000
A, B = BASE + 2048, BASE + 4096
TRIALS = ((A, 0), (B, 0), (A, B), (B, A))
GROUP = (1610, 1611, [10] + [16]*len(TRIALS))
QUIET = (BUSY, 0, 0)
CONTROL = (0x544F4E31, 0, 0, 0, 0, 0, 0, *QUIET)
EXPECTED = {(1610, i): w for i, w in enumerate(CONTROL)}
for cid, (second, third) in enumerate(TRIALS, 1611):
    words = (*QUIET, BUSY, IRQ, BUSY | FULL, BUSY | FULL, 0,
             BUSY, 1, IRQ, 0, 0, 0, second, third)
    EXPECTED.update({(cid, i): w for i, w in enumerate(words)})
