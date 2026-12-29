"""AI promotion length and interrupt observations, SDK 5.2 rcp.htm 609–658.

Rows 0–4 show first status/IRQ, second/third status and cleared IRQ.
Rows 5–9 show status after FULL clears, LEN >128, LEN >0, IRQ and
acknowledgement. Rows 10–15 show drained status, immediate and late IRQ,
late status, cleared IRQ and disabled status. Warm tests observed the last submitted length class on promotion
and no new interrupt after the final drain.
"""
from ai import BUSY, FULL, IRQ

TRIALS = [(0, 0)] + [(b, c) for b in (64, 1024) for c in (0, 64, 1024)]
GROUP = (1320, 1321, [3] + [16]*len(TRIALS))
EXPECTED = {(1320, 0): 0x51553031, (1320, 1): 0, (1320, 2): 0}
for cid, (second, third) in enumerate(TRIALS, 1321):
    status = BUSY | FULL if second else BUSY
    length = third or second or 256
    words = (BUSY, IRQ, status, status, 0,
             BUSY, int(length > 128), 1, IRQ if second else 0, 0,
             0, 0, 0, 0, 0, 0)
    EXPECTED.update({(cid, i): w for i, w in enumerate(words)})
