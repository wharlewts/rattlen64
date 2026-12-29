"""Full AI queue register and signal controls, SDK 5.2 rcp.h 609–658.

Queue a 512-frame 500 Hz marker, then 512 frames of A (1 kHz) or B
(2 kHz). Confirm FULL before the intervention. Frequencies are nominal.
The third address always refers to the opposite candidate.

ID    Second buffer   Additional writes before promotion
2101       A          None
2102       B          None
2103       A          AI_DRAM_ADDR = B
2104       B          AI_DRAM_ADDR = A
2105       A          AI_DRAM_ADDR = B followed by AI_LEN = 0
2106       B          AI_DRAM_ADDR = A followed by AI_LEN = 0

The two controls must establish the signal labels. Compare 2103–04 with
the controls for address sensitivity, then 2105–06 with 2103–04 for a
zero-length strobe effect. A missing or distorted candidate stays open.
Do not infer playback from the pointer echoes or from AI_LEN. A zero
length while FULL is a hypothesis outside the SDK submission routine.

Same fields as tones.py. Index 6 observes BUSY/FULL after the intervention.
Preflight 2100.0 carries the failed AI wait ordinal, 254 if the queue
was not full, 255 if the Count guard timed out, or the completion magic.
Stop on these failures. Untouched later records are unexecuted. Each
trial has 1,280 frames of leading silence. A bounded Count guard holds
the nominal two-buffer interval even if the FIFO drains early. Actual
timing is UNPINNED. Keep late and dropped audio observations distinct.
"""
from ai import BUSY, FULL, IRQ

A, B = 0x002A0800, 0x002A1000
TRIALS = ((A, 0), (B, 0), (A, B), (B, A), (A, B), (B, A))
GROUP = (2100, 2101, [10] + [16]*len(TRIALS))
QUIET = (BUSY, 0, 0)
CONTROL = (0x4C415431, 0, 0, 0, 0, 0, 0, *QUIET)
EXPECTED = {(2100, i): w for i, w in enumerate(CONTROL)}
for cid, (second, address) in enumerate(TRIALS, 2101):
    words = (*QUIET, BUSY, IRQ, BUSY | FULL, BUSY | FULL, 0,
             BUSY if cid < 2105 else 0, int(cid < 2105), IRQ, 0, 0, 0, second, address)
    EXPECTED.update({(cid, i): w for i, w in enumerate(words)})
